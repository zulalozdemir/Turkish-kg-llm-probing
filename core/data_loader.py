# -*- coding: utf-8 -*-
"""Data loading utilities for KG datasets, Before->After diffs, and probing results."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import streamlit as st

from core.evaluation import temiz

APP_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = APP_DIR / "data"
RESULTS_DIR = DATA_DIR / "results"
GUNCEL_KG_PATH = DATA_DIR / "kg_guncel_kaynaklar.xlsx"


def _clean_df(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    return df


def _load_guncel_sheet(sheet_name: str, ensure_cols: Tuple[str, ...] = ()) -> pd.DataFrame:
    """Load and clean one sheet from data/kg_guncel_kaynaklar.xlsx."""
    if not GUNCEL_KG_PATH.exists():
        return pd.DataFrame()
    df = _clean_df(pd.read_excel(GUNCEL_KG_PATH, sheet_name=sheet_name))
    if {"head", "relation", "tail"}.issubset(df.columns):
        df = df.dropna(subset=["head", "relation", "tail"]).reset_index(drop=True)
    for col in df.columns:
        df[col] = df[col].apply(temiz)
    for col in ensure_cols:
        if col not in df.columns:
            df[col] = ""
    if "task_id" not in df.columns or (df["task_id"] == "").all():
        df["task_id"] = [f"TASK_{i + 1:03d}" for i in range(len(df))]
    return df


@st.cache_data(show_spinner=False)
def load_main_kg_sheet3() -> pd.DataFrame:
    """Load Sheet3 (main updated KG dataset, 222 triples)."""
    return _load_guncel_sheet(
        "Sheet3",
        ensure_cols=(
            "page_title",
            "head_qid",
            "head_label",
            "head_kind",
            "head_type",
            "tail_features",
            "tail_qid",
            "tail_label",
            "tail_kind",
            "tail_type",
            "source",
        ),
    )


@st.cache_data(show_spinner=False)
def load_wd_dbp_relations_kg() -> pd.DataFrame:
    """Load KG_WD_DBP (relations mapped/verified against Wikidata & DBpedia, 222 triples)."""
    return _load_guncel_sheet(
        "KG_WD_DBP",
        ensure_cols=(
            "page_title",
            "head_qid",
            "head_label",
            "head_kind",
            "head_type",
            "tail_features",
            "tail_qid",
            "tail_label",
            "tail_kind",
            "tail_type",
            "source",
            "wd_relkey",
            "wd_pid",
            "wd_property_en",
            "wd_property_tr",
            "wd_direction",
            "wd_check",
            "wd_other_links",
            "dbpedia_property",
            "dbpedia_check",
            "mapping_note",
        ),
    )


@st.cache_data(show_spinner=False)
def load_entity_types_kg() -> pd.DataFrame:
    """Load KG_entity_tur (entity types retrieved from Wikidata & DBpedia, 222 triples)."""
    return _load_guncel_sheet(
        "KG_entity_tur",
        ensure_cols=(
            "task_id",
            "page_title",
            "head_qid",
            "head_label",
            "head_kind",
            "head_type",
            "wd_head_type_en",
            "wd_head_type_tr",
            "wd_head_type_qid",
            "dbpedia_head_type_class",
            "dbpedia_head_type_en",
            "dbpedia_head_type_tr",
            "tail_features",
            "tail_qid",
            "tail_label",
            "tail_kind",
            "tail_type",
            "wd_tail_type_en",
            "wd_tail_type_tr",
            "wd_tail_type_qid",
            "dbpedia_tail_type_class",
            "dbpedia_tail_type_en",
            "dbpedia_tail_type_tr",
            "wd_pid",
            "wd_property_en",
            "wd_property_tr",
            "wd_check",
            "dbpedia_property",
            "dbpedia_check",
            "mapping_note",
            "iliski_adi",
            "cevap_turu",
            "f4_metin",
            "tur_not",
            "dogrulama_notu",
        ),
    )


@st.cache_data(show_spinner=False)
def load_kesin_kg() -> pd.DataFrame:
    """Load the 116-triple probing KG (kesin_kg.xlsx) with deduplication."""
    path = DATA_DIR / "kesin_kg.xlsx"
    if not path.exists():
        return pd.DataFrame()
    df = _clean_df(pd.read_excel(path))
    if {"head", "relation", "tail"}.issubset(df.columns):
        df = df.dropna(subset=["head", "relation", "tail"])
        df = df.drop_duplicates(subset=["head", "relation", "tail"]).reset_index(drop=True)
    df["task_id"] = [f"TASK_{i + 1:03d}" for i in range(len(df))]
    for col in ("head_qid", "head_label", "head_type", "tail_qid", "tail_label", "tail_type", "tail_features", "KG yapısı", "page_title"):
        if col not in df.columns:
            df[col] = ""
        df[col] = df[col].apply(temiz)
    return df


@st.cache_data(show_spinner=False)
def load_corrected_v3_kg() -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Load KG_duzeltilmis_ilk800_v3.xlsx (corrected triples + deleted triples)."""
    path = DATA_DIR / "kg_duzeltilmis_v3.xlsx"
    if not path.exists():
        return pd.DataFrame(), pd.DataFrame()
    df_corr = _clean_df(pd.read_excel(path, sheet_name="KG (düzeltilmiş)"))
    df_del = _clean_df(pd.read_excel(path, sheet_name="Silinenler"))
    for col in df_corr.columns:
        df_corr[col] = df_corr[col].apply(temiz)
    for col in df_del.columns:
        df_del[col] = df_del[col].apply(temiz)
    return df_corr, df_del


@st.cache_data(show_spinner=False)
def load_raw_kg() -> pd.DataFrame:
    """Load raw triples.csv from Benchmarkv2."""
    path = DATA_DIR / "raw_triples.csv"
    if not path.exists():
        return pd.DataFrame()
    df = _clean_df(pd.read_csv(path))
    for col in df.columns:
        df[col] = df[col].apply(temiz)
    return df


@st.cache_data(show_spinner=False)
def build_before_after_diff() -> pd.DataFrame:
    """Match rows in kg_duzeltilmis_v3.xlsx against raw_triples.csv via kaynak_satirlar."""
    df_corr, _ = load_corrected_v3_kg()
    df_raw = load_raw_kg()
    if df_corr.empty or df_raw.empty:
        return pd.DataFrame()

    rows = []
    for _, row in df_corr.iterrows():
        src_str = str(row.get("kaynak_satirlar", ""))
        nums = [int(x) for x in re.findall(r"\d+", src_str)]
        raw_head = raw_rel = raw_tail = raw_tail_type = ""
        if nums:
            # Excel row 2 corresponds to 0-based index 0 in raw_triples.csv
            raw_idx = nums[0] - 2
            if 0 <= raw_idx < len(df_raw):
                r_raw = df_raw.iloc[raw_idx]
                raw_head = r_raw.get("head", "")
                raw_rel = r_raw.get("relation", "")
                raw_tail = r_raw.get("tail", "")
                raw_tail_type = r_raw.get("tail_type", "")

        rel_changed = raw_rel != row.get("relation", "")
        tail_changed = raw_tail != row.get("tail", "")
        type_changed = raw_tail_type != row.get("tail_type", "")
        has_feature = bool(row.get("tail_feature", ""))

        rows.append(
            {
                "satir": src_str,
                "page_title": row.get("page_title", ""),
                "raw_head": raw_head,
                "raw_relation": raw_rel,
                "raw_tail": raw_tail,
                "raw_tail_type": raw_tail_type,
                "new_head": row.get("head", ""),
                "new_relation": row.get("relation", ""),
                "new_tail": row.get("tail", ""),
                "tail_feature": row.get("tail_feature", ""),
                "new_tail_type": row.get("tail_type", ""),
                "degisiklik_notu": row.get("degisiklik_notu", ""),
                "rel_changed": rel_changed,
                "tail_changed": tail_changed,
                "type_changed": type_changed,
                "has_feature": has_feature,
            }
        )
    return pd.DataFrame(rows)


@st.cache_data(show_spinner=False)
def load_report_benchmarks() -> Dict[str, Any]:
    """Load the report's benchmark tables (Nemotron M1, M2, M3* and relation averages)."""
    path = DATA_DIR / "report_benchmarks.json"
    if not path.exists():
        return {"models": [], "report_relation_averages": []}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def parse_results_file(file_obj_or_path, filename: str = "") -> Optional[pd.DataFrame]:
    """Parse a probing results Excel (.xlsx) or JSONL (.jsonl) file into a standard DataFrame."""
    name = filename or (str(file_obj_or_path) if isinstance(file_obj_or_path, (str, Path)) else "")
    lower = name.lower()

    try:
        if lower.endswith(".jsonl"):
            if isinstance(file_obj_or_path, (str, Path)):
                with open(file_obj_or_path, "r", encoding="utf-8") as f:
                    lines = [json.loads(line) for line in f if line.strip()]
            else:
                raw_text = file_obj_or_path.getvalue().decode("utf-8")
                lines = [json.loads(line) for line in raw_text.splitlines() if line.strip()]
            df = pd.DataFrame(lines)
        else:
            xl = pd.ExcelFile(file_obj_or_path)
            if "Tum_Yanitlar" in xl.sheet_names:
                df = pd.read_excel(xl, sheet_name="Tum_Yanitlar")
            elif "Labeled_Rows" in xl.sheet_names:
                df = pd.read_excel(xl, sheet_name="Labeled_Rows")
            elif "Manuel_Kontrol" in xl.sheet_names:
                df = pd.read_excel(xl, sheet_name="Manuel_Kontrol")
            else:
                df = pd.read_excel(xl, sheet_name=xl.sheet_names[0])
    except Exception:
        return None

    df = _clean_df(df)

    # Normalize column names across Tum_Yanitlar / Manuel_Kontrol / Labeled_Rows
    rename_map = {
        "KG_Target": "target",
        "target (KG)": "target",
        "KG_Target_Label": "target_label",
        "Target_Type": "target_type",
        "Prompt_Method": "prompt_method",
        "method": "prompt_method",
        "Prompt": "prompt_text",
        "Model_Prediction": "prediction",
        "Exact_Match_Automatic": "exact_match",
        "auto exact": "exact_match",
        "Contains_Match_Automatic": "contains_match",
        "auto contains": "contains_match",
        "API_Status": "status",
        "API status": "status",
    }
    df = df.rename(columns={k: v for k, v in rename_map.items() if k in df.columns and v not in df.columns})

    # Map shorthand method names if needed
    method_map = {
        "M1 cloze": "method_1_cloze",
        "M2 direct QA": "method_2_direct_qa",
        "M3 type-aware QA": "method_3_type_aware_natural_qa",
    }
    if "prompt_method" in df.columns:
        df["prompt_method"] = df["prompt_method"].replace(method_map)

    if "model" not in df.columns:
        stem = Path(name).stem if name else "uploaded_model"
        df["model"] = stem
    if "status" not in df.columns:
        df["status"] = "success"
    for num_col in ("exact_match", "contains_match"):
        if num_col in df.columns:
            df[num_col] = pd.to_numeric(df[num_col], errors="coerce").fillna(0).astype(int)
        else:
            df[num_col] = 0

    for text_col in ("task_id", "subject", "relation", "target", "target_label", "target_type", "prompt_text", "prediction"):
        if text_col not in df.columns:
            df[text_col] = ""
        df[text_col] = df[text_col].apply(temiz)

    return df


def parse_error_analysis_file(file_obj_or_path) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Parse an error-analysis Excel workbook (Labeled_Rows, Category_Guide, Verify_KG)."""
    try:
        xl = pd.ExcelFile(file_obj_or_path)
    except Exception:
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame()

    labeled = pd.DataFrame()
    guide = pd.DataFrame()
    verify = pd.DataFrame()

    if "Labeled_Rows" in xl.sheet_names:
        labeled = _clean_df(pd.read_excel(xl, sheet_name="Labeled_Rows"))
        for col in labeled.columns:
            if col not in ("auto exact", "auto contains"):
                labeled[col] = labeled[col].apply(temiz)
        for c in ("auto exact", "auto contains"):
            if c in labeled.columns:
                labeled[c] = pd.to_numeric(labeled[c], errors="coerce").fillna(0).astype(int)

    if "Category_Guide" in xl.sheet_names:
        guide = _clean_df(pd.read_excel(xl, sheet_name="Category_Guide"))
        guide = guide[guide["Code"].notna()].copy()
        for col in guide.columns:
            guide[col] = guide[col].apply(temiz)

    if "Verify_KG" in xl.sheet_names:
        verify = _clean_df(pd.read_excel(xl, sheet_name="Verify_KG"))
        verify = verify[verify["task_id"].notna()].copy()
        verify = verify[verify["task_id"].astype(str).str.startswith("TASK_")].copy()
        for col in verify.columns:
            verify[col] = verify[col].apply(temiz)

    return labeled, guide, verify


@st.cache_data(show_spinner=False)
def load_bundled_results() -> Dict[str, Dict[str, Any]]:
    """Load all bundled result and error-analysis files from data/results/."""
    models: Dict[str, Dict[str, Any]] = {}
    if not RESULTS_DIR.exists():
        return models

    gemma_res_path = RESULTS_DIR / "gemma_3_27b_it_results.xlsx"
    gemma_err_path = RESULTS_DIR / "gemma_3_27b_it_error_analysis.xlsx"

    if gemma_res_path.exists():
        df_res = parse_results_file(gemma_res_path, gemma_res_path.name)
        labeled, guide, verify = (
            parse_error_analysis_file(gemma_err_path) if gemma_err_path.exists() else (pd.DataFrame(), pd.DataFrame(), pd.DataFrame())
        )
        if df_res is not None and not df_res.empty:
            model_name = df_res["model"].iloc[0] or "google/gemma-3-27b-it"
            models[model_name] = {
                "display_name": f"Gemma 3 27B IT ({model_name})",
                "runner": "Zülal (Tam Veri — 348/348)",
                "df_results": df_res,
                "df_labeled": labeled,
                "df_guide": guide,
                "df_verify": verify,
            }

    # Auto-discover any extra .xlsx/.jsonl files dropped into data/results/
    for p in sorted(RESULTS_DIR.iterdir()):
        if p.name in ("gemma_3_27b_it_results.xlsx", "gemma_3_27b_it_error_analysis.xlsx"):
            continue
        if p.suffix.lower() in (".xlsx", ".jsonl"):
            if "error" in p.stem.lower():
                continue
            df_extra = parse_results_file(p, p.name)
            if df_extra is not None and not df_extra.empty:
                m_name = df_extra["model"].iloc[0] or p.stem
                if m_name not in models:
                    models[m_name] = {
                        "display_name": f"{m_name} ({p.name})",
                        "runner": f"Yerel Dosya: {p.name}",
                        "df_results": df_extra,
                        "df_labeled": pd.DataFrame(),
                        "df_guide": pd.DataFrame(),
                        "df_verify": pd.DataFrame(),
                    }
    return models
