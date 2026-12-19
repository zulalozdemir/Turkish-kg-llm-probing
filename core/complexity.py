# -*- coding: utf-8 -*-
"""Triple zorluk (Low / Medium / High) sınıflandırması.

Seviyeler ilişki türüne göre belirlenir; rapordaki ilişki bazlı doğruluk
ortalamaları (Type-Aware QA) ve sorunun doğası (konum mu, kişiye/esere bağlı mı)
dikkate alınmıştır. Haritayı değiştirmek için sadece RELATION_COMPLEXITY'yi düzenleyin.
"""

from __future__ import annotations

import pandas as pd

from core.evaluation import temiz

COMPLEXITY_LEVELS = ["Low", "Medium", "High"]

RELATION_COMPLEXITY = {
    # LOW — tek adımlı, genelde konum / idari yapı bilgisi (rapor: %50-100)
    "başkenti olmak": "Low",
    "merkezi olmak": "Low",
    "bulunmak": "Low",
    "yer almak": "Low",
    # MEDIUM — sayı, kurum, dönem gibi biçim / granülerlik hatasına açık ilişkiler
    "nüfusu olmak": "Medium",
    "görev yapmak": "Medium",
    "doktora konusu olmak": "Medium",
    "milletvekilliği yapmak": "Medium",
    "geliştirilmek": "Medium",
    # HIGH — kişiye / esere / keşfe bağlı uzun-kuyruk bilgi (rapor: %0-15)
    "mezun olmak": "High",
    "eğitim almak": "High",
    "keşfedilmek": "High",
    "yayınlanmak": "High",
    "tipi olmak": "High",
    "yaygın olmak": "High",
}

# Low ilişkilerde bu tür hedefler (ör. takımyıldızı) daha zordur -> Medium'a yükselt.
_LOW_BUMP_HINTS = ("takımyıldız", "katalog")


def get_complexity(relation: str, tail_type: str = "") -> str:
    rel = temiz(relation).lower()
    level = RELATION_COMPLEXITY.get(rel, "Medium")
    if level == "Low" and any(h in temiz(tail_type).lower() for h in _LOW_BUMP_HINTS):
        return "Medium"
    return level


def add_complexity(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of df with a 'complexity' column (needs 'relation', optional 'tail_type')."""
    out = df.copy()
    if out.empty or "relation" not in out.columns:
        out["complexity"] = []
        return out
    tt = out["tail_type"] if "tail_type" in out.columns else [""] * len(out)
    out["complexity"] = [get_complexity(r, t) for r, t in zip(out["relation"], tt)]
    return out
