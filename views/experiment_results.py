# -*- coding: utf-8 -*-
"""Deney Sonuçları: (1) baseline / parantez / cevap türü, (2) head türü eklemenin etkisi (altı model)."""
from __future__ import annotations

import json
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

REPLAY = Path(__file__).resolve().parent.parent / "data" / "replay"
NAVY, ORANGE, GRAY, LIGHT = "#123C69", "#D9822B", "#8A94A6", "#C9CED6"
STIL_AD = {"f0_yok": "Baseline", "f2_parantez": "Parenthesis", "f4_cevap_turu": "Answer type"}
STIL_RENK = [GRAY, ORANGE, NAVY]
MODEL_SIRASI = ["DeepSeek V4 Pro", "DeepSeek V4.1 Flash", "Qwen 3.5 27B", "Qwen 3.5 9B", "Gemma 3 27B", "Gemma 3 12B"]
KOSUL_AD = {"T1_wd": "Wikidata head type", "T2_dbp": "DBpedia head type", "B2": "Noise (same question again)"}


@st.cache_data(show_spinner=False)
def _ozet():
    return json.load(open(REPLAY / "experiment_summary.json", encoding="utf-8"))


@st.cache_data(show_spinner=False)
def _kisi_ayrimi():
    """Kişi / kişi olmayan soruların ayrı ortalama farkı (6 model birlikte, açıklayıcı)."""
    R = pd.read_csv(REPLAY / "replay_results.csv", keep_default_na=False,
                    usecols=["model", "task_id", "yontem", "kosul", "top1_correct", "top5_correct", "kisi"])
    anahtar = ["model", "task_id", "yontem"]
    b0 = R[R.kosul == "B0"].set_index(anahtar)
    out = []
    for kosul, ad in (("T1_wd", "Wikidata head type"), ("T2_dbp", "DBpedia head type")):
        k = R[R.kosul == kosul].set_index(anahtar)
        j = k.join(b0, rsuffix="_b0", how="inner")
        for kisi, grup in j.groupby("kisi"):
            out.append({
                "Condition": ad, "Question group": "Person (head type: human)" if kisi == 1 else "Non-person",
                "Questions (6 models)": len(grup),
                "Δ Top-1 (pp)": round(100 * (grup.top1_correct - grup.top1_correct_b0).mean(), 1),
                "Δ Top-5 (pp)": round(100 * (grup.top5_correct - grup.top5_correct_b0).mean(), 1),
            })
    return pd.DataFrame(out)


def _stil_grafigi(ozet, metrik: str):
    rows = []
    for model, d in ozet["stil"].items():
        for stil in ("f0_yok", "f2_parantez", "f4_cevap_turu"):
            v = d[stil]
            lo, hi = v[f"{metrik}_ci"]
            rows.append({"Model": model, "Method": STIL_AD[stil], "Accuracy (%)": v[metrik], "Alt": lo, "Üst": hi})
    df = pd.DataFrame(rows)
    sira = list(STIL_AD.values())
    base = alt.Chart(df).encode(
        x=alt.X("Model:N", title=None, axis=alt.Axis(labelAngle=0, labelLimit=220)),
        xOffset=alt.XOffset("Method:N", sort=sira),
        color=alt.Color("Method:N", sort=sira, scale=alt.Scale(domain=sira, range=STIL_RENK), legend=alt.Legend(title=None, orient="top")),
        tooltip=["Model", "Method", "Accuracy (%)", "Alt", "Üst"],
    )
    barlar = base.mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3).encode(
        y=alt.Y("Accuracy (%):Q", scale=alt.Scale(domain=[0, 70]), title=f"{metrik.upper().replace('TOP', 'Top-')} accuracy (%)"))
    hata = base.mark_rule(color="#3b3b3b").encode(y="Alt:Q", y2="Üst:Q")
    return (barlar + hata).properties(height=330)


def _etki_grafigi(ozet, metrik: str, kosullar):
    rows = []
    for r in ozet["fark_B0"]:
        if r["koşul"] in kosullar:
            p = r[f"{metrik}_entp"]
            rows.append({"Model": r["model"], "Condition": KOSUL_AD[r["koşul"]], "Difference (pp)": round(r[f"{metrik}_fark"], 2),
                         "p (entity level)": round(p, 3), "Significant (p<0.05)": "yes" if p < 0.05 else "no"})
    df = pd.DataFrame(rows)
    sira = [KOSUL_AD[k] for k in kosullar]
    renk = {"T1_wd": NAVY, "T2_dbp": ORANGE, "B2": LIGHT}
    ch = alt.Chart(df).mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3).encode(
        x=alt.X("Model:N", sort=MODEL_SIRASI, title=None, axis=alt.Axis(labelAngle=0, labelLimit=220)),
        xOffset=alt.XOffset("Condition:N", sort=sira),
        y=alt.Y("Difference (pp):Q", title=f"{metrik.upper().replace('TOP', 'Top-')} difference (percentage points vs. baseline)"),
        color=alt.Color("Condition:N", sort=sira, scale=alt.Scale(domain=sira, range=[renk[k] for k in kosullar]), legend=alt.Legend(title=None, orient="top")),
        opacity=alt.condition(alt.datum["Significant (p<0.05)"] == "yes", alt.value(1.0), alt.value(0.55)),
        tooltip=["Model", "Condition", "Difference (pp)", "p (entity level)", "Significant (p<0.05)"],
    )
    sifir = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color="#3b3b3b").encode(y="y:Q")
    return (ch + sifir).properties(height=330)


def render_experiment_results():
    ozet = _ozet()
    st.title("Results Dashboard")

    # ---------------- 1. üç yöntem ----------------
    st.markdown("### 1) Baseline, parenthesis and answer type")
    metrik = st.radio("Metric", ["top1", "top5"], format_func=lambda m: "Top-1" if m == "top1" else "Top-5", horizontal=True, key="m_stil")
    st.altair_chart(_stil_grafigi(ozet, metrik), use_container_width=True)
    st.caption(
        "On the **34 rows (102 questions)** whose relation name carries extra information (inverse direction, year, country, etc.), with two models. "
        "Error bars are row-level bootstrap 95% confidence intervals; the sample is small, so the intervals are wide and "
        "differences between the methods are not settled by this data. Baseline is the lowest in both models."
    )

    # ---------------- 2. head türü ----------------
    st.markdown("### 2) Adding the head (subject) type to the question")
    c1, c2 = st.columns([1, 2])
    metrik2 = c1.radio("Metric", ["top1", "top5"], format_func=lambda m: "Top-1" if m == "top1" else "Top-5", horizontal=True, key="m_tur")
    gurultu = c2.checkbox("Also show the noise condition (same question asked a second time)", value=True)
    kosullar = ["T1_wd", "T2_dbp"] + (["B2"] if gurultu else [])
    st.altair_chart(_etki_grafigi(ozet, metrik2, kosullar), use_container_width=True)
    st.caption(
        "Each bar is the percentage-point difference from the baseline on the same questions. Dark bars have entity-level p<0.05. "
        "Noise bars show the random difference obtained by asking the same question again; the type effect should be above that."
    )

    st.markdown("**All six models pooled**")
    h = pd.DataFrame(ozet["havuz"])
    h = h[h["ref"] == "B0"] if "ref" in h else h
    h["Condition"] = h["koşul"].map({**KOSUL_AD})
    h["Metric"] = h["metrik"].map({"top1": "Top-1", "top5": "Top-5"})
    h = h.rename(columns={"n_entity": "Number of entities", "fark": "Difference (pp)", "p": "p"})
    h["Difference (pp)"] = h["Difference (pp)"].round(2)
    h["p"] = h["p"].map(lambda x: "<0.001" if x < 0.001 else f"{x:.3f}")
    st.dataframe(h[["Condition", "Metric", "Number of entities", "Difference (pp)", "p"]], hide_index=True, use_container_width=True)
    st.caption("The unit is the subject (entity); sign-flip permutation test with 40,000 permutations. The Bonferroni threshold (4 comparisons) is 0.0125: only the Wikidata type passes it. The pooled analysis was added post hoc.")

    with st.expander("Per-model detail table"):
        t = pd.DataFrame(ozet["fark_B0"])
        t = t[t["koşul"].isin(["T1_wd", "T2_dbp", "B2"])]
        t["Condition"] = t["koşul"].map(KOSUL_AD)
        t = t.rename(columns={"model": "Model", "soru": "Questions", "top1_b0": "Top-1 baseline", "top1_k": "Top-1 condition", "top1_fark": "Δ Top-1",
                              "top1_entp": "p (Top-1)", "top5_b0": "Top-5 baseline", "top5_k": "Top-5 condition", "top5_fark": "Δ Top-5", "top5_entp": "p (Top-5)"})
        t["_s"] = t["Model"].map({m: i for i, m in enumerate(MODEL_SIRASI)})
        t = t.sort_values(["_s", "Condition"])
        st.dataframe(t[["Model", "Condition", "Questions", "Top-1 baseline", "Top-1 condition", "Δ Top-1", "p (Top-1)",
                        "Top-5 baseline", "Top-5 condition", "Δ Top-5", "p (Top-5)"]].round(3), hide_index=True, use_container_width=True)

    with st.expander("Person questions vs. others (post hoc, exploratory split)"):
        st.dataframe(_kisi_ayrimi(), hide_index=True, use_container_width=True)
        st.caption(
            "For questions whose head type is 'insan' (human), adding the type has almost no effect; for the other questions it is clear. "
            "This split was made after the experiment was designed and is confounded with relation type (person questions ask different relations); "
            "read it as an interesting pattern, not a firm result."
        )
