# COMP 491 · Turkish KG Probing Demo — Kullanım Kılavuzu (User Guide)

Bu kılavuz, **COMP 491 Bitirme Projesi Demo Arayüzü**ndeki her bir sekmenin, kontrol panelinin, anahtarın (toggle) ve grafiğin ne işe yaradığını ve sunum/deney sırasında nasıl kullanılacağını adım adım açıklar.

---

## 1. Başlatma ve Sol Menü (Sidebar)

### Uygulamayı Açma
- `run_app.bat` dosyasına çift tıklayın **veya** proje klasörü içinde terminalde çalıştırın:
  ```powershell
  python -m streamlit run app.py
  ```
- Tarayıcıda **http://localhost:8501** adresinden açılır.

### Sol Menü Bileşenleri
| Bileşen | Ne İşe Yarar? |
|---|---|
| **Demo Modülleri** | Uygulamadaki 3 ana ekran arasında geçiş yapar: `Canlı Probing Stüdyosu`, `Dataset Havuzu & Bilgi Grafiği`, `Kayıtlı Sonuçlar`. |
| **OpenRouter API Key** | Canlı model sorguları için OpenRouter API anahtarınızı gireceğiniz alan. Anahtar **hiçbir dosyaya kaydedilmez**, yalnızca açık tarayıcı oturumunda bellekte tutulur. *(Boş bırakırsanız `Hızlı Demo (API'siz Simülasyon)` ile tüm akışı test edebilirsiniz.)* |

---

## 2. Modül 1 · Canlı Probing Stüdyosu ("Borsa Ekranı")

Bu ekran, canlı interaktif demo merkezidir. Model, zorluk seviyesi ve yöntem anahtarlarını değiştirdikçe prompt anında güncellenir; çalıştırdığınızda grafikler, fark göstergeleri (`▲ / ▼`) ve hatalılar listesi otomatik açılır.

### A. Üst Kontrol Paneli (Veri & Model Seçimi)
| Kontrol | Ne İşe Yarar? | Nasıl Kullanılır? |
|---|---|---|
| **Kaynak** | Test edilecek triple'ların nereden geleceğini seçer. | • **Sunum Örnekleri:** `data/demo_examples.json` içindeki seçilmiş örnekler.<br>• **Ana Veri (Sheet3):** Güncel Excel ana verisindeki 222 triple.<br>• **WD/DBP İlişkiler (`KG_WD_DBP`):** Wikidata (`wd_property_tr` / PID) veya DBpedia ilişkileriyle sorgulama.<br>• **WD/DBP Türler (`KG_Entity_Tür`):** Wikidata veya DBpedia varlık türleriyle Type-Aware / Tür İpucu sorgulama.<br>• **Kesin KG:** 116 triple'lık önceki probing veri seti.<br>• **Özel Triple:** Jüri anında yeni bir soru sorarsa elle yazıp test etme. |
| **Complexity Bar** | Yalnızca `Sunum Örnekleri` seçiliyken aktiftir; örnekleri zorluk seviyesine göre filtreler. | `Low` (temel başkent/konum), `Medium` (orta düzey), `High` (belirsiz/uzmanlık gerektiren vakalar) veya `Tümü`. |
| **Model(ler) & Özel Model ID** | Sorgulanacak 1 veya birden fazla LLM seçmenizi sağlar. | Listeden `Gemma 3 27B`, `DeepSeek V3`, `Nemotron`, `Qwen` vb. seçebilir veya alttaki kutuya herhangi bir OpenRouter Model ID yazabilirsiniz. Birden fazla model seçerseniz aynı soruyu yan yana karşılaştırır. |
| **Örnek Triple'lar** | Seçili zorluk grubundan hangi triple'ların çalıştırılacağını belirler. | Sunumda hız için 3–5 örnek seçili bırakmanız önerilir. |

---

### B. Yöntem & Danışman Anahtarları (Toggles)
| Anahtar / Kontrol | Ne İşe Yarar? |
|---|---|
| **Prompt Üretici: `Human Prompt`** | İnsan tarafından hazırlanmış Türkçe şablonları kullanır (`Direct QA`, `Cloze ([MASK])`, `Type-Aware QA`). |
| **Prompt Üretici: `LLM Advisor`** | *"LLM'e Danışalım mı?"* modu. Model önce triple'a bakarak **kendi Türkçe sorusunu üretir** (cevabı sızdırmadan), ardından bu ürettiği soruyu hedef modele gönderir. |
| **Wikidata Advisor** | *"Wikidata'ya Danışalım mı?"* anahtarı. Açıldığında 3 alt seçenek görünür:<br>• **`+ Definition`:** İlişkinin Wikidata açıklamasını (`[Wikidata İlişki Tanımı: ...]`) prompt'a ekler.<br>• **`Tür İpucu`:** `Parantez İpucu (Özne/Tür)`, `Açık Cevap Türü` veya `Yok`.<br>• **`+ Bağlam`:** `tail_features` bilgisini cevabı sızdırmadan `(Bağlam: ...)` olarak ekler. |
| **İlişkiyi Çıkar (Ablasyon)** | İlişki adını prompt'tan tamamen çıkarır (*"'X' ile doğrudan ilişkili temel bilgi nedir?"*). İlişki bilgisinin model başarısındaki rolünü göstermek için kullanılır. |
| **Top-5 Aday Modu** | Modelden tek cevap yerine en olası 5 adayı sıralamasını ister. Doğru cevap 1. sırada olmasa bile ilk 5 içinde geçiyorsa `Top-K` isabeti olarak yakalanır. |
| **Thinking Kapalı** | DeepSeek gibi düşünme (reasoning) üreten modellerde token sınırını tüketmemek için düşünme çıktısını kapatır/temizler. |
| **Aktif Strateji Etiketi (Sarı Pill)** | O an açık olan tüm anahtarların kısa özetini gösterir (örn. `Direct QA · WD+Def+Type+Ctx · Top-5`). Bu etiket koşum geçmişi grafiğinde sütun adı olarak kullanılır. |

---

### C. Canlı Prompt Önizleme ve Çalıştırma Butonları
- **CANLI PROMPT Şeridi:** Seçili ilk triple için oluşturulan prompt'u gösterir. Anahtarları açıp kapattıkça metin anında güncellenir.
- **Canlı Çalıştır (OpenRouter):** Sol menüdeki API anahtarı ile gerçek OpenRouter çağrısı yapar.
- **Hızlı Demo (API'siz Simülasyon):** API anahtarı olmadan veya sunumda internet kesilirse, `data/demo_examples.json` içindeki örnek yanıtlarla tüm grafik ve akışı anında gösterir.
- **Koşum Geçmişini Sıfırla:** Önceki denemeleri temizleyip `Koşum Karşılaştırması` grafiğini sıfırlar.

---

### D. Canlı Sonuç Paneli ("Borsa Ekranı")
1. **Üst KPI Şeridi (`▲ / ▼` Fark Göstergeleri):** `Exact Match`, `Contains / Top-K`, `Doğru / Toplam`, `Hatalı / Eşleşmeyen`, `Ort. Süre`. İkinci koşumdan itibaren önceki koşuma göre artış/düşüş (`+Δ` / `-Δ`) otomatik görünür.
2. **Otomatik Grafikler:** Sol tarafta tek koşumda **Model Bazlı Skor**, 2+ koşumda **`#1 → #2 → #3` Koşum Karşılaştırması**; sağ tarafta **Yanıt Dağılımı** halka grafiği.
3. **Alt Sekmeler (`Hatalılar` · `Doğrular` · `Tüm Tablo`):**
   - `Hatalılar` sekmesindeki her satırda 3 aksiyon butonu bulunur: **`Ters Yön`** (`Tail + Relation → Head`), **`Evet/Hayır`** (olgusal doğrulama), **`LLM Adv.`** (LLM Advisor ile yeniden sorgu).
   - `Tüm Tablo` sekmesinden **JSONL** veya **Excel Raporu** indirilebilir.

---

## 3. Modül 2 · Dataset Havuzu & Bilgi Grafiği

- **Veri Kaynağı Seçin:** Güncel Excel'den 3 ayrı veri kaynağı — **`Ana Veri · Sheet3 (222)`**, **`İlişkiler · KG_WD_DBP (222)`** (Wikidata / DBpedia ilişki eşleştirme ve doğrulama istatistikleri) ve **`Varlık Türleri · KG_Entity_Tür (222)`** (Wikidata / DBpedia varlık türleri) — ayrıca `Düzeltilmiş KG v3 (530)`, `Kesin KG (116)`, `Ham Havuz (3.582)` veya `Yeni Dataset Yükle` (`.xlsx` / `.csv`).
- **Anlık Açılan 3 Grafik:** Seçili kaynağa göre dinamik KPI'lar ve 3 Altair grafiği (Sheet3 için ilişki/tür dağılımı; `KG_WD_DBP` için WD/DBpedia ilişki dağılımları ve doğrulama karşılaştırması; `KG_Entity_Tür` için WD/DBpedia Head/Tail tür dağılımları).
- **Bilgi Grafiği (Vis.js):** `Varlık`, `İlişki` veya `Top 25` filtresi; düğüm sürükleme, yakınlaştırma, `Ekrana Sığdır`, `Fiziği Aç/Durdur` ve tıklanabilir **Wikidata QID / WD-DBP detay kartı**.
- **Kaynak Veri Tablosu & Önce → Sonra Tablosu:** Seçili Excel sayfasının aranabilir/filtrelenebilir tablosu ve ham KG ile düzeltilmiş KG v3 arasındaki farklar.

---

## 4. Modül 3 · Kayıtlı Sonuçlar

- **`+ Yeni Model Sonucu / Hata Analizi Yükle`:** Ekip arkadaşlarınızın `.xlsx` veya `.jsonl` sonuç dosyalarını anında karşılaştırmaya dahil eder.
- **Grafikler:** `Model × Yöntem` (`Exact %` / `Contains %`), `Hata Dağılımı (0 / A / B / C)`, `İlişki Isı Haritası` ve hata koduna/ilişkiye göre `Hatalılar & Satır Filtresi`.

---

## 5. Sunum İçin Önerilen 4 Dakikalık Canlı Demo Akışı

1. **Dataset Havuzu (45 sn):** Veri setleri arasında tıklayarak dağılım grafiklerinin anında değişimini ve Vis.js grafiğini gösterin.
2. **Baz Koşum — Run #1 (45 sn):** `Canlı Probing Stüdyosu`'nda `Complexity = High` + `Human Prompt (Direct QA)` çalıştırın → baz skor ve `Hatalılar` listesi görünsün.
3. **Wikidata Advisor — Run #2 (45 sn):** `Wikidata Advisor` (`+ Definition` + `Parantez İpucu`) açıp tekrar çalıştırın → `▲` fark göstergesi ve `#1 → #2` grafiği oluşsun.
4. **LLM Advisor & Hatalı Doğrulama (60 sn):** `LLM Advisor` veya `Top-5` deneyin; kalan bir hatalı satırda `Ters Yön` / `Evet/Hayır` butonlarıyla bilgi eksikliği vs geri getirme farkını gösterin.

---

## 6. Kendi Sunum Örneklerinizi Nasıl Eklersiniz?

`data/demo_examples.json` dosyasını açıp yeni örnekleri aynı JSON şemasıyla ekleyebilirsiniz (`complexity` değeri `"Low"`, `"Medium"` veya `"High"` olmalıdır).
