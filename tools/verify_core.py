# -*- coding: utf-8 -*-
"""Demo çekirdeğinin araştırma hattıyla aynı sonucu verdiğini kanıtlar.

Çalıştırma (repo kökünden):  python tools/verify_core.py
 1) Her kayıtlı sonucun promptu, prompt_uret() çıktısıyla birebir aynı mı?
 2) Her kayıtlı cevap listesi matcher v3 ile yeniden değerlendirilince Top-1 / Top-5 / sıra aynı mı?
Beklenen çıktı: iki satırda da "uyuşmayan 0".
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core.experiment_prompts import katalog, prompt_uret  # noqa: E402
from core.matcher_v3 import topk_degerlendir  # noqa: E402

R = pd.read_csv(ROOT / "data/replay/replay_results.csv", keep_default_na=False)
S = pd.read_csv(ROOT / "data/replay/style_test_results.csv", keep_default_na=False)
kmap = {"B0": "yok", "B2": "yok", "T1_wd": "wikidata", "T2_dbp": "dbpedia"}

bad_p = sum(prompt_uret(r.task_id, r.yontem, kmap[r.kosul]) != r.prompt_text for r in R.itertuples())
bad_p += sum(prompt_uret(r.task_id, r.yontem, "yok", r.stil) != r.prompt_text for r in S.itertuples())
print(f"Prompt kontrolü: {len(R) + len(S)} kayıt, uyuşmayan {bad_p}")

cat = katalog()
bad_e = 0
for df in (R, S):
    for r in df.itertuples():
        valid = set(cat[r.task_id]["valid_targets"])
        for x in list(valid):
            if "/" in x:
                valid.update(p.strip() for p in x.split("/") if p.strip())
        cand = [c for c in str(r.top5_predictions).split(" | ") if c]
        t1, t5, sira, _, _ = topk_degerlendir(cand, valid)
        if (t1, t5, sira) != (int(r.top1_correct), int(r.top5_correct), int(r.first_correct_rank)):
            bad_e += 1
print(f"Değerlendirme kontrolü: {len(R) + len(S)} kayıt, uyuşmayan {bad_e}")
sys.exit(1 if (bad_p or bad_e) else 0)
