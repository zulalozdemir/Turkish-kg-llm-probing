# -*- coding: utf-8 -*-
"""OpenRouter API client, Turkish translation helper, and Excel report exporter."""

from __future__ import annotations

import io
import re
import time
from typing import Dict, List, Optional, Tuple

import pandas as pd
import requests
from openpyxl import load_workbook
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from core.templates import SYSTEM_PROMPT

API_URL = "https://openrouter.ai/api/v1/chat/completions"

# Deneyde kullanılan altı model (Gemma ailesi, Qwen ailesi, DeepSeek ailesi); ardından eski kayıtlı modeller.
PRESET_MODELS = [
    "deepseek/deepseek-v4-pro-0813",
    "deepseek/deepseek-v4.1-flash",
    "qwen/qwen3.5-27b",
    "qwen/qwen3.5-9b",
    "google/gemma-3-27b-it",
    "google/gemma-3-12b-it",
    "google/gemma-3-27b-it:free",
    "deepseek/deepseek-chat-v3-0324",
    "nvidia/nemotron-3-ultra-550b-a55b",
    "qwen/qwen-2.5-72b-instruct",
]

# Düşünme (reasoning) bu model önekleri için kapatılır: {"reasoning": {"enabled": False}}.
# DeepSeek V4 ve Qwen 3.5 düşünme token'larıyla max_tokens'ı doldurup cevabı boş bırakabiliyordu.
# Gemma ve diğerlerine reasoning parametresi hiç gönderilmez (deneyle aynı).
REASONING_OFF_PREFIXES = ("deepseek/deepseek-v4", "qwen/qwen3")


def reasoning_kapatilmali(model_name: str) -> bool:
    return model_name.strip().lower().startswith(REASONING_OFF_PREFIXES)

CEVIRI_PROMPT = (
    "Aşağıdaki kısa cevabı Türkçeye çevir. Özel isimleri Türkçe Vikipedi'de kullanılan "
    "adlarıyla yaz (örnek: Texas → Teksas, Boötes → Çoban takımyıldızı, "
    "barred spiral galaxy → çubuklu sarmal galaksi). Cevap zaten Türkçeyse aynen yaz. "
    "Sadece çeviriyi yaz, açıklama ekleme.\n\nCevap: {metin}"
)


def call_openrouter(
    api_key: str,
    model_name: str,
    user_prompt: str,
    system_prompt: Optional[str] = None,
    max_retries: int = 3,
    timeout: int = 90,
    provider_order: Optional[List[str]] = None,
    disable_thinking: bool = True,
    keep_all_lines: bool = False,
    max_tokens: int = 1024,
) -> Tuple[str, str, float]:
    """Send a chat completion request to OpenRouter.

    Returns:
        (cleaned_answer, raw_or_error_detail, latency_seconds)
    """
    if not api_key or not api_key.strip():
        return "ERROR_API_FAILED", "OpenRouter API anahtarı girilmedi.", 0.0

    headers = {
        "Authorization": f"Bearer {api_key.strip()}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://comp491-kg-probing.local",
        "X-Title": "TurkLink-KG-Probing-UI",
    }

    payload: Dict[str, object] = {
        "model": model_name.strip(),
        "messages": [
            {"role": "system", "content": system_prompt or SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.0,
        "max_tokens": max_tokens,
    }
    if disable_thinking and reasoning_kapatilmali(model_name):
        payload["reasoning"] = {"enabled": False}
    if provider_order:
        payload["provider"] = {"order": provider_order, "allow_fallbacks": True}

    t0 = time.perf_counter()
    last_err = ""

    for attempt in range(max_retries):
        try:
            response = requests.post(API_URL, headers=headers, json=payload, timeout=timeout)
            elapsed = time.perf_counter() - t0

            if response.status_code == 200:
                data = response.json()
                if "error" in data:
                    last_err = f"OpenRouter error: {data['error']}"
                    time.sleep(2)
                    continue

                choices = data.get("choices", [])
                if not choices:
                    last_err = "Empty choices list"
                    time.sleep(2)
                    continue

                content = choices[0].get("message", {}).get("content")
                if content is not None and str(content).strip():
                    raw_text = str(content).strip()
                    clean_ans = re.sub(r"<think>.*?</think>", "", raw_text, flags=re.DOTALL).strip()
                    if keep_all_lines:
                        return clean_ans, raw_text, elapsed
                    lines = [line.strip() for line in clean_ans.split("\n") if line.strip()]
                    final_ans = lines[-1] if lines else clean_ans
                    return final_ans, raw_text, elapsed

                last_err = "Empty model response"
                time.sleep(2)

            elif response.status_code == 429:
                wait_time = min(8 * (attempt + 1), 20)
                last_err = f"HTTP 429 Rate Limit ({response.text[:160]})"
                time.sleep(wait_time)
            else:
                last_err = f"HTTP {response.status_code}: {response.text[:220]}"
                if response.status_code in (401, 402, 403, 404):
                    return "ERROR_API_FAILED", last_err, elapsed
                time.sleep(3)

        except Exception as exc:
            last_err = f"Bağlantı hatası: {exc}"
            time.sleep(2)

    return "ERROR_API_FAILED", last_err, time.perf_counter() - t0


def translate_prediction_tr(
    api_key: str,
    model_name: str,
    metin: str,
    cache: Optional[Dict[str, str]] = None,
) -> str:
    """Translate a short non-matching LLM answer to Turkish for secondary check."""
    text = str(metin or "").strip()
    if not text or text == "ERROR_API_FAILED":
        return text
    if cache is not None and text in cache:
        return cache[text]
    ans, _, _ = call_openrouter(
        api_key=api_key,
        model_name=model_name,
        user_prompt=CEVIRI_PROMPT.format(metin=text),
        system_prompt="Sen kısa ifadeleri Türkçeye çeviren bir çevirmensin.",
        max_retries=2,
        timeout=45,
    )
    if ans == "ERROR_API_FAILED":
        return text
    if cache is not None:
        cache[text] = ans
    return ans


def build_excel_report_bytes(df_res: pd.DataFrame) -> bytes:
    """Build a formatted multi-sheet Excel report identical to zulal_code_v2.ipynb."""
    if df_res.empty:
        return b""

    successful_df = df_res[df_res["status"] == "success"].copy()

    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        if not successful_df.empty:
            overall = pd.DataFrame(
                [
                    {
                        "Total_KG_Triples": df_res["task_id"].nunique(),
                        "Expected_Requests": len(df_res),
                        "Successful_Requests": len(successful_df),
                        "Failed_Requests": len(df_res) - len(successful_df),
                        "Exact_Matches": int(successful_df["exact_match"].sum()),
                        "Contains_Matches": int(successful_df["contains_match"].sum()),
                        "Overall_Exact_Accuracy": round(successful_df["exact_match"].mean() * 100, 2),
                        "Overall_Contains_Accuracy": round(successful_df["contains_match"].mean() * 100, 2),
                    }
                ]
            )
            method_summary = (
                successful_df.groupby(["model", "prompt_method"])
                .agg(
                    Total_Questions=("task_id", "count"),
                    Exact_Matches=("exact_match", "sum"),
                    Exact_Accuracy=("exact_match", lambda x: round(x.mean() * 100, 2)),
                    Contains_Matches=("contains_match", "sum"),
                    Contains_Accuracy=("contains_match", lambda x: round(x.mean() * 100, 2)),
                )
                .reset_index()
            )
            relation_summary = (
                successful_df.groupby(["relation", "prompt_method"])
                .agg(
                    Total_Questions=("task_id", "count"),
                    Exact_Accuracy=("exact_match", lambda x: round(x.mean() * 100, 2)),
                    Contains_Accuracy=("contains_match", lambda x: round(x.mean() * 100, 2)),
                )
                .reset_index()
            )
            overall.to_excel(writer, sheet_name="Genel_Ozet", index=False)
            method_summary.to_excel(writer, sheet_name="Prompt_Bazli_Analiz", index=False)
            relation_summary.to_excel(writer, sheet_name="Iliski_Bazli_Analiz", index=False)

        df_res.to_excel(writer, sheet_name="Tum_Yanitlar", index=False)

        manual_df = pd.DataFrame(
            {
                "task_id": df_res["task_id"],
                "subject": df_res["subject"],
                "relation": df_res["relation"],
                "KG_Target": df_res["target"],
                "KG_Target_Label": df_res.get("target_label", ""),
                "Target_Type": df_res.get("target_type", ""),
                "Prompt_Method": df_res["prompt_method"],
                "Prompt": df_res["prompt_text"],
                "Model_Prediction": df_res["prediction"],
                "Prediction_TR": df_res.get("prediction_tr", ""),
                "Exact_Match_Automatic": df_res["exact_match"],
                "Contains_Match_Automatic": df_res["contains_match"],
                "API_Status": df_res["status"],
                "Manual_Check": "",
                "Manual_Correct_Answer": "",
                "Manual_Notes": "",
            }
        )
        manual_df.to_excel(writer, sheet_name="Manuel_Kontrol", index=False)

    buf.seek(0)
    wb = load_workbook(buf)
    header_fill = PatternFill(fill_type="solid", fgColor="123C69")
    header_font = Font(bold=True, color="FFFFFF")

    for ws in wb.worksheets:
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(vertical="center", wrap_text=True)
        ws.row_dimensions[1].height = 28
        for col_cells in ws.columns:
            col_letter = get_column_letter(col_cells[0].column)
            max_len = max((min(len(str(c.value or "")), 50) for c in col_cells), default=12)
            ws.column_dimensions[col_letter].width = max(13, min(max_len + 3, 52))

    if "Manuel_Kontrol" in wb.sheetnames:
        ws_m = wb["Manuel_Kontrol"]
        mc_idx = list(manual_df.columns).index("Manual_Check") + 1
        dv = DataValidation(type="list", formula1='"Doğru,Yanlış,Kısmen,Kontrol Edilmedi"', allow_blank=True)
        ws_m.add_data_validation(dv)
        mc_letter = get_column_letter(mc_idx)
        dv.add(f"{mc_letter}2:{mc_letter}{ws_m.max_row}")

        em_idx = list(manual_df.columns).index("Exact_Match_Automatic") + 1
        em_letter = get_column_letter(em_idx)
        ws_m.conditional_formatting.add(
            f"{em_letter}2:{em_letter}{ws_m.max_row}",
            CellIsRule(operator="equal", formula=["1"], fill=PatternFill(fill_type="solid", fgColor="C6EFCE")),
        )
        ws_m.conditional_formatting.add(
            f"{em_letter}2:{em_letter}{ws_m.max_row}",
            CellIsRule(operator="equal", formula=["0"], fill=PatternFill(fill_type="solid", fgColor="FFC7CE")),
        )

    out_buf = io.BytesIO()
    wb.save(out_buf)
    out_buf.seek(0)
    return out_buf.getvalue()
