# -*- coding: utf-8 -*-
"""Deney Sonuçları: (1) baseline / parantez / cevap türü, (2) head türü eklemenin etkisi (altı model)."""
from __future__ import annotations

import html as _h
import json
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from core.data_loader import (
    DATA_DIR,
    load_entity_types_kg,
    load_main_kg_sheet3,
    load_wd_dbp_relations_kg,
    parse_error_analysis_file,
)
from core.evaluation import temiz

REPLAY = Path(__file__).resolve().parent.parent / "data" / "replay"
NAVY, ORANGE, GRAY, LIGHT = "#123C69", "#D9822B", "#8A94A6", "#C9CED6"
STIL_AD = {"f0_yok": "Baseline", "f2_parantez": "Parenthesis", "f4_cevap_turu": "Answer type"}
STIL_RENK = [GRAY, ORANGE, NAVY]
MODEL_SIRASI = ["DeepSeek V4 Pro", "DeepSeek V4.1 Flash", "Qwen 3.5 27B", "Qwen 3.5 9B", "Gemma 3 27B", "Gemma 3 12B"]
KOSUL_AD = {"T1_wd": "Wikidata head type", "T2_dbp": "DBpedia head type", "B2": "Noise (same question again)"}


_CSS = """
<style>
.rs-hero{background:linear-gradient(135deg,#123C69 0%,#1E5A96 100%);color:#fff;border-radius:14px;padding:18px 24px;margin:4px 0 18px 0}
.rs-hero b{color:#FFD9A8}
.rs-hero .t{font-size:1.05rem;line-height:1.55}
.rs-tiles{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin:0 0 22px 0}
.rs-tile{border-radius:12px;padding:14px 18px;border-top:5px solid #8A94A6;background:#F1F2F5}
.rs-tile.wd{background:#E8EEF7;border-top-color:#123C69}
.rs-tile.db{background:#FDF0E1;border-top-color:#D9822B}
.rs-tile h4{margin:0 0 6px 0;font-size:.95rem;color:#374151}
.rs-tile.wd h4{color:#123C69}.rs-tile.db h4{color:#A85F12}
.rs-tile .big{font-size:1.5rem;font-weight:800;color:#1F2937;line-height:1.3}
.rs-tile .sm{font-size:.82rem;color:#4B5563}
.rs-tile .ok{color:#047857;font-weight:700}.rs-tile .no{color:#6B7280;font-weight:700}
.rs-band{margin:30px 0 12px 0;padding:11px 18px;border-radius:10px;font-weight:700;font-size:1.25rem}
.rs-band small{font-weight:500;font-size:.85rem;opacity:.85;margin-left:10px}
.rs-b1{background:#F3EBDD;color:#5B4220;border-left:8px solid #D9822B}
.rs-b2{background:#123C69;color:#fff;border-left:8px solid #D9822B}
.rs-b3{background:#E8EEF7;color:#123C69;border-left:8px solid #123C69}
.rs-note{background:#FFFFFF;border:1px solid #E5E7EB;border-left:5px solid #8A94A6;border-radius:8px;padding:10px 16px;
  font-size:.9rem;color:#4B5563;line-height:1.55;margin:6px 0 4px 0}

.st-key-rs_c1,.st-key-rs_c2,.st-key-rs_c3{background:#FFFFFF;border:1px solid #D9D4C7;border-radius:14px;padding:14px 18px}
.rs-b4{background:#EFEAF8;color:#4C1D95;border-left:8px solid #6D28D9}
.rs-note{box-shadow:0 1px 3px rgba(18,60,105,.06)}

.rs-tbl-wrap{overflow-x:auto;border-radius:12px;border:1px solid #D9D4C7;margin:4px 0 10px 0}
table.rs-tbl{border-collapse:collapse;width:100%;font-size:.92rem;color:#1F2937;background:#FFFFFF}
table.rs-tbl th{background:#123C69;color:#fff;font-weight:600;text-align:left;padding:10px 12px;white-space:nowrap}
table.rs-tbl th.grp{background:#1E5A96;text-align:center;border-left:2px solid #F7F5F0}
table.rs-tbl td{padding:8px 12px;border-top:1px solid #ECE8DE;white-space:nowrap}
table.rs-tbl td.num{text-align:right;font-variant-numeric:tabular-nums}
table.rs-tbl tr:nth-child(even) td{background:#FAF8F3}
table.rs-tbl tr.sig td{background:#E3F4EA}
table.rs-tbl tr.mrow td{background:#E8EEF7;color:#123C69;font-weight:700;border-top:2px solid #123C69}
.rs-chip{display:inline-block;padding:2px 10px;border-radius:999px;font-size:.82rem;font-weight:600}
.chip-wd{background:#DCE6F4;color:#123C69}.chip-db{background:#FBE3C6;color:#A85F12}.chip-no{background:#E5E7EB;color:#4B5563}
.chip-pe{background:#D6EEF2;color:#0E6577}.chip-np{background:#EDE4F5;color:#5B3A87}
.rs-pos{color:#047857;font-weight:700}.rs-neg{color:#B91C1C;font-weight:700}.rs-zero{color:#6B7280;font-weight:600}
.rs-p{display:inline-block;padding:1px 9px;border-radius:6px;font-weight:700;font-size:.85rem}
.rs-p.s{background:#BFE8CF;color:#065F46}.rs-p.n{background:#F1F2F5;color:#4B5563}
</style>
"""


def _band(sinif: str, metin: str, alt: str = "") -> None:
    ek = f"<small>{alt}</small>" if alt else ""
    st.markdown(f"<div class='rs-band {sinif}'>{metin}{ek}</div>", unsafe_allow_html=True)


def _not(metin_html: str) -> None:
    st.markdown(f"<div class='rs-note'>{metin_html}</div>", unsafe_allow_html=True)


def _p(x: float) -> str:
    return "p<0.001" if x < 0.001 else f"p={x:.3f}"


def _tiles(ozet) -> str:
    """Headline cards: pooled difference from the baseline (6 models, entity level), read from the summary file."""
    h = {(r["koşul"], r["metrik"]): r for r in ozet["havuz"] if r["ref"] == "B0"}
    def kutu(sinif, baslik, k, n_etiket):
        a, b = h[(k, "top1")], h[(k, "top5")]
        def satir(ad, r):
            sig = r["p"] < 0.05
            cls = "ok" if sig else "no"
            return f"<div class='big'>{r['fark']:+.1f} pp <span class='sm'>{ad}</span></div><div class='sm'><span class='{cls}'>{_p(r['p'])}</span></div>"
        return (f"<div class='rs-tile {sinif}'><h4>{baslik}</h4>{satir('Top-1', a)}{satir('Top-5', b)}"
                f"<div class='sm'>{a['n_entity']} entities · {n_etiket}</div></div>")
    return ("<div class='rs-tiles'>"
            + kutu("wd", "+ Wikidata head type", "T1_wd", "6 models pooled")
            + kutu("db", "+ DBpedia head type", "T2_dbp", "6 models pooled")
            + kutu("", "Noise (same question again)", "B2", "6 models pooled")
            + "</div>")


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


_CHIP = {"T1_wd": ("chip-wd", "Wikidata head type"), "T2_dbp": ("chip-db", "DBpedia head type"), "B2": ("chip-no", "Noise (same question again)")}


def _chip(kosul: str) -> str:
    c, t = _CHIP[kosul]
    return f"<span class='rs-chip {c}'>{t}</span>"


def _delta(x: float, nd: int = 2) -> str:
    cls = "rs-pos" if x > 0.0049 else ("rs-neg" if x < -0.0049 else "rs-zero")
    return f"<span class='{cls}'>{x:+.{nd}f}</span>"


def _pbadge(x: float) -> str:
    txt = "&lt;0.001" if x < 0.001 else f"{x:.3f}"
    return f"<span class='rs-p {'s' if x < 0.05 else 'n'}'>{txt}</span>"


def _html_tablo(basliklar, satirlar, sig_satir=None) -> str:
    th = "".join(basliklar)
    govde = ""
    for i, (sinif, hucreler) in enumerate(satirlar):
        govde += f"<tr class='{sinif}'>" + "".join(hucreler) + "</tr>"
    return f"<div class='rs-tbl-wrap'><table class='rs-tbl'><thead><tr>{th}</tr></thead><tbody>{govde}</tbody></table></div>"


def _havuz_tablosu(ozet) -> str:
    sira = {"T1_wd": 0, "T2_dbp": 1, "B2": 2}
    rows = sorted([r for r in ozet["havuz"] if r["ref"] == "B0"], key=lambda r: (sira[r["koşul"]], r["metrik"]))
    satir = []
    for r in rows:
        sinif = "sig" if r["p"] < 0.05 and r["koşul"] != "B2" else ""
        satir.append((sinif, [
            f"<td>{_chip(r['koşul'])}</td>", f"<td>{'Top-1' if r['metrik'] == 'top1' else 'Top-5'}</td>",
            f"<td class='num'>{r['n_entity']}</td>", f"<td class='num'>{_delta(r['fark'])} pp</td>", f"<td>{_pbadge(r['p'])}</td>"]))
    return _html_tablo(["<th>Condition</th>", "<th>Metric</th>", "<th>Number of entities</th>", "<th>Difference</th>", "<th>p</th>"], satir)


def _model_tablosu(ozet) -> str:
    t = pd.DataFrame(ozet["fark_B0"])
    t = t[t["koşul"].isin(["T1_wd", "T2_dbp", "B2"])].copy()
    t["_m"] = t["model"].map({m: i for i, m in enumerate(MODEL_SIRASI)})
    t["_k"] = t["koşul"].map({"T1_wd": 0, "T2_dbp": 1, "B2": 2})
    t = t.sort_values(["_m", "_k"])
    bas = ["<th>Condition</th>", "<th>Questions</th>",
           "<th class='grp'>Top-1 baseline</th>", "<th>Top-1 with condition</th>", "<th>Δ Top-1 (pp)</th>", "<th>p</th>",
           "<th class='grp'>Top-5 baseline</th>", "<th>Top-5 with condition</th>", "<th>Δ Top-5 (pp)</th>", "<th>p</th>"]
    satir = []
    for m, g in t.groupby("model", sort=False):
        satir.append(("mrow", [f"<td colspan='{len(bas)}'>{_h.escape(m)}</td>"]))
        for _, r in g.iterrows():
            sinif = "sig" if (r["top1_entp"] < 0.05 or r["top5_entp"] < 0.05) and r["koşul"] != "B2" else ""
            satir.append((sinif, [
                f"<td>{_chip(r['koşul'])}</td>", f"<td class='num'>{int(r['soru'])}</td>",
                f"<td class='num'>{r['top1_b0']:.1f}</td>", f"<td class='num'>{r['top1_k']:.1f}</td>",
                f"<td class='num'>{_delta(r['top1_fark'], 1)}</td>", f"<td>{_pbadge(r['top1_entp'])}</td>",
                f"<td class='num'>{r['top5_b0']:.1f}</td>", f"<td class='num'>{r['top5_k']:.1f}</td>",
                f"<td class='num'>{_delta(r['top5_fark'], 1)}</td>", f"<td>{_pbadge(r['top5_entp'])}</td>"]))
    return _html_tablo(bas, satir)


def _kisi_tablosu() -> str:
    d = _kisi_ayrimi()
    rk = {"Wikidata head type": "T1_wd", "DBpedia head type": "T2_dbp"}
    satir = []
    for _, r in d.iterrows():
        kisi = r["Question group"].startswith("Person")
        grup = f"<span class='rs-chip {'chip-pe' if kisi else 'chip-np'}'>{_h.escape(r['Question group'])}</span>"
        satir.append(("", [f"<td>{_chip(rk[r['Condition']])}</td>", f"<td>{grup}</td>", f"<td class='num'>{int(r['Questions (6 models)'])}</td>",
                           f"<td class='num'>{_delta(r['Δ Top-1 (pp)'], 1)}</td>", f"<td class='num'>{_delta(r['Δ Top-5 (pp)'], 1)}</td>"]))
    return _html_tablo(["<th>Condition</th>", "<th>Question group</th>", "<th>Questions (6 models)</th>", "<th>Δ Top-1 (pp)</th>", "<th>Δ Top-5 (pp)</th>"], satir)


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
        color=alt.Color("Method:N", sort=sira, scale=alt.Scale(domain=sira, range=STIL_RENK), legend=alt.Legend(title=None, orient="top", labelLimit=320)),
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
        color=alt.Color("Condition:N", sort=sira, scale=alt.Scale(domain=sira, range=[renk[k] for k in kosullar]), legend=alt.Legend(title=None, orient="top", labelLimit=320)),
        tooltip=["Model", "Condition", "Difference (pp)", "p (entity level)", "Significant (p<0.05)"],
    )
    sifir = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color="#3b3b3b").encode(y="y:Q")
    yildiz = alt.Chart(df[df["Significant (p<0.05)"] == "yes"]).mark_text(text="*", fontSize=22, fontWeight="bold", color="#1F2937", dy=4, baseline="bottom").encode(
        x=alt.X("Model:N", sort=MODEL_SIRASI),
        xOffset=alt.XOffset("Condition:N", sort=sira),
        y="Difference (pp):Q",
    )
    return (ch + yildiz + sifir).properties(height=330)


# ---- Table colouring (Project Excel tables): colour by column role -------------------------------
_TINT = {
    "subject": ("#E6EEF7", "#123C69", "600"),   # head / subject columns: light blue
    "relation": ("#FCEBD7", "#8A4A12", "500"),  # relation columns: light amber
    "answer": ("#E3F1E9", "#1F5C3F", "600"),    # tail / answer columns: light green
    "meta": ("#EFE8DA", "#3B3526", "600"),      # model / condition / method: sand
    "type": ("#EEE8F6", "#4A3A78", "500"),      # entity-type columns: light lavender
}


def _kolon_rolu(ad: str):
    a = str(ad).lower()
    if a.endswith("_correct") or a in ("correct", "is_correct"):
        return "correct"
    if a in ("model", "kosul", "yontem", "task_id", "condition", "method"):
        return "meta"
    if a.startswith("head_tur") or "type" in a or a.endswith("_tur"):
        return "type"
    if a.startswith("head") or a in ("subject", "page_title", "entity", "head_label"):
        return "subject"
    if "relation" in a or "iliski" in a or a.startswith(("wd_", "dbp_", "dbpedia")):
        return "relation"
    if a.startswith("tail") or a in ("hedef", "answer", "gold") or "prediction" in a or a.startswith("top5"):
        return "answer"
    return None


def _renklendir(df: pd.DataFrame):
    """Return a pandas Styler with column-role colours; falls back to the plain frame on any problem."""
    try:
        def _kolon_css(col: pd.Series):
            rol = _kolon_rolu(col.name)
            if rol == "correct":
                return [
                    "background-color:#CFE8D8;color:#1F5C3F;font-weight:700;text-align:center" if str(v) in ("1", "1.0", "True")
                    else "background-color:#F6D9D3;color:#9B2C1D;text-align:center" if str(v) in ("0", "0.0", "False")
                    else ""
                    for v in col
                ]
            if rol in _TINT:
                bg, fg, w = _TINT[rol]
                return [f"background-color:{bg};color:{fg};font-weight:{w}"] * len(col)
            return [""] * len(col)

        return df.style.apply(_kolon_css, axis=0)
    except Exception:
        return df



def _excel_tables_section():
    """Project Excel tables & experiment data viewer (shown at the top of the dashboard)."""
    _band("rs-b4", "1) Project Excel Tables & Experiment Data", "inspect, filter & preview new spreadsheets")
    with st.container(key="rs_c3"):
        xl_choice = st.segmented_control(
            "Spreadsheet",
            [
                "Main KG Table",
                "WD & DBpedia Relations",
                "Entity Types (WD/DBP)",
                "Model Outputs (6 models)",
                "Error Analysis (.xlsx)",
                "Upload Excel / CSV",
            ],
            default="Main KG Table",
            key="rs_xl_pick",
        ) or "Main KG Table"

        df_xl = pd.DataFrame()
        dl_name = "dashboard_table.csv"

        if xl_choice == "Main KG Table":
            df_xl = load_main_kg_sheet3()
            dl_name = "main_kg.csv"
        elif xl_choice == "WD & DBpedia Relations":
            df_xl = load_wd_dbp_relations_kg()
            dl_name = "kg_wd_dbp_relations.csv"
        elif xl_choice == "Entity Types (WD/DBP)":
            df_xl = load_entity_types_kg()
            dl_name = "kg_entity_types.csv"
        elif xl_choice == "Model Outputs (6 models)":
            rep_path = REPLAY / "replay_results.csv"
            if rep_path.exists():
                df_raw_rep = pd.read_csv(rep_path, keep_default_na=False)
                fc1, fc2, fc3 = st.columns(3)
                m_opts = ["All"] + sorted(df_raw_rep["model"].unique().tolist())
                c_opts = ["All"] + sorted(df_raw_rep["kosul"].unique().tolist())
                y_opts = ["All"] + sorted(df_raw_rep["yontem"].unique().tolist())
                m_f = fc1.selectbox("Model", m_opts, key="rs_rep_m")
                c_f = fc2.selectbox("Condition", c_opts, key="rs_rep_c")
                y_f = fc3.selectbox("Method", y_opts, key="rs_rep_y")
                df_xl = df_raw_rep
                if m_f != "All":
                    df_xl = df_xl[df_xl["model"] == m_f]
                if c_f != "All":
                    df_xl = df_xl[df_xl["kosul"] == c_f]
                if y_f != "All":
                    df_xl = df_xl[df_xl["yontem"] == y_f]
                dl_name = "experiment_outputs.csv"
        elif xl_choice == "Error Analysis (.xlsx)":
            err_path = DATA_DIR / "results" / "gemma_3_27b_it_error_analysis.xlsx"
            if err_path.exists():
                df_xl, _g, _v = parse_error_analysis_file(err_path)
                dl_name = "error_analysis.csv"
        else:
            up_xl = st.file_uploader("Upload an Excel (.xlsx) or CSV file", type=["xlsx", "csv"], key="rs_up_xl")
            if up_xl is not None:
                if up_xl.name.lower().endswith(".csv"):
                    df_xl = pd.read_csv(up_xl)
                else:
                    xl_f = pd.ExcelFile(up_xl)
                    sh_pick = st.selectbox("Sheet", xl_f.sheet_names, key="rs_up_sh")
                    df_xl = pd.read_excel(xl_f, sheet_name=sh_pick)
                for col in df_xl.columns:
                    df_xl[col] = df_xl[col].apply(temiz)
                dl_name = f"{Path(up_xl.name).stem}.csv"

        if not df_xl.empty:
            s_col, d_col = st.columns([3.0, 1.0])
            with s_col:
                q_xl = st.text_input(
                    "Search table",
                    placeholder="filter by entity, relation, PID, type or answer...",
                    label_visibility="collapsed",
                    key="rs_xl_q",
                )
            v_xl = df_xl
            if q_xl.strip():
                ql = q_xl.strip().lower()
                v_xl = v_xl[v_xl.astype(str).apply(lambda c: c.str.lower().str.contains(ql, regex=False)).any(axis=1)]

            # Quick stats bar
            stat_cols = st.columns(4)
            stat_cols[0].metric("Rows shown", f"{len(v_xl):,}")
            stat_cols[1].metric("Columns", f"{len(v_xl.columns)}")
            if "relation" in v_xl.columns:
                stat_cols[2].metric("Unique relations", f"{v_xl['relation'].replace('', pd.NA).dropna().nunique():,}")
            elif "model" in v_xl.columns:
                stat_cols[2].metric("Models", f"{v_xl['model'].nunique()}")
            else:
                stat_cols[2].metric("Non-empty cells", f"{int((v_xl.astype(str) != '').sum().sum()):,}")
            if "head" in v_xl.columns:
                stat_cols[3].metric("Unique subjects", f"{v_xl['head'].replace('', pd.NA).dropna().nunique():,}")
            elif "task_id" in v_xl.columns:
                stat_cols[3].metric("Unique tasks", f"{v_xl['task_id'].nunique():,}")
            else:
                stat_cols[3].metric("Total rows", f"{len(df_xl):,}")

            with d_col:
                st.download_button(
                    "Download CSV",
                    v_xl.to_csv(index=False).encode("utf-8-sig"),
                    file_name=dl_name,
                    mime="text/csv",
                    use_container_width=True,
                )

            st.dataframe(_renklendir(v_xl.head(1000)), use_container_width=True, hide_index=True, height=380)
            if len(v_xl) > 1000:
                st.caption(f"Showing first 1,000 of {len(v_xl):,} rows. Use search or Download CSV for the full table.")
        elif xl_choice == "Upload Excel / CSV":
            st.caption("Upload any `.xlsx` or `.csv` file above to inspect its summary metrics and table inside the dashboard.")


def render_experiment_results():
    ozet = _ozet()
    st.markdown(_CSS, unsafe_allow_html=True)
    st.title("Results Dashboard")
    _excel_tables_section()
    st.markdown(
        "<div class='rs-hero'><div class='t'><b>Question:</b> does adding the type of the subject entity to the question help a model recall the answer? "
        "Below: the headline result (differences from the baseline, all six models pooled), then the details.</div></div>",
        unsafe_allow_html=True,
    )
    st.markdown(_tiles(ozet), unsafe_allow_html=True)

    # ---------------- 1. üç yöntem ----------------
    _band("rs-b1", "2) Baseline, parenthesis and answer type", "34 rows · 2 models")
    with st.container(key="rs_c1"):
        metrik = st.radio("Metric", ["top1", "top5"], format_func=lambda m: "Top-1" if m == "top1" else "Top-5", horizontal=True, key="m_stil")
        st.altair_chart(_stil_grafigi(ozet, metrik), use_container_width=True)
    _not(
        "On the <b>34 rows (102 questions)</b> whose relation name carries extra information (inverse direction, year, country, etc.), with two models. "
        "Error bars are row-level bootstrap 95% confidence intervals; the sample is small, so the intervals are wide and "
        "differences between the methods are not settled by this data. Baseline is the lowest in both models."
    )

    # ---------------- 2. head türü ----------------
    _band("rs-b2", "3) Adding the head (subject) type to the question", "6 models · full benchmark")
    with st.container(key="rs_c2"):
        c1, c2 = st.columns([1, 2])
        metrik2 = c1.radio("Metric", ["top1", "top5"], format_func=lambda m: "Top-1" if m == "top1" else "Top-5", horizontal=True, key="m_tur")
        gurultu = c2.checkbox("Also show the noise condition (same question asked a second time)", value=True)
        kosullar = ["T1_wd", "T2_dbp"] + (["B2"] if gurultu else [])
        st.altair_chart(_etki_grafigi(ozet, metrik2, kosullar), use_container_width=True)
    _not(
        "Each bar is the percentage-point difference from the baseline on the same questions. A <b>*</b> above a bar means entity-level p&lt;0.05. "
        "Noise bars show the random difference obtained by asking the same question again; the type effect should be above that."
    )

    _band("rs-b3", "All six models pooled")
    st.markdown(_havuz_tablosu(ozet), unsafe_allow_html=True)
    _not("The unit is the subject (entity); sign-flip permutation test with 40,000 permutations. The Bonferroni threshold (4 comparisons) is 0.0125: only the Wikidata type passes it. The pooled analysis was added post hoc.")

    with st.expander("Per-model detail table"):
        st.markdown(_model_tablosu(ozet), unsafe_allow_html=True)
        st.caption("Green rows: entity-level p<0.05 in Top-1 or Top-5. Values are accuracy in %; Δ is the difference in percentage points.")

    with st.expander("Person questions vs. others (post hoc, exploratory split)"):
        st.markdown(_kisi_tablosu(), unsafe_allow_html=True)
        st.caption(
            "For questions whose head type is 'insan' (human), adding the type has almost no effect; for the other questions it is clear. "
            "This split was made after the experiment was designed and is confounded with relation type (person questions ask different relations); "
            "read it as an interesting pattern, not a firm result."
        )
