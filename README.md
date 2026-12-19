# COMP 491 · Probing Large Language Models Using Turkish Knowledge Graphs

Türkçe Bilgi Grafikleri (Knowledge Graphs) kullanılarak Büyük Dil Modellerinin (LLM) olgusal bilgisini farklı istem stratejileriyle yoklamak ve canlı olarak karşılaştırmak için geliştirilmiş interaktif **Streamlit** demo arayüzü.

> **MEF Üniversitesi · Bilgisayar Mühendisliği · Senior Design Project (COMP 491)**  
> **Ekip:** Tuğçe Akay · Zülal Özdemir · Nur Şahin  
> **Danışman:** Dr. Şeniz Demir

---

## Özellikler

1. **Canlı Probing Stüdyosu ("Borsa Ekranı")**
   - **Complexity Bar (`Low` / `Medium` / `High`):** Örnek triple'ları zorluk seviyesine göre filtreleme (`data/demo_examples.json`), `Kesin KG (116)` veya anlık `Özel Triple` testi.
   - **Çoklu Model Seçimi:** OpenRouter üzerinden `Gemma 3 27B`, `DeepSeek V3`, `Nemotron`, `Qwen` veya özel model ID'leri (`Thinking Kapalı` opsiyonlu).
   - **İnteraktif Danışman & Ablasyon Anahtarları:**
     - `Human Prompt` (`Direct QA`, `Cloze ([MASK])`, `Type-Aware QA`) ↔ **`LLM Advisor`**
     - **`Wikidata Advisor`** (`+ Definition`, `Parantez İpucu` / `Açık Cevap Türü`, `+ Bağlam`)
     - **`İlişkiyi Çıkar` (Ablasyon)** ve **`Top-5 Aday Modu`**
   - **Anlık Ticker & Hatalı Doğrulama:** Koşumlar arası `▲/▼` fark göstergeleri, otomatik karşılaştırma grafikleri ve her hatalı satırda tek tık **`Ters Yön (Tail→Head)`**, **`Evet/Hayır`** doğrulama ve **`LLM Advisor`** aksiyonları.
2. **Dataset Havuzu & İnteraktif Bilgi Grafiği**
   - `Kesin KG (116)`, `Düzeltilmiş KG v3 (530)`, `Ham Havuz (3.582)` veya yeni yüklenen `.xlsx/.csv` veri setleri için anlık ilişki/tür dağılım grafikleri.
   - **Vis.js (`vis-network`)** tabanlı interaktif Knowledge Graph gezgini ve `Önce → Sonra` manuel düzeltme tablosu.
3. **Kayıtlı Sonuçlar**
   - Önceden alınmış `.xlsx` / `.jsonl` deney sonuçları ve hata analizi (`0 / A / B / C`) grafikleri, ilişki ısı haritası ve yeni dosya yükleme desteği.

Detaylı panel ve kullanım rehberi için: [USER_GUIDE.md](USER_GUIDE.md)

---

## Kurulum ve Çalıştırma

### 1. Gereksinimleri Yükleyin (Python 3.10+)
```bash
pip install -r requirements.txt
```

### 2. Uygulamayı Başlatın
```bash
python -m streamlit run app.py
```
Windows'ta doğrudan `run_app.bat` dosyasına çift tıklayarak da başlatabilirsiniz. Uygulama tarayıcıda **http://localhost:8501** adresinde açılır.

### 3. OpenRouter API Anahtarı (İsteğe Bağlı)
- Canlı LLM sorguları için OpenRouter API anahtarınızı doğrudan sol menüdeki **OpenRouter API Key** alanına girebilir, ortam değişkeni olarak (`OPENROUTER_API_KEY`) tanımlayabilir veya Streamlit Cloud'da `Secrets` bölümüne ekleyebilirsiniz.
- API anahtarı olmadan tüm arayüz akışını test etmek için **`Hızlı Demo (API'siz Simülasyon)`** butonunu kullanabilirsiniz.

---

## Proje Yapısı

```text
kg_probing_app/
├── app.py                     # Ana Streamlit giriş noktası
├── requirements.txt           # Python bağımlılıkları
├── run_app.bat                # Windows hızlı başlatıcı
├── USER_GUIDE.md              # Ayrıntılı kullanım kılavuzu
├── .streamlit/config.toml     # Tema ayarları
├── core/
│   ├── data_loader.py         # KG ve Excel/JSONL sonuç yükleyicileri
│   ├── evaluation.py          # Türkçe-duyarlı normalizasyon ve eşleştirme
│   ├── graph_viz.py           # Vis.js interaktif Knowledge Graph bileşeni
│   ├── openrouter_client.py   # OpenRouter API istemcisi ve Excel dışa aktarma
│   ├── probing_engine.py      # Human / LLM Advisor / Wikidata / Top-5 motoru
│   └── templates.py           # v1 & v2 Türkçe ilişki şablon katalogları
├── views/
│   ├── live_studio.py         # Sekme 1: Canlı Probing Stüdyosu
│   ├── dataset_hub.py         # Sekme 2: Dataset Havuzu & Bilgi Grafiği
│   └── results_compact.py     # Sekme 3: Kayıtlı Sonuçlar
└── data/
    ├── demo_examples.json     # Low / Medium / High sunum örnekleri
    ├── kesin_kg.xlsx          # 116 triple probing veri seti
    ├── kg_duzeltilmis_v3.xlsx # 530 düzeltilmiş KG triple'ı
    ├── raw_triples.csv        # Ham BenchmarkV2 triple havuzu
    ├── report_benchmarks.json # Ara rapor benchmark metrikleri
    └── results/               # Örnek önceden çalıştırılmış model sonuçları
```

---

## Veri Lisansları & Atıf

- Bilgi grafikleri Türkçe Vikipedi ([CC BY-SA](https://creativecommons.org/licenses/by-sa/4.0/)) ve Wikidata ([CC0](https://creativecommons.org/publicdomain/zero/1.0/)) kaynaklı kamuya açık ansiklopedik olgulardan türetilmiştir.
- Hiçbir API anahtarı veya kişisel veri depoda saklanmaz.
