# -*- coding: utf-8 -*-
"""Deneyde kullanılan promptları üretir (data/replay/prompt_catalog.json).

Üç ayrı anahtar:
  * yöntem      : m1 (cloze), m2 (doğrudan soru), m4 (üçlü tamamlama)
  * head türü   : "yok" | "wikidata" | "dbpedia"  -> özne "X (tür)" olarak yazılır (yalnızca HEAD türü;
                  cevap/tail türü eklenmez, çünkü cevabı sızdırır)
  * stil        : "f4_cevap_turu" (varsayılan, deneyin B0'ı) | "f0_yok" (baseline) | "f2_parantez"
                  Stil farkı yalnızca ek bilgisi olan 34 satırda vardır; diğer satırlarda promptlar aynıdır.
Üretilen metinler araştırma hattındaki promptlarla birebir aynıdır (testlerle doğrulandı).
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional

from core.matcher_v3 import SYSTEM_PROMPT_TOPK, TOPK_TALIMAT, cevaplari_ayir, topk_degerlendir  # noqa: F401

CATALOG_PATH = Path(__file__).resolve().parent.parent / "data" / "replay" / "prompt_catalog.json"

YONTEMLER = {"m1": "Method 1: Cloze ([MASK])", "m2": "Method 2: Direct question", "m4": "Method 3: Triple completion"}
HEAD_TUR_KAYNAKLARI = {"yok": "None (baseline)", "wikidata": "Wikidata head type", "dbpedia": "DBpedia head type"}
STILLER = {"f0_yok": "Baseline (no extra)", "f2_parantez": "Parenthesis", "f4_cevap_turu": "Answer type"}


@lru_cache(maxsize=1)
def katalog() -> Dict[str, dict]:
    with open(CATALOG_PATH, encoding="utf-8") as f:
        return json.load(f)["tasks"]


def gorev_listesi() -> List[str]:
    return sorted(katalog())


def tur_adi(x) -> str:
    """Soruya girecek tür metni: parantez içi açıklama atılır ("ilçe (county)" -> "ilçe")."""
    x = re.sub(r"\s*\(.*?\)", "", str(x or "")).strip()
    return "" if x.lower() in ("nan", "none") else x


def head_turu(task_id: str, kaynak: str) -> str:
    t = katalog()[task_id]
    ham = {"wikidata": t["head_tur_wd"], "dbpedia": t["head_tur_dbp"]}.get(kaynak, "")
    return tur_adi(ham)


def stil_farki_var(task_id: str) -> bool:
    """Bu satırda f0/f2/f4 stilleri gerçekten farklı prompt üretir mi (34 satır)?"""
    return "stil" in katalog()[task_id]


def prompt_uret(task_id: str, yontem: str, head_tur_kaynagi: str = "yok", stil: str = "f4_cevap_turu") -> str:
    """Deney promptunu üretir. head_tur_kaynagi='yok' -> B0 (baseline)."""
    t = katalog()[task_id]
    sablonlar = t.get("stil", {}).get(stil) or t["prompts"]
    sablon = sablonlar[yontem]
    ozne = t["subject"]
    tur = head_turu(task_id, head_tur_kaynagi)
    if tur:
        ozne = f"{ozne} ({tur})"
    return sablon.replace("{HEAD}", ozne, 1)


def degerlendir(task_id: str, ham_cevap: str):
    """Ham model çıktısını araştırmadaki gibi değerlendirir.
    Döner: dict(adaylar, top1, top5, sira, etiket)"""
    valid = set(katalog()[task_id]["valid_targets"])
    for x in list(valid):
        if "/" in x:
            valid.update(p.strip() for p in x.split("/") if p.strip())
    adaylar = cevaplari_ayir(ham_cevap)
    t1, t5, sira, et, _ = topk_degerlendir(adaylar, valid)
    return {"adaylar": adaylar, "top1": bool(t1), "top5": bool(t5), "sira": sira, "etiket": et}
