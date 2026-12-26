# -*- coding: utf-8 -*-
"""Saved Runs: recorded results of the final experiment (6 models, 3 methods, 222 hand-checked triples)."""

from __future__ import annotations

from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

REPLAY = Path(__file__).resolve().parent.parent / "data" / "replay"

MODEL_ORDER = ["Gemma 3 12B", "Gemma 3 27B", "Qwen 3.5 9B", "Qwen 3.5 27B", "DeepSeek V4.1 Flash", "DeepSeek V4 Pro"]
# One hue per family; the larger model is the darker shade.
MODEL_COLORS = ["#8CBFA9", "#2E7D6B", "#F0B987", "#D9822B", "#6F94BD", "#123C69"]
METHODS = {"m1": "Cloze", "m2": "Direct question", "m4": "Triple completion"}
METHOD_ORDER = list(METHODS.values())
CONDITIONS = {
    "Baseline (no type)": "B0",
    "+ Wikidata head type": "T1_wd",
    "+ DBpedia head type": "T2_dbp",
    "Noise (same question asked again)": "B2",
}
RESULT_ORDER = ["Correct at #1", "Only in the top 5", "Not found"]
RESULT_COLORS = ["#123C69", "#E8B67D", "#B45309"]


@st.cache_data(show_spinner=False)
def _load() -> pd.DataFrame:
    df = pd.read_csv(REPLAY / "replay_results.csv", keep_default_na=False)
    df["Method"] = df["yontem"].map(METHODS)
    df["Result"] = "Not found"
    df.loc[df["top5_correct"] == 1, "Result"] = "Only in the top 5"
    df.loc[df["top1_correct"] == 1, "Result"] = "Correct at #1"
    return df


def render_results_compact() -> None:
    st.markdown("## Saved Experiment Results")
    st.caption(
        "Recorded results of the final experiment: 6 models, 3 prompting methods, 222 hand-checked triples (no API calls are made)."
    )

    df_all = _load()

    c_met, c_cond = st.columns([1, 2.2])
    with c_met:
        metric = st.segmented_control("Metric", ["Top-1", "Top-5"], default="Top-1", key="rc_met") or "Top-1"
    with c_cond:
        cond_label = (
                st.segmented_control("Condition", list(CONDITIONS), default="Baseline (no type)", key="rc_cond")
                or "Baseline (no type)"
        )
    col = "top1_correct" if metric == "Top-1" else "top5_correct"
    df = df_all[df_all["kosul"] == CONDITIONS[cond_label]]
    if CONDITIONS[cond_label] == "T2_dbp":
        st.caption("A DBpedia type exists for 178 of the 222 triples, so this condition covers those 178.")

    summary = (
        df.groupby(["model", "Method"])[col].mean().mul(100).round(1).reset_index().rename(columns={col: "Accuracy (%)"})
    )

    c1, c2 = st.columns([1.25, 1.0], gap="medium")
    with c1:
        base = alt.Chart(summary).encode(
            x=alt.X("Method:N", sort=METHOD_ORDER, title="", axis=alt.Axis(labelAngle=0)),
            xOffset=alt.XOffset("model:N", sort=MODEL_ORDER),
            y=alt.Y("Accuracy (%):Q", scale=alt.Scale(domain=[0, 100 if metric == "Top-5" else 60]), title=f"{metric} accuracy (%)"),
            color=alt.Color(
                "model:N",
                sort=MODEL_ORDER,
                scale=alt.Scale(domain=MODEL_ORDER, range=MODEL_COLORS),
                legend=alt.Legend(orient="top", title="", columns=3),
            ),
            tooltip=[alt.Tooltip("model:N", title="Model"), "Method", alt.Tooltip("Accuracy (%):Q", format=".1f")],
        )
        bars = base.mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3)
        labels = base.mark_text(dy=-6, fontSize=10, color="#374151").encode(text=alt.Text("Accuracy (%):Q", format=".0f"))
        st.altair_chart((bars + labels).properties(height=300, title="Model × Method"), use_container_width=True)

    with c2:
        dist = df.groupby(["model", "Result"]).size().reset_index(name="n")
        dist["Share (%)"] = dist["n"] / dist.groupby("model")["n"].transform("sum") * 100
        ch2 = (
            alt.Chart(dist)
            .mark_bar(cornerRadius=3)
            .encode(
                x=alt.X("Share (%):Q", stack="normalize", axis=alt.Axis(format="%", title="")),
                y=alt.Y("model:N", sort=MODEL_ORDER, title=""),
                color=alt.Color(
                    "Result:N",
                    sort=RESULT_ORDER,
                    scale=alt.Scale(domain=RESULT_ORDER, range=RESULT_COLORS),
                    legend=alt.Legend(orient="top", title=""),
                ),
                order=alt.Order("Result:N", sort="ascending"),
                tooltip=[alt.Tooltip("model:N", title="Model"), "Result", alt.Tooltip("Share (%):Q", format=".1f")],
            )
            .properties(height=300, title="Where the correct answer appears (all methods)")
        )
        st.altair_chart(ch2, use_container_width=True)

    t_hm, t_rows = st.tabs(["Relation heatmap", "Rows & filter"])

    with t_hm:
        m_pick = st.selectbox("Model", ["All models"] + MODEL_ORDER, key="rc_hm_model")
        d_hm = df if m_pick == "All models" else df[df["model"] == m_pick]
        n_rel = d_hm.groupby("relation")["task_id"].nunique()
        top_rel = n_rel.sort_values(ascending=False).head(15).index
        piv = (
            d_hm[d_hm["relation"].isin(top_rel)]
            .groupby(["relation", "Method"])
            .agg(Score=(col, lambda x: round(x.mean() * 100, 1)), n=("task_id", "nunique"))
            .reset_index()
        )
        sort_rel = alt.EncodingSortField(field="Score", op="mean", order="descending")
        hm = (
            alt.Chart(piv)
            .mark_rect(cornerRadius=3, stroke="#FFFFFF", strokeWidth=2)
            .encode(
                x=alt.X("Method:N", sort=METHOD_ORDER, title="", axis=alt.Axis(labelAngle=0)),
                y=alt.Y("relation:N", sort=sort_rel, title=""),
                color=alt.Color("Score:Q", scale=alt.Scale(scheme="blues", domain=[0, 100]), title="%"),
                tooltip=["relation", "Method", "Score", alt.Tooltip("n:Q", title="Triples")],
            )
            .properties(height=420)
        )
        txt = (
            alt.Chart(piv)
            .mark_text(fontWeight="bold", fontSize=11)
            .encode(
                x=alt.X("Method:N", sort=METHOD_ORDER),
                y=alt.Y("relation:N", sort=sort_rel),
                text=alt.Text("Score:Q", format=".0f"),
                color=alt.condition(alt.datum.Score > 50, alt.value("#FFFFFF"), alt.value("#1E293B")),
            )
        )
        st.altair_chart(hm + txt, use_container_width=True)
        st.caption(f"{metric} accuracy (%) for the 15 relations with the most triples. Hover a cell to see how many triples it covers.")

    with t_rows:
        f1, f2, f3, f4 = st.columns(4)
        with f1:
            m_f = st.selectbox("Model", ["All"] + MODEL_ORDER, key="rc_row_model")
        with f2:
            y_f = st.selectbox("Method", ["All"] + METHOD_ORDER, key="rc_row_method")
        with f3:
            r_f = st.selectbox("Result", ["All"] + RESULT_ORDER, index=3, key="rc_row_result")
        with f4:
            rel_f = st.selectbox("Relation", ["All"] + sorted(df["relation"].unique().tolist()), key="rc_row_rel")
        v = df
        if m_f != "All":
            v = v[v["model"] == m_f]
        if y_f != "All":
            v = v[v["Method"] == y_f]
        if r_f != "All":
            v = v[v["Result"] == r_f]
        if rel_f != "All":
            v = v[v["relation"] == rel_f]
        cols = ["task_id", "subject", "relation", "hedef", "model", "Method", "top1_prediction", "Result"]
        show = v[cols].rename(
            columns={"subject": "Subject", "relation": "Relation", "hedef": "KG answer", "model": "Model", "top1_prediction": "Model's first answer"}
        )
        st.caption(f"{len(show):,} rows")
        st.dataframe(show.head(1000), use_container_width=True, hide_index=True, height=380)
        if len(show) > 1000:
            st.caption("Showing the first 1,000 rows. Narrow the filters to see the rest.")
