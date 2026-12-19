# -*- coding: utf-8 -*-
"""Interactive Probing Engine: Human Prompt, LLM Advisor, Wikidata Advisor, Ablations, Top-5 & Verification."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from core.evaluation import evaluate_prediction, hedef_varyantlari, normalize_text, temiz
from core.openrouter_client import call_openrouter
from core.templates import (
    SYSTEM_PROMPT,
    TEMPLATES_V1,
    TEMPLATES_V2,
    baglam_ifadesi,
    cevap_turu,
    generate_type_aware_v2,
)

DEMO_EXAMPLES_PATH = Path(__file__).resolve().parent.parent / "data" / "demo_examples.json"

TOP5_SYSTEM_PROMPT = (
    "Sen Türkçe bilgi grafiği tamamlama testinde yarışan uzman bir asistansın. "
    "Sorulan soru için en olası 5 cevabı önem sırasına göre her satıra SADECE bir varlık adı "
    "gelecek şekilde (numarasız, açıklamasız) Türkçe olarak yaz."
)

VERIFY_SYSTEM_PROMPT = (
    "Sen olgusal doğrulama yapan bir asistansın. Verilen ifadenin olgusal olarak doğru olup olmadığını "
    "SADECE 'Evet' veya 'Hayır' yazarak cevapla. Ek açıklama yazma."
)

LLM_ADVISOR_PROMPT_GEN = (
    "Aşağıdaki Türkçe Bilgi Grafiği (KG) sorgusu için bir Büyük Dil Modelinden hedef cevabı en doğru "
    "şekilde alabilecek TEK bir kısa, doğal Türkçe soru yaz. "
    "DİKKAT: Hedef cevabı kesinlikle sorunun içine yazma veya ima etme. Sadece soruyu döndür.\n\n"
    "Özne (Head): {head}\n"
    "Özne Türü: {head_type}\n"
    "İlişki: {relation}\n"
    "{extra_block}"
)

# Fallback Wikidata definitions for common relations when user picks triples from Kesin KG
RELATION_DEFINITIONS: Dict[str, str] = {
    "başkenti olmak": "Bir idari birimin (ülke, eyalet veya il) resmi başkenti olma ilişkisi (P1376).",
    "merkezi olmak": "Bir yerleşimin bir idari birimin yönetim merkezi olması veya onu barındırması (P1376/P36).",
    "idari merkezi olmak": "Bir şehrin ilçe/kontluk düzeyindeki idari birimin yönetim merkezi olması (P1376).",
    "idari merkez olarak barındırmak": "Bir idari birimin yönetim merkezi olan şehir (P36).",
    "bulunmak": "Ögenin coğrafi veya astronomik olarak konumlandığı bölge/takımyıldızı (P131/P59).",
    "takımyıldızında yer almak": "Bir gök cisminin gökyüzünde konumlandığı astronomik takımyıldızı (P59).",
    "idari birimde yer almak": "Ögenin idari olarak bağlı bulunduğu üst coğrafi veya yönetsel birim (P131).",
    "ülkede yer almak": "Coğrafi ögenin bulunduğu egemen devlet veya ülke (P17).",
    "yer almak": "Ögenin kayıtlı olduğu katalog, yapı veya idari birim (P528/P131).",
    "kataloğunda listelenmek": "Bir gök cisminin dahil olduğu astronomi kataloğu (P528).",
    "nüfusu olmak": "Bir yerleşim yerinin belirli bir sayımdaki toplam kişi sayısı (P1082).",
    "keşfedilmek": "Bir gök cismini veya nesneyi ilk kez gözlemleyip keşfeden kişi (P61).",
    "mezun olmak": "Kişinin eğitim gördüğü veya mezun olduğu yükseköğretim kurumu / bölüm (P69).",
    "öğrenim görmek": "Kişinin öğrenim gördüğü okul veya üniversite (P69).",
    "eğitim almak": "Kişinin eğitim aldığı kurum, alan veya öğretmen (P69/P1066).",
    "doktora konusu olmak": "Kişinin doktora tezinde incelediği ana konu veya odak (P921).",
    "görev yapmak": "Kişinin görev yaptığı kurum, meclis veya siyasi parti (P39/P102).",
    "siyasi partiye üye olmak": "Bir siyasetçinin üyesi olduğu siyasi parti (P102).",
    "milletvekilliği yapmak": "Kişinin milletvekili olarak görev yaptığı meclis veya yasama dönemi (P39).",
    "geliştirilmek": "Bir yazılım veya oyunun geliştiricisi ya da çalıştığı platform (P178/P400).",
    "platformunda çalışmak": "Bir yazılım veya video oyununun çalıştığı işletim sistemi / donanım platformu (P400).",
    "yayınlanmak": "Bir eserin yayıncısı veya kişinin yayımladığı eser (P123/P800).",
    "tipi olmak": "Gök cisminin morfolojik sınıfı veya galaksi türü (P223).",
    "yaygın olarak uygulanmak": "Bir bölgede veya ülkede yaygın olan spor/faaliyet dalı (P641).",
}


def load_demo_examples() -> List[Dict[str, Any]]:
    if not DEMO_EXAMPLES_PATH.exists():
        return []
    with open(DEMO_EXAMPLES_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def get_relation_definition(triple: Dict[str, Any]) -> str:
    custom = temiz(triple.get("wikidata_definition", ""))
    if custom:
        return custom
    return RELATION_DEFINITIONS.get(temiz(triple.get("relation", "")), "")


def compose_prompt(
    triple: Dict[str, Any],
    base_style: str = "Direct QA",
    use_wikidata_def: bool = False,
    type_hint_mode: str = "Yok",
    use_context: bool = False,
    remove_relation: bool = False,
    top_k: int = 1,
) -> Dict[str, Any]:
    """Build a dynamic prompt according to all interactive demo toggles."""
    head = temiz(triple.get("head", ""))
    head_type = temiz(triple.get("head_type", ""))
    rel = temiz(triple.get("relation", ""))
    tail = temiz(triple.get("tail", ""))
    tail_label = temiz(triple.get("tail_label", ""))
    tail_type = temiz(triple.get("tail_type", ""))
    tail_features = temiz(triple.get("tail_features", triple.get("tail_feature", "")))

    valid_targets = hedef_varyantlari([tail, tail_label], include_v2_rules=True)
    baglam, baglam_notu = baglam_ifadesi(tail_features, [tail, tail_label], enable_tail_feature=use_context)

    if remove_relation:
        # Ablation: relation stripped out
        base_q = f"'{head}' ile doğrudan ilişkili temel bilgi nedir?"
        if base_style == "Cloze ([MASK])":
            base_q = f"{head} hakkında temel ilişki hedefi [MASK]'dir. [MASK] yerine tek ifade yazınız."
    else:
        tpl = TEMPLATES_V2.get(rel) or TEMPLATES_V1.get(rel)
        if base_style == "Cloze ([MASK])":
            if tpl:
                s = tpl["cloze"].format(baş=head)
            else:
                s = f"{head} ögesinin '{rel}' ilişkisindeki hedef [MASK]'dir."
            base_q = f"{s} Cümledeki [MASK] yerine gelmesi gereken tek ifadeyi yazınız."
        elif base_style == "Type-Aware QA":
            qa = tpl["qa"].format(baş=head) if tpl else f"{head} ögesinin '{rel}' ilişkisindeki hedef nedir?"
            base_q = generate_type_aware_v2(qa, tail_type)
        else:  # Direct QA
            base_q = tpl["qa"].format(baş=head) if tpl else f"{head} ögesinin '{rel}' ilişkisindeki hedef nedir?"

    extras: List[str] = []

    if type_hint_mode == "Parantez İpucu (Özne/Tür)" and (tail_type or head_type):
        parts = []
        if head_type:
            parts.append(f"Özne: {head_type}")
        if tail_type:
            parts.append(f"Beklenen tür: {cevap_turu(tail_type)}")
        extras.append(f"({', '.join(parts)})")
    elif type_hint_mode == "Açık Cevap Türü" and tail_type:
        tur = cevap_turu(tail_type)
        if any(k in tur for k in ("sayı", "nüfus")):
            extras.append("Cevap yalnızca bir sayı olmalıdır.")
        else:
            extras.append(f"Cevap türü: {tur} adı.")

    if use_wikidata_def and not remove_relation:
        wdef = get_relation_definition(triple)
        if wdef:
            extras.append(f"[Wikidata İlişki Tanımı: {wdef}]")

    if baglam:
        extras.append(baglam.strip())

    if top_k > 1:
        extras.append(f"En olası {top_k} adayı satır satır sırala.")

    full_prompt = " ".join([base_q] + extras).strip()
    return {
        "prompt": full_prompt,
        "valid_targets": valid_targets,
        "baglam_notu": baglam_notu,
        "system_prompt": TOP5_SYSTEM_PROMPT if top_k > 1 else SYSTEM_PROMPT,
    }


def generate_llm_advisor_prompt(
    triple: Dict[str, Any],
    api_key: str,
    model_name: str,
    use_wikidata_def: bool = True,
    use_type_hint: bool = True,
    use_context: bool = True,
    disable_thinking: bool = True,
) -> Tuple[str, float]:
    """Ask LLM Advisor to synthesize the best probing question itself."""
    head = temiz(triple.get("head", ""))
    head_type = temiz(triple.get("head_type", "")) or "belirtilmedi"
    rel = temiz(triple.get("relation", ""))
    tail_type = temiz(triple.get("tail_type", ""))
    tail = temiz(triple.get("tail", ""))
    tail_label = temiz(triple.get("tail_label", ""))
    tail_features = temiz(triple.get("tail_features", triple.get("tail_feature", "")))

    extra_lines = []
    if use_type_hint and tail_type:
        extra_lines.append(f"Beklenen Cevap Türü: {tail_type}")
    if use_wikidata_def:
        wdef = get_relation_definition(triple)
        if wdef:
            extra_lines.append(f"Wikidata İlişki Açıklaması: {wdef}")
    if use_context:
        b, _ = baglam_ifadesi(tail_features, [tail, tail_label], enable_tail_feature=True)
        if b:
            extra_lines.append(f"Ek Bağlam: {b.strip()}")

    meta_prompt = LLM_ADVISOR_PROMPT_GEN.format(
        head=head,
        head_type=head_type,
        relation=rel,
        extra_block="\n".join(extra_lines),
    )

    if not api_key.strip():
        # Offline deterministic fallback showing advisor-crafted style
        t_hint = f" ({cevap_turu(tail_type)} adı olarak)" if (use_type_hint and tail_type) else ""
        h_hint = f" ({head_type})" if head_type != "belirtilmedi" else ""
        return f"[LLM Advisor] {head}{h_hint} için '{rel}' ilişkisine karşılık gelen hedef{t_hint} nedir?", 0.0

    ans, _, lat = call_openrouter(
        api_key=api_key,
        model_name=model_name,
        user_prompt=meta_prompt,
        system_prompt="Sen bilgi grafiği sorgulama uzmanı bir prompt mühendisisin. Sadece tek bir net Türkçe soru döndür.",
        max_retries=2,
        disable_thinking=disable_thinking,
    )
    if ans == "ERROR_API_FAILED":
        return f"{head} için '{rel}' ilişkisindeki hedef nedir?", lat
    return ans.strip('"\' '), lat


def parse_top_k_candidates(raw_text: str, k: int = 5) -> List[str]:
    """Parse numbered or newline-separated candidate answers into a clean list."""
    lines = [ln.strip() for ln in str(raw_text or "").splitlines() if ln.strip()]
    if len(lines) == 1 and "," in lines[0]:
        lines = [p.strip() for p in lines[0].split(",") if p.strip()]
    cleaned = []
    for ln in lines:
        ln = re.sub(r"^\s*[\d]+[\.\)\-:]\s*", "", ln)
        ln = re.sub(r"^\s*[-•*]\s*", "", ln).strip()
        if ln:
            cleaned.append(ln)
    return cleaned[:k]


def evaluate_top_k(candidates: List[str], valid_targets: List[str]) -> Tuple[bool, bool, int]:
    """Return (top1_exact, topk_hit, hit_rank_1based_or_0)."""
    if not candidates:
        return False, False, 0
    top1_ex, _ = evaluate_prediction(candidates[0], valid_targets)
    for idx, cand in enumerate(candidates, start=1):
        ex, co = evaluate_prediction(cand, valid_targets)
        if ex or co:
            return top1_ex, True, idx
    return top1_ex, False, 0


def build_reverse_prompt(triple: Dict[str, Any]) -> str:
    """Tail + Relation -> Head reverse probe to check if knowledge exists in reverse direction."""
    tail = temiz(triple.get("tail", ""))
    rel = temiz(triple.get("relation", ""))
    head_type = temiz(triple.get("head_type", "")) or "varlık"
    return f"'{rel}' ilişkisi '{tail}' olan {head_type} hangisidir? Sadece adını yaz."


def build_verify_prompt(triple: Dict[str, Any]) -> str:
    """Yes/No factual verification probe."""
    head = temiz(triple.get("head", ""))
    rel = temiz(triple.get("relation", ""))
    tail = temiz(triple.get("tail", ""))
    return f"Doğru mu? '{head}' için '{rel}' bilgisinin cevabı '{tail}' ifadesidir. Sadece 'Evet' veya 'Hayır' yaz."


def simulate_cached_answer(
    triple: Dict[str, Any],
    use_llm_advisor: bool,
    use_wikidata_def: bool,
    type_hint_mode: str,
    remove_relation: bool,
    top_k: int,
) -> Tuple[str, List[str]]:
    """Return realistic simulated answer from demo_cache (or fallback) when running without API key."""
    cache = triple.get("demo_cache") or {}
    if top_k > 1:
        cands = cache.get("top5") or [triple.get("tail_label") or triple.get("tail", "")]
        return "\n".join(cands[:top_k]), cands[:top_k]
    if remove_relation:
        ans = cache.get("no_relation", "Bilinmiyor")
        return ans, [ans]
    if use_llm_advisor:
        ans = cache.get("llm_advisor", triple.get("tail_label") or triple.get("tail", ""))
        return ans, [ans]
    if use_wikidata_def or type_hint_mode != "Yok":
        ans = cache.get("human_wikidata", triple.get("tail_label") or triple.get("tail", ""))
        return ans, [ans]
    ans = cache.get("human_base", triple.get("tail", ""))
    return ans, [ans]
