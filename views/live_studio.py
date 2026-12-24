# -*- coding: utf-8 -*-
"""Live Probing Studio — Interactive 'Borsa Ekranı' Control Center."""

from __future__ import annotations

import json
from typing import Any, Dict, List

import altair as alt
import pandas as pd
import streamlit as st

from core.data_loader import (
    load_entity_types_kg,
    load_kesin_kg,
    load_main_kg_sheet3,
    load_wd_dbp_relations_kg,
)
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


def _build_strategy_tag(
        prompt_mode: str,
        human_style: str,
        wikidata_on: bool,
        use_def: bool,
        type_hint: str,
        use_ctx: bool,
        remove_rel: bool,
        top_k: int,
) -> str:
    parts = [prompt_mode if prompt_mode == "LLM Advisor" else human_style]
    if wikidata_on:
        w = []
        if use_def:
            w.append("Def")
        if type_hint != "Yok":
            w.append("Type")
        if use_ctx:
            w.append("Ctx")
        if w:
            parts.append("WD+" + "+".join(w))
    if remove_rel:
        parts.append("No-Rel")
    if top_k > 1:
        parts.append(f"Top-{top_k}")
    return " · ".join(parts)


def render_live_studio(api_key: str) -> None:
    st.markdown("## Live Probing Studio")

    demo_examples = load_demo_examples()
    df_sheet3 = load_main_kg_sheet3()
    df_wd_dbp = load_wd_dbp_relations_kg()
    df_ent_tur = load_entity_types_kg()
    df_kesin = load_kesin_kg()

    # ==========================================================================
    # 1. COMPACT CONTROL DECK
    # ==========================================================================
    with st.container(border=True):
        r1_c1, r1_c2, r1_c3 = st.columns([1.85, 1.05, 1.3])

        with r1_c1:
            source_mode = st.segmented_control(
                "Source",
                [
                    "Custom Triple",
                    "Demo Examples",
                    "Main Dataset",
                    "WD/DBP Relations",
                    "WD/DBP Types",
                    "Verified KG",
                ],
                default="Custom Triple",
                key="studio_src",
            ) or "Custom Triple"

        with r1_c2:
            complexity = st.segmented_control(
                "Complexity",
                ["Low", "Medium", "High", "All"],
                default="All",
                disabled=(source_mode != "Demo Examples"),
                key="studio_complexity",
            ) or "All"

        with r1_c3:
            selected_models = st.multiselect(
                "Model(s)",
                PRESET_MODELS,
                default=["deepseek/deepseek-v4.1-flash"] if "deepseek/deepseek-v4.1-flash" in PRESET_MODELS else [PRESET_MODELS[0]],
                key="studio_models",
            )
            custom_model = st.text_input(
                "Custom model ID",
                value="",
                placeholder="optional, e.g. qwen/qwen3-32b",
                label_visibility="collapsed",
                key="studio_custom_model",
            )
            if custom_model.strip() and custom_model.strip() not in selected_models:
                selected_models = selected_models + [custom_model.strip()]

        # Triple selector row
        selected_triples: List[Dict[str, Any]] = []
        if source_mode == "Demo Examples":
            pool = (
                demo_examples
                if complexity == "All"
                else [ex for ex in demo_examples if ex["complexity"] == complexity]
            )
            labels = [
                f"[{ex['complexity']}] {ex['head']} — {ex['relation']} → {ex['tail']}"
                for ex in pool
            ]
            picked_labels = st.multiselect(
                "Example triples (data/demo_examples.json)",
                labels,
                default=labels[: min(5, len(labels))],
                key=f"studio_picks_{complexity}",
            )
            for lbl in picked_labels:
                selected_triples.append(pool[labels.index(lbl)])
        elif source_mode == "Main Dataset":
            s3_labels = [
                f"{r['task_id']} | {r['head']} — {r['relation']} → {r['tail']}"
                for _, r in df_sheet3.iterrows()
            ]
            picked_s3 = st.multiselect(
                "Main dataset · Select example(s)",
                s3_labels,
                default=s3_labels[:3],
                max_selections=12,
                key="studio_s3_picks",
            )
            for lbl in picked_s3:
                r = df_sheet3.iloc[s3_labels.index(lbl)]
                selected_triples.append(
                    {
                        "id": r["task_id"],
                        "complexity": "Main",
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
        elif source_mode == "WD/DBP Relations":
            wd_rel_src = st.radio(
                "Relation source (KG_WD_DBP)",
                ["Wikidata (wd_property_tr)", "DBpedia (dbpedia_property)", "Original KG"],
                horizontal=True,
                key="studio_wd_rel_src",
            )
            wd_labels = []
            wd_chosen_rels = []
            for _, r in df_wd_dbp.iterrows():
                if wd_rel_src.startswith("Wikidata"):
                    chosen_r = r["wd_property_tr"] or r["relation"]
                    tag = f"{r['wd_pid']}: {chosen_r}" if r["wd_pid"] else chosen_r
                elif wd_rel_src.startswith("DBpedia"):
                    chosen_r = r["dbpedia_property"] or r["relation"]
                    tag = chosen_r
                else:
                    chosen_r = r["relation"]
                    tag = chosen_r
                wd_chosen_rels.append(chosen_r)
                wd_labels.append(f"{r['task_id']} | {r['head']} — [{tag}] → {r['tail']}")

            picked_wd = st.multiselect(
                "WD/DBP Relations · Select example(s)",
                wd_labels,
                default=wd_labels[:3],
                max_selections=12,
                key=f"studio_wd_picks_{wd_rel_src}",
            )
            for lbl in picked_wd:
                idx_row = wd_labels.index(lbl)
                r = df_wd_dbp.iloc[idx_row]
                wd_def_parts = []
                if r["wd_pid"] or r["wd_property_tr"]:
                    wd_def_parts.append(f"{r['wd_pid']} {r['wd_property_tr']} ({r['wd_property_en']})".strip())
                if r["dbpedia_property"]:
                    wd_def_parts.append(f"DBpedia: {r['dbpedia_property']}")
                if r["mapping_note"]:
                    wd_def_parts.append(r["mapping_note"])
                selected_triples.append(
                    {
                        "id": r["task_id"],
                        "complexity": "KG_WD_DBP",
                        "head": r["head"],
                        "head_type": r["head_type"],
                        "relation": wd_chosen_rels[idx_row],
                        "tail": r["tail"],
                        "tail_label": r["tail_label"],
                        "tail_type": r["tail_type"],
                        "tail_features": r["tail_features"],
                        "wikidata_definition": " | ".join(wd_def_parts),
                    }
                )
        elif source_mode == "WD/DBP Types":
            et_type_src = st.radio(
                "Entity type source (KG_Entity_Type)",
                ["Wikidata types", "DBpedia types", "Original KG"],
                horizontal=True,
                key="studio_et_type_src",
            )
            et_labels = []
            et_pairs = []
            for _, r in df_ent_tur.iterrows():
                if et_type_src == "Wikidata types":
                    ht = r["wd_head_type_tr"] or r["head_type"]
                    tt = r["wd_tail_type_tr"] or r["tail_type"]
                elif et_type_src == "DBpedia types":
                    ht = r["dbpedia_head_type_tr"] or r["dbpedia_head_type_class"] or r["head_type"]
                    tt = r["dbpedia_tail_type_tr"] or r["dbpedia_tail_type_class"] or r["tail_type"]
                else:
                    ht = r["head_type"]
                    tt = r["tail_type"]
                et_pairs.append((ht, tt))
                et_labels.append(f"{r['task_id']} | {r['head']} ({ht or '-'}) — {r['relation']} → {r['tail']} ({tt or '-'})")

            picked_et = st.multiselect(
                "WD/DBP Types · Select example(s)",
                et_labels,
                default=et_labels[:3],
                max_selections=12,
                key=f"studio_et_picks_{et_type_src}",
            )
            for lbl in picked_et:
                idx_row = et_labels.index(lbl)
                r = df_ent_tur.iloc[idx_row]
                ht, tt = et_pairs[idx_row]
                wdef_parts = []
                if r["wd_pid"] or r["wd_property_tr"]:
                    wdef_parts.append(f"{r['wd_pid']} {r['wd_property_tr']}".strip())
                if r["f4_metin"]:
                    wdef_parts.append(f"F4: {r['f4_metin']}")
                selected_triples.append(
                    {
                        "id": r["task_id"],
                        "complexity": "KG_Entity_Tür",
                        "head": r["head"],
                        "head_type": ht,
                        "relation": r["relation"],
                        "tail": r["tail"],
                        "tail_label": r["tail_label"],
                        "tail_type": tt,
                        "tail_features": r["tail_features"],
                        "wikidata_definition": " | ".join(wdef_parts),
                    }
                )
        elif source_mode == "Verified KG":
            kg_labels = [
                f"{r['task_id']} | {r['head']} — {r['relation']} → {r['tail']}"
                for _, r in df_kesin.iterrows()
            ]
            picked_kg = st.multiselect(
                "Verified KG triples",
                kg_labels,
                default=kg_labels[:3],
                max_selections=12,
                key="studio_kg_picks",
            )
            for lbl in picked_kg:
                r = df_kesin.iloc[kg_labels.index(lbl)]
                selected_triples.append(
                    {
                        "id": r["task_id"],
                        "complexity": "KG",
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
            ec1, ec2, ec3 = st.columns(3)
            with ec1:
                ch = st.text_input("Head (Subject)", value="Muhittin Gökmen", key="c_h")
                cht = st.text_input(
                    "Head Type (optional)",
                    value="",
                    placeholder="optional, e.g. akademisyen",
                    key="c_ht",
                    help="Optional — leave blank to probe without any entity type. Only sent to the model if Wikidata Advisor → Head type is enabled.",
                )
            with ec2:
                cr = st.text_input(
                    "Relation (type your own)",
                    value="çalıştığı kurum",
                    placeholder="e.g. çalıştığı kurum, pozisyon, doğum yeri",
                    key="c_r_free",
                    help="Type any relation freely. Known Turkish relations use their template; any custom relation builds a natural Turkish question.",
                ).strip() or "ilişki"
                ct = st.text_input(
                    "Expected Answer (Tail)",
                    value="MEF Üniversitesi",
                    placeholder="optional expected answer",
                    key="c_t",
                    help="Used only to score the model's response. Never sent to the model.",
                )
            with ec3:
                ctf = st.text_input(
                    "Context (optional)",
                    value="",
                    placeholder="optional, e.g. 2010 census",
                    key="c_tf",
                    help="Optional extra context. Used only if Wikidata Advisor → '+ Context' is enabled.",
                )
                cwd = st.text_input(
                    "Wikidata definition (optional)",
                    value="",
                    placeholder="optional relation description",
                    key="c_wd",
                    help="Optional short description of the relation. Used only if Wikidata Advisor → '+ Definition' is enabled.",
                )
            selected_triples = [
                {
                    "id": "CUSTOM_1",
                    "complexity": "Custom",
                    "head": ch,
                    "head_type": cht,
                    "relation": cr,
                    "tail": ct,
                    "tail_label": ct,
                    "tail_type": "",
                    "tail_features": ctf,
                    "wikidata_definition": cwd,
                    "demo_cache": {
                        "human_base": "İstanbul Teknik Üniversitesi",
                        "human_wikidata": "İstanbul Teknik Üniversitesi",
                        "llm_advisor": "MEF Üniversitesi",
                        "no_relation": "İstanbul Teknik Üniversitesi",
                        "top5": [
                            "İstanbul Teknik Üniversitesi",
                            "MEF Üniversitesi",
                            "Boğaziçi Üniversitesi",
                            "Orta Doğu Teknik Üniversitesi",
                            "Yıldız Teknik Üniversitesi",
                        ],
                    },
                }
            ]

        st.markdown("---")

        # Advisor & Ablation Toggles Row
        t1, t2, t3, t4 = st.columns([1.25, 1.45, 1.15, 1.15])

        with t1:
            prompt_mode = st.segmented_control(
                "Prompt generator",
                ["Human Prompt", "LLM Advisor"],
                default="Human Prompt",
                key="studio_pmode",
            ) or "Human Prompt"
            if prompt_mode == "Human Prompt":
                human_style = st.segmented_control(
                    "Template style",
                    ["Direct QA", "Cloze ([MASK])", "Triple completion"],
                    default="Direct QA",
                    key="studio_hstyle",
                ) or "Direct QA"
            else:
                human_style = "LLM Advisor"

        with t2:
            wikidata_on = st.toggle("Wikidata Advisor (consult Wikidata)", value=False, key="studio_wd_on")
            if wikidata_on:
                wc1, wc2 = st.columns(2)
                with wc1:
                    use_def = st.checkbox("+ Definition", value=True, key="studio_wd_def")
                    use_ctx = st.checkbox("+ Context", value=True, key="studio_wd_ctx")
                with wc2:
                    type_hint = st.selectbox(
                        "Type hint",
                        ["Yok", "Head Türü"],
                        format_func=lambda v: {
                            "Head Türü": "Head type in parentheses",
                            "Yok": "None",
                        }[v],
                        help="Adds the SUBJECT's type next to its name, e.g. \"Orhan Pamuk (yazar) ...\", exactly as in the experiment. "
                             "The answer's (tail) type is never sent to the model, because it would reveal the answer's category.",
                        key="studio_wd_type",
                    )
            else:
                use_def = False
                use_ctx = False
                type_hint = "Yok"

        with t3:
            remove_rel = st.toggle("Remove relation (ablation)", value=False, key="studio_norel")
            top5_on = st.toggle("Top-5 candidate mode", value=True, key="studio_top5")
            top_k = 5 if top5_on else 1

        with t4:
            disable_thinking = st.toggle("Thinking off", value=True, key="studio_nothink")
            strategy_tag = _build_strategy_tag(
                prompt_mode, human_style, wikidata_on, use_def, type_hint, use_ctx, remove_rel, top_k
            )
            st.markdown(f"<div class='strat-pill'>{strategy_tag}</div>", unsafe_allow_html=True)

    # ==========================================================================
    # 2. LIVE PROMPT PREVIEW (WITH OPTIONAL MANUAL EDIT) + ACTION BAR
    # ==========================================================================
    manual_prompt_override = ""
    if selected_triples:
        preview_t = selected_triples[0]
        if prompt_mode == "LLM Advisor":
            preview_text = (
                f"[LLM Advisor → When run, {selected_models[0] if selected_models else 'LLM'} "
                f"'{preview_t['head']}' + '{preview_t['relation']}' → the model writes the question itself]"
            )
        else:
            comp_prev = compose_prompt(
                preview_t,
                base_style=human_style,
                use_wikidata_def=use_def,
                type_hint_mode=type_hint,
                use_context=use_ctx,
                remove_relation=remove_rel,
                top_k=top_k,
            )
            preview_text = comp_prev["prompt"]

        # Keep manual prompt editor synced whenever auto-generated prompt changes
        if st.session_state.get("studio_last_auto_prompt") != preview_text:
            st.session_state["studio_last_auto_prompt"] = preview_text
            if prompt_mode != "LLM Advisor":
                st.session_state["studio_manual_prompt_txt"] = preview_text

        lp_col, ed_col = st.columns([4.2, 1.0])
        with ed_col:
            edit_manual = st.toggle(
                "Edit prompt manually",
                value=False,
                key="studio_manual_prompt_on",
                help="Turn on to freely edit the exact Turkish question sent to the model (e.g. 'Muhittin Gökmen'in çalıştığı kurum neresidir?').",
            )
        if edit_manual:
            manual_prompt_override = st.text_area(
                "Manual prompt (sent directly to selected model(s))",
                height=86,
                key="studio_manual_prompt_txt",
            ).strip()
            shown_tag = f"MANUAL PROMPT · {preview_t['head']}"
            shown_text = manual_prompt_override or preview_text
        else:
            shown_tag = f"LIVE PROMPT · {preview_t['head']}"
            shown_text = preview_text

        with lp_col:
            st.markdown(
                f"""
                <div class="live-preview">
                    <span class="lp-tag">{shown_tag}</span>
                    <span class="lp-text">{shown_text.replace(chr(10), "<br>")}</span>
                </div>
                """,
                unsafe_allow_html=True,
            )

    a1, a2, a3 = st.columns([1.4, 1.4, 0.8])
    with a1:
        btn_live = st.button(
            "Run live (OpenRouter)",
            type="primary",
            use_container_width=True,
            disabled=(not selected_triples or not selected_models),
        )
    with a2:
        btn_sim = st.button(
            "Quick demo (simulated, no API)",
            use_container_width=True,
            disabled=(not selected_triples or not selected_models),
        )
    with a3:
        if st.button("Reset run history", use_container_width=True):
            st.session_state["studio_runs"] = []
            st.session_state["studio_last_df"] = pd.DataFrame()
            st.session_state["studio_followups"] = {}
            st.rerun()

    # ==========================================================================
    # 3. EXECUTION (LIVE OR SIMULATED)
    # ==========================================================================
    if btn_live or btn_sim:
        if btn_live and not api_key.strip():
            st.error("Enter your OpenRouter API key in the sidebar or use the 'Quick demo' button.")
        else:
            is_sim = bool(btn_sim)
            rows: List[Dict[str, Any]] = []
            total = len(selected_triples) * len(selected_models)
            pbar = st.progress(0, text="Querying...")
            step = 0

            for tr in selected_triples:
                valid_targets = hedef_varyantlari([tr.get("tail", ""), tr.get("tail_label", "")], include_v2_rules=True)
                for m_name in selected_models:
                    if manual_prompt_override:
                        prompt_text = manual_prompt_override
                        sys_prompt = compose_prompt(tr, top_k=top_k)["system_prompt"]
                        adv_lat = 0.0
                    elif prompt_mode == "LLM Advisor":
                        adv_q, adv_lat = generate_llm_advisor_prompt(
                            tr,
                            api_key="" if is_sim else api_key,
                            model_name=m_name,
                            use_wikidata_def=use_def,
                            use_type_hint=(type_hint != "Yok"),
                            use_context=use_ctx,
                            disable_thinking=disable_thinking,
                        )
                        prompt_text = adv_q + (f" En olası {top_k} adayı satır satır sırala." if top_k > 1 else "")
                        sys_prompt = compose_prompt(tr, top_k=top_k)["system_prompt"]
                    else:
                        comp = compose_prompt(
                            tr,
                            base_style=human_style,
                            use_wikidata_def=use_def,
                            type_hint_mode=type_hint,
                            use_context=use_ctx,
                            remove_relation=remove_rel,
                            top_k=top_k,
                        )
                        prompt_text = comp["prompt"]
                        sys_prompt = comp["system_prompt"]
                        adv_lat = 0.0

                    if is_sim:
                        pred_raw, cands = simulate_cached_answer(
                            tr,
                            use_llm_advisor=(prompt_mode == "LLM Advisor"),
                            use_wikidata_def=use_def,
                            type_hint_mode=type_hint,
                            remove_relation=remove_rel,
                            top_k=top_k,
                        )
                        latency = 0.25
                        status = "success"
                        err_msg = ""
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
                            status = "error"
                            err_msg = raw_det
                            cands = []
                        else:
                            status = "success"
                            err_msg = ""
                            cands = parse_top_k_candidates(pred_raw, k=top_k) if top_k > 1 else [pred_raw]

                    if status == "success":
                        if top_k > 1:
                            ex, topk_hit, hit_rank = evaluate_top_k(cands, valid_targets)
                            co = topk_hit
                            pred_display = " | ".join(cands)
                        else:
                            ex, co = evaluate_prediction(pred_raw, valid_targets)
                            topk_hit, hit_rank = (ex or co), (1 if (ex or co) else 0)
                            pred_display = pred_raw
                    else:
                        ex = co = topk_hit = False
                        hit_rank = 0
                        pred_display = "ERROR_API_FAILED"

                    rows.append(
                        {
                            "task_id": tr.get("id", f"T_{step+1}"),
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
                            "prompt_method": strategy_tag,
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
                    )
                    step += 1
                    pbar.progress(step / max(1, total), text=f"{step}/{total} · {tr.get('head', '')}")

            pbar.empty()
            df_new = pd.DataFrame(rows)
            st.session_state["studio_last_df"] = df_new
            st.session_state["studio_followups"] = {}

            succ = df_new[df_new["status"] == "success"]
            run_idx = len(st.session_state.get("studio_runs", [])) + 1
            st.session_state.setdefault("studio_runs", []).append(
                {
                    "run": f"#{run_idx}",
                    "label": f"#{run_idx} · {strategy_tag}",
                    "strategy": strategy_tag,
                    "models": ", ".join(m.split("/")[-1] for m in selected_models),
                    "exact_pct": round(succ["exact_match"].mean() * 100, 1) if len(succ) else 0.0,
                    "contains_pct": round(succ["contains_match"].mean() * 100, 1) if len(succ) else 0.0,
                    "topk_pct": round(succ["topk_hit"].mean() * 100, 1) if len(succ) else 0.0,
                    "n": len(df_new),
                    "fails": int((df_new["exact_match"] == 0).sum()),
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
    k1.metric("Exact Match", f"{cur_exact}%", delta=delta_ex)
    k2.metric("Contains / Top-K", f"{cur_topk if df_res['top_k'].max() > 1 else cur_contains}%", delta=delta_co)
    k3.metric("Correct / Total", f"{int(df_res['exact_match'].sum())} / {len(df_res)}")
    k4.metric("Wrong / Unmatched", f"{cur_fails}", delta=f"-{cur_fails}" if cur_fails else "0", delta_color="inverse")
    k5.metric("Avg. latency", f"{avg_lat} s")

    # Auto-Generated Live Charts (2 columns)
    ch1, ch2 = st.columns([1.35, 1.0], gap="medium")

    with ch1:
        if len(runs_hist) >= 2:
            df_hist = pd.DataFrame(runs_hist)
            df_hm = df_hist.melt(
                id_vars=["label"],
                value_vars=["exact_pct", "contains_pct"],
                var_name="Metric",
                value_name="Score",
            )
            df_hm["Metric"] = df_hm["Metric"].map({"exact_pct": "Exact %", "contains_pct": "Contains / Top-K %"})
            c_hist = (
                alt.Chart(df_hm)
                .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
                .encode(
                    x=alt.X("label:N", sort=None, title="", axis=alt.Axis(labelAngle=-15)),
                    y=alt.Y("Score:Q", scale=alt.Scale(domain=[0, 100]), title="Accuracy (%)"),
                    color=alt.Color("Metric:N", scale=alt.Scale(range=["#123C69", "#D9822B"]), legend=alt.Legend(orient="top", title="")),
                    xOffset="Metric:N",
                    tooltip=["label", "Metric", alt.Tooltip("Score:Q", format=".1f")],
                )
                .properties(height=230, title="Run comparison (live ticker)")
            )
            st.altair_chart(c_hist, use_container_width=True)
        else:
            df_by_m = (
                succ.groupby("model")
                .agg(Exact=("exact_match", lambda x: round(x.mean() * 100, 1)), Contains=("contains_match", lambda x: round(x.mean() * 100, 1)))
                .reset_index()
                .melt(id_vars=["model"], var_name="Metric", value_name="Score")
            )
            df_by_m["model"] = df_by_m["model"].apply(lambda s: s.split("/")[-1])
            c_mod = (
                alt.Chart(df_by_m)
                .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
                .encode(
                    x=alt.X("model:N", title="", axis=alt.Axis(labelAngle=0)),
                    y=alt.Y("Score:Q", scale=alt.Scale(domain=[0, 100]), title="Accuracy (%)"),
                    color=alt.Color("Metric:N", scale=alt.Scale(range=["#123C69", "#D9822B"]), legend=alt.Legend(orient="top", title="")),
                    xOffset="Metric:N",
                    tooltip=["model", "Metric", "Score"],
                )
                .properties(height=230, title="Score by model")
            )
            st.altair_chart(c_mod, use_container_width=True)

    with ch2:
        def _status_bucket(r):
            if r["status"] != "success":
                return "API error"
            if r["exact_match"] == 1:
                return "Correct (exact)"
            if r["contains_match"] == 1 or r["topk_hit"] == 1:
                return "Partial / Top-K"
            return "Wrong"

        df_stat = df_res.apply(_status_bucket, axis=1).value_counts().reset_index()
        df_stat.columns = ["Status", "Count"]
        c_stat = (
            alt.Chart(df_stat)
            .mark_arc(innerRadius=50, outerRadius=90)
            .encode(
                theta=alt.Theta("Count:Q"),
                color=alt.Color(
                    "Status:N",
                    scale=alt.Scale(
                        domain=["Correct (exact)", "Partial / Top-K", "Wrong", "API error"],
                        range=["#16A34A", "#D9822B", "#DC2626", "#64748B"],
                    ),
                    legend=alt.Legend(orient="right", title=""),
                ),
                tooltip=["Status", "Count"],
            )
            .properties(height=230, title="Answer distribution")
        )
        st.altair_chart(c_stat, use_container_width=True)

    # ==========================================================================
    # 5. LIVE FEED: FAILED ROWS FIRST + ONE-CLICK RE-PROBE / VERIFICATION
    # ==========================================================================
    df_fails = df_res[df_res["exact_match"] == 0].reset_index(drop=True)
    df_ok = df_res[df_res["exact_match"] == 1].reset_index(drop=True)

    ft_fail, ft_ok, ft_all = st.tabs(
        [
            f"Wrong ({len(df_fails)})",
            f"Correct ({len(df_ok)})",
            f"All rows ({len(df_res)})",
        ]
    )

    followups: Dict[str, str] = st.session_state.setdefault("studio_followups", {})

    with ft_fail:
        if df_fails.empty:
            st.success("No wrong answers — 100% exact match!")
        else:
            for idx, r in df_fails.iterrows():
                row_key = f"{r['task_id']}_{r['model']}_{idx}"
                with st.container(border=True):
                    fc1, fc2, fc3 = st.columns([2.1, 1.3, 1.3])
                    with fc1:
                        st.markdown(
                            f"**{r['subject']}** · `{r['relation']}` → Expected: **`{r['target']}`** "
                            f"*(Model: `{r['model'].split('/')[-1]}`)*"
                        )
                        st.caption(r["prompt_text"])
                    with fc2:
                        if r["contains_match"] == 1 or r["topk_hit"] == 1:
                            st.warning(f"Answer: **{r['prediction']}**")
                        else:
                            st.error(f"Answer: **{r['prediction']}**")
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
                        if b_rev.button("Reverse", key=f"rev_{row_key}", help="Ask Tail + Relation → Head"):
                            q_rev = build_reverse_prompt(tr_dict)
                            if r["is_sim"] or not api_key.strip():
                                ans_r = r["subject"]
                            else:
                                ans_r, _, _ = call_openrouter(api_key, r["model"], q_rev, disable_thinking=disable_thinking)
                            followups[row_key] = f"Reverse → Question: `{q_rev}` | Answer: **`{ans_r}`**"

                        if b_ver.button("Yes/No", key=f"ver_{row_key}", help="Ask a factual verification question"):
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
                            followups[row_key] = f"Verification → Question: `{q_ver}` | Answer: **`{ans_v}`**"

                        if b_adv.button("LLM Adv.", key=f"adv_{row_key}", help="Ask again with LLM Advisor"):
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
                            followups[row_key] = f"LLM Advisor → Question: `{q_adv}` | Answer: **`{ans_a}`**"

                    if row_key in followups:
                        st.info(followups[row_key])

    with ft_ok:
        if df_ok.empty:
            st.caption("No correct answers.")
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
            st.download_button("Download JSONL", jsonl_data.encode("utf-8"), "live_studio_results.jsonl", "application/json")
        with d2:
            st.download_button(
                "Download Excel report",
                build_excel_report_bytes(df_res),
                "live_studio_report.xlsx",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
