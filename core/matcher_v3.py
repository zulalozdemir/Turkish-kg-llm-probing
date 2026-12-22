# -*- coding: utf-8 -*-
"""Alias-aware matcher v3 + top-5 cevap ayrıştırma.

Araştırma hattındaki (entity_tur_f4_birlesik.ipynb, Hücre 2) kodun AYNEN taşınmış halidir.
Demoda canlı çalıştırma ve kayıtlı (replay) sonuçlar bu modülle değerlendirilir; böylece
rapordaki Top-1 / Top-5 / MRR ile demodaki sayılar birebir tutar.
Değişiklik yapmayın: araştırma kodu değişirse buraya yeniden taşıyın.
"""
import re
import unicodedata

TOP_K = 5

GENERIC = ["takımyıldızı","takımyıldız","takim yildizi","eyaleti","eyalet","şehri","şehir","kenti","kent","bölgesi","ilçesi",
           "ilçe","ili","il","kontluğu","kontluk","valiliği","rayonu","ülkesi","county","parish","district","governorate",
           "tipi","tip","bölümü","bölüm","galaksisi","galaksidir","galaksi","kişi","state","ödülleri","ödülü","ödül","üniversitesi sahipleri listesi"]
# equivalence classes: every phrase in a class is mapped to the first (canonical) one.
# Written from the tails/labels of the merged KG (Sheet3) + the wrong answers seen in earlier runs.
ALIASES = [
 # --- US states / places
 ["teksas","texas"],["kaliforniya","california"],["florida"],["michigan"],["louisiana"],
 # --- countries / regions
 ["abd","amerika birleşik devletleri","united states","united states of america","usa","us","birleşik devletler","amerika"],
 ["ispanya","spain","kuzeybatı ispanya","kuzeybati ispanya"],["rusya","russia","rusya federasyonu"],
 ["türkiye","turkey","türkiye cumhuriyeti","turkiye"],["ukrayna","ukraine"],["avustralya","australia"],
 ["çin","çin halk cumhuriyeti","china","chinese"],["güney afrika","south africa"],["güney amerika","south america"],
 ["yeni zelanda","new zealand"],["büyük britanya","büyük britanya adası","great britain","britain","birleşik krallık","united kingdom","uk"],
 ["azerbaycan","azerbaycan cumhuriyeti","azerbaijan"],["fransa","france"],
 ["sscb","sovyetler birliği","sovyet sosyalist cumhuriyetler birliği","ussr","soviet union","sovyet birliği"],
 ["osmanlı imparatorluğu","osmanlı","osmanlı devleti","ottoman empire"],
 ["avrupa birliği","ab","european union","eu"],
 ["moskova","moscow"],["kiev","kyiv","kyev"],
 # --- administrative seats
 ["doğu baton rouge","east baton rouge","east baton rouge parish","doğu baton rouge kontluğu","east baton rouge bölgesi","doğu baton rouge bölgesi"],
 ["salt lake","salt lake county","salt lake kontluğu","salt lake bölgesi"],
 ["eriha","jericho","eriha valiliği","jericho governorate","eriha ili"],
 ["füzuli rayonu","fuzuli district","füzuli ilçesi","füzuli bölgesi"],
 ["berrien","berrien county","berrien bölgesi","berrien ilçesi"],["kenosha","kenosha county","kenosha bölgesi"],
 ["pocahontas","pocahontas county","pocahontas bölgesi"],
 # --- constellations (Turkish / Latin / English)
 ["bootes","boötes","çoban","bootes takımyıldızı","herdsman","çoban takımyıldızı"],
 ["reticulum","ağcık","retikulum","retikül","ağcık takımyıldızı"],
 ["eridanus","irmak","eridan","nehir","ırmak"],
 ["draco","ejderha","dragon","ejderha takımyıldızı"],["ursa major","büyük ayı","great bear"],["cetus","balina","whale"],
 ["dorado","doruk","kılıçbalığı","kilicbaligi","altınbalık","altın balık","swordfish"],
 ["crux","güneyhaçı","güney haçı","güney haç","southern cross","haç"],
 ["pegasus","kanatlıat","kanatlı at","kanatli at"],
 # --- catalogs / galaxy types.  NOTE: Sb (unbarred spiral) and SB (barred) are DIFFERENT classes.
 ["ngc","yeni genel katalog","new general catalogue","new general catalog","yeni genel kataloğu","ngc kataloğu",
  "bulutsular ve yıldız kümelerinin yeni genel kataloğu","yeni genel katalog ngc"],
 ["çubuklu sarmal","barlı spiral","barlı sarmal","barred spiral","çubuklu spiral","sba","sbb","sbc","çubuklu sarmal galaksidir"],
 ["sb","sb tipi","sb galaksi"],
 ["e0","e0 tipi"],
 ["s0","merceksi","lentiküler","lenticular","merceksi galaksi","lentiküler galaksi","s0 tipi"],
 # --- people (short forms)
 ["lewis a swift","lewis swift","lewis a. swift","l swift"],["john herschel","sir john herschel"],
 ["francis leavenworth","francis p leavenworth","francis preserved leavenworth"],
 ["wilhelm tempel","ernst wilhelm leberecht tempel","ernst tempel"],
 # --- software / platforms / protocols
 ["macos","mac","os x","mac os x","mac os","macintosh","apple macos"],["windows","microsoft windows","win"],["linux","gnu/linux","gnu linux"],
 ["xbox one","xbox1","xbox 1"],["xbox 360","xbox360"],
 ["oxeye game studio","oxeye","oxeye studios","oxeye game studios"],["mojang","mojang studios","mojang ab"],
 ["apple","apple inc","apple computer","apple inc."],["gnu tasarısı","gnu projesi","gnu project"],
 ["ftp","file transfer protocol","dosya aktarım protokolü","dosya aktarım iletişim kuralı"],
 ["sftp","ssh file transfer protocol","ssh dosya aktarım protokolü"],["ftps","ftp over ssl","ftp ssl"],
 # --- institutions / politics
 ["türkiye büyük millet meclisi","tbmm","türk büyük millet meclisi","büyük millet meclisi"],
 ["cumhuriyet halk partisi","chp"],["saadet partisi","sp","saadet"],
 ["kaliforniya eyalet senatosu","california state senate","kaliforniya senatosu","kaliforniya eyaleti senatosu"],
 ["kurucu meclis","tbmm 1961 kurucu meclisi","1961 kurucu meclisi","1961 kurucu meclis"],
 ["ssc b bilimler akademisi","sscb bilimler akademisi","sovyet bilimler akademisi","ussr academy of sciences","sovyetler birliği bilimler akademisi"],
 ["ermenistan silahlı kuvvetleri","ermeni silahlı kuvvetleri","armenian armed forces","ermenistan ordusu"],
 # --- education
 ["mimar sinan güzel sanatlar üniversitesi","mimar sinan üniversitesi","msgsü","msgs ü","mimar sinan gsü"],
 ["harvard medical school","harvard tıp fakültesi","harvard tıp okulu","harvard tıp"],
 ["paris konservatuvarı","conservatoire de paris","paris konservatuarı","paris conservatoire","paris ulusal konservatuvarı"],
 ["berklee müzik okulu","berklee college of music","berklee","berklee müzik koleji"],
 ["dallas teksas üniversitesi","dallas texas üniversitesi","university of texas at dallas","teksas üniversitesi dallas","dallas teksas","ut dallas","dallas texas"],
 ["istanbul üniversitesi hukuk fakültesi","istanbul hukuk fakültesi","i̇stanbul üniversitesi hukuk fakültesi"],
 ["hukuk","hukuk bölümü","hukuk fakültesi"],["darülfünun tıp fakültesi","darülfünun tıp","istanbul darülfünun tıp fakültesi"],
 # --- awards / works / misc
 ["emmy","emmy ödülü","emmy ödülleri","emmy awards","primetime emmy","primetime emmy ödülü","primetime emmy ödülleri"],
 ["altın küre","altın küre ödülü","altın küre ödülleri","golden globe","golden globe ödülü","golden globe awards"],
 ["nobel fizyoloji ve tıp ödülü","nobel fizyoloji veya tıp ödülü","nobel tıp ödülü","nobel fizyoloji ödülü","nobel prize in physiology or medicine","nobel fizyoloji veya tıp ödülü sahipleri listesi"],
 ["daredevil","marvels daredevil","marvel's daredevil"],["spider man","spiderman","örümcek adam"],
 ["lilies of the field","tarla zambakları"],["the walt disney company","walt disney company","walt disney","disney"],
 ["anavatan çağırıyor heykeli","anavatan çağırıyor","the motherland calls","motherland calls"],
 ["sovyet savaş anıtı","sovyet askeri anıtı","treptow anıtı"],
 ["tekvando","taekwondo","tekwondo","tae kwon do"],["kuraş","kurash","kurash güreşi"],["futbol","football","soccer"],
 ["e-karikatür","e-karikatürleri","e karikatür","e karikatürleri"],["klasik müzik","classical music"],
 ["i̇stanbul devlet senfoni orkestrası","istanbul devlet senfoni orkestrası","istanbul state symphony orchestra"],
 ["varanda","varanda şehri"],
]
ROMAN = {"i":1,"v":5,"x":10,"l":50,"c":100}
_TR = str.maketrans("çğıöşüâîû","cgiosuaiu")
MONTHS = {"ocak":1,"şubat":2,"subat":2,"mart":3,"nisan":4,"mayıs":5,"mayis":5,"haziran":6,"temmuz":7,"ağustos":8,"agustos":8,
          "eylül":9,"eylul":9,"ekim":10,"kasım":11,"kasim":11,"aralık":12,"aralik":12,
          "january":1,"february":2,"march":3,"april":4,"may":5,"june":6,"july":7,"august":8,"september":9,"october":10,
          "november":11,"december":12,"jan":1,"feb":2,"mar":3,"apr":4,"jun":6,"jul":7,"aug":8,"sep":9,"sept":9,"oct":10,"nov":11,"dec":12}
_MON = "|".join(sorted(MONTHS, key=len, reverse=True))

def tr_lower(s):
    s = unicodedata.normalize("NFC", str(s or ""))
    return s.replace("İ","i").replace("I","ı").lower().replace("i̇","i")

def norm(s):
    s = tr_lower(s)
    s = re.sub(r"[’`´]", "'", s)
    s = re.sub(r"'\w+", "", s)                       # Utah'ta -> utah
    s = re.sub(r"[\"'.,;:!?()\[\]{}*_/\\-]", " ", s)
    return re.sub(r"\s+", " ", s).strip()

def fold(s): return norm(s).translate(_TR)

_alias_map = {}
for cls in ALIASES:
    canon_ = fold(cls[0])
    for a in cls: _alias_map[fold(a)] = canon_
_generic = sorted({fold(g) for g in GENERIC}, key=len, reverse=True)

def roman_to_int(t):
    t=t.lower()
    if not t or any(c not in ROMAN for c in t): return None
    tot=0
    for a,b in zip(t,t[1:]+" "):
        v=ROMAN[a]; tot += -v if b in ROMAN and ROMAN[b]>v else v
    return tot

def canon(s):
    f = fold(s)
    toks = [str(roman_to_int(t)) if (roman_to_int(t) and len(t)<=5 and t not in("i","v","x","l","c")) else t for t in f.split()]
    f = " ".join(toks)
    if f in _alias_map: return _alias_map[f]
    for g in _generic:
        if f.endswith(" "+g) and len(f)-len(g)-1>=3: f = f[:-len(g)-1].strip()
    return _alias_map.get(f, f)

# ---------------- dates: '7 Şubat 1971' == 'February 7, 1971' == '07.02.1971' == '1971-02-07'
def parse_date(s):
    """returns (year, month, day) with None for missing parts, or None if no date found."""
    t = tr_lower(s)
    m = re.search(r"(\d{1,2})\s*(?:\.|/|-)\s*(\d{1,2})\s*(?:\.|/|-)\s*(\d{4})", t)
    if m: return (int(m.group(3)), int(m.group(2)), int(m.group(1)))
    m = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", t)
    if m: return (int(m.group(1)), int(m.group(2)), int(m.group(3)))
    m = re.search(r"(\d{1,2})(?:st|nd|rd|th)?\s+(" + _MON + r")\b\.?,?\s+(\d{4})", t)
    if m: return (int(m.group(3)), MONTHS[m.group(2)], int(m.group(1)))
    m = re.search(r"\b(" + _MON + r")\b\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})", t)
    if m: return (int(m.group(3)), MONTHS[m.group(1)], int(m.group(2)))
    m = re.search(r"\b(" + _MON + r")\b\.?,?\s+(\d{4})", t)
    if m: return (int(m.group(2)), MONTHS[m.group(1)], None)
    return None

def num_tokens(s):
    out=[]
    for m in re.findall(r"\d[\d.,\s]*\d|\d", str(s or "")):
        out.append(re.sub(r"\D","",m))
    return out

def is_number_target(t):
    t=str(t or "").strip()
    return bool(re.fullmatch(r"[\d.,\s]+(kişi|km|kilometre|metre|m)?\.?", tr_lower(t)))

def parse_weight(s):
    """'10.7 gram' / '10,7 g' -> 10.7 (grams) or None."""
    m = re.fullmatch(r"\s*(\d+(?:[.,]\d+)?)\s*(gram|gr|g)\.?\s*", tr_lower(s))
    return float(m.group(1).replace(",", ".")) if m else None

def find_weight(s):
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(gram|gr|g)\b", tr_lower(s))
    return float(m.group(1).replace(",", ".")) if m else None

def segments(pred):
    parts = re.split(r"[,;\n]| ve | and | veya |\(|\)", str(pred))
    return [p.strip() for p in parts if p.strip()]

def whole_word_contains(a, b):
    ta, tb = a.split(), b.split()
    if not ta or not tb or len(ta) > len(tb): return False
    return any(tb[i:i+len(ta)] == ta for i in range(len(tb)-len(ta)+1))

def evaluate(pred, valid_targets, alt_targets=()):
    if pred is None or str(pred).strip()=="" or pred=="ERROR_API_FAILED": return "none"
    vt=[t for t in valid_targets if t]; at=[t for t in alt_targets if t]
    p_norm=norm(pred); p_can=canon(pred)
    # ---- weights
    pw = find_weight(pred)
    for t in vt:
        tw = parse_weight(t)
        if tw is not None and pw is not None and abs(pw - tw) < 1e-9: return "number_exact"
    # ---- dates
    pd_ = parse_date(pred)
    for t in vt:
        td_ = parse_date(t)
        if td_ and td_[2] is not None and pd_ and pd_[2] is not None and pd_ == td_: return "date_exact"
        if td_ and td_[2] is None and pd_ and pd_[2] is None and pd_ == td_: return "date_exact"   # 'Eylül 2006'
    # ---- plain numbers / years (checked against EVERY numeric target, not just the first)
    num_targets=[t for t in vt if is_number_target(t)]
    if num_targets and not any(parse_date(t) for t in vt):
        pts=num_tokens(pred)
        for t in num_targets:
            td=re.sub(r"\D","",str(t))
            if td and pts and (pts[0]==td or td in pts): return "number_exact"
        for t in num_targets:
            td=re.sub(r"\D","",str(t))
            try:
                if pts and td and abs(float(pts[0])-float(td))/float(td)<=0.03: return "number_near"
            except: pass
        if len(num_targets)==len([t for t in vt if t]): return "none"
    vt=vt+[p.strip() for t in vt for p in str(t).split("/") if "/" in str(t)]
    for t in vt:
        if p_norm==norm(t): return "exact"
    for t in vt:
        if p_can==canon(t): return "alias"
    for seg in segments(pred):
        sc=canon(seg)
        for t in vt:
            if sc and sc==canon(t): return "segment"
    for t in at:
        if p_can==canon(t) or any(canon(s)==canon(t) for s in segments(pred)): return "valid_alt"
    for t in vt:
        a,b=p_can,canon(t)
        if len(a)>=3 and len(b)>=3 and (whole_word_contains(a,b) or whole_word_contains(b,a)):
            if min(len(a.split()),len(b.split()))>=2 and b.endswith(a):
                return "partial"      # descriptor prefix only: 'İngiliz Astronom John Herschel'
            return "granular"         # parent/child entity: NOT correct
    return "none"

CORRECT = {"exact","alias","segment","number_exact","date_exact","partial"}


SYSTEM_PROMPT_TOPK = (
    "Sen Türkçe bilgi grafiği (Knowledge Graph) tamamlama testinde yarışan uzman bir asistansın. "
    f"Her soru için en olası {TOP_K} cevabı, en olasından başlayarak numaralı liste halinde yaz "
    "(1. ... 2. ... gibi). Her satıra yalnızca cevabın kendisini (varlık adı, sayı, tarih ya da kavram) yaz. "
    f"Açıklama yapma, cümle kurma. Emin olduğun cevap {TOP_K}'ten azsa daha az satır yazabilirsin."
)

TOPK_TALIMAT = (
    f"\n\nEn olası {TOP_K} cevabı numaralı liste halinde yaz (1. en olası). "
    "Her satırda yalnızca cevabı yaz."
)


def cevaplari_ayir(text, k=TOP_K):
    """Model çıktısından sıralı cevap listesi çıkarır."""
    if not text or text == "ERROR_API_FAILED":
        return []
    text = re.sub(r"<think>.*?</think>", "", str(text), flags=re.DOTALL).strip()
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    numbered = []
    for l in lines:
        m = re.match(r"^\s*(?:\d+)\s*[\.\)\-:]\s*(.+)$", l)
        if m:
            numbered.append(m.group(1))
    items = numbered if numbered else lines
    if len(items) == 1 and not numbered and ("," in items[0] or ";" in items[0]):
        items = re.split(r"[;,]", items[0])
    out = []
    for it in items:
        it = re.sub(r"^[\-\*•]\s*", "", it).strip().strip("*").strip()
        it = re.sub(r"\s*\(.*?\)\s*$", "", it).strip() or it
        if it and it.lower() not in [o.lower() for o in out]:
            out.append(it)
    return out[:k]


def topk_degerlendir(adaylar, valid_targets):
    """Döner: top1_dogru, top5_dogru, ilk_dogru_sira (0 = yok), top1_etiket, top1_contains"""
    etiketler = [evaluate(a, list(valid_targets)) for a in adaylar]
    sira = next((i + 1 for i, e in enumerate(etiketler) if e in CORRECT), 0)
    top1_etiket = etiketler[0] if etiketler else "none"
    top1_contains = top1_etiket in CORRECT or top1_etiket in ("granular", "number_near")
    return int(sira == 1), int(sira >= 1), sira, top1_etiket, int(top1_contains)
