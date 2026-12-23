# -*- coding: utf-8 -*-
"""Compact Pre-Computed Results Panel (Pure Charts & Filterable Table, Zero Prose)."""

from __future__ import annotations

from typing import Any, Dict

import altair as alt
import pandas as pd
import streamlit as st

from core.data_loader import (
    load_bundled_results,
    load_report_benchmarks,
    parse_error_analysis_file,
    parse_results_file,
)
from core.templates import METHOD_SHORT


def _all_models() -> Dict[str, Dict[str, Any]]:
    models = dict(load_bundled_results())
    models.update(st.session_state.get("uploaded_models", {}))
    return models


def render_results_compact() -> None:
    st.markdown("## Saved Experiment Results")

    with st.expander("+ Upload new model results / error analysis (.xlsx / .jsonl)", expanded=False):
        u1, u2 = st.columns(2)
        with u1:
            up_res = st.file_uploader("Results file", type=["xlsx", "jsonl"], key="rc_up_res")
        with u2:
            up_err = st.file_uploader("Error analysis (optional)", type=["xlsx"], key="rc_up_err")
        if up_res is not None:
            df_u = parse_results_file(up_res, up_res.name)
            if df_u is not None and not df_u.empty:
                lab_u, g_u, v_u = parse_error_analysis_file(up_err) if up_err else (pd.DataFrame(), pd.DataFrame(), pd.DataFrame())
                key = f"{df_u['model'].iloc[0]} ({up_res.name})"
                st.session_state.setdefault("uploaded_models", {})[key] = {
                    "display_name": key,
                    "runner": up_res.name,
                    "df_results": df_u,
                    "df_labeled": lab_u,
                    "df_guide": g_u,
                    "df_verify": v_u,
                }
                st.success(f"{key} uploaded ({len(df_u)} rows).")

    models = _all_models()
    benchmarks = load_report_benchmarks()

    # Build comparison dataframe
    comp_rows = []
    grp_rows = []

    for meta in models.values():
        df_r = meta["df_results"]
        succ = df_r[df_r["status"] == "success"]
        short_m = meta["display_name"].split("(")[0].strip()
        for mk, ms in METHOD_SHORT.items():
            sub = succ[succ["prompt_method"] == mk]
            if not sub.empty:
                comp_rows.append(
                    {
                        "Model": short_m,
                        "Method": ms,
                        "Exact (%)": round(sub["exact_match"].mean() * 100, 1),
                        "Contains (%)": round(sub["contains_match"].mean() * 100, 1),
                    }
                )
        df_l = meta.get("df_labeled", pd.DataFrame())
        if not df_l.empty and "group" in df_l.columns:
            tot = len(df_l)
            g_map = {
                "0. Correct": "Correct",
                "1. Probably not an error (metric too strict)": "A · Metric too strict",
                "2. Valid/plausible but different from KG target": "B · Valid ≠ KG target",
                "3. Real model error": "C · Real error",
            }
            vc = df_l["group"].map(g_map).fillna(df_l["group"]).value_counts()
            for g in ["Correct", "A · Metric too strict", "B · Valid ≠ KG target", "C · Real error"]:
                grp_rows.append({"Model": short_m, "Group": g, "Share (%)": round(vc.get(g, 0) / tot * 100, 1)})

    for bm in benchmarks.get("models", []):
        if bm.get("is_preliminary"):
            continue
        for mk, ms in METHOD_SHORT.items():
            mv = bm["methods"].get(mk, {})
            comp_rows.append(
                {
                    "Model": bm["display_name"],
                    "Method": ms,
                    "Exact (%)": mv.get("exact", 0.0),
                    "Contains (%)": mv.get("contains", 0.0),
                }
            )
        bmap = {
            "0. Doğru (Exact Match)": "Correct",
            "A. Eşleştirici Çok Katı": "A · Metric too strict",
            "B. Geçerli ama KG Hedefi Değil": "B · Valid ≠ KG target",
            "C. Gerçek Model Hatası": "C · Real error",
        }
        for k, v in bm.get("group_breakdown", {}).items():
            grp_rows.append({"Model": bm["display_name"], "Group": bmap.get(k, k), "Share (%)": v})

    c1, c2 = st.columns([1.2, 1.0], gap="medium")
    with c1:
        met = st.segmented_control("Metric", ["Exact (%)", "Contains (%)"], default="Exact (%)", key="rc_met") or "Exact (%)"
        df_c = pd.DataFrame(comp_rows)
        ch1 = (
            alt.Chart(df_c)
            .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
            .encode(
                x=alt.X("Method:N", sort=["Cloze", "Direct QA", "Type-Aware QA"], title="", axis=alt.Axis(labelAngle=0)),
                y=alt.Y(f"{met}:Q", scale=alt.Scale(domain=[0, 50]), title=met),
                color=alt.Color("Model:N", scale=alt.Scale(range=["#123C69", "#D9822B", "#2E7D6B", "#7C3AED"]), legend=alt.Legend(orient="top", title="")),
                xOffset="Model:N",
                tooltip=["Model", "Method", met],
            )
            .properties(height=270, title="Model × Method")
        )
        st.altair_chart(ch1, use_container_width=True)

    with c2:
        df_g = pd.DataFrame(grp_rows)
        g_order = ["Correct", "A · Metric too strict", "B · Valid ≠ KG target", "C · Real error"]
        ch2 = (
            alt.Chart(df_g)
            .mark_bar(cornerRadius=3)
            .encode(
                x=alt.X("Share (%):Q", stack="normalize", axis=alt.Axis(format="%", title="")),
                y=alt.Y("Model:N", title=""),
                color=alt.Color("Group:N", sort=g_order, scale=alt.Scale(domain=g_order, range=["#123C69", "#7FA6C9", "#E8B67D", "#B45309"]), legend=alt.Legend(orient="top", title="")),
                tooltip=["Model", "Group", alt.Tooltip("Share (%):Q", format=".1f")],
            )
            .properties(height=270, title="Error distribution (0 / A / B / C)")
        )
        st.altair_chart(ch2, use_container_width=True)

    # Row-level Heatmap + Filterable Table
    t_hm, t_err = st.tabs(["Relation heatmap", "Errors & row filter"])

    sel_m = st.selectbox("Row-level model", list(models.keys()), format_func=lambda k: models[k]["display_name"], key="rc_selm")
    meta_s = models[sel_m]
    df_r = meta_s["df_results"]
    df_l = meta_s.get("df_labeled", pd.DataFrame())

    with t_hm:
        succ = df_r[df_r["status"] == "success"]
        piv = (
            succ.groupby(["relation", "prompt_method"])
            .agg(Score=("exact_match", lambda x: round(x.mean() * 100, 1)), n=("task_id", "count"))
            .reset_index()
        )
        piv["Method"] = piv["prompt_method"].map(METHOD_SHORT).fillna(piv["prompt_method"])
        hm = (
            alt.Chart(piv)
            .mark_rect(cornerRadius=3, stroke="#FFFFFF", strokeWidth=2)
            .encode(
                x=alt.X("Method:N", sort=["Cloze", "Direct QA", "Type-Aware QA"], title="", axis=alt.Axis(labelAngle=0)),
                y=alt.Y("relation:N", sort=alt.EncodingSortField(field="Score", op="mean", order="descending"), title=""),
                color=alt.Color("Score:Q", scale=alt.Scale(scheme="blues", domain=[0, 100]), title="%"),
                tooltip=["relation", "Method", "Score", "n"],
            )
            .properties(height=380)
        )
        txt = (
            alt.Chart(piv)
            .mark_text(fontWeight="bold", fontSize=11)
            .encode(
                x=alt.X("Method:N", sort=["Cloze", "Direct QA", "Type-Aware QA"]),
                y=alt.Y("relation:N", sort=alt.EncodingSortField(field="Score", op="mean", order="descending")),
                text=alt.Text("Score:Q", format=".0f"),
                color=alt.condition(alt.datum.Score > 50, alt.value("#FFFFFF"), alt.value("#1E293B")),
            )
        )
        st.altair_chart(hm + txt, use_container_width=True)

    with t_err:
        if not df_l.empty:
            f1, f2 = st.columns(2)
            with f1:
                codes = ["Errors (excluding OK)", "All", "OK"] + sorted(c for c in df_l["code"].unique() if c != "OK")
                c_pick = st.selectbox("Code", codes, key="rc_code")
            with f2:
                rels = ["All"] + sorted(df_l["relation"].unique().tolist())
                r_pick = st.selectbox("Relation", rels, key="rc_rel")
            v = df_l.copy()
            if c_pick == "Errors (excluding OK)":
                v = v[v["code"] != "OK"]
            elif c_pick != "All":
                v = v[v["code"] == c_pick]
            if r_pick != "All":
                v = v[v["relation"] == r_pick]
            cols = [c for c in ["task_id", "subject", "relation", "target (KG)", "method", "prediction", "code", "category"] if c in v.columns]
            st.dataframe(v[cols], use_container_width=True, hide_index=True, height=380)
        else:
            only_f = st.checkbox("Errors only", value=True, key="rc_onlyf")
            v = df_r[df_r["exact_match"] == 0] if only_f else df_r
            st.dataframe(
                v[["task_id", "subject", "relation", "target", "prompt_method", "prediction", "exact_match", "contains_match"]],
                use_container_width=True,
                hide_index=True,
                height=380,
            )
