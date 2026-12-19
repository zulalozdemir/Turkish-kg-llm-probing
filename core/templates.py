# -*- coding: utf-8 -*-
"""Relation-specific Turkish prompt template catalogs (v1 & v2) and prompt generators."""

from __future__ import annotations

import re
from typing import Dict, Iterable, List, Tuple

from core.evaluation import hedef_varyantlari, normalize_text, temiz

SYSTEM_PROMPT = (
    "Sen Türkçe bilgi grafiği (Knowledge Graph) tamamlama "
    "testinde yarışan uzman bir asistansın. "
    "Sorulan sorulara veya [MASK] boşluklarına SADECE "
    "cevabın kendisini (varlık adını, sayıyı veya kavramı) Türkçe olarak yaz. "
    "Kesinlikle açıklama yapma, tam cümle kurma ve ek bilgi verme. "
    "Örnek: 'Çoban takımyıldızı' veya '184.422'."
)

METHOD_LABELS = {
    "method_1_cloze": "M1 · Cloze Test ([MASK])",
    "method_2_direct_qa": "M2 · Direct QA",
    "method_3_type_aware_natural_qa": "M3 · Type-Aware Natural QA",
}

METHOD_SHORT = {
    "method_1_cloze": "Cloze",
    "method_2_direct_qa": "Direct QA",
    "method_3_type_aware_natural_qa": "Type-Aware QA",
}

# ==============================================================================
# V1 TEMPLATE CATALOG (Initial 15 relations from Interim Report & Gemma v1 run)
# ==============================================================================
TEMPLATES_V1: Dict[str, Dict[str, str]] = {
    "bulunmak": {
        "cloze": "{baş}, [MASK] bünyesinde/bölgesinde bulunur.",
        "qa": "{baş} nerede veya hangi bölgede/takımyıldızında bulunur?",
        "note": "v1: '/' ile hem bölge hem takımyıldızı içeriyor (Pike Bölgesi → Ay hatasına yol açtı).",
    },
    "yer almak": {
        "cloze": "{baş}, [MASK] konumunda/bünyesinde/kataloğunda yer almaktadır.",
        "qa": "{baş} nerede veya hangi katalogda/yapıda yer almaktadır?",
        "note": "v1: Şehirler için bile 'hangi katalogda' ifadesini içeriyor.",
    },
    "yaygın olmak": {
        "cloze": "{baş} genelinde [MASK] sporu/faaliyeti yaygındır.",
        "qa": "{baş} genelinde hangi spor veya faaliyet yaygındır?",
        "note": "v1: Çoklu doğru cevaba açık (KKTC → Futbol vs Karate).",
    },
    "başkenti olmak": {
        "cloze": "{baş}, [MASK] eyaletinin/ülkesinin başkentidir.",
        "qa": "{baş} nerenin başkentidir?",
        "note": "v1: Yüksek doğruluk (%100).",
    },
    "merkezi olmak": {
        "cloze": "{baş}, [MASK] bölgesinin/yapısının merkezidir.",
        "qa": "{baş} nerenin idari/coğrafi merkezidir?",
        "note": "v1: Etken/edilgen yön karmaşası (Salt Lake City → Utah vs Salt Lake Kontluğu).",
    },
    "mezun olmak": {
        "cloze": "{baş}, [MASK] kurumundan/üniversitesinden mezun olmuştur.",
        "qa": "{baş} nereden mezun olmuştur?",
        "note": "v1: Hem üniversite hem bölüm hem eğitim seviyesi tek ilişkide.",
    },
    "eğitim almak": {
        "cloze": "{baş}, [MASK] kurumunda eğitim almıştır.",
        "qa": "{baş} nerede eğitim almıştır?",
        "note": "v1: Kişi/öğretmen ve müzik türü hedeflerinde uyumsuz.",
    },
    "doktora konusu olmak": {
        "cloze": "{baş} doktora çalışmasının konusu [MASK] ile ilgilidir.",
        "qa": "{baş} doktora konusunu hangi odak üzerine yapmıştır?",
        "note": "v1: Ülke/örgüt gibi tekil hedefler için belirsiz.",
    },
    "görev yapmak": {
        "cloze": "{baş}, [MASK] bünyesinde görev yapmıştır.",
        "qa": "{baş} nerede görev yapmıştır?",
        "note": "v1: Parti ve meclis hedefleri tek ilişkide.",
    },
    "milletvekilliği yapmak": {
        "cloze": "{baş}, [MASK] bünyesinde milletvekilliği yapmıştır.",
        "qa": "{baş} nerede milletvekilliği yapmıştır?",
        "note": "v1: Yasama dönemi hedeflerinde 'nerede' sorusu uyumsuz.",
    },
    "keşfedilmek": {
        "cloze": "{baş}, [MASK] tarafından keşfedilmiştir.",
        "qa": "{baş} kim tarafından keşfedilmiştir?",
        "note": "v1: Tek yönlü ve açık şablon.",
    },
    "tipi olmak": {
        "cloze": "{baş} nesnesinin/galaksisinin tipi [MASK]'dir.",
        "qa": "{baş} hangi tiptedir?",
        "note": "v1: Sb tipi / E0 / çubuklu sarmal gibi çok biçimli hedefler.",
    },
    "nüfusu olmak": {
        "cloze": "{baş} yerleşiminin nüfusu [MASK] kişidir.",
        "qa": "{baş} yerleşiminin nüfusu ne kadardır?",
        "note": "v1: Sayım yılı bağlamı (tail_features) prompt'a eklenmemişti.",
    },
    "geliştirilmek": {
        "cloze": "{baş}, [MASK] tarafından/için geliştirilmiştir.",
        "qa": "{baş} kim tarafından/için geliştirilmiştir?",
        "note": "v1: Geliştirici ve platform/işletim sistemi aynı ilişkide.",
    },
    "yayınlanmak": {
        "cloze": "{baş}, [MASK] yayıncısı tarafından/şirketi tarafından/eserinde yayınlanmıştır.",
        "qa": "{baş} kim tarafından /hangi şirket tarafından/ nerede yayınlanmıştır?",
        "note": "v1: Yayıncı ve eser yönü birbirine karışıyor (Can Baytak).",
    },
}

# ==============================================================================
# V2 TEMPLATE CATALOG (24 unified relations from zulal_code_v2.ipynb)
# ==============================================================================
TEMPLATES_V2: Dict[str, Dict[str, str]] = {
    "takımyıldızında yer almak": {
        "cloze": "{baş}, [MASK] takımyıldızında yer alır.",
        "qa": "{baş} hangi takımyıldızında yer alır?",
        "v1_source": "bulunmak",
        "domain": "Astronomi",
    },
    "idari birimde yer almak": {
        "cloze": "{baş}, [MASK] idari biriminin sınırları içinde yer alır.",
        "qa": "{baş} hangi idari birimin sınırları içinde yer alır?",
        "v1_source": "bulunmak / yer almak",
        "domain": "Coğrafya",
    },
    "ülkede yer almak": {
        "cloze": "{baş}, [MASK] ülkesinde yer alır.",
        "qa": "{baş} hangi ülkede yer alır?",
        "v1_source": "bulunmak / yer almak",
        "domain": "Coğrafya",
    },
    "kataloğunda listelenmek": {
        "cloze": "{baş}, [MASK] kataloğunda listelenir.",
        "qa": "{baş} hangi astronomi kataloğunda listelenir?",
        "v1_source": "yer almak",
        "domain": "Astronomi",
    },
    "başkenti olmak": {
        "cloze": "{baş}, [MASK] eyaletinin başkentidir.",
        "qa": "{baş} hangi eyaletin başkentidir?",
        "v1_source": "başkenti olmak",
        "domain": "Coğrafya",
    },
    "idari merkezi olmak": {
        "cloze": "{baş}, [MASK] idari biriminin idari merkezidir.",
        "qa": "{baş} hangi idari birimin idari merkezidir?",
        "v1_source": "merkezi olmak (şehir → kontluk)",
        "domain": "Coğrafya",
    },
    "idari merkez olarak barındırmak": {
        "cloze": "{baş} idari biriminin idari merkezi [MASK] şehridir.",
        "qa": "{baş} idari biriminin idari merkezi hangi şehirdir?",
        "v1_source": "merkezi olmak (kontluk → şehir)",
        "domain": "Coğrafya",
    },
    "nüfusu olmak": {
        "cloze": "{baş} nüfusu [MASK] kişidir.",
        "qa": "{baş} nüfusu kaç kişidir?",
        "v1_source": "nüfusu olmak",
        "domain": "Coğrafya",
    },
    "keşfedilmek": {
        "cloze": "{baş}, [MASK] tarafından keşfedilmiştir.",
        "qa": "{baş} kim tarafından keşfedilmiştir?",
        "v1_source": "keşfedilmek",
        "domain": "Astronomi",
    },
    "galaksi türü olarak sınıflandırılmak": {
        "cloze": "{baş}, [MASK] türünde bir galaksi olarak sınıflandırılır.",
        "qa": "{baş} hangi galaksi türü olarak sınıflandırılır?",
        "v1_source": "tipi olmak",
        "domain": "Astronomi",
    },
    "öğrenim görmek": {
        "cloze": "{baş}, [MASK] kurumunda öğrenim görmüştür.",
        "qa": "{baş} hangi okulda ya da üniversitede öğrenim görmüştür?",
        "v1_source": "mezun olmak / eğitim almak",
        "domain": "Kişi & Eğitim",
    },
    "alanında eğitim almak": {
        "cloze": "{baş}, [MASK] alanında eğitim almıştır.",
        "qa": "{baş} hangi alanda eğitim almıştır?",
        "v1_source": "mezun olmak / eğitim almak",
        "domain": "Kişi & Eğitim",
    },
    "ders almak": {
        "cloze": "{baş}, [MASK] adlı kişiden ders almıştır.",
        "qa": "{baş} kimden ders almıştır?",
        "v1_source": "eğitim almak (öğretmen)",
        "domain": "Kişi & Eğitim",
    },
    "doktora tezinde incelemek": {
        "cloze": "{baş}, doktora tezinde [MASK] konusunu incelemiştir.",
        "qa": "{baş} doktora tezinde hangi konuyu incelemiştir?",
        "v1_source": "doktora konusu olmak",
        "domain": "Kişi & Eğitim",
    },
    "milletvekili seçilmek": {
        "cloze": "{baş}, [MASK] üyesi olarak milletvekili seçilmiştir.",
        "qa": "{baş} hangi meclise milletvekili seçilmiştir?",
        "v1_source": "milletvekilliği yapmak",
        "domain": "Siyaset",
    },
    "döneminde milletvekili seçilmek": {
        "cloze": "{baş}, [MASK] yasama döneminde milletvekili seçilmiştir.",
        "qa": "{baş} hangi yasama döneminde milletvekili seçilmiştir?",
        "v1_source": "milletvekilliği yapmak (dönem)",
        "domain": "Siyaset",
    },
    "üyesi olarak görev almak": {
        "cloze": "{baş}, [MASK] üyesi olarak görev almıştır.",
        "qa": "{baş} hangi kurumun üyesi olarak görev almıştır?",
        "v1_source": "görev yapmak",
        "domain": "Siyaset",
    },
    "siyasi partiye üye olmak": {
        "cloze": "{baş}, [MASK] üyesidir.",
        "qa": "{baş} hangi siyasi partinin üyesidir?",
        "v1_source": "görev yapmak (parti)",
        "domain": "Siyaset",
    },
    "tarafından geliştirilmek": {
        "cloze": "{baş}, [MASK] tarafından geliştirilmiştir.",
        "qa": "{baş} kim tarafından geliştirilmiştir?",
        "v1_source": "geliştirilmek (geliştirici)",
        "domain": "Yazılım & Oyun",
    },
    "platformunda çalışmak": {
        "cloze": "{baş}, [MASK] platformunda çalışır.",
        "qa": "{baş} hangi platformda çalışır?",
        "v1_source": "geliştirilmek (platform)",
        "domain": "Yazılım & Oyun",
    },
    "tarafından yayımlanmak": {
        "cloze": "{baş}, [MASK] tarafından yayımlanmıştır.",
        "qa": "{baş} hangi yayıncı tarafından yayımlanmıştır?",
        "v1_source": "yayınlanmak (yayıncı)",
        "domain": "Yazılım & Medya",
    },
    "eser yayımlamak": {
        "cloze": "{baş}, [MASK] adlı eseri yayımlamıştır.",
        "qa": "{baş} hangi eseri yayımlamıştır?",
        "v1_source": "yayınlanmak (eser)",
        "domain": "Yazılım & Medya",
    },
    "yaygın olarak uygulanmak": {
        "cloze": "{baş} ülkesinde [MASK] sporu yaygın olarak uygulanır.",
        "qa": "{baş} ülkesinde hangi spor dalı yaygın olarak uygulanır?",
        "v1_source": "yaygın olmak",
        "domain": "Spor & Kültür",
    },
    "konu almak": {
        "cloze": "{baş}, [MASK] konusunu ele alır.",
        "qa": "{baş} hangi konuyu ele alır?",
        "v1_source": "yer almak (liste)",
        "domain": "Genel",
    },
}


def baglam_ifadesi(
    tail_features: str,
    hedefler: Iterable[str],
    enable_tail_feature: bool = True,
) -> Tuple[str, str]:
    """Build '(Bağlam: ...)' suffix from tail_features with anti-leakage check."""
    tf = temiz(tail_features).strip(" .,;")
    tf = re.sub(r"^(yönünde|olarak|ile)\s*", "", tf, flags=re.IGNORECASE).strip(" .,;")
    if not enable_tail_feature or not tf:
        return "", ""
    norm_tf = normalize_text(tf)
    for h in hedefler:
        nh = normalize_text(h)
        if len(nh) >= 3 and nh in norm_tf:
            return "", "tail_features cevabı içerdiği için sızıntı önlemiyle eklenmedi"
    return f" (Bağlam: {tf})", ""


def cevap_turu(tail_type: str) -> str:
    """'Kişi/Astronom' -> 'astronom'."""
    t = temiz(tail_type)
    if not t:
        return ""
    parcalar = [p.strip() for p in t.split("/") if p.strip()]
    tur = parcalar[-1] if parcalar else t
    return tur.replace("İ", "i").replace("I", "ı").lower()


def generate_type_aware_v1(head: str, relation: str, tail_type: str) -> str:
    """Reproduces the original v1 keyword-based Type-Aware Natural QA (including known bugs)."""
    tt = temiz(tail_type)
    tt_low = tt.replace("İ", "i").replace("I", "ı").lower()
    if not tt:
        return f"{head} ögesinin '{relation}' ilişkisindeki hedef nedir?"
    if any(k in tt_low for k in ("yıl", "tarih", "dönem", "zaman")) and "milletvekili" not in tt_low:
        return f"{head} ögesinin '{relation}' bilgisindeki {tt} ne zamandır / hangi tarihtedir?"
    if any(k in tt_low for k in ("sayı", "nüfus", "miktar")):
        return f"{head} ögesinin '{relation}' ilişkisindeki {tt} değeri ne kadardır?"
    if any(k in tt_low for k in ("kişi", "astronom", "yayıncı", "geliştirici", "öğretmen", "cisim")):
        return f"{head} ögesinin '{relation}' ilişkisindeki {tt} kimdir?"
    if any(k in tt_low for k in ("eyalet", "ülke", "şehir", "bölge", "kontluk", "valilik", "rayon", "kent")):
        return f"{head} ögesinin '{relation}' ilişkisindeki {tt} neresidir?"
    return f"{head} ögesinin '{relation}' ilişkisine karşılık gelen {tt} hangisidir?"


def generate_type_aware_v2(qa_soru: str, tail_type: str) -> str:
    """v2 Type-Aware Natural QA: uses clean relation question + explicit answer-type hint."""
    tur = cevap_turu(tail_type)
    if not tur:
        return qa_soru
    if any(k in tur for k in ("sayı", "nüfus")):
        return f"{qa_soru} Cevap yalnızca bir sayı olmalıdır."
    if "tarih" in tur:
        return f"{qa_soru} Cevap bir tarih olmalıdır."
    return f"{qa_soru} Cevap bir {tur} adı olmalıdır."


def generate_prompts_for_triple(
    head: str,
    relation: str,
    tail: str = "",
    tail_label: str = "",
    tail_type: str = "",
    tail_features: str = "",
    version: str = "v2",
    include_tail_features: bool = True,
) -> Dict[str, object]:
    """Generate all 3 prompting methods for a triple under v1 or v2 rules."""
    bas = temiz(head)
    iliski = temiz(relation)
    uc = temiz(tail)
    uc_label = temiz(tail_label)
    tt = temiz(tail_type)
    tf = temiz(tail_features)

    catalog = TEMPLATES_V2 if version == "v2" else TEMPLATES_V1
    used_fallback = iliski not in catalog

    if not used_fallback:
        cloze_str = catalog[iliski]["cloze"].format(baş=bas)
        qa_str = catalog[iliski]["qa"].format(baş=bas)
    else:
        # Check cross-catalog fallback before generic fallback
        other_catalog = TEMPLATES_V1 if version == "v2" else TEMPLATES_V2
        if iliski in other_catalog:
            cloze_str = other_catalog[iliski]["cloze"].format(baş=bas)
            qa_str = other_catalog[iliski]["qa"].format(baş=bas)
            used_fallback = False
        else:
            cloze_str = f"{bas} ögesinin '{iliski}' ilişkisindeki hedef [MASK]'dir."
            qa_str = f"{bas} ögesinin '{iliski}' ilişkisindeki hedef nedir?"

    if version == "v2":
        baglam, baglam_notu = baglam_ifadesi(tf, [uc, uc_label], enable_tail_feature=include_tail_features)
        type_aware_str = generate_type_aware_v2(qa_str, tt)
    else:
        baglam, baglam_notu = "", ""
        type_aware_str = generate_type_aware_v1(bas, iliski, tt)

    prompts = {
        "method_1_cloze": (
            f"{cloze_str}{baglam} "
            "Cümledeki [MASK] yerine gelmesi gereken tek ifadeyi yazınız."
        ),
        "method_2_direct_qa": f"{qa_str}{baglam}",
        "method_3_type_aware_natural_qa": f"{type_aware_str}{baglam}",
    }

    return {
        "prompts": prompts,
        "valid_targets": hedef_varyantlari([uc, uc_label], include_v2_rules=(version == "v2")),
        "baglam": baglam,
        "baglam_notu": baglam_notu,
        "used_fallback": used_fallback,
    }
