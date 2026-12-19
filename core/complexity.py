# -*- coding: utf-8 -*-
"""Live Probing Studio — Interactive 'Borsa Ekranı' Control Center."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

import altair as alt
import pandas as pd
import streamlit as st

from core.data_loader import load_kesin_kg
from core.evaluation import evaluate_prediction, hedef_varyantlari, temiz
from core.openrouter_client import PRESET_MODELS, build_excel_report_bytes, call_openrouter
from core.probing_engine import (
    VERIFY_SYSTEM_PROMPT,
    build_reverse_prompt,
    build_verify_prompt,
    compose_prompt,
    evaluate_top_k,
    generate_llm_advisor_prompt,
    load_demo_examples,
    parse_top_k_candidates,
    simulate_cached_answer,
)
from core.templates import TEMPLATES_V1, TEMPLATES_V2


import html as _html

from core.complexity import add_complexity

# ---------------------------------------------------------------------------
# A/B KARŞILAŞTIRMA PRESETLERİ — her preset, temel ayarların üstüne yazılan override listesidir.
# Yeni bir karşılaştırma eklemek için sadece buraya bir satır ekleyin.
# ---------------------------------------------------------------------------
_WD_OFF = {"use_def": False, "use_ctx": False, "type_hint": "Yok"}
_WD_ON = {"use_def": True, "use_ctx": True, "type_hint": "Parantez İpucu (Özne/Tür)"}

COMPARE_PRESETS: Dict[str, List[Dict[str, Any]]] = {
    "İnsan Prompt ↔ LLM Advisor": [{"prompt_mode": "Human Prompt"}, {"prompt_mode": "LLM Advisor"}],
    "Wikidata Kapalı ↔ Açık": [_WD_OFF, _WD_ON],
    "Definition Yok ↔ Var": [{"use_def": False}, {"use_def": True}],
    "İlişki Var ↔ Yok (Ablasyon)": [{"remove_rel": False}, {"remove_rel": True}],
    "Şablon: Cloze ↔ Direct ↔ Type-Aware": [
        {"prompt_mode": "Human Prompt", "human_style": "Cloze ([MASK])"},
        {"prompt_mode": "Human Prompt", "human_style": "Direct QA"},
        {"prompt_mode": "Human Prompt", "human_style": "Type-Aware QA"},
    ],
}

COMPLEXITY_ORDER = ["Low", "Medium", "High"]


def _expand_strategies(base_cfg: Dict[str, Any], compare_key: Optional[str]) -> List[Dict[str, Any]]:
    """Tek ayar -> [cfg]; karşılaştırma modunda -> [cfg_A, cfg_B, (cfg_C)]."""
    if not compare_key:
        return [dict(base_cfg)]
    out = []
    for override in COMPARE_PRESETS[compare_key]:
        c = dict(base_cfg)
        c.update(override)
        out.append(c)
    return out


def _build_strategy_tag(cfg: Dict[str, Any]) -> str:
    parts = ["LLM Advisor" if cfg["prompt_mode"] == "LLM Advisor" else cfg["human_style"]]
    w = []
    if cfg["use_def"]:
        w.append("Def")
    if cfg["type_hint"] != "Yok":
        w.append("Type")
    if cfg["use_ctx"]:
        w.append("Ctx")
    if w:
        parts.append("WD+" + "+".join(w))
    if cfg["remove_rel"]:
        parts.append("No-Rel")
    if cfg["top_k"] > 1:
        parts.append(f"Top-{cfg['top_k']}")
    return " · ".join(parts)


def _preview_text(cfg: Dict[str, Any], triple: Dict[str, Any], models: List[str]) -> str:
    if cfg["prompt_mode"] == "LLM Advisor":
        m = models[0] if models else "LLM"
        return f"[LLM Advisor → {m} '{triple['head']}' + '{triple['relation']}' için soruyu kendi üretecek]"
    return compose_prompt(
        triple,
        base_style=cfg["human_style"],
        use_wikidata_def=cfg["use_def"],
        type_hint_mode=cfg["type_hint"],
        use_context=cfg["use_ctx"],
        remove_relation=cfg["remove_rel"],
        top_k=cfg["top_k"],
    )["prompt"]


def _run_one(
    tr: Dict[str, Any],
    m_name: str,
    cfg: Dict[str, Any],
    api_key: str,
    is_sim: bool,
    disable_thinking: bool,
    seq: int,
) -> Dict[str, Any]:
    """Tek (triple × model × strateji) koşumu -> sonuç satırı."""
    tag = _build_strategy_tag(cfg)
    top_k = cfg["top_k"]
    valid_targets = hedef_varyantlari([tr.get("tail", ""), tr.get("tail_label", "")], include_v2_rules=True)

    if cfg["prompt_mode"] == "LLM Advisor":
        adv_q, adv_lat = generate_llm_advisor_prompt(
            tr,
            api_key="" if is_sim else api_key,
            model_name=m_name,
            use_wikidata_def=cfg["use_def"],
            use_type_hint=(cfg["type_hint"] != "Yok"),
            use_context=cfg["use_ctx"],
            disable_thinking=disable_thinking,
        )
        prompt_text = adv_q + (f" En olası {top_k} adayı satır satır sırala." if top_k > 1 else "")
        sys_prompt = compose_prompt(tr, top_k=top_k)["system_prompt"]
    else:
        comp = compose_prompt(
            tr,
            base_style=cfg["human_style"],
            use_wikidata_def=cfg["use_def"],
            type_hint_mode=cfg["type_hint"],
            use_context=cfg["use_ctx"],
            remove_relation=cfg["remove_rel"],
            top_k=top_k,
        )
        prompt_text, sys_prompt, adv_lat = comp["prompt"], comp["system_prompt"], 0.0

    if is_sim:
        pred_raw, cands = simulate_cached_answer(
            tr,
            use_llm_advisor=(cfg["prompt_mode"] == "LLM Advisor"),
            use_wikidata_def=cfg["use_def"],
            type_hint_mode=cfg["type_hint"],
            remove_relation=cfg["remove_rel"],
            top_k=top_k,
        )
        latency, status, err_msg = 0.25, "success", ""
    else:
        pred_raw, raw_det, latency = call_openrouter(
            api_key=api_key,
            model_name=m_name,
            user_prompt=prompt_text,
            system_prompt=sys_prompt,
            disable_thinking=disable_thinking,
            keep_all_lines=(top_k > 1),
        )
        if pred_raw == "ERROR_API_FAILED":
            status, err_msg, cands = "error", raw_det, []
        else:
            status, err_msg = "success", ""
            cands = parse_top_k_candidates(pred_raw, k=top_k) if top_k > 1 else [pred_raw]

    ex = co = topk_hit = False
    hit_rank = 0
    pred_display = "ERROR_API_FAILED"
    if status == "success":
        if top_k > 1:
            ex, topk_hit, hit_rank = evaluate_top_k(cands, valid_targets)
            co = topk_hit
            pred_display = " | ".join(cands)
        else:
            ex, co = evaluate_prediction(pred_raw, valid_targets)
            topk_hit, hit_rank = (ex or co), (1 if (ex or co) else 0)
            pred_display = pred_raw

    return {
        "task_id": tr.get("id", f"T_{seq}"),
        "complexity": tr.get("complexity", ""),
        "subject": tr.get("head", ""),
        "head_type": tr.get("head_type", ""),
        "relation": tr.get("relation", ""),
        "target": tr.get("tail", ""),
        "target_label": tr.get("tail_label", ""),
        "target_type": tr.get("tail_type", ""),
        "tail_features": tr.get("tail_features", ""),
        "wikidata_definition": tr.get("wikidata_definition", ""),
        "model": m_name,
        "prompt_method": tag,
        "prompt_text": prompt_text,
        "prediction": pred_display,
        "exact_match": int(ex),
        "contains_match": int(co),
        "topk_hit": int(topk_hit),
        "hit_rank": hit_rank,
        "latency_s": round(latency + adv_lat, 2),
        "status": status,
        "error": err_msg,
        "top_k": top_k,
        "is_sim": is_sim,
    }


def render_live_studio(api_key: str) -> None:
    st.markdown("## Canlı Probing Stüdyosu")

    demo_examples = load_demo_examples()
    df_kesin = add_complexity(load_kesin_kg())

    # ==========================================================================
    # 1. COMPACT CONTROL DECK
    # ==========================================================================
    with st.container(border=True):
        r1_c1, r1_c2, r1_c3 = st.columns([1.2, 1.35, 1.45])

        with r1_c1:
            source_mode = st.segmented_control(
                "Kaynak",
                ["Sunum Örnekleri", "Kesin KG", "Özel Triple"],
                default="Sunum Örnekleri",
                key="studio_src",
            ) or "Sunum Örnekleri"

        with r1_c2:
            complexity = st.segmented_control(
                "Complexity Bar",
                ["Low", "Medium", "High", "Tümü"],
                default="Tümü",
                disabled=(source_mode == "Özel Triple"),
                key="studio_complexity",
            ) or "Tümü"

        with r1_c3:
            selected_models = st.multiselect(
                "Model(ler)",
                PRESET_MODELS,
                default=[PRESET_MODELS[0]],
                key="studio_models",
            )
            custom_model = st.text_input(
                "Özel Model ID",
                value="",
                placeholder="opsiyonel: ör. qwen/qwen3-32b",
                label_visibility="collapsed",
                key="studio_custom_model",
            )
            if custom_model.strip() and custom_model.strip() not in selected_models:
                selected_models = selected_models + [custom_model.strip()]

        # Triple selector row
        selected_triples: List[Dict[str, Any]] = []
        if source_mode == "Sunum Örnekleri":
            pool = (
                demo_examples
                if complexity == "Tümü"
                else [ex for ex in demo_examples if ex["complexity"] == complexity]
            )
            labels = [
                f"[{ex['complexity']}] {ex['head']} — {ex['relation']} → {ex['tail']}"
                for ex in pool
            ]
            picked_labels = st.multiselect(
                "Örnek Triple'lar (data/demo_examples.json)",
                labels,
                default=labels[: min(5, len(labels))],
                key=f"studio_picks_{complexity}",
            )
            for lbl in picked_labels:
                selected_triples.append(pool[labels.index(lbl)])
        elif source_mode == "Kesin KG":
            df_pool = (
                df_kesin if complexity == "Tümü" else df_kesin[df_kesin["complexity"] == complexity]
            ).reset_index(drop=True)
            cnt = df_kesin["complexity"].value_counts()
            st.caption(
                f"Kesin KG zorluk dağılımı · Low {cnt.get('Low', 0)} · "
                f"Medium {cnt.get('Medium', 0)} · High {cnt.get('High', 0)}"
            )
            balanced = st.checkbox(
                "Her seviyeden 3 örnek seç (dengeli)",
                value=False,
                disabled=(complexity != "Tümü"),
                key="studio_kg_bal",
            )
            kg_labels = [
                f"[{r['complexity']}] {r['task_id']} | {r['head']} — {r['relation']} → {r['tail']}"
                for _, r in df_pool.iterrows()
            ]
            if balanced and complexity == "Tümü":
                default_kg = [kg_labels[i] for i in df_pool.groupby("complexity").head(3).index]
            else:
                default_kg = kg_labels[:3]
            picked_kg = st.multiselect(
                "Kesin KG Triple'ları",
                kg_labels,
                default=default_kg,
                max_selections=12,
                key=f"studio_kg_picks_{complexity}_{int(balanced)}",
            )
            for lbl in picked_kg:
                r = df_pool.iloc[kg_labels.index(lbl)]
                selected_triples.append(
                    {
                        "id": r["task_id"],
                        "complexity": r["complexity"],
                        "head": r["head"],
                        "head_type": r["head_type"],
                        "relation": r["relation"],
                        "tail": r["tail"],
                        "tail_label": r["tail_label"],
                        "tail_type": r["tail_type"],
                        "tail_features": r["tail_features"],
                        "wikidata_definition": "",
                    }
                )
        else:
            ec1, ec2, ec3, ec4 = st.columns(4)
            with ec1:
                ch = st.text_input("Head", value="Orhan Pamuk", key="c_h")
                cht = st.text_input("Head Type", value="yazar", key="c_ht")
            with ec2:
                rel_opts = sorted(set(list(TEMPLATES_V2.keys()) + list(TEMPLATES_V1.keys())))
                cr = st.selectbox("Relation", rel_opts, index=rel_opts.index("eser yayımlamak") if "eser yayımlamak" in rel_opts else 0, key="c_r")
                ct = st.text_input("Tail (Beklenen)", value="Kar", key="c_t")
            with ec3:
                ctl = st.text_input("Tail Label", value="Kar", key="c_tl")
                ctt = st.text_input("Tail Type", value="roman", key="c_tt")
            with ec4:
                ctf = st.text_input("Bağlam (tail_features)", value="", key="c_tf")
                cwd = st.text_input("Wikidata Tanımı", value="", key="c_wd")
            selected_triples = [
                {
                    "id": "CUSTOM_1",
                    "complexity": "Custom",
                    "head": ch,
                    "head_type": cht,
                    "relation": cr,
                    "tail": ct,
                    "tail_label": ctl,
                    "tail_type": ctt,
                    "tail_features": ctf,
                    "wikidata_definition": cwd,
                }
            ]

        st.markdown("---")

        # Advisor & Ablation Toggles Row
        t1, t2, t3, t4 = st.columns([1.25, 1.45, 1.15, 1.15])

        with t1:
            prompt_mode = st.segmented_control(
                "Prompt Üretici",
                ["Human Prompt", "LLM Advisor"],
                default="Human Prompt",
                key="studio_pmode",
            ) or "Human Prompt"
            if prompt_mode == "Human Prompt":
                human_style = st.segmented_control(
                    "Şablon Biçimi",
                    ["Direct QA", "Cloze ([MASK])", "Type-Aware QA"],
                    default="Direct QA",
                    key="studio_hstyle",
                ) or "Direct QA"
            else:
                human_style = "LLM Advisor"

        with t2:
            wikidata_on = st.toggle("Wikidata Advisor (Wikidata'ya Danış)", value=False, key="studio_wd_on")
            if wikidata_on:
                wc1, wc2 = st.columns(2)
                with wc1:
                    use_def = st.checkbox("+ Definition", value=True, key="studio_wd_def")
                    use_ctx = st.checkbox("+ Bağlam", value=True, key="studio_wd_ctx")
                with wc2:
                    type_hint = st.selectbox(
                        "Tür İpucu",
                        ["Parantez İpucu (Özne/Tür)", "Açık Cevap Türü", "Yok"],
                        key="studio_wd_type",
                    )
            else:
                use_def = False
                use_ctx = False
                type_hint = "Yok"

        with t3:
            remove_rel = st.toggle("İlişkiyi Çıkar (Ablasyon)", value=False, key="studio_norel")
            top5_on = st.toggle("Top-5 Aday Modu", value=False, key="studio_top5")
            top_k = 5 if top5_on else 1
            compare_on = st.toggle("A/B Karşılaştırma Modu", value=False, key="studio_cmp_on")
            compare_key = (
                st.selectbox(
                    "Karşılaştırma Türü",
                    list(COMPARE_PRESETS.keys()),
                    key="studio_cmp_key",
                    label_visibility="collapsed",
                )
                if compare_on
                else None
            )

        with t4:
            disable_thinking = st.toggle("Thinking Kapalı", value=True, key="studio_nothink")
            base_cfg = {
                "prompt_mode": prompt_mode,
                "human_style": human_style if human_style != "LLM Advisor" else "Direct QA",
                "use_def": use_def,
                "use_ctx": use_ctx,
                "type_hint": type_hint,
                "remove_rel": remove_rel,
                "top_k": top_k,
            }
            strategies = _expand_strategies(base_cfg, compare_key)
            for _i, _cfg in enumerate(strategies):
                _pre = f"{'ABC'[_i]} · " if len(strategies) > 1 else ""
                st.markdown(
                    f"<div class='strat-pill'>{_pre}{_build_strategy_tag(_cfg)}</div>",
                    unsafe_allow_html=True,
                )

    # ==========================================================================
    # 2. LIVE PROMPT PREVIEW (her strateji için) + ACTION BAR
    # ==========================================================================
    if selected_triples:
        preview_t = selected_triples[0]
        for _i, _cfg in enumerate(strategies):
            lbl = "ABC"[_i] + " · " if len(strategies) > 1 else ""
            st.markdown(
                f"""
                <div class="live-preview">
                    <span class="lp-tag">{lbl}CANLI PROMPT · {_html.escape(str(preview_t['head']))}</span>
                    <span class="lp-text">{_html.escape(_preview_text(_cfg, preview_t, selected_models))}</span>
                </div>
                """,
                unsafe_allow_html=True,
            )

    a1, a2, a3 = st.columns([1.4, 1.4, 0.8])
    with a1:
        btn_live = st.button(
            "Canlı Çalıştır (OpenRouter)",
            type="primary",
            use_container_width=True,
            disabled=(not selected_triples or not selected_models),
        )
    with a2:
        btn_sim = st.button(
            "Hızlı Demo (API'siz Simülasyon)",
            use_container_width=True,
            disabled=(not selected_triples or not selected_models),
        )
    with a3:
        if st.button("Koşum Geçmişini Sıfırla", use_container_width=True):
            st.session_state["studio_runs"] = []
            st.session_state["studio_last_df"] = pd.DataFrame()
            st.session_state["studio_followups"] = {}
            st.rerun()

    # ==========================================================================
    # 3. EXECUTION (LIVE OR SIMULATED) — triple × model × strateji
    # ==========================================================================
    if btn_live or btn_sim:
        if btn_live and not api_key.strip():
            st.error("OpenRouter API anahtarını sol menüden girin veya 'Hızlı Demo' butonunu kullanın.")
        else:
            is_sim = bool(btn_sim)
            rows: List[Dict[str, Any]] = []
            total = len(selected_triples) * len(selected_models) * len(strategies)
            pbar = st.progress(0, text="Sorgulanıyor...")
            step = 0

            for tr in selected_triples:
                for m_name in selected_models:
                    for cfg in strategies:
                        rows.append(_run_one(tr, m_name, cfg, api_key, is_sim, disable_thinking, step + 1))
                        step += 1
                        pbar.progress(step / max(1, total), text=f"{step}/{total} · {tr.get('head', '')}")

            pbar.empty()
            df_new = pd.DataFrame(rows)
            st.session_state["studio_last_df"] = df_new
            st.session_state["studio_followups"] = {}

            # Her strateji ayrı bir "koşum" olarak geçmişe yazılır -> A/B, ticker grafiğinde de görünür
            runs = st.session_state.setdefault("studio_runs", [])
            for tag, g in df_new.groupby("prompt_method", sort=False):
                succ_g = g[g["status"] == "success"]
                run_idx = len(runs) + 1
                runs.append(
                    {
                        "run": f"#{run_idx}",
                        "label": f"#{run_idx} · {tag}",
                        "strategy": tag,
                        "models": ", ".join(m.split("/")[-1] for m in selected_models),
                        "exact_pct": round(succ_g["exact_match"].mean() * 100, 1) if len(succ_g) else 0.0,
                        "contains_pct": round(succ_g["contains_match"].mean() * 100, 1) if len(succ_g) else 0.0,
                        "topk_pct": round(succ_g["topk_hit"].mean() * 100, 1) if len(succ_g) else 0.0,
                        "n": len(g),
                        "fails": int((g["exact_match"] == 0).sum()),
                    }
                )

    # ==========================================================================
    # 4. LIVE 'BORSA EKRANI' TICKER, AUTO CHARTS & FAILED LIST
    # ==========================================================================
    df_res: pd.DataFrame = st.session_state.get("studio_last_df", pd.DataFrame())
    runs_hist: List[Dict[str, Any]] = st.session_state.get("studio_runs", [])

    if df_res.empty:
        return

    succ = df_res[df_res["status"] == "success"]
    cur_exact = round(succ["exact_match"].mean() * 100, 1) if len(succ) else 0.0
    cur_contains = round(succ["contains_match"].mean() * 100, 1) if len(succ) else 0.0
    cur_topk = round(succ["topk_hit"].mean() * 100, 1) if len(succ) else 0.0
    cur_fails = int((df_res["exact_match"] == 0).sum())
    avg_lat = round(succ["latency_s"].mean(), 2) if len(succ) else 0.0

    prev_exact = runs_hist[-2]["exact_pct"] if len(runs_hist) >= 2 else None
    prev_contains = runs_hist[-2]["contains_pct"] if len(runs_hist) >= 2 else None

    delta_ex = f"{cur_exact - prev_exact:+.1f}%" if prev_exact is not None else None
    delta_co = f"{cur_contains - prev_contains:+.1f}%" if prev_contains is not None else None

    # KPI Ticker Strip
    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Exact Match", f"%{cur_exact}", delta=delta_ex)
    k2.metric("Contains / Top-K", f"%{cur_topk if df_res['top_k'].max() > 1 else cur_contains}", delta=delta_co)
    k3.metric("Doğru / Toplam", f"{int(df_res['exact_match'].sum())} / {len(df_res)}")
    k4.metric("Hatalı / Eşleşmeyen", f"{cur_fails}", delta=f"-{cur_fails}" if cur_fails else "0", delta_color="inverse")
    k5.metric("Ort. Süre", f"{avg_lat} sn")

    # Auto-Generated Live Charts (2 columns)
    ch1, ch2 = st.columns([1.35, 1.0], gap="medium")

    with ch1:
        if len(runs_hist) >= 2:
            df_hist = pd.DataFrame(runs_hist)
            df_hm = df_hist.melt(
                id_vars=["label"],
                value_vars=["exact_pct", "contains_pct"],
                var_name="Metrik",
                value_name="Skor",
            )
            df_hm["Metrik"] = df_hm["Metrik"].map({"exact_pct": "Exact %", "contains_pct": "Contains / Top-K %"})
            c_hist = (
                alt.Chart(df_hm)
                .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
                .encode(
                    x=alt.X("label:N", sort=None, title="", axis=alt.Axis(labelAngle=-15)),
                    y=alt.Y("Skor:Q", scale=alt.Scale(domain=[0, 100]), title="Doğruluk (%)"),
                    color=alt.Color("Metrik:N", scale=alt.Scale(range=["#123C69", "#D9822B"]), legend=alt.Legend(orient="top", title="")),
                    xOffset="Metrik:N",
                    tooltip=["label", "Metrik", alt.Tooltip("Skor:Q", format=".1f")],
                )
                .properties(height=230, title="Koşum Karşılaştırması (Canlı Ticker)")
            )
            st.altair_chart(c_hist, use_container_width=True)
        else:
            df_by_m = (
                succ.groupby("model")
                .agg(Exact=("exact_match", lambda x: round(x.mean() * 100, 1)), Contains=("contains_match", lambda x: round(x.mean() * 100, 1)))
                .reset_index()
                .melt(id_vars=["model"], var_name="Metrik", value_name="Skor")
            )
            df_by_m["model"] = df_by_m["model"].apply(lambda s: s.split("/")[-1])
            c_mod = (
                alt.Chart(df_by_m)
                .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
                .encode(
                    x=alt.X("model:N", title="", axis=alt.Axis(labelAngle=0)),
                    y=alt.Y("Skor:Q", scale=alt.Scale(domain=[0, 100]), title="Doğruluk (%)"),
                    color=alt.Color("Metrik:N", scale=alt.Scale(range=["#123C69", "#D9822B"]), legend=alt.Legend(orient="top", title="")),
                    xOffset="Metrik:N",
                    tooltip=["model", "Metrik", "Skor"],
                )
                .properties(height=230, title="Model Bazlı Skor")
            )
            st.altair_chart(c_mod, use_container_width=True)

    with ch2:
        def _status_bucket(r):
            if r["status"] != "success":
                return "API Hatası"
            if r["exact_match"] == 1:
                return "Doğru (Exact)"
            if r["contains_match"] == 1 or r["topk_hit"] == 1:
                return "Kısmi / Top-K"
            return "Hatalı"

        df_stat = df_res.apply(_status_bucket, axis=1).value_counts().reset_index()
        df_stat.columns = ["Durum", "Adet"]
        c_stat = (
            alt.Chart(df_stat)
            .mark_arc(innerRadius=50, outerRadius=90)
            .encode(
                theta=alt.Theta("Adet:Q"),
                color=alt.Color(
                    "Durum:N",
                    scale=alt.Scale(
                        domain=["Doğru (Exact)", "Kısmi / Top-K", "Hatalı", "API Hatası"],
                        range=["#16A34A", "#D9822B", "#DC2626", "#64748B"],
                    ),
                    legend=alt.Legend(orient="right", title=""),
                ),
                tooltip=["Durum", "Adet"],
            )
            .properties(height=230, title="Yanıt Dağılımı")
        )
        st.altair_chart(c_stat, use_container_width=True)

    # ==========================================================================
    # 4b. A/B KARŞILAŞTIRMA + ZORLUK ANALİZİ
    # ==========================================================================
    strat_run = df_res["prompt_method"].drop_duplicates().tolist()
    df_ok_all = df_res[df_res["status"] == "success"]

    if len(strat_run) > 1:
        st.markdown("### A/B Karşılaştırma")
        agg = (
            df_ok_all.groupby(["prompt_method", "model"])
            .agg(
                Exact=("exact_match", lambda x: round(x.mean() * 100, 1)),
                Contains=("contains_match", lambda x: round(x.mean() * 100, 1)),
            )
            .reset_index()
            .melt(id_vars=["prompt_method", "model"], var_name="Metrik", value_name="Skor")
        )
        agg["model"] = agg["model"].apply(lambda s: s.split("/")[-1])
        c_ab = (
            alt.Chart(agg)
            .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
            .encode(
                x=alt.X("prompt_method:N", sort=strat_run, title="", axis=alt.Axis(labelAngle=-10, labelLimit=220)),
                y=alt.Y("Skor:Q", scale=alt.Scale(domain=[0, 100]), title="Doğruluk (%)"),
                color=alt.Color("Metrik:N", scale=alt.Scale(range=["#123C69", "#D9822B"]), legend=alt.Legend(orient="top", title="")),
                xOffset="Metrik:N",
                column=alt.Column("model:N", title=""),
                tooltip=["prompt_method", "model", "Metrik", "Skor"],
            )
            .properties(height=210, width=max(140, 420 // max(1, len(set(agg["model"])))))
        )
        st.altair_chart(c_ab)

        p1, p2 = st.columns(2)
        sa = p1.selectbox("A stratejisi", strat_run, index=0, key="ab_sa")
        sb = p2.selectbox("B stratejisi", strat_run, index=min(1, len(strat_run) - 1), key="ab_sb")
        if sa != sb:
            key_cols = ["task_id", "complexity", "subject", "relation", "target", "model"]
            da = df_res[df_res["prompt_method"] == sa][key_cols + ["prediction", "exact_match"]]
            db = df_res[df_res["prompt_method"] == sb][key_cols + ["prediction", "exact_match"]]
            mg = da.merge(db, on=key_cols, suffixes=("_A", "_B"))

            def _verdict(r):
                if r["exact_match_A"] == r["exact_match_B"]:
                    return "İkisi de doğru" if r["exact_match_A"] == 1 else "İkisi de yanlış"
                return "B kazandı" if r["exact_match_B"] == 1 else "A kazandı"

            mg["Sonuç"] = mg.apply(_verdict, axis=1)
            vc = mg["Sonuç"].value_counts()
            v1, v2, v3, v4 = st.columns(4)
            v1.metric("B kazandı (A✗ → B✓)", int(vc.get("B kazandı", 0)))
            v2.metric("A kazandı (A✓ → B✗)", int(vc.get("A kazandı", 0)))
            v3.metric("İkisi de doğru", int(vc.get("İkisi de doğru", 0)))
            v4.metric("İkisi de yanlış", int(vc.get("İkisi de yanlış", 0)))

            only_diff = st.checkbox("Sadece farklı çıkanları göster", value=True, key="ab_only_diff")
            view = mg[mg["exact_match_A"] != mg["exact_match_B"]] if only_diff else mg
            st.dataframe(
                view[["complexity", "subject", "relation", "target", "model", "prediction_A", "prediction_B", "Sonuç"]].rename(
                    columns={"prediction_A": "A · Cevap", "prediction_B": "B · Cevap", "target": "Beklenen"}
                ),
                use_container_width=True,
                hide_index=True,
            )

    cplx_vals = [c for c in COMPLEXITY_ORDER if c in set(df_ok_all["complexity"])]
    if len(cplx_vals) > 1 or (cplx_vals and len(strat_run) > 1):
        st.markdown("### Zorluk Bazlı Skor")
        df_c = (
            df_ok_all[df_ok_all["complexity"].isin(COMPLEXITY_ORDER)]
            .groupby(["complexity", "prompt_method"])
            .agg(Exact=("exact_match", lambda x: round(x.mean() * 100, 1)), n=("task_id", "count"))
            .reset_index()
        )
        c_cx = (
            alt.Chart(df_c)
            .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
            .encode(
                x=alt.X("complexity:N", sort=COMPLEXITY_ORDER, title="", axis=alt.Axis(labelAngle=0)),
                y=alt.Y("Exact:Q", scale=alt.Scale(domain=[0, 100]), title="Exact (%)"),
                color=alt.Color("prompt_method:N", title="", legend=alt.Legend(orient="top")),
                xOffset="prompt_method:N",
                tooltip=["complexity", "prompt_method", "Exact", "n"],
            )
            .properties(height=220)
        )
        st.altair_chart(c_cx, use_container_width=True)

    # ==========================================================================
    # 5. LIVE FEED: FAILED ROWS FIRST + ONE-CLICK RE-PROBE / VERIFICATION
    # ==========================================================================
    df_fails = df_res[df_res["exact_match"] == 0].reset_index(drop=True)
    df_ok = df_res[df_res["exact_match"] == 1].reset_index(drop=True)

    ft_fail, ft_ok, ft_all = st.tabs(
        [
            f"Hatalılar ({len(df_fails)})",
            f"Doğrular ({len(df_ok)})",
            f"Tüm Tablo ({len(df_res)})",
        ]
    )

    followups: Dict[str, str] = st.session_state.setdefault("studio_followups", {})

    with ft_fail:
        if df_fails.empty:
            st.success("Hatalı yanıt yok — %100 Exact Match!")
        else:
            for idx, r in df_fails.iterrows():
                row_key = f"{r['task_id']}_{r['model']}_{idx}"
                with st.container(border=True):
                    fc1, fc2, fc3 = st.columns([2.1, 1.3, 1.3])
                    with fc1:
                        st.markdown(
                            f"**{r['subject']}** · `{r['relation']}` → Beklenen: **`{r['target']}`** "
                            f"*(Model: `{r['model'].split('/')[-1]}`)*"
                        )
                        st.caption(r["prompt_text"])
                    with fc2:
                        if r["contains_match"] == 1 or r["topk_hit"] == 1:
                            st.warning(f"Cevap: **{r['prediction']}**")
                        else:
                            st.error(f"Cevap: **{r['prediction']}**")
                    with fc3:
                        b_rev, b_ver, b_adv = st.columns(3)
                        tr_dict = {
                            "head": r["subject"],
                            "head_type": r.get("head_type", ""),
                            "relation": r["relation"],
                            "tail": r["target"],
                            "tail_label": r.get("target_label", ""),
                            "tail_type": r.get("target_type", ""),
                            "tail_features": r.get("tail_features", ""),
                            "wikidata_definition": r.get("wikidata_definition", ""),
                        }
                        if b_rev.button("Ters Yön", key=f"rev_{row_key}", help="Tail + Relation → Head sor"):
                            q_rev = build_reverse_prompt(tr_dict)
                            if r["is_sim"] or not api_key.strip():
                                ans_r = r["subject"]
                            else:
                                ans_r, _, _ = call_openrouter(api_key, r["model"], q_rev, disable_thinking=disable_thinking)
                            followups[row_key] = f"Ters Yön → Soru: `{q_rev}` | Cevap: **`{ans_r}`**"

                        if b_ver.button("Evet/Hayır", key=f"ver_{row_key}", help="Olgusal doğrulama sor"):
                            q_ver = build_verify_prompt(tr_dict)
                            if r["is_sim"] or not api_key.strip():
                                ans_v = "Evet"
                            else:
                                ans_v, _, _ = call_openrouter(
                                    api_key,
                                    r["model"],
                                    q_ver,
                                    system_prompt=VERIFY_SYSTEM_PROMPT,
                                    disable_thinking=disable_thinking,
                                )
                            followups[row_key] = f"Doğrulama → Soru: `{q_ver}` | Cevap: **`{ans_v}`**"

                        if b_adv.button("LLM Adv.", key=f"adv_{row_key}", help="LLM Advisor ile yeniden sor"):
                            q_adv, _ = generate_llm_advisor_prompt(
                                tr_dict,
                                api_key="" if (r["is_sim"] or not api_key.strip()) else api_key,
                                model_name=r["model"],
                                disable_thinking=disable_thinking,
                            )
                            if r["is_sim"] or not api_key.strip():
                                ans_a = r["target_label"] or r["target"]
                            else:
                                ans_a, _, _ = call_openrouter(api_key, r["model"], q_adv, disable_thinking=disable_thinking)
                            followups[row_key] = f"LLM Advisor → Soru: `{q_adv}` | Cevap: **`{ans_a}`**"

                    if row_key in followups:
                        st.info(followups[row_key])

    with ft_ok:
        if df_ok.empty:
            st.caption("Doğru eşleşen yanıt yok.")
        else:
            st.dataframe(
                df_ok[["task_id", "subject", "relation", "target", "model", "prediction", "latency_s"]],
                use_container_width=True,
                hide_index=True,
            )

    with ft_all:
        st.dataframe(
            df_res[["task_id", "complexity", "subject", "relation", "target", "model", "prompt_method", "prediction", "exact_match", "contains_match", "latency_s"]],
            use_container_width=True,
            hide_index=True,
        )
        d1, d2 = st.columns(2)
        with d1:
            jsonl_data = "\n".join(json.dumps(x, ensure_ascii=False) for x in df_res.to_dict("records"))
            st.download_button("JSONL İndir", jsonl_data.encode("utf-8"), "live_studio_results.jsonl", "application/json")
        with d2:
            st.download_button(
                "Excel Raporu İndir",
                build_excel_report_bytes(df_res),
                "live_studio_report.xlsx",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
