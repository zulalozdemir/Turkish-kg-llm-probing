# -*- coding: utf-8 -*-
"""Dataset Pool Switcher (Instant Distribution Charts) + Interactive Vis.js KG Viewer."""

from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from core.data_loader import (
    build_before_after_diff,
    load_corrected_v3_kg,
    load_kesin_kg,
    load_raw_kg,
)
from core.evaluation import temiz
from core.graph_viz import build_kg_graph_html


def render_dataset_hub() -> None:
    st.markdown("## Dataset Havuzu & Bilgi Grafiği")

    df_kesin = load_kesin_kg()
    df_v3, df_del = load_corrected_v3_kg()
    df_raw = load_raw_kg()

    c_sw, c_up = st.columns([2.2, 1.0])
    with c_sw:
        ds_pick = st.segmented_control(
            "Veri Seti Seçin",
            [
                f"Kesin KG ({len(df_kesin)})",
                f"Düzeltilmiş KG v3 ({len(df_v3)})",
                f"Ham Havuz ({len(df_raw)})",
                "Yeni Dataset Yükle",
            ],
            default=f"Düzeltilmiş KG v3 ({len(df_v3)})",
            key="hub_ds_pick",
        ) or f"Düzeltilmiş KG v3 ({len(df_v3)})"

    df_active = df_v3
    if ds_pick.startswith("Kesin"):
        df_active = df_kesin
    elif ds_pick.startswith("Ham"):
        df_active = df_raw
    elif ds_pick.startswith("Yeni"):
        with c_up:
            up = st.file_uploader("Excel / CSV", type=["xlsx", "csv"], label_visibility="collapsed", key="hub_up")
        if up is not None:
            if up.name.lower().endswith(".csv"):
                df_active = pd.read_csv(up)
            else:
                xl = pd.ExcelFile(up)
                sh = st.selectbox("Sayfa", xl.sheet_names, key="hub_up_sh")
                df_active = pd.read_excel(xl, sheet_name=sh)
            for col in df_active.columns:
                df_active[col] = df_active[col].apply(temiz)
        else:
            df_active = pd.DataFrame()

    if df_active.empty or not {"head", "relation", "tail"}.issubset(df_active.columns):
        st.warning("`head`, `relation`, `tail` sütunlarını içeren bir veri seti seçin veya yükleyin.")
        return

    # ==========================================================================
    # INSTANT "PAT PAT" POOL KPI + DISTRIBUTION CHARTS
    # ==========================================================================
    total_t = len(df_active)
    uniq_rel = df_active["relation"].nunique()
    uniq_ent = len(set(df_active["head"].tolist() + df_active["tail"].tolist()))
    lit_pct = (
        df_active["tail_kind"].astype(str).str.upper().str.contains("LITERAL").mean() * 100
        if "tail_kind" in df_active.columns and total_t > 0
        else 0.0
    )

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Toplam Triple", f"{total_t:,}".replace(",", "."))
    m2.metric("Benzersiz İlişki", f"{uniq_rel:,}".replace(",", "."))
    m3.metric("Benzersiz Varlık", f"{uniq_ent:,}".replace(",", "."))
    m4.metric("Entity / Literal", f"%{100 - lit_pct:.0f} / %{lit_pct:.0f}")

    g1, g2, g3 = st.columns([1.2, 1.0, 1.1])

    with g1:
        rel_df = df_active["relation"].value_counts().head(12).reset_index()
        rel_df.columns = ["İlişki", "Adet"]
        rel_df["Oran (%)"] = (rel_df["Adet"] / total_t * 100).round(1)
        ch_rel = (
            alt.Chart(rel_df)
            .mark_bar(color="#123C69", cornerRadiusEnd=4)
            .encode(
                x=alt.X("Adet:Q", title="Triple"),
                y=alt.Y("İlişki:N", sort="-x", title=""),
                tooltip=["İlişki", "Adet", alt.Tooltip("Oran (%):Q", format=".1f")],
            )
            .properties(height=270, title="İlişki Dağılımı (Top 12)")
        )
        st.altair_chart(ch_rel, use_container_width=True)

    with g2:
        if "tail_type" in df_active.columns:
            tt_series = df_active["tail_type"].replace("", "Belirsiz").str.lower()
            tt_df = tt_series.value_counts().head(10).reset_index()
            tt_df.columns = ["Tür", "Adet"]
            tt_df["Oran (%)"] = (tt_df["Adet"] / total_t * 100).round(1)
            ch_tt = (
                alt.Chart(tt_df)
                .mark_bar(color="#D9822B", cornerRadiusEnd=4)
                .encode(
                    x=alt.X("Oran (%):Q", title="Yüzde (%)"),
                    y=alt.Y("Tür:N", sort="-x", title=""),
                    tooltip=["Tür", "Adet", alt.Tooltip("Oran (%):Q", format=".1f")],
                )
                .properties(height=270, title="Hedef Türü Dağılımı (%)")
            )
            st.altair_chart(ch_tt, use_container_width=True)

    with g3:
        if {"head_type", "tail_type"}.issubset(df_active.columns):
            pairs = (
                df_active["head_type"].replace("", "?").str.lower()
                + " → "
                + df_active["tail_type"].replace("", "?").str.lower()
            )
            p_df = pairs.value_counts().head(10).reset_index()
            p_df.columns = ["Tür Çifti", "Adet"]
            p_df["Oran (%)"] = (p_df["Adet"] / total_t * 100).round(1)
            ch_p = (
                alt.Chart(p_df)
                .mark_bar(color="#2E7D6B", cornerRadiusEnd=4)
                .encode(
                    x=alt.X("Adet:Q", title="Triple"),
                    y=alt.Y("Tür Çifti:N", sort="-x", title=""),
                    tooltip=["Tür Çifti", "Adet", alt.Tooltip("Oran (%):Q", format=".1f")],
                )
                .properties(height=270, title="Head → Tail Tür Çiftleri")
            )
            st.altair_chart(ch_p, use_container_width=True)

    # ==========================================================================
    # INTERACTIVE VIS.JS KNOWLEDGE GRAPH + BEFORE/AFTER TABLE
    # ==========================================================================
    t_kg, t_diff = st.tabs(["Bilgi Grafiği (Vis.js)", "Önce → Sonra Tablosu"])

    with t_kg:
        f1, f2, f3 = st.columns([1.1, 1.5, 0.9])
        with f1:
            mode = st.radio("Filtre", ["Varlık", "İlişki", "Top 25"], horizontal=True, key="hub_kg_mode")
        center_node = ""
        if mode == "Varlık":
            ents = sorted(df_active["head"].dropna().unique().tolist())
            def_i = ents.index("Salt Lake City") if "Salt Lake City" in ents else 0
            with f2:
                sel_e = st.multiselect("Varlık(lar)", ents, default=[ents[def_i]] if ents else [], key="hub_kg_ent")
            df_sub = df_active[df_active["head"].isin(sel_e)].copy() if sel_e else df_active.head(20).copy()
            center_node = sel_e[0] if sel_e else ""
        elif mode == "İlişki":
            rels = df_active["relation"].value_counts().index.tolist()
            with f2:
                sel_r = st.selectbox("İlişki", rels, key="hub_kg_rel")
            with f3:
                lim = st.slider("Limit", 5, 45, 20, key="hub_kg_lim")
            df_sub = df_active[df_active["relation"] == sel_r].head(lim).copy()
        else:
            with f3:
                lim = st.slider("Limit", 10, 45, 25, key="hub_kg_lim2")
            top_h = df_active["head"].value_counts().head(8).index.tolist()
            df_sub = df_active[df_active["head"].isin(top_h)].head(lim).copy()

        if not df_sub.empty:
            components.html(build_kg_graph_html(df_sub, height=540, center_node=center_node), height=555, scrolling=False)

    with t_diff:
        df_diff = build_before_after_diff()
        if not df_diff.empty:
            q = st.text_input("Ara", placeholder="varlık, ilişki veya not...", label_visibility="collapsed", key="hub_diff_q")
            v = df_diff
            if q.strip():
                ql = q.strip().lower()
                v = v[v.astype(str).apply(lambda c: c.str.lower().str.contains(ql, regex=False)).any(axis=1)]
            st.dataframe(
                v[["page_title", "raw_relation", "new_relation", "raw_tail", "new_tail", "tail_feature", "degisiklik_notu"]].rename(
                    columns={
                        "page_title": "Varlık",
                        "raw_relation": "ÖNCE · İlişki",
                        "new_relation": "SONRA · İlişki",
                        "raw_tail": "ÖNCE · Tail",
                        "new_tail": "SONRA · Tail",
                        "tail_feature": "tail_feature",
                        "degisiklik_notu": "Not",
                    }
                ),
                use_container_width=True,
                hide_index=True,
                height=380,
            )
