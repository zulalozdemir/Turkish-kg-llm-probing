# -*- coding: utf-8 -*-
"""Replay: deneyde kaydedilmiş GERÇEK model cevaplarını aynı soru için üç koşulda yan yana gösterir.

API anahtarı ve internet gerekmez. Promptlar core/experiment_prompts.py ile üretilir (deneyle birebir aynı),
cevaplar data/replay/replay_results.csv içindeki kayıtlardır.
"""
from __future__ import annotations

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
    ("B0", "yok", "Baseline (tür yok)"),
    ("T1_wd", "wikidata", "+ Wikidata head türü"),
    ("T2_dbp", "dbpedia", "+ DBpedia head türü"),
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


def _prompt_goster(task_id: str, yontem: str, kaynak: str, stil: str = "f4_cevap_turu"):
    """Promptu (top-5 talimatı hariç) sarılan bir alıntı olarak yazar; özne/head kalın gösterilir."""
    metin = prompt_uret(task_id, yontem, kaynak, stil).split("\n\nEn olası")[0]
    t = katalog()[task_id]
    tur = head_turu(task_id, kaynak)
    ozne = f"{t['subject']} ({tur})" if tur else t["subject"]
    metin = metin.replace(ozne, f"**{ozne}**", 1)
    st.markdown("\n".join("> " + satir for satir in metin.split("\n")))


def _cevap_blogu(kayit, bekle: str):
    """Top-5 listesi + rozet."""
    if kayit is None:
        st.caption("Bu koşul için kayıt yok.")
        return
    adaylar = [c for c in str(kayit["top5_predictions"]).split(" | ") if c]
    sira = int(kayit["first_correct_rank"])
    if int(kayit["top1_correct"]):
        st.markdown(":green[**Top-1 doğru**]")
    elif int(kayit["top5_correct"]):
        st.markdown(f":orange[**Top-5 içinde doğru (sıra {sira})**]")
    else:
        st.markdown(":red[**Top-5 içinde yok**]")
    satirlar = []
    for i, c in enumerate(adaylar, start=1):
        isaret = " ✅" if i == sira else ""
        satirlar.append(f"{i}. {c}{isaret}")
    st.markdown("\n".join(satirlar) if satirlar else "_(cevap yok)_")


def render_experiment_replay():
    st.title("Replay: Tür İpucu Etkisi")
    st.caption(
        "Aşağıdaki cevaplar deneyde modellerden alınmış gerçek kayıtlardır (API çağrısı yapılmaz). "
        "Promptlar deneydekiyle birebir aynı koddan üretilir."
    )
    Ri, Si, stil_modelleri, ornekler = _yukle()
    kat = katalog()

    # ---- soru seçimi -------------------------------------------------------------
    etiketler = {f"{o['task_id']} · {kat[o['task_id']]['subject']} · {kat[o['task_id']]['iliski']} — {o['rol']}": o for o in ornekler}
    mod = st.radio("Soru seçimi", ["Hazır örnek", "Tüm 222 satırdan seç"], horizontal=True)
    if mod == "Hazır örnek":
        sec = st.selectbox("Örnek", list(etiketler))
        task_id, yontem = etiketler[sec]["task_id"], etiketler[sec]["yontem"]
        st.info(etiketler[sec]["not"])
        yontem = st.radio("Yöntem", list(YONTEMLER), index=list(YONTEMLER).index(yontem),
                          format_func=lambda k: YONTEMLER[k], horizontal=True)
    else:
        tum = {f"{t} · {kat[t]['subject']} · {kat[t]['iliski']}": t for t in gorev_listesi()}
        task_id = tum[st.selectbox("Satır", list(tum))]
        yontem = st.radio("Yöntem", list(YONTEMLER), format_func=lambda k: YONTEMLER[k], horizontal=True)

    modeller = st.multiselect("Modeller", MODEL_SIRASI, default=VARSAYILAN_MODELLER)

    t = kat[task_id]
    c1, c2, c3 = st.columns([2, 2, 3])
    c1.markdown(f"<div style='font-size:0.75rem;color:#6b7280'>Özne (head)</div><div style='font-size:1.25rem;font-weight:600;color:#123C69'>{t['subject']}</div>", unsafe_allow_html=True)
    c2.markdown(f"<div style='font-size:0.75rem;color:#6b7280'>İlişki</div><div style='font-size:1.25rem;font-weight:600;color:#123C69'>{t['iliski']}</div>", unsafe_allow_html=True)
    c3.markdown(f"<div style='font-size:0.75rem;color:#6b7280'>Beklenen cevap</div><div style='font-size:1.25rem;font-weight:600;color:#D9822B'>{t['hedef']}</div>", unsafe_allow_html=True)
    st.caption(
        f"Wikidata head türü: **{head_turu(task_id, 'wikidata') or '—'}** · "
        f"DBpedia head türü: **{head_turu(task_id, 'dbpedia') or '—'}**"
    )

    # ---- promptlar -----------------------------------------------------------------
    kolonlar = st.columns(3)
    for col, (_k, kaynak, baslik) in zip(kolonlar, KOSUL_SUTUN):
        with col:
            st.markdown(f"##### {baslik}")
            if kaynak != "yok" and not head_turu(task_id, kaynak):
                st.caption("Bu satır için bu kaynakta tür yok; soru baseline ile aynı.")
            _prompt_goster(task_id, yontem, kaynak)

    # ---- model cevapları ------------------------------------------------------------
    for m in modeller:
        st.markdown(f"#### {m}")
        kolonlar = st.columns(3)
        for col, (kosul, _kaynak, _b) in zip(kolonlar, KOSUL_SUTUN):
            with col:
                _cevap_blogu(Ri.get((task_id, yontem, m, kosul)), t["hedef"])

    # ---- stil karşılaştırması (yalnızca 34 satır) --------------------------------------
    if stil_farki_var(task_id):
        st.markdown("---")
        st.markdown("### Baseline / parantez / cevap türü (ilişki yazım stili)")
        st.caption("Bu satır ek bilgisi taşıyan 34 satırdan biri; stil testi yalnızca Gemma 3 27B ve DeepSeek V4.1 Flash ile yapıldı.")
        kol = st.columns(3)
        for col, stil in zip(kol, STILLER):
            with col:
                st.markdown(f"##### {STILLER[stil]}")
                _prompt_goster(task_id, yontem, "yok", stil)
        for m in stil_modelleri:
            st.markdown(f"#### {m}")
            kol = st.columns(3)
            for col, stil in zip(kol, STILLER):
                with col:
                    _cevap_blogu(Si.get((task_id, yontem, m, stil)), t["hedef"])
