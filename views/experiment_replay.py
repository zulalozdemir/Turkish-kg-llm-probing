# -*- coding: utf-8 -*-
"""Replay: deneyde kaydedilmiş GERÇEK model cevaplarını aynı soru için üç koşulda yan yana gösterir.

API anahtarı ve internet gerekmez. Promptlar core/experiment_prompts.py ile üretilir (deneyle birebir aynı),
cevaplar data/replay/replay_results.csv içindeki kayıtlardır.
"""
from __future__ import annotations

import html as _html
from core import matcher_v3 as _m3
import json
from pathlib import Path

import pandas as pd
import streamlit as st

from core.experiment_prompts import (
    STILLER,
    YONTEMLER,
    gorev_listesi,
    head_turu,
    katalog,
    prompt_uret,
    stil_farki_var,
)

REPLAY = Path(__file__).resolve().parent.parent / "data" / "replay"
MODEL_SIRASI = ["DeepSeek V4 Pro", "DeepSeek V4.1 Flash", "Qwen 3.5 27B", "Qwen 3.5 9B", "Gemma 3 27B", "Gemma 3 12B"]
VARSAYILAN_MODELLER = ["DeepSeek V4 Pro", "Qwen 3.5 27B", "Gemma 3 27B"]
KOSUL_SUTUN = [
    ("B0", "yok", "Baseline (no type)"),
    ("T1_wd", "wikidata", "+ Wikidata head type"),
    ("T2_dbp", "dbpedia", "+ DBpedia head type"),
]


@st.cache_data(show_spinner=False)
def _yukle():
    R = pd.read_csv(REPLAY / "replay_results.csv", keep_default_na=False)
    S = pd.read_csv(REPLAY / "style_test_results.csv", keep_default_na=False)
    ornekler = json.load(open(REPLAY / "demo_examples_replay.json", encoding="utf-8"))["ornekler"]
    R = R[R.kosul.isin(["B0", "T1_wd", "T2_dbp"])]
    Ri = {k: v for k, v in R.set_index(["task_id", "yontem", "model", "kosul"]).iterrows()}
    Si = {k: v for k, v in S.set_index(["task_id", "yontem", "model", "stil"]).iterrows()}
    return Ri, Si, sorted(S.model.unique()), ornekler


# Colours match the Results Dashboard charts: baseline grey, Wikidata / answer type navy, DBpedia / parenthesis orange.
_GRI = ("#F1F2F5", "#8A94A6", "#4B5563")
_LACIVERT = ("#E8EEF7", "#123C69", "#123C69")
_TURUNCU = ("#FDF0E1", "#D9822B", "#A85F12")
KAYNAK_RENK = {"yok": _GRI, "wikidata": _LACIVERT, "dbpedia": _TURUNCU}
STIL_RENK = {"f0_yok": _GRI, "f2_parantez": _TURUNCU, "f4_cevap_turu": _LACIVERT}

_CSS = """
<style>
.rl-facts{display:grid;grid-template-columns:2fr 2fr 3fr;gap:18px;background:#FFFFFF;border:1px solid #E5E7EB;
  border-left:6px solid #123C69;border-radius:12px;padding:14px 20px;margin:10px 0 6px 0;box-shadow:0 1px 3px rgba(18,60,105,.08)}
.rl-facts .lbl{font-size:.75rem;letter-spacing:.04em;text-transform:uppercase;color:#6B7280;margin-bottom:2px}
.rl-facts .val{font-size:1.3rem;font-weight:700;color:#123C69}
.rl-facts .ans{color:#D9822B}
.rl-types{font-size:.85rem;color:#4B5563;margin:2px 0 14px 4px}
.rl-card{border-radius:10px;padding:14px 18px;margin-bottom:10px;border-top:5px solid #8A94A6;height:100%}
.rl-card-title{font-weight:700;font-size:1.0rem;margin-bottom:8px}
.rl-prompt{font-size:.95rem;line-height:1.6;color:#1F2937}
.rl-note{font-size:.8rem;color:#6B7280;font-style:italic;margin-bottom:6px}
.rl-badge{display:inline-block;padding:2px 12px;border-radius:999px;font-size:.8rem;font-weight:700;margin-bottom:8px}
.rl-ok{background:#D1FAE5;color:#065F46}.rl-mid{background:#FFEDD5;color:#9A3412}.rl-no{background:#FEE2E2;color:#991B1B}
.rl-list{margin:0;padding-left:1.4rem;line-height:1.75;color:#1F2937}
.rl-yes{color:#047857;font-weight:800;margin-right:6px}.rl-x{color:#B91C1C;font-weight:800;margin-right:6px}
.rl-list li.hit{font-weight:700;background:rgba(16,185,129,.18);border-radius:4px;padding:0 6px;margin-left:-6px}
.rl-model{margin:28px 0 10px 0;padding:9px 16px;background:#123C69;color:#FFFFFF;
  font-weight:700;font-size:1.1rem;border-radius:8px;letter-spacing:.01em}
.rl-section{margin:26px 0 4px 0;padding:10px 16px;background:#F3EBDD;border-radius:8px;color:#5B4220;font-weight:700;font-size:1.1rem}
</style>
"""


def _kart(baslik: str, govde: str, renk) -> str:
    bg, kenar, yazi = renk
    return (f"<div class='rl-card' style='background:{bg};border-top-color:{kenar}'>"
            f"<div class='rl-card-title' style='color:{yazi}'>{_html.escape(baslik)}</div>{govde}</div>")


def _prompt_html(task_id: str, yontem: str, kaynak: str, stil: str = "f4_cevap_turu") -> str:
    """Prompt text (top-5 instruction removed) as HTML; the subject/head is shown in bold."""
    metin = prompt_uret(task_id, yontem, kaynak, stil).split("\n\nEn olası")[0]
    t = katalog()[task_id]
    tur = head_turu(task_id, kaynak)
    ozne = f"{t['subject']} ({tur})" if tur else t["subject"]
    metin = _html.escape(metin).replace(_html.escape(ozne), f"<b>{_html.escape(ozne)}</b>", 1)
    return "<div class='rl-prompt'>" + metin.replace("\n", "<br>") + "</div>"


def _cevap_html(kayit, renk, task_id) -> str:
    """Top-5 list + badge, inside a card tinted with the condition colour."""
    if kayit is None:
        return _kart("", "<div class='rl-note'>DBpedia has no type for this entity.</div>", renk)
    adaylar = [c for c in str(kayit["top5_predictions"]).split(" | ") if c]
    sira = int(kayit["first_correct_rank"])
    if int(kayit["top1_correct"]):
        rozet = "<span class='rl-badge rl-ok'>Correct at Top-1</span>"
    elif int(kayit["top5_correct"]):
        rozet = f"<span class='rl-badge rl-mid'>Correct within Top-5 (rank {sira})</span>"
    else:
        rozet = "<span class='rl-badge rl-no'>Not in Top-5</span>"
    gecerli = set(katalog()[task_id]["valid_targets"])
    for x in list(gecerli):
        if "/" in x:
            gecerli.update(p.strip() for p in x.split("/") if p.strip())
    maddeler = ""
    for i, c in enumerate(adaylar, start=1):
        dogru = _m3.evaluate(c, list(gecerli)) in _m3.CORRECT
        isaret = "<span class='rl-yes'>✓</span>" if dogru else "<span class='rl-x'>✗</span>"
        sinif = " class='hit'" if i == sira else ""
        maddeler += f"<li{sinif}>{isaret} {_html.escape(c)}</li>"
    liste = f"<ol class='rl-list'>{maddeler}</ol>" if maddeler else "<div class='rl-note'>(no answer)</div>"
    bg, kenar, _y = renk
    return f"<div class='rl-card' style='background:{bg};border-top-color:{kenar}'>{rozet}{liste}</div>"


def render_experiment_replay():
    st.title("Replay Lab: Does a type hint help?")
    st.caption(
        "The answers below are real recorded model outputs from the experiment (no API calls are made). "
        "Prompts are generated by exactly the same code used in the experiment."
    )
    Ri, Si, stil_modelleri, ornekler = _yukle()
    kat = katalog()

    # ---- soru seçimi -------------------------------------------------------------
    etiketler = {f"{o['task_id']} · {kat[o['task_id']]['subject']} · {kat[o['task_id']]['iliski']} — {o['rol']}": o for o in ornekler}
    mod = st.radio("Question source", ["Featured examples", "Browse all & Select an Example"], horizontal=True)
    if mod == "Featured examples":
        sec = st.selectbox("Example", list(etiketler))
        task_id, yontem = etiketler[sec]["task_id"], etiketler[sec]["yontem"]
        st.info(etiketler[sec]["not"])
        yontem = st.radio("Method", list(YONTEMLER), index=list(YONTEMLER).index(yontem),
                          format_func=lambda k: YONTEMLER[k], horizontal=True)
    else:
        tum = {f"{t} · {kat[t]['subject']} · {kat[t]['iliski']}": t for t in gorev_listesi()}
        task_id = tum[st.selectbox("Example", list(tum))]
        yontem = st.radio("Method", list(YONTEMLER), format_func=lambda k: YONTEMLER[k], horizontal=True)

    modeller = st.multiselect("Models", MODEL_SIRASI, default=VARSAYILAN_MODELLER)

    t = kat[task_id]
    st.markdown(_CSS, unsafe_allow_html=True)
    st.markdown(
        "<div class='rl-facts'>"
        f"<div><div class='lbl'>Subject (head)</div><div class='val'>{_html.escape(t['subject'])}</div></div>"
        f"<div><div class='lbl'>Relation</div><div class='val'>{_html.escape(t['iliski'])}</div></div>"
        f"<div><div class='lbl'>Expected answer</div><div class='val ans'>{_html.escape(str(t['hedef']))}</div></div>"
        "</div>"
        f"<div class='rl-types'>Wikidata head type: <b>{_html.escape(head_turu(task_id, 'wikidata') or '—')}</b> · "
        f"DBpedia head type: <b>{_html.escape(head_turu(task_id, 'dbpedia') or '—')}</b></div>",
        unsafe_allow_html=True,
    )

    # ---- prompts ---------------------------------------------------------------------
    kolonlar = st.columns(3)
    for col, (_k, kaynak, baslik) in zip(kolonlar, KOSUL_SUTUN):
        with col:
            govde = ""
            if kaynak != "yok" and not head_turu(task_id, kaynak):
                govde += "<div class='rl-note'>No type in this source for this row; the question is identical to the baseline.</div>"
            govde += _prompt_html(task_id, yontem, kaynak)
            st.markdown(_kart(baslik, govde, KAYNAK_RENK[kaynak]), unsafe_allow_html=True)

    # ---- model answers ---------------------------------------------------------------
    for m in modeller:
        st.markdown(f"<div class='rl-model'>{_html.escape(m)}</div>", unsafe_allow_html=True)
        kolonlar = st.columns(3)
        for col, (kosul, kaynak, _b) in zip(kolonlar, KOSUL_SUTUN):
            with col:
                st.markdown(_cevap_html(Ri.get((task_id, yontem, m, kosul)), KAYNAK_RENK[kaynak], task_id), unsafe_allow_html=True)

    # ---- wording-style comparison (34 rows only) -----------------------------------------
    if stil_farki_var(task_id):
        st.markdown("<div class='rl-section'>Baseline / parenthesis / answer type (relation wording style)</div>", unsafe_allow_html=True)
        st.caption("This row is one of the 34 rows whose relation carries extra information; the style test was run only with Gemma 3 27B and DeepSeek V4.1 Flash.")
        kol = st.columns(3)
        for col, stil in zip(kol, STILLER):
            with col:
                st.markdown(_kart(STILLER[stil], _prompt_html(task_id, yontem, "yok", stil), STIL_RENK[stil]), unsafe_allow_html=True)
        for m in stil_modelleri:
            st.markdown(f"<div class='rl-model'>{_html.escape(m)}</div>", unsafe_allow_html=True)
            kol = st.columns(3)
            for col, stil in zip(kol, STILLER):
                with col:
                    st.markdown(_cevap_html(Si.get((task_id, yontem, m, stil)), STIL_RENK[stil], task_id), unsafe_allow_html=True)
