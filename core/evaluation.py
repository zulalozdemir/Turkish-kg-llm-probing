# -*- coding: utf-8 -*-
"""Turkish-aware normalization, target variant generation, and probing evaluation.

Directly adapted from zulal_code_v2.ipynb so live runs and offline re-evaluations
match the research pipeline identically.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Callable, Iterable, List, Optional, Tuple

import pandas as pd

TR_KATLA = str.maketrans("çğıöşüâîû", "cgiosuaiu")

GENEL_KELIMELER = [
    "takımyıldızı",
    "takımyıldız",
    "eyaleti",
    "şehri",
    "kenti",
    "bölgesi",
    "ilçesi",
    "ili",
    "kontluğu",
    "valiliği",
    "rayonu",
    "ülkesi",
    "tipi",
    "kişi",
]

KISALTMALAR = {
    "abd": "amerika birleşik devletleri",
    "tbmm": "türkiye büyük millet meclisi",
    "ab": "avrupa birliği",
    "chp": "cumhuriyet halk partisi",
    "kktc": "kuzey kıbrıs türk cumhuriyeti",
    "ngc": "yeni genel katalog",
}


def temiz(deger) -> str:
    """Convert NaN, 'yok', 'nil', 'unlinked', etc. into empty string."""
    if deger is None or (isinstance(deger, float) and pd.isna(deger)):
        return ""
    s = str(deger).strip()
    return "" if s.lower() in ("nan", "yok", "nil", "unlinked", "none", "-", "–") else s


def normalize_text(text: Optional[str]) -> str:
    """Turkish-aware lowercase, strip possessive apostrophe suffixes and punctuation."""
    if text is None:
        return ""
    text = unicodedata.normalize("NFC", str(text))
    text = text.replace("İ", "i").replace("I", "ı").lower()
    text = text.replace("i̇", "i")
    text = re.sub(r"[’`´]", "'", text)
    text = re.sub(r"'\w+", "", text)
    text = re.sub(r'["\'.,;:!?()\[\]{}*_]', " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def katla(text: Optional[str]) -> str:
    """Fold Turkish diacritics to ASCII equivalents (kılıçbalığı -> kilicbaligi)."""
    return normalize_text(text).translate(TR_KATLA)


def sadece_rakam(text: Optional[str]) -> str:
    """Extract digits when text is primarily numeric (e.g., population counts)."""
    s = str(text or "")
    if re.search(r"[a-zçğıöşü]{3,}", s.lower().replace("kişi", "")):
        return ""
    return re.sub(r"\D", "", s)


def hedef_varyantlari(hedefler: Iterable[Optional[str]], include_v2_rules: bool = True) -> List[str]:
    """Generate valid target variants (split '/', abbreviations, generic word stripping)."""
    out = set()
    for h in hedefler:
        h_clean = temiz(h)
        if not h_clean:
            continue
        parts = [h_clean] + [p.strip() for p in h_clean.split("/") if p.strip()]
        for parca in parts:
            out.add(parca)
            if not include_v2_rules:
                continue
            n = normalize_text(parca)
            for kisa, uzun in KISALTMALAR.items():
                if n == uzun:
                    out.add(kisa)
                elif n == kisa:
                    out.add(uzun)
            for k in GENEL_KELIMELER:
                if n.endswith(" " + k):
                    kisa = n[: -len(k) - 1].strip()
                    if len(kisa) >= 3:
                        out.add(kisa)
    return sorted(out)


def evaluate_prediction(
    prediction: str,
    valid_targets: Iterable[str],
    use_ascii_folding: bool = True,
    use_number_match: bool = True,
) -> Tuple[bool, bool]:
    """Return (exact_match, contains_match) comparing prediction against valid_targets."""
    norm_pred = normalize_text(prediction)
    if not norm_pred or norm_pred == "error api failed" or prediction == "ERROR_API_FAILED":
        return False, False

    pred_rakam = sadece_rakam(prediction) if use_number_match else ""
    exact = False
    contains = False

    for target in valid_targets:
        norm_target = normalize_text(target)
        if not norm_target:
            continue

        if use_number_match:
            hedef_rakam = sadece_rakam(target)
            if hedef_rakam and len(hedef_rakam) >= 2 and pred_rakam:
                if pred_rakam == hedef_rakam:
                    return True, True
                continue

        pairs = [(norm_pred, norm_target)]
        if use_ascii_folding:
            pairs.append((katla(prediction), katla(target)))

        for p, t in pairs:
            if p == t:
                return True, True
            if len(p) >= 3 and len(t) >= 3 and (t in p or p in t):
                contains = True

    return exact, contains


def evaluate_with_translation(
    prediction: str,
    valid_targets: Iterable[str],
    translate_fn: Optional[Callable[[str], str]] = None,
    use_translation: bool = False,
) -> Tuple[bool, bool, str, str]:
    """Evaluate directly first, then optionally translate prediction to Turkish and re-check."""
    exact, contains = evaluate_prediction(prediction, valid_targets)
    if exact or not use_translation or translate_fn is None or prediction == "ERROR_API_FAILED":
        return exact, contains, "", ("orijinal" if (exact or contains) else "")

    ceviri = translate_fn(prediction)
    if normalize_text(ceviri) == normalize_text(prediction):
        return exact, contains, ceviri, ("orijinal" if contains else "")

    t_exact, t_contains = evaluate_prediction(ceviri, valid_targets)
    if t_exact:
        return True, True, ceviri, "çeviri"
    if contains:
        return False, True, ceviri, "orijinal"
    if t_contains:
        return False, True, ceviri, "çeviri"
    return False, False, ceviri, ""
