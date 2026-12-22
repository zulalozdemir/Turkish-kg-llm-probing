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
STIL_AD = {"f0_yok": "Baseline", "f2_parantez": "Parantez", "f4_cevap_turu": "Cevap türü"}
STIL_RENK = [GRAY, ORANGE, NAVY]
MODEL_SIRASI = ["DeepSeek V4 Pro", "DeepSeek V4.1 Flash", "Qwen 3.5 27B", "Qwen 3.5 9B", "Gemma 3 27B", "Gemma 3 12B"]
KOSUL_AD = {"T1_wd": "Wikidata head türü", "T2_dbp": "DBpedia head türü", "B2": "Gürültü (aynı soru tekrar)"}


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
    for kosul, ad in (("T1_wd", "Wikidata head türü"), ("T2_dbp", "DBpedia head türü")):
        k = R[R.kosul == kosul].set_index(anahtar)
        j = k.join(b0, rsuffix="_b0", how="inner")
        for kisi, grup in j.groupby("kisi"):
            out.append({
                "Koşul": ad, "Soru grubu": "Kişi (head türü: insan)" if kisi == 1 else "Kişi olmayan",
                "Soru (6 model)": len(grup),
                "Δ Top-1 (puan)": round(100 * (grup.top1_correct - grup.top1_correct_b0).mean(), 1),
                "Δ Top-5 (puan)": round(100 * (grup.top5_correct - grup.top5_correct_b0).mean(), 1),
            })
    return pd.DataFrame(out)


def _stil_grafigi(ozet, metrik: str):
    rows = []
    for model, d in ozet["stil"].items():
        for stil in ("f0_yok", "f2_parantez", "f4_cevap_turu"):
            v = d[stil]
            lo, hi = v[f"{metrik}_ci"]
            rows.append({"Model": model, "Yöntem": STIL_AD[stil], "Doğruluk (%)": v[metrik], "Alt": lo, "Üst": hi})
    df = pd.DataFrame(rows)
    sira = list(STIL_AD.values())
    base = alt.Chart(df).encode(
        x=alt.X("Model:N", title=None, axis=alt.Axis(labelAngle=0, labelLimit=220)),
        xOffset=alt.XOffset("Yöntem:N", sort=sira),
        color=alt.Color("Yöntem:N", sort=sira, scale=alt.Scale(domain=sira, range=STIL_RENK), legend=alt.Legend(title=None, orient="top")),
        tooltip=["Model", "Yöntem", "Doğruluk (%)", "Alt", "Üst"],
    )
    barlar = base.mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3).encode(
        y=alt.Y("Doğruluk (%):Q", scale=alt.Scale(domain=[0, 70]), title=f"{metrik.upper().replace('TOP', 'Top-')} doğruluğu (%)"))
    hata = base.mark_rule(color="#3b3b3b").encode(y="Alt:Q", y2="Üst:Q")
    return (barlar + hata).properties(height=330)


def _etki_grafigi(ozet, metrik: str, kosullar):
    rows = []
    for r in ozet["fark_B0"]:
        if r["koşul"] in kosullar:
            p = r[f"{metrik}_entp"]
            rows.append({"Model": r["model"], "Koşul": KOSUL_AD[r["koşul"]], "Fark (puan)": round(r[f"{metrik}_fark"], 2),
                         "p (entity düzeyi)": round(p, 3), "Anlamlı (p<0,05)": "evet" if p < 0.05 else "hayır"})
    df = pd.DataFrame(rows)
    sira = [KOSUL_AD[k] for k in kosullar]
    renk = {"T1_wd": NAVY, "T2_dbp": ORANGE, "B2": LIGHT}
    ch = alt.Chart(df).mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3).encode(
        x=alt.X("Model:N", sort=MODEL_SIRASI, title=None, axis=alt.Axis(labelAngle=0, labelLimit=220)),
        xOffset=alt.XOffset("Koşul:N", sort=sira),
        y=alt.Y("Fark (puan):Q", title=f"{metrik.upper().replace('TOP', 'Top-')} farkı (yüzde puan, baseline'a göre)"),
        color=alt.Color("Koşul:N", sort=sira, scale=alt.Scale(domain=sira, range=[renk[k] for k in kosullar]), legend=alt.Legend(title=None, orient="top")),
        opacity=alt.condition(alt.datum["Anlamlı (p<0,05)"] == "evet", alt.value(1.0), alt.value(0.55)),
        tooltip=["Model", "Koşul", "Fark (puan)", "p (entity düzeyi)", "Anlamlı (p<0,05)"],
    )
    sifir = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color="#3b3b3b").encode(y="y:Q")
    return (ch + sifir).properties(height=330)


def render_experiment_results():
    ozet = _ozet()
    st.title("Deney Sonuçları")

    # ---------------- 1. üç yöntem ----------------
    st.markdown("### 1) Baseline, parantez ve cevap türü")
    metrik = st.radio("Metrik", ["top1", "top5"], format_func=lambda m: "Top-1" if m == "top1" else "Top-5", horizontal=True, key="m_stil")
    st.altair_chart(_stil_grafigi(ozet, metrik), use_container_width=True)
    st.caption(
        "İlişki adına ek bilgi (ters yön, yıl, ülke gibi) taşıyan **34 satır (102 soru)** üzerinde, iki modelle. "
        "Hata çubukları satır düzeyinde bootstrap %95 güven aralığıdır; örneklem küçük olduğundan aralıklar geniştir ve "
        "yöntemler arasındaki farklar bu veriyle kesinleşmiş sayılmaz. Baseline her iki modelde de en düşüktür."
    )

    # ---------------- 2. head türü ----------------
    st.markdown("### 2) Soruya head (özne) türü eklemek")
    c1, c2 = st.columns([1, 2])
    metrik2 = c1.radio("Metrik", ["top1", "top5"], format_func=lambda m: "Top-1" if m == "top1" else "Top-5", horizontal=True, key="m_tur")
    gurultu = c2.checkbox("Gürültü koşulunu da göster (aynı soru ikinci kez sorulmuş)", value=True)
    kosullar = ["T1_wd", "T2_dbp"] + (["B2"] if gurultu else [])
    st.altair_chart(_etki_grafigi(ozet, metrik2, kosullar), use_container_width=True)
    st.caption(
        "Her çubuk, aynı sorularda baseline'a göre yüzde puan farkıdır. Koyu çubuklar entity düzeyinde p<0,05 olanlardır. "
        "Gürültü çubukları, aynı sorunun tekrar sorulmasıyla çıkan rastgele farkı gösterir; tür etkisi bunun üzerinde olmalıdır."
    )

    st.markdown("**Altı modeli birlikte değerlendirince**")
    h = pd.DataFrame(ozet["havuz"])
    h = h[h["ref"] == "B0"] if "ref" in h else h
    h["Koşul"] = h["koşul"].map({**KOSUL_AD})
    h["Metrik"] = h["metrik"].map({"top1": "Top-1", "top5": "Top-5"})
    h = h.rename(columns={"n_entity": "Entity sayısı", "fark": "Fark (puan)", "p": "p"})
    h["Fark (puan)"] = h["Fark (puan)"].round(2)
    h["p"] = h["p"].map(lambda x: "<0,001" if x < 0.001 else f"{x:.3f}".replace(".", ","))
    st.dataframe(h[["Koşul", "Metrik", "Entity sayısı", "Fark (puan)", "p"]], hide_index=True, use_container_width=True)
    st.caption("Birim özne (entity)dir; 40.000 permütasyonlu işaret çevirme testi. Bonferroni eşiği (4 karşılaştırma) 0,0125: yalnızca Wikidata türü bunu geçer. Birlikte analiz sonradan (post hoc) eklenmiştir.")

    with st.expander("Model bazında ayrıntı tablosu"):
        t = pd.DataFrame(ozet["fark_B0"])
        t = t[t["koşul"].isin(["T1_wd", "T2_dbp", "B2"])]
        t["Koşul"] = t["koşul"].map(KOSUL_AD)
        t = t.rename(columns={"model": "Model", "soru": "Soru", "top1_b0": "Top-1 baseline", "top1_k": "Top-1 koşul", "top1_fark": "Δ Top-1",
                              "top1_entp": "p (Top-1)", "top5_b0": "Top-5 baseline", "top5_k": "Top-5 koşul", "top5_fark": "Δ Top-5", "top5_entp": "p (Top-5)"})
        t["_s"] = t["Model"].map({m: i for i, m in enumerate(MODEL_SIRASI)})
        t = t.sort_values(["_s", "Koşul"])
        st.dataframe(t[["Model", "Koşul", "Soru", "Top-1 baseline", "Top-1 koşul", "Δ Top-1", "p (Top-1)",
                        "Top-5 baseline", "Top-5 koşul", "Δ Top-5", "p (Top-5)"]].round(3), hide_index=True, use_container_width=True)

    with st.expander("Kişi soruları ve diğerleri (sonradan yapılan, keşifsel ayrım)"):
        st.dataframe(_kisi_ayrimi(), hide_index=True, use_container_width=True)
        st.caption(
            "Head türü 'insan' olan sorularda tür eklemenin etkisi yok denecek kadar küçük; diğer sorularda belirgin. "
            "Bu ayrım deney tasarlandıktan sonra yapıldı ve ilişki türüyle karışıktır (kişi soruları farklı ilişkiler sorar); "
            "kesin sonuç olarak değil, ilgi çekici bir örüntü olarak okunmalıdır."
        )
