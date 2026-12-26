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
    load_entity_types_kg,
    load_kesin_kg,
    load_main_kg_sheet3,
    load_raw_kg,
    load_wd_dbp_relations_kg,
)
from core.evaluation import temiz
from core.graph_viz import build_kg_graph_html


def _build_wd_dbp_graph_df(df: pd.DataFrame, rel_mode: str) -> pd.DataFrame:
    """Prepare a copy of KG_WD_DBP with the chosen relation label and verification note."""
    out = df.copy()

    def _pick_rel(r: pd.Series) -> str:
        kg_r = str(r.get("relation", "")).strip()
        wd_tr = str(r.get("wd_property_tr", "")).strip()
        wd_pid = str(r.get("wd_pid", "")).strip()
        dbp = str(r.get("dbpedia_property", "")).strip()
        if rel_mode == "Wikidata (TR)":
            return wd_tr or f"{kg_r} (KG)"
        if rel_mode == "Wikidata (PID + TR)":
            if wd_pid and wd_tr:
                return f"{wd_pid}: {wd_tr}"
            return wd_tr or wd_pid or f"{kg_r} (KG)"
        if rel_mode == "DBpedia":
            return dbp or f"{kg_r} (KG)"
        return kg_r

    def _make_note(r: pd.Series) -> str:
        parts = []
        kg_r = str(r.get("relation", "")).strip()
        if kg_r:
            parts.append(f"KG: {kg_r}")
        wd_pid = str(r.get("wd_pid", "")).strip()
        wd_tr = str(r.get("wd_property_tr", "")).strip()
        wd_chk = str(r.get("wd_check", "")).strip()
        if wd_pid or wd_tr:
            parts.append(f"WD: {wd_pid} {wd_tr} ({wd_chk or '-'})".strip())
        dbp = str(r.get("dbpedia_property", "")).strip()
        dbp_chk = str(r.get("dbpedia_check", "")).strip()
        if dbp:
            parts.append(f"DBP: {dbp} ({dbp_chk or '-'})")
        mnote = str(r.get("mapping_note", "")).strip()
        if mnote:
            parts.append(mnote)
        return " | ".join(parts)

    out["relation"] = out.apply(_pick_rel, axis=1)
    out["graph_note"] = out.apply(_make_note, axis=1)
    return out


def _build_entity_type_graph_df(df: pd.DataFrame, et_mode: str) -> pd.DataFrame:
    """Prepare a copy of KG_entity_tur with the selected WD/DBP entity types."""
    out = df.copy()

    def _pick_type(r: pd.Series, side: str) -> str:
        kind = str(r.get(f"{side}_kind", "")).upper()
        kg_t = str(r.get(f"{side}_type", "")).strip()
        wd_t = str(r.get(f"wd_{side}_type_tr", "")).strip()
        dbp_t = str(r.get(f"dbpedia_{side}_type_tr", "")).strip() or str(r.get(f"dbpedia_{side}_type_class", "")).strip()
        if et_mode == "Wikidata types":
            if wd_t:
                return wd_t
            return "LITERAL" if "LITERAL" in kind else (kg_t or "Unspecified")
        if et_mode == "DBpedia types":
            if dbp_t:
                return dbp_t
            return "LITERAL" if "LITERAL" in kind else "Unmatched"
        return kg_t or "Unspecified"

    def _extra_type(r: pd.Series, side: str) -> str:
        parts = []
        wd_t = str(r.get(f"wd_{side}_type_tr", "")).strip()
        wd_q = str(r.get(f"wd_{side}_type_qid", "")).strip()
        dbp_t = str(r.get(f"dbpedia_{side}_type_tr", "")).strip()
        dbp_c = str(r.get(f"dbpedia_{side}_type_class", "")).strip()
        if wd_t:
            parts.append(f"WD: {wd_t}" + (f" ({wd_q})" if wd_q else ""))
        if dbp_t or dbp_c:
            parts.append(f"DBP: {dbp_t or dbp_c}" + (f" [{dbp_c}]" if dbp_t and dbp_c else ""))
        return " · ".join(parts)

    out["head_type"] = out.apply(lambda r: _pick_type(r, "head"), axis=1)
    out["tail_type"] = out.apply(lambda r: _pick_type(r, "tail"), axis=1)
    out["head_extra_type"] = out.apply(lambda r: _extra_type(r, "head"), axis=1)
    out["tail_extra_type"] = out.apply(lambda r: _extra_type(r, "tail"), axis=1)
    out["graph_note"] = out.apply(
        lambda r: " | ".join(
            x
            for x in [
                f"F4: {r.get('f4_metin', '')}" if str(r.get("f4_metin", "")).strip() else "",
                str(r.get("tur_not", "")).strip(),
                str(r.get("dogrulama_notu", "")).strip(),
            ]
            if x
        ),
        axis=1,
    )
    return out


def render_dataset_hub() -> None:
    st.markdown("## Dataset & Graph Explorer")

    df_sheet3 = load_main_kg_sheet3()
    df_wd_dbp = load_wd_dbp_relations_kg()
    df_ent_tur = load_entity_types_kg()
    df_v3, _ = load_corrected_v3_kg()
    df_kesin = load_kesin_kg()
    df_raw = load_raw_kg()

    opt_sheet3 = "Main Dataset"
    opt_wd_dbp = "WD/DBP Relations"
    opt_ent_tur = "WD/DBP Entity Types"
    opt_v3 = "Corrected KG v3"
    opt_kesin = "Verified KG"
    opt_raw = "Raw Pool"
    opt_up = "Upload new dataset"

    c_sw, c_up = st.columns([3.0, 1.0])
    with c_sw:
        ds_pick = (
                st.segmented_control(
                    "Select data source",
                    [opt_raw, opt_sheet3, opt_wd_dbp, opt_ent_tur, opt_v3, opt_kesin, opt_up],
                    default=opt_raw,
                    key="hub_ds_pick",
                )
                or opt_raw
        )

    source_kind = "standard"
    df_active = df_sheet3

    if ds_pick == opt_sheet3:
        source_kind = "sheet3"
        df_active = df_sheet3
    elif ds_pick == opt_wd_dbp:
        source_kind = "wd_dbp"
        df_active = df_wd_dbp
    elif ds_pick == opt_ent_tur:
        source_kind = "entity_tur"
        df_active = df_ent_tur
    elif ds_pick == opt_v3:
        df_active = df_v3
    elif ds_pick == opt_kesin:
        df_active = df_kesin
    elif ds_pick == opt_raw:
        df_active = df_raw
    elif ds_pick == opt_up:
        with c_up:
            up = st.file_uploader("Excel / CSV", type=["xlsx", "csv"], label_visibility="collapsed", key="hub_up")
        if up is not None:
            if up.name.lower().endswith(".csv"):
                df_active = pd.read_csv(up)
            else:
                xl = pd.ExcelFile(up)
                sh = st.selectbox("Sheet", xl.sheet_names, key="hub_up_sh")
                df_active = pd.read_excel(xl, sheet_name=sh)
            for col in df_active.columns:
                df_active[col] = df_active[col].apply(temiz)
        else:
            df_active = pd.DataFrame()

    if df_active.empty or not {"head", "relation", "tail"}.issubset(df_active.columns):
        st.warning("Select or upload a dataset that contains `head`, `relation` and `tail` columns.")
        return

    # ==========================================================================
    # SOURCE-SPECIFIC KPI + DISTRIBUTION CHARTS
    # ==========================================================================
    total_t = len(df_active)
    df_graph = df_active

    if source_kind == "wd_dbp":
        rel_mode = st.radio(
            "Relation display (KG_WD_DBP)",
            ["Wikidata (TR)", "Wikidata (PID + TR)", "DBpedia", "Original KG"],
            horizontal=True,
            key="hub_wd_rel_mode",
        )
        df_graph = _build_wd_dbp_graph_df(df_active, rel_mode)

        wd_mapped = int((df_active["wd_property_tr"] != "").sum())
        wd_uniq_pid = int(df_active["wd_pid"].replace("", pd.NA).dropna().nunique())
        wd_ok = int((df_active["wd_check"] == "Doğrulandı").sum())
        dbp_ok = int((df_active["dbpedia_check"] == "Doğrulandı").sum())

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Total Triples", f"{total_t:,}")
        m2.metric("WD relation / PID", f"{wd_mapped}/{total_t} · {wd_uniq_pid} PIDs")
        m3.metric("WD verified", f"{wd_ok / total_t * 100:.1f}% ({wd_ok})")
        m4.metric("DBpedia verified", f"{dbp_ok / total_t * 100:.1f}% ({dbp_ok})")

        g1, g2, g3 = st.columns([1.2, 1.0, 1.1])

        with g1:
            if rel_mode == "DBpedia":
                rel_series = df_active["dbpedia_property"].replace("", "(Unmatched)")
            else:
                rel_series = df_graph["relation"]
            rel_df = rel_series.value_counts().head(12).reset_index()
            rel_df.columns = ["Relation", "Count"]
            rel_df["Share (%)"] = (rel_df["Count"] / total_t * 100).round(1)
            ch_rel = (
                alt.Chart(rel_df)
                .mark_bar(color="#123C69", cornerRadiusEnd=4)
                .encode(
                    x=alt.X("Count:Q", title="Triples"),
                    y=alt.Y("Relation:N", sort="-x", title=""),
                    tooltip=["Relation", "Count", alt.Tooltip("Share (%):Q", format=".1f")],
                )
                .properties(height=270, title=f"Relation distribution · {rel_mode} (Top 12)")
            )
            st.altair_chart(ch_rel, use_container_width=True)

        with g2:
            status_en = {"Doğrulandı": "Verified", "Bulunamadı": "Not found", "Farklı değer": "Different value", "": "Unmatched"}
            wd_vc = df_active["wd_check"].map(lambda x: status_en.get(x, x or "Unmatched")).value_counts().reset_index()
            wd_vc.columns = ["Status", "Count"]
            wd_vc["Source"] = "Wikidata"
            dbp_vc = df_active["dbpedia_check"].map(lambda x: status_en.get(x, x or "Unmatched")).value_counts().reset_index()
            dbp_vc.columns = ["Status", "Count"]
            dbp_vc["Source"] = "DBpedia"
            chk_df = pd.concat([wd_vc, dbp_vc], ignore_index=True)
            ch_chk = (
                alt.Chart(chk_df)
                .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
                .encode(
                    x=alt.X("Status:N", title="", sort=["Verified", "Not found", "Different value", "Unmatched"], axis=alt.Axis(labelAngle=-15)),
                    y=alt.Y("Count:Q", title="Triples"),
                    color=alt.Color(
                        "Source:N",
                        scale=alt.Scale(domain=["Wikidata", "DBpedia"], range=["#123C69", "#D9822B"]),
                        legend=alt.Legend(orient="top", title=""),
                    ),
                    xOffset="Source:N",
                    tooltip=["Source", "Status", "Count"],
                )
                .properties(height=270, title="Verification status (WD vs DBpedia)")
            )
            st.altair_chart(ch_chk, use_container_width=True)

        with g3:
            if rel_mode == "DBpedia":
                sec_series = df_active["wd_property_tr"].replace("", "(Unmatched)")
                sec_title = "Wikidata Property (Top 10)"
            else:
                sec_series = df_active["dbpedia_property"].replace("", "(Unmatched)")
                sec_title = "DBpedia Property (Top 10)"
            sec_df = sec_series.value_counts().head(10).reset_index()
            sec_df.columns = ["Property", "Count"]
            sec_df["Share (%)"] = (sec_df["Count"] / total_t * 100).round(1)
            ch_sec = (
                alt.Chart(sec_df)
                .mark_bar(color="#2E7D6B", cornerRadiusEnd=4)
                .encode(
                    x=alt.X("Count:Q", title="Triples"),
                    y=alt.Y("Property:N", sort="-x", title=""),
                    tooltip=["Property", "Count", alt.Tooltip("Share (%):Q", format=".1f")],
                )
                .properties(height=270, title=sec_title)
            )
            st.altair_chart(ch_sec, use_container_width=True)

    elif source_kind == "entity_tur":
        et_mode = st.radio(
            "Entity type source (KG_Entity_Type)",
            ["Wikidata types", "DBpedia types", "Original KG types"],
            horizontal=True,
            key="hub_et_mode",
        )
        df_graph = _build_entity_type_graph_df(df_active, et_mode)

        wd_h = int((df_active["wd_head_type_tr"] != "").sum())
        wd_t = int((df_active["wd_tail_type_tr"] != "").sum())
        dbp_h = int((df_active["dbpedia_head_type_tr"] != "").sum())
        dbp_t = int((df_active["dbpedia_tail_type_tr"] != "").sum())
        uniq_types = len(set(df_graph["head_type"].tolist() + df_graph["tail_type"].tolist()) - {"", "Unspecified", "Unmatched", "LITERAL"})

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Total Triples", f"{total_t:,}")
        m2.metric("WD head / tail type", f"{wd_h} / {wd_t}")
        m3.metric("DBpedia head / tail type", f"{dbp_h} / {dbp_t}")
        m4.metric("Unique types (selected)", f"{uniq_types}")

        g1, g2, g3 = st.columns([1.15, 1.05, 1.15])

        with g1:
            ht_df = df_graph["head_type"].replace("", "Unspecified").value_counts().head(12).reset_index()
            ht_df.columns = ["Head type", "Count"]
            ht_df["Share (%)"] = (ht_df["Count"] / total_t * 100).round(1)
            ch_ht = (
                alt.Chart(ht_df)
                .mark_bar(color="#123C69", cornerRadiusEnd=4)
                .encode(
                    x=alt.X("Count:Q", title="Triples"),
                    y=alt.Y("Head type:N", sort="-x", title=""),
                    tooltip=["Head type", "Count", alt.Tooltip("Share (%):Q", format=".1f")],
                )
                .properties(height=270, title=f"Head type · {et_mode} (Top 12)")
            )
            st.altair_chart(ch_ht, use_container_width=True)

        with g2:
            tt_df = df_graph["tail_type"].replace("", "Unspecified").value_counts().head(12).reset_index()
            tt_df.columns = ["Tail type", "Count"]
            tt_df["Share (%)"] = (tt_df["Count"] / total_t * 100).round(1)
            ch_tt = (
                alt.Chart(tt_df)
                .mark_bar(color="#D9822B", cornerRadiusEnd=4)
                .encode(
                    x=alt.X("Share (%):Q", title="Percent (%)"),
                    y=alt.Y("Tail type:N", sort="-x", title=""),
                    tooltip=["Tail type", "Count", alt.Tooltip("Share (%):Q", format=".1f")],
                )
                .properties(height=270, title=f"Tail type · {et_mode} (%)")
            )
            st.altair_chart(ch_tt, use_container_width=True)

        with g3:
            pairs = df_graph["head_type"].replace("", "?") + " → " + df_graph["tail_type"].replace("", "?")
            p_df = pairs.value_counts().head(10).reset_index()
            p_df.columns = ["Type pair", "Count"]
            p_df["Share (%)"] = (p_df["Count"] / total_t * 100).round(1)
            ch_p = (
                alt.Chart(p_df)
                .mark_bar(color="#2E7D6B", cornerRadiusEnd=4)
                .encode(
                    x=alt.X("Count:Q", title="Triples"),
                    y=alt.Y("Type pair:N", sort="-x", title=""),
                    tooltip=["Type pair", "Count", alt.Tooltip("Share (%):Q", format=".1f")],
                )
                .properties(height=270, title=f"Head → Tail · {et_mode}")
            )
            st.altair_chart(ch_p, use_container_width=True)

    else:
        uniq_rel = df_active["relation"].nunique()
        uniq_ent = len(set(df_active["head"].tolist() + df_active["tail"].tolist()))
        lit_pct = (
            df_active["tail_kind"].astype(str).str.upper().str.contains("LITERAL").mean() * 100
            if "tail_kind" in df_active.columns and total_t > 0
            else 0.0
        )

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Total Triples", f"{total_t:,}")
        m2.metric("Unique relations", f"{uniq_rel:,}")
        m3.metric("Unique entities", f"{uniq_ent:,}")
        m4.metric("Entity / Literal", f"{100 - lit_pct:.0f}% / {lit_pct:.0f}%")

        g1, g2, g3 = st.columns([1.2, 1.0, 1.1])

        with g1:
            rel_df = df_active["relation"].value_counts().head(12).reset_index()
            rel_df.columns = ["Relation", "Count"]
            rel_df["Share (%)"] = (rel_df["Count"] / total_t * 100).round(1)
            ch_rel = (
                alt.Chart(rel_df)
                .mark_bar(color="#123C69", cornerRadiusEnd=4)
                .encode(
                    x=alt.X("Count:Q", title="Triples"),
                    y=alt.Y("Relation:N", sort="-x", title=""),
                    tooltip=["Relation", "Count", alt.Tooltip("Share (%):Q", format=".1f")],
                )
                .properties(height=270, title="Relation distribution (Top 12)")
            )
            st.altair_chart(ch_rel, use_container_width=True)

        with g2:
            if "tail_type" in df_active.columns:
                tt_series = df_active["tail_type"].replace("", "Unspecified").str.lower()
                tt_df = tt_series.value_counts().head(10).reset_index()
                tt_df.columns = ["Type", "Count"]
                tt_df["Share (%)"] = (tt_df["Count"] / total_t * 100).round(1)
                ch_tt = (
                    alt.Chart(tt_df)
                    .mark_bar(color="#D9822B", cornerRadiusEnd=4)
                    .encode(
                        x=alt.X("Share (%):Q", title="Percent (%)"),
                        y=alt.Y("Type:N", sort="-x", title=""),
                        tooltip=["Type", "Count", alt.Tooltip("Share (%):Q", format=".1f")],
                    )
                    .properties(height=270, title="Target type distribution (%)")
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
                p_df.columns = ["Type pair", "Count"]
                p_df["Share (%)"] = (p_df["Count"] / total_t * 100).round(1)
                ch_p = (
                    alt.Chart(p_df)
                    .mark_bar(color="#2E7D6B", cornerRadiusEnd=4)
                    .encode(
                        x=alt.X("Count:Q", title="Triples"),
                        y=alt.Y("Type pair:N", sort="-x", title=""),
                        tooltip=["Type pair", "Count", alt.Tooltip("Share (%):Q", format=".1f")],
                    )
                    .properties(height=270, title="Head → Tail type pairs")
                )
                st.altair_chart(ch_p, use_container_width=True)

    # ==========================================================================
    # INTERACTIVE VIS.JS KNOWLEDGE GRAPH + SOURCE TABLE + BEFORE/AFTER TABLE
    # ==========================================================================
    tab_labels = ["Knowledge graph (vis.js)"]
    if source_kind == "wd_dbp":
        tab_labels.append("WD/DBP Relations table")
    elif source_kind == "entity_tur":
        tab_labels.append("Entity Types table")
    elif source_kind == "sheet3":
        tab_labels.append("Main Dataset table")
    else:
        tab_labels.append("Data table")
    tab_labels.append("Before → After table")

    t_kg, t_tbl, t_diff = st.tabs(tab_labels)

    with t_kg:
        f1, f2, f3 = st.columns([1.1, 1.5, 0.9])
        with f1:
            mode = st.radio("Filter", ["Entity", "Relation", "Top 25"], horizontal=True, key="hub_kg_mode")
        center_node = ""
        if mode == "Entity":
            ents = sorted(df_graph["head"].dropna().unique().tolist())
            def_i = ents.index("Salt Lake City") if "Salt Lake City" in ents else 0
            with f2:
                sel_e = st.multiselect("Entity(ies)", ents, default=[ents[def_i]] if ents else [], key="hub_kg_ent")
            df_sub = df_graph[df_graph["head"].isin(sel_e)].copy() if sel_e else df_graph.head(20).copy()
            center_node = sel_e[0] if sel_e else ""
        elif mode == "Relation":
            rels = df_graph["relation"].value_counts().index.tolist()
            with f2:
                sel_r = st.selectbox("Relation", rels, key="hub_kg_rel")
            with f3:
                lim = st.slider("Limit", 5, 45, 20, key="hub_kg_lim")
            df_sub = df_graph[df_graph["relation"] == sel_r].head(lim).copy()
        else:
            with f3:
                lim = st.slider("Limit", 10, 45, 25, key="hub_kg_lim2")
            top_h = df_graph["head"].value_counts().head(8).index.tolist()
            df_sub = df_graph[df_graph["head"].isin(top_h)].head(lim).copy()

        if not df_sub.empty:
            components.html(build_kg_graph_html(df_sub, height=540, center_node=center_node), height=555, scrolling=False)

    with t_tbl:
        if source_kind == "wd_dbp":
            fc1, fc2 = st.columns([1.8, 1.2])
            with fc1:
                q_t = st.text_input("Search", placeholder="entity, PID, property or note...", label_visibility="collapsed", key="hub_wd_q")
            with fc2:
                chk_opts = ["All", "Doğrulandı", "Bulunamadı", "Farklı değer"]
                chk_f = st.selectbox("WD verification", chk_opts, label_visibility="collapsed", key="hub_wd_chk")
            v = df_active.copy()
            if chk_f != "All":
                v = v[v["wd_check"] == chk_f]
            if q_t.strip():
                ql = q_t.strip().lower()
                v = v[v.astype(str).apply(lambda c: c.str.lower().str.contains(ql, regex=False)).any(axis=1)]
            cols = [
                "task_id", "head", "relation", "wd_pid", "wd_property_tr", "wd_direction",
                "wd_check", "dbpedia_property", "dbpedia_check", "tail", "mapping_note",
            ]
            st.dataframe(
                v[[c for c in cols if c in v.columns]].rename(
                    columns={
                        "task_id": "ID",
                        "head": "Head",
                        "relation": "KG relation",
                        "wd_pid": "WD PID",
                        "wd_property_tr": "WD relation (TR)",
                        "wd_direction": "Direction",
                        "wd_check": "WD Status",
                        "dbpedia_property": "DBpedia Property",
                        "dbpedia_check": "DBP Status",
                        "tail": "Tail",
                        "mapping_note": "Note",
                    }
                ),
                use_container_width=True,
                hide_index=True,
                height=420,
            )
        elif source_kind == "entity_tur":
            q_t = st.text_input("Search", placeholder="entity, WD type, DBpedia class or note...", label_visibility="collapsed", key="hub_et_q")
            v = df_active.copy()
            if q_t.strip():
                ql = q_t.strip().lower()
                v = v[v.astype(str).apply(lambda c: c.str.lower().str.contains(ql, regex=False)).any(axis=1)]
            cols = [
                "task_id", "head", "head_type", "wd_head_type_tr", "dbpedia_head_type_tr",
                "relation", "tail", "tail_type", "wd_tail_type_tr", "dbpedia_tail_type_tr",
                "f4_metin", "tur_not", "dogrulama_notu",
            ]
            st.dataframe(
                v[[c for c in cols if c in v.columns]].rename(
                    columns={
                        "task_id": "ID",
                        "head": "Head",
                        "head_type": "KG head type",
                        "wd_head_type_tr": "WD head type",
                        "dbpedia_head_type_tr": "DBP head type",
                        "relation": "Relation",
                        "tail": "Tail",
                        "tail_type": "KG tail type",
                        "wd_tail_type_tr": "WD tail type",
                        "dbpedia_tail_type_tr": "DBP tail type",
                        "f4_metin": "F4 relation",
                        "tur_not": "Type note",
                        "dogrulama_notu": "Verification note",
                    }
                ),
                use_container_width=True,
                hide_index=True,
                height=420,
            )
        elif source_kind == "sheet3":
            fc1, fc2 = st.columns([1.8, 1.2])
            with fc1:
                q_t = st.text_input("Search", placeholder="entity, relation or tail...", label_visibility="collapsed", key="hub_s3_q")
            with fc2:
                src_opts = ["All"] + sorted([x for x in df_active["source"].unique().tolist() if x])
                src_f = st.selectbox("Source section", src_opts, label_visibility="collapsed", key="hub_s3_src")
            v = df_active.copy()
            if src_f != "All":
                v = v[v["source"] == src_f]
            if q_t.strip():
                ql = q_t.strip().lower()
                v = v[v.astype(str).apply(lambda c: c.str.lower().str.contains(ql, regex=False)).any(axis=1)]
            cols = [
                "task_id", "page_title", "head", "head_type", "relation",
                "tail", "tail_type", "tail_kind", "tail_features", "source",
            ]
            st.dataframe(
                v[[c for c in cols if c in v.columns]],
                use_container_width=True,
                hide_index=True,
                height=420,
            )
        else:
            q_t = st.text_input("Search", placeholder="entity, relation or target...", label_visibility="collapsed", key="hub_std_q")
            v = df_active.copy()
            if q_t.strip():
                ql = q_t.strip().lower()
                v = v[v.astype(str).apply(lambda c: c.str.lower().str.contains(ql, regex=False)).any(axis=1)]
            st.dataframe(v.head(500), use_container_width=True, hide_index=True, height=420)

    with t_diff:
        df_diff = build_before_after_diff()
        if not df_diff.empty:
            q = st.text_input("Search", placeholder="entity, relation or note...", label_visibility="collapsed", key="hub_diff_q")
            v = df_diff
            if q.strip():
                ql = q.strip().lower()
                v = v[v.astype(str).apply(lambda c: c.str.lower().str.contains(ql, regex=False)).any(axis=1)]
            st.dataframe(
                v[["page_title", "raw_relation", "new_relation", "raw_tail", "new_tail", "tail_feature", "degisiklik_notu"]].rename(
                    columns={
                        "page_title": "Entity",
                        "raw_relation": "BEFORE · Relation",
                        "new_relation": "AFTER · Relation",
                        "raw_tail": "BEFORE · Tail",
                        "new_tail": "AFTER · Tail",
                        "tail_feature": "tail_feature",
                        "degisiklik_notu": "Note",
                    }
                ),
                use_container_width=True,
                hide_index=True,
                height=380,
            )
