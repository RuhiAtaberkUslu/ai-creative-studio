# AI PROMPTLARI — Envanter

Bu doküman, sistemde **AI'ya gönderilen tüm promptları** konumları ve kullanım
amaçlarıyla listeler. Sağlayıcılar:

| Alan | Sağlayıcı | Model / Ayar |
| --- | --- | --- |
| Metin (LLM) | Ollama (yerel) | `qwen3:30b`, `/api/chat` |
| Görsel | ComfyUI (yerel) | `RealVisXL_V4.0.safetensors` |
| Video | OpenRouter (bulut) | `google/veo-3.1` (anahtar yoksa devre dışı) |

---

## Özet tablo

| # | Prompt | Konum (dosya :: fonksiyon) | Sağlayıcı | Amaç |
| --- | --- | --- | --- | --- |
| T1 | Campaign Brief (system+user) | `app/services/brief.py::build_prompt` | Ollama | Kampanya brief'i (konsept/slogan/reklam metni/hashtag) |
| T2 | Storyboard (system+user) | `app/services/storyboard.py::build_prompt` | Ollama | Sahne sahne video planı (storyboard) |
| T3 | Serbest metin (system+prompt) | `app/api/v1/providers.py::text_generate` | Ollama | Elle/test amaçlı metin üretimi (API) |
| T4 | `/no_think` soneki | `app/providers/text/ollama.py::generate` | Ollama | qwen3 düşünme çıktısını bastırıp nihai yanıtı almak |
| T5 | OpenRouter bulut metin | `app/providers/text/openrouter.py::generate` | OpenRouter | Yönetici ayarıyla seçilen bulut metin (`qwen/qwen3-30b-a3b`); anahtar yoksa devre dışı |
| G1 | Storyboard görsel promptu + stil soneki | `app/services/storyboard.py::build_prompt` + `STYLE_SUFFIX` | ComfyUI | Her sahnenin fotoğrafik görseli |
| G2 | Hero promptu | `app/services/oneclick.py::_hero_prompt` | ComfyUI | Tek-tıkla kampanyada kahraman görsel |
| G3 | Negatif prompt (workflow) | `app/providers/image/workflows/realvis_xl_txt2img.json` (düğüm 7) | ComfyUI | UI/mockup/metin/bozuk çıktıları engelleme |
| G4 | Pozitif prompt (workflow) | aynı dosya (düğüm 6, kod doldurur) | ComfyUI | Kullanıcı/sahne pozitif promptu |
| G5 | Elle görsel promptu | `app/api/v1/projects.py::generate_images` | ComfyUI | Elle görsel üretimi (kullanıcı promptu) |
| V1 | Video promptu | `app/services/motion.py` (sahne döngüsü) | OpenRouter | `ai_video` sahneleri için klip üretimi |

> **AI kullanmayanlar (deterministik):** Paylaşım metni (`app/services/caption.py`),
> kalite kontrol (`app/services/qc.py`) ve şablon/tasarım render (`template_render.py`)
> hiç AI/prompt kullanmaz; veriler tur kaydından birebir gelir.

---

## T1 — Campaign Brief

- **Konum:** `apps/api/app/services/brief.py` → `build_prompt()` (satır ~55)
- **Çağrı:** `provider.generate(user, system=system, temperature=0.6, json_format=True)` (json_format=True → Ollama `format: "json"`)
- **Facts:** Tur/kampanya verisi `app/services/facts.py::serialize_facts` ile **düz metin** olarak basılır (Python `repr` yok). Varsayılan telefon `DEFAULT_PHONE` ve çıkış şehirleri `DEFAULT_DEPARTURE_CITIES` buradan gelir.
- **Marka bağlamı:** `app/services/brand_memory.py::brand_context` çıktısı (onaylı ses profili + beğeni/ret örnekleri, sınırlı uzunluk) prompt'a eklenir.
- **Kurallar:** hitap kitleye göre sen/siz (system); hashtag yalnızca Reels/reklam (user). Brief `think=True` (`BRIEF_THINK`).
- **Amaç:** Tur+kampanya verisinden yapılandırılmış kreatif brief üretir
  (3 konsept, ≥5 slogan, kısa/orta/uzun reklam metni, 8-12 hashtag).
- **Kullanıldığı yerler:** Brief üretimi ve **Tek-Tıkla Kampanya** (`oneclick.py`).

**System:**
```
Sen bir turizm reklamcılığı kreatif direktörüsün. YALNIZCA verilen tur bilgilerini kullan. Tarih, fiyat, destinasyon, dahil/hariç gibi gerçekleri ASLA değiştirme, tahmin etme veya uydurma. Verilmeyen bir bilgi için uydurmak yerine genel ve doğrulanabilir dil kullan. Tüm metinler Türkçe olmalıdır. Yanıtı SADECE geçerli JSON olarak ver; JSON dışında hiçbir açıklama, giriş veya kapanış yazma.
```

**User (değişkenler `{facts}`, `{schema}`):**
```
Aşağıdaki tur bilgilerinden yapılandırılmış bir kampanya brief'i oluştur.

TUR BİLGİLERİ:
{facts}

İstenen JSON şeması:
{schema}

Kurallar:
- concepts: birbirinden farklı 3 kreatif konsept.
- slogans: en az 5 kısa slogan.
- ad_copy: kısa/orta/uzun reklam metinleri.
- hashtags: 8-12 uygun, # ile başlayan etiket.
- Tüm içerik Türkçe.
- Yalnızca JSON döndür.
```

---

## T2 — Storyboard (video sahne planı)

- **Konum:** `apps/api/app/services/storyboard.py` → `build_prompt()` (satır ~55)
- **Çağrı:** `provider.generate(user, system=system, temperature=0.7, json_format=True)` (Ollama `format: "json"`)
- **Facts:** `app/services/facts.py::serialize_facts` (düz metin).
- **Marka bağlamı:** `app/services/brand_memory.py::brand_context` (onaylı ses profili + beğeni/ret) prompt'a eklenir.
- **Amaç:** Turdan sahne sahne video planı çıkarır (hook/info/cta; 5-8 sahne),
  her sahne için ekran metni + fotoğrafik `image_prompt` üretir. Çıktı `Storyboard`
  şemasına valide edilir.

**System:**
```
Sen bir turizm reklam filmi kreatif yönetmenisin. YALNIZCA verilen tur bilgilerini kullan; gerçekleri uydurma/değiştirme. Tüm ekran metinleri Türkçe olmalı. Yanıtı SADECE istenen JSON nesnesi olarak ver.
```

**User (özet):**
```
Aşağıdaki turdan 15-30 saniyelik kısa bir tanıtım videosu storyboard'u üret.

TUR BİLGİLERİ:
{facts}

ÇIKTI ŞEKLİ (TAM olarak bu yapıda, tek bir JSON nesnesi):
{example_json}

Kurallar:
- scenes: 5-8 sahne; index 1..N artan.
- type: hook (ilk sahne), info, cta (kapanış). Harita/rota sahnesi KULLANMA.
- camera_movement: push-in, pan-left, drone-orbit, dolly, tilt gibi.
- duration_seconds: 3-6 (tamsayı).
- on_screen_text: kısa, Türkçe (en fazla ~6 kelime).
- image_prompt: İngilizce, virgüllü, 12-25 kelime. MUTLAKA gerçek destinasyonun FOTOĞRAFİK bir sahnesi olsun (manzara, mimari, yerel yaşam, yemek, aktivite, tren). Işık ve atmosfer belirt (golden hour, snowfall, moody). KESİNLİKLE yasak: telefon/ekran/mockup, arayüz (UI), düğme, uygulama, afiş/poster, infografik, harita grafiği, çizim/illüstrasyon, yazı/metin/logo içeren görseller.
- cta sahnesi de fotoğrafik ve davetkâr bir manzara olsun (rezervasyon ekranı DEĞİL).
- image_prompt şu stil sonekiyle bitsin: "<STYLE_SUFFIX>".
- aspect_ratio: 9:16.
- SADECE bu JSON nesnesini döndür; 'properties', '$defs', 'type', 'required' gibi ŞEMA anahtarlarını YAZMA.
```

`{example_json}` (prompt içinde gömülü örnek):
```json
{
  "title": "Kısa video adı",
  "summary": "1-2 cümle özet",
  "aspect_ratio": "9:16",
  "scenes": [
    {
      "index": 1,
      "type": "hook",
      "title": "Sahne adı",
      "description": "Sahnede ne görünüyor",
      "camera_movement": "push-in",
      "duration_seconds": 4,
      "on_screen_text": "Ekran metni (Türkçe)",
      "image_prompt": "scene visual in English, no text"
    }
  ]
}
```

---

## T3 — Serbest metin üretimi (API / test)

- **Konum:** `apps/api/app/api/v1/providers.py` → `POST /providers/text/generate`
- **Amaç:** Panelden/elle verilen `system` + `prompt` ile Ollama'ya metin ürettirme
  (geliştirme/test). Doğrudan kullanıcı girdisidir; sabit bir prompt yoktur.

---

## T4 — `/no_think` soneki

- **Konum:** `apps/api/app/providers/text/ollama.py` → `generate()`
- **Amaç:** qwen3 gibi "thinking" modellerinde düşünme çıktısı ile nihai yanıtı
  ayırmak. `think=False` iken kullanıcı promptuna otomatik **` /no_think`** eklenir.
- **Ek Ollama seçenekleri:** `num_ctx` (varsayılan 8192), `top_p` (0.9), `top_k` (40)
  her çağrıya eklenir; yapılandırılmış çıktı için `format: "json"` (`json_format=True`).
  `num_predict` sınırı verilmezse model bitene kadar çalışır.

```
user_content = f"{prompt} /no_think"
options = {"temperature": ..., "num_ctx": ..., "top_p": ..., "top_k": ...}
if json_format: options["format"] = "json"
```

---

## T5 — OpenRouter bulut metin sağlayıcısı

- **Konum:** `apps/api/app/providers/text/openrouter.py` → `generate()`
- **Ne zaman kullanılır:** Kiracı `provider_settings.text_provider = "openrouter"`
  ise (yönetici ayarı). Aksi halde yerel Ollama varsayılandır.
- **Anahtar:** yalnızca `OPENROUTER_API_KEY` (ortam). Yoksa `ProviderNotConfigured`.
- **Model:** `OPENROUTER_TEXT_MODEL` (varsayılan `qwen/qwen3-30b-a3b`).
- **Seçim:** `text_provider_from_settings()` / `image_provider_from_settings()`
  (`app/providers/__init__.py`); iş çalıştırıcıları kiracının ayarını okur
  (`app/services/tenant.py::provider_settings_for_project`). Uç kullanıcıya gizli.

```
POST {OPENROUTER_BASE_URL}/chat/completions
{ model, messages:[system?,user], temperature, [max_tokens], [response_format] }
```

---

## G1 — Storyboard görsel promptu + stil soneki

- **Konum:** `apps/api/app/services/storyboard.py`
  - Stil soneki sabiti: `STYLE_SUFFIX`
  - Zorlama: `generate_storyboard()` (satır ~129-134) — model soneki unutsa bile
    her fotoğrafik sahnenin `image_prompt`'una eklenir.
- **Amaç:** Storyboard her sahnesi için tutarlı, fotoğrafik görseller.

**STYLE_SUFFIX (koda gömülü):**
```
, photorealistic travel photograph, cinematic natural light, 35mm, high detail, sharp focus, no text, no watermark, no ui, no screenshot
```

---

## G2 — Hero promptu (Tek-Tıkla Kampanya)

- **Konum:** `apps/api/app/services/oneclick.py` → `_hero_prompt(tour, campaign)`
- **Çağrı:** `provider.generate(_hero_prompt(...), width=1024, height=1024)`
- **Amaç:** Kampanya için tek kahraman (hero) görsel üretir.
- **Kural (Faz 0):** Türkçe özel adlar prompt'a **GİRMEZ** (SDXL/İngilizce).
  Yalnızca ASCII destinasyon ipucu eklenir; yoksa jenerik İngilizce sahne.

Jenerik sahne (ipucu yoksa):
```
breathtaking cinematic travel photograph, golden hour light, wide landscape, highly detailed, professional tourism photography, no text, no watermark, no people close-up
```
ASCII destinasyon ipucu varsa (ör. "Kas"):
```
{hint}, {scene}
```

---

## G3 / G4 — ComfyUI workflow promptları

- **Konum:** `apps/api/app/providers/image/workflows/realvis_xl_txt2img.json`
- **Düğüm 7 = Negatif** (varsayılan; istek negatif vermezse bu kullanılır):
```
worst quality, low quality, blurry, watermark, text, logo, signature, deformed, ugly, ui, user interface, screenshot, phone screen, mockup, app interface, buttons, infographic, poster, graphic design, illustration, cartoon, 3d render, oversaturated
```
- **Düğüm 6 = Pozitif** (boş başlar; kod, gelen promptu buraya yazar)
- **Örnekleyici:** `KSampler` — `dpmpp_2m / karras`, 30 adım, cfg 5, boyut kod tarafından ayarlanır.
- **Kod bağlama:** `app/providers/image/comfyui.py::_build_graph()` pozitif metni,
  negatif metni `5 EmptyLatentImage` boyutlarını ve `seed`'i enjekte eder.

> Not: Negatif prompt kod tarafında **override edilebilir** — API'ye `negative_prompt`
> verilirse (bkz. G5) düğüm 7 metni onunla değiştirilir.

---

## G5 — Elle görsel üretimi

- **Konum:** `apps/api/app/api/v1/projects.py` → `POST /projects/{id}/images/generate`
- **Şema:** `app/schemas/image.py::ImageGenerateRequest` (`prompt`, `negative_prompt`,
  `width`, `height`, `seed`, `count`)
- **Amaç:** Kullanıcının verdiği promptla görsel üretir. Sabit prompt yoktur; boyut/
  negatif/seed opsiyoneldir. İş akışı: `app/services/imagegen.py`.

---

## V1 — Video promptu (OpenRouter)

- **Konum:** `apps/api/app/services/motion.py` (sahne işleme döngüsü, `ai_video` dalı)
- **Amaç:** Sahne kaynağı `ai_video` seçildiyse ve sağlayıcı yapılandırılmışsa klip
  üretir. Prompt, sahnenin storyboard `image_prompt`'udur (yoksa `on_screen_text`).
- **Sağlayıcı:** `app/providers/video/openrouter.py` → `POST /api/v1/videos`
  (asenkron: job → `polling_url` → `unsigned_urls` indir).
- **Not (Faz 0):** Video varsayılan **KAPALI** (`VIDEO_ENABLED=false`); Veo süre
  uyumu doğrulanana kadar açılmaz. Kapalıysa sahte video üretilmez, görsele düşülür
  ve durum **loglanır** (sessiz yutma yok).

```
prompt = scene["image_prompt"] or scene["on_screen_text"]
```

---

## Ek: Çağrı grafiği (kim kimi çağırıyor)

```
brief.py ──(T1)──> Ollama ──> CampaignBrief
storyboard.py ──(T2)──> Ollama ──> Storyboard (sahneler)
   └─ her sahne.image_prompt ──(G1)──> ComfyUI ──(G3 negatif)──> sahne görseli
oneclick.py ──(T1 brief + G2 hero + template render)──> tasarımlar
motion.py ──(G1 sahne görselleri | V1 ai_video)──> MP4
caption.py / qc.py / template_render.py ──> (AI YOK, deterministik)
```

Son güncelleme: 2026-12-06
