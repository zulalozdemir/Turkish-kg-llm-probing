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
    st.markdown("## Kayıtlı Deney Sonuçları")

    with st.expander("+ Yeni Model Sonucu / Hata Analizi Yükle (.xlsx / .jsonl)", expanded=False):
        u1, u2 = st.columns(2)
        with u1:
            up_res = st.file_uploader("Sonuç Dosyası", type=["xlsx", "jsonl"], key="rc_up_res")
        with u2:
            up_err = st.file_uploader("Hata Analizi (opsiyonel)", type=["xlsx"], key="rc_up_err")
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
                st.success(f"{key} yüklendi ({len(df_u)} satır).")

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
                        "Yöntem": ms,
                        "Exact (%)": round(sub["exact_match"].mean() * 100, 1),
                        "Contains (%)": round(sub["contains_match"].mean() * 100, 1),
                    }
                )
        df_l = meta.get("df_labeled", pd.DataFrame())
        if not df_l.empty and "group" in df_l.columns:
            tot = len(df_l)
            g_map = {
                "0. Correct": "Doğru",
                "1. Probably not an error (metric too strict)": "A · Metrik Katı",
                "2. Valid/plausible but different from KG target": "B · Geçerli ≠ KG",
                "3. Real model error": "C · Gerçek Hata",
            }
            vc = df_l["group"].map(g_map).fillna(df_l["group"]).value_counts()
            for g in ["Doğru", "A · Metrik Katı", "B · Geçerli ≠ KG", "C · Gerçek Hata"]:
                grp_rows.append({"Model": short_m, "Grup": g, "Oran (%)": round(vc.get(g, 0) / tot * 100, 1)})

    for bm in benchmarks.get("models", []):
        if bm.get("is_preliminary"):
            continue
        for mk, ms in METHOD_SHORT.items():
            mv = bm["methods"].get(mk, {})
            comp_rows.append(
                {
                    "Model": bm["display_name"],
                    "Yöntem": ms,
                    "Exact (%)": mv.get("exact", 0.0),
                    "Contains (%)": mv.get("contains", 0.0),
                }
            )
        bmap = {
            "0. Doğru (Exact Match)": "Doğru",
            "A. Eşleştirici Çok Katı": "A · Metrik Katı",
            "B. Geçerli ama KG Hedefi Değil": "B · Geçerli ≠ KG",
            "C. Gerçek Model Hatası": "C · Gerçek Hata",
        }
        for k, v in bm.get("group_breakdown", {}).items():
            grp_rows.append({"Model": bm["display_name"], "Grup": bmap.get(k, k), "Oran (%)": v})

    c1, c2 = st.columns([1.2, 1.0], gap="medium")
    with c1:
        met = st.segmented_control("Metrik", ["Exact (%)", "Contains (%)"], default="Exact (%)", key="rc_met") or "Exact (%)"
        df_c = pd.DataFrame(comp_rows)
        ch1 = (
            alt.Chart(df_c)
            .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
            .encode(
                x=alt.X("Yöntem:N", sort=["Cloze", "Direct QA", "Type-Aware QA"], title="", axis=alt.Axis(labelAngle=0)),
                y=alt.Y(f"{met}:Q", scale=alt.Scale(domain=[0, 50]), title=met),
                color=alt.Color("Model:N", scale=alt.Scale(range=["#123C69", "#D9822B", "#2E7D6B", "#7C3AED"]), legend=alt.Legend(orient="top", title="")),
                xOffset="Model:N",
                tooltip=["Model", "Yöntem", met],
            )
            .properties(height=270, title="Model × Yöntem")
        )
        st.altair_chart(ch1, use_container_width=True)

    with c2:
        df_g = pd.DataFrame(grp_rows)
        g_order = ["Doğru", "A · Metrik Katı", "B · Geçerli ≠ KG", "C · Gerçek Hata"]
        ch2 = (
            alt.Chart(df_g)
            .mark_bar(cornerRadius=3)
            .encode(
                x=alt.X("Oran (%):Q", stack="normalize", axis=alt.Axis(format="%", title="")),
                y=alt.Y("Model:N", title=""),
                color=alt.Color("Grup:N", sort=g_order, scale=alt.Scale(domain=g_order, range=["#123C69", "#7FA6C9", "#E8B67D", "#B45309"]), legend=alt.Legend(orient="top", title="")),
                tooltip=["Model", "Grup", alt.Tooltip("Oran (%):Q", format=".1f")],
            )
            .properties(height=270, title="Hata Dağılımı (0 / A / B / C)")
        )
        st.altair_chart(ch2, use_container_width=True)

    # Row-level Heatmap + Filterable Table
    t_hm, t_err = st.tabs(["İlişki Isı Haritası", "Hatalılar & Satır Filtresi"])

    sel_m = st.selectbox("Satır Bazlı Model", list(models.keys()), format_func=lambda k: models[k]["display_name"], key="rc_selm")
    meta_s = models[sel_m]
    df_r = meta_s["df_results"]
    df_l = meta_s.get("df_labeled", pd.DataFrame())

    with t_hm:
        succ = df_r[df_r["status"] == "success"]
        piv = (
            succ.groupby(["relation", "prompt_method"])
            .agg(Skor=("exact_match", lambda x: round(x.mean() * 100, 1)), n=("task_id", "count"))
            .reset_index()
        )
        piv["Yöntem"] = piv["prompt_method"].map(METHOD_SHORT).fillna(piv["prompt_method"])
        hm = (
            alt.Chart(piv)
            .mark_rect(cornerRadius=3, stroke="#FFFFFF", strokeWidth=2)
            .encode(
                x=alt.X("Yöntem:N", sort=["Cloze", "Direct QA", "Type-Aware QA"], title="", axis=alt.Axis(labelAngle=0)),
                y=alt.Y("relation:N", sort=alt.EncodingSortField(field="Skor", op="mean", order="descending"), title=""),
                color=alt.Color("Skor:Q", scale=alt.Scale(scheme="blues", domain=[0, 100]), title="%"),
                tooltip=["relation", "Yöntem", "Skor", "n"],
            )
            .properties(height=380)
        )
        txt = (
            alt.Chart(piv)
            .mark_text(fontWeight="bold", fontSize=11)
            .encode(
                x=alt.X("Yöntem:N", sort=["Cloze", "Direct QA", "Type-Aware QA"]),
                y=alt.Y("relation:N", sort=alt.EncodingSortField(field="Skor", op="mean", order="descending")),
                text=alt.Text("Skor:Q", format=".0f"),
                color=alt.condition(alt.datum.Skor > 50, alt.value("#FFFFFF"), alt.value("#1E293B")),
            )
        )
        st.altair_chart(hm + txt, use_container_width=True)

    with t_err:
        if not df_l.empty:
            f1, f2 = st.columns(2)
            with f1:
                codes = ["Hatalılar (OK Hariç)", "Tümü", "OK"] + sorted(c for c in df_l["code"].unique() if c != "OK")
                c_pick = st.selectbox("Kod", codes, key="rc_code")
            with f2:
                rels = ["Tümü"] + sorted(df_l["relation"].unique().tolist())
                r_pick = st.selectbox("İlişki", rels, key="rc_rel")
            v = df_l.copy()
            if c_pick == "Hatalılar (OK Hariç)":
                v = v[v["code"] != "OK"]
            elif c_pick != "Tümü":
                v = v[v["code"] == c_pick]
            if r_pick != "Tümü":
                v = v[v["relation"] == r_pick]
            cols = [c for c in ["task_id", "subject", "relation", "target (KG)", "method", "prediction", "code", "category"] if c in v.columns]
            st.dataframe(v[cols], use_container_width=True, hide_index=True, height=380)
        else:
            only_f = st.checkbox("Sadece Hatalılar", value=True, key="rc_onlyf")
            v = df_r[df_r["exact_match"] == 0] if only_f else df_r
            st.dataframe(
                v[["task_id", "subject", "relation", "target", "prompt_method", "prediction", "exact_match", "contains_match"]],
                use_container_width=True,
                hide_index=True,
                height=380,
            )
