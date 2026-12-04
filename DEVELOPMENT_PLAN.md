# DEVELOPMENT PLAN — AI Creative Studio

Her faz, **çalışır ve test edilmiş** modüllere bölünmüştür. Bir modül
tamamlanmadan sonrakine geçilmez. Her modül sonunda kullanıcı onayı istenir.

Durum etiketleri: `[ ]` bekliyor · `[~]` devam ediyor · `[x]` tamam.

---

## PHASE 1 — FOUNDATION

### Modül 1.1 — Altyapı ve Monorepo İskeleti ✅ TAMAMLANDI
- [x] `docker-compose.yml`: postgres, redis, api, web, worker servisleri
- [x] `apps/api/Dockerfile` ve `apps/web/Dockerfile`
- [x] FastAPI iskeleti: `main.py`, `/api/v1/health`, CORS, settings
- [x] Next.js iskeleti: App Router, Tailwind, temel layout + dark mode
- [x] Celery worker iskeleti + `ping` görevi
- [x] `.env.example` → `.env` akışı dokümante
- **Test (geçti):** `docker compose up` sonrası `/api/v1/health` → `{"status":"ok",
  database:ok, redis:ok}`; web `:3000` → HTTP 200 ve gerçek sağlık verisi;
  Celery `ping` → `pong`; worker `ready`; `tsc --noEmit` temiz.
- **Kabul:** Beş servis ayakta ve `healthy`; health yeşil; hata yok.
- **Not:** Next.js 16.5 / `cacheComponents: true` — dinamik veri `Suspense` +
  `connection()` ile çalışır. `celery[redis]` ekstrası (kombu `packaging`)
  gerekliydi.

### Modül 1.2 — Veritabanı Katmanı ✅ TAMAMLANDI
- [x] `app/db/base.py`, `session.py` (+ `UUIDMixin`, `TimestampMixin`)
- [x] Tüm Phase 1 modelleri (16 tablo: brands, brand_assets, brand_guidelines,
      media_files, projects, tours, campaigns, templates, designs, videos, ai_jobs,
      ai_usage, approvals, versions, export_jobs, audit_logs)
- [x] Alembic kurulumu + ilk migration (`c864b5e62bf3_initial_schema`)
- [x] `alembic upgrade head` çalışır; `alembic current` = head
- **Test (geçti):** 7 test — marka→proje→tur akışı + Türkçe karakterler, JSONB
  varsayılanları, media `origin` ayrımı, CASCADE silme, slug tekilliği, API
  health/root. Ayrı `*_test` veritabanı kullanılır.
- **Kabul:** `\dt` 16 tabloyu listeler; `pytest` 7/7 geçer.
- **Not:** Kolonlar VARCHAR + uygulama doğrulaması (yeni enum değeri migration
  gerektirmez). Test istemcisi `httpx` için Starlette deprecation uyarısı var
  (ileride `httpx2`'ye geçilecek).

### Modül 1.3 — Storage ve Medya Kaydı ✅ TAMAMLANDI
- [x] `StorageBackend` arayüzü + `LocalStorage` (+ `get_storage` fabrikası)
- [x] `media_files` servisi (`save_upload`: doğrula, checksum, kaydet, thumbnail)
- [x] Yükleme doğrulaması (MIME/uzantı/boyut + Pillow bütünlük kontrolü)
- [x] Pillow ile thumbnail üretimi (`thumbs/`)
- [x] `origin` ayrımı ve orijinal koruma kuralı (üzerine yazma reddi, ayrı klasör)
- [x] Mükerrer içerik (checksum) tekilleştirme
- [x] API: upload / list / get / content / thumbnail / delete
- **Test (geçti):** 21 test — depolama (save/read/delete, overwrite reddi, path
  traversal), servis (thumbnail, dedupe, origin klasörleri, tür/boyut/bozuk görsel
  reddi), API uçtan uca. Gerçek `curl` ile upload/İçerik/thumbnail/delete de
  doğrulandı.
- **Kabul:** Yüklenen görsel `data/originals/`, thumbnail `data/thumbs/`; DB
  kaydı doğru `origin` ile; orijinal üzerine yazılamaz.
- **Düzeltilen bug:** Bozuk görselde Pillow `SyntaxError` fırlatıyordu → 500;
  artık servis bunu yakalayıp temiz 422 döndürüyor (regresyon testi eklendi).

### Modül 1.4 — Brand Intelligence ✅ TAMAMLANDI
- [x] Marka CRUD API + UI (liste + detay sayfaları)
- [x] Logo/alt logo/font/referans/beğenilen/reddedilen yükleme (varlık türleri)
- [x] Renk paleti editörü (HEX doğrulamalı; RGB şemada destekli)
- [x] Tipografi kuralları ve ton-of-voice alanları
- [x] Birincil varlık seçimi (aynı tür için tek birincil)
- [x] Türkçe slug üretimi (transliterasyon) + benzersizlik
- [x] Audit kayıtları (brand/brand_asset işlemleri)
- **Test (geçti):** 29 test — slugify (Türkçe), benzersiz slug, HEX doğrulama,
  marka CRUD, rehber kaydet/getir, geçersiz renk reddi, varlık yükleme +
  birincil yönetimi, geçersiz varlık türü reddi. Gerçek `curl` ile marka+rehber+
  logo oluşturulup detay sayfası doğrulandı; `tsc --noEmit` ve `eslint` temiz.
- **Kabul:** Marka bilgileri kalıcı; UI'da görüntülenip güncellenir.
- **Not:** Marka silindiğinde varlıkları cascade silinir; ilişkili `media_files`
  kayıtları korunur (ileride "kullanılmayan medya temizliği" görevi eklenebilir).

### Modül 1.5 — Proje ve Tur Yönetimi ✅ TAMAMLANDI
- [x] Proje CRUD (tip/durum Literal doğrulaması ile)
- [x] Tur CRUD (tüm alanlar: destinasyon, tarih, fiyat, dahil/hariç, konaklama,
      ulaşım, program, hedef kitle, rezervasyon, kampanya amacı)
- [x] Kampanya (taslak) CRUD
- [x] Proje ↔ tur ↔ kampanya ilişkileri + nested endpoint'ler
- [x] Sürüm kaydı (`versions`): proje/tur/kampanya oluşturma ve güncellemede
- [x] Audit kayıtları
- [x] Web: `/projects` liste + oluşturma; `/projects/[id]` detay (tur yöneticisi,
      kampanya yöneticisi, sürüm geçmişi)
- **Test (geçti):** 36 test — proje CRUD + sürüm artışı, 404, geçersiz tip,
  turlar (Türkçe karakter/JSONB), kampanya, cascade silme. Gerçek `curl` ile
  proje+tur+kampanya oluşturulup detay sayfası doğrulandı; tsc + eslint temiz.
- **Kabul:** Tur bilgileri girilip kaydedilir; sürüm geçmişi tutulur.

### Modül 1.6 — Dashboard ✅ TAMAMLANDI
- [x] `GET /api/v1/dashboard/summary` — gerçek DB sorgularıyla sayımlar
- [x] Son projeler, aktif işler (ai_jobs), son medya, bekleyen onay/medya özeti
- [x] Web dashboard: istatistik kartları, son projeler, aktif işler (ilerleme
      çubuğu), son medya ızgarası, sistem durumu, hızlı proje oluşturma
- [x] Marka/seçim sayımları ve aktif kampanya durumu
- **Test (geçti):** 38 test — boş özet ve gerçek veri yansıması. Gerçek `curl`
  ile marka+proje+medya oluşturulup dashboard sayfası doğrulandı; tsc + eslint temiz.
- **Kabul:** **Sahte veri yok**; tüm kartlar gerçek DB sorgularından gelir.

**PHASE 1 çıkış kriteri (karşılandı):** Beş servis çalışır (`healthy`), marka +
proje + tur + kampanya kaydedilir, medya yüklenir, dashboard gerçek veriyi
gösterir, tüm testler (38) geçer.

---

## PHASE 2 — AI DESIGN

### Modül 2.1 — Provider Sistemi ✅ TAMAMLANDI
- [x] `providers/base.py`: `TextProvider` / `ImageProvider` arayüzleri, `TextResult`,
      `ImageResult`, `ProviderHealth`; `ProviderNotConfigured` + `ProviderUnavailable`
- [x] `providers/__init__.py`: yapılandırmaya göre fabrika (lru_cache)
- [x] **Ollama metin adapter'ı** (yerel, `qwen3:30b`): `/api/chat` + ` /no_think`
      ile temiz Türkçe; `thinking` alanı ayrıştırılır
- [x] **ComfyUI görsel adapter'ı**: workflow JSON yükleme, parametre enjeksiyonu
      (pozitif/negatif prompt, seed, boyut), `/prompt` → `/history` → `/view`,
      checkpoint farkındalıklı health
- [x] Noop sağlayıcılar (yapılandırılmamışsa **sahte üretim yok**)
- [x] API: `GET /providers/status`, `POST /providers/text/generate`
- [x] Web: Dashboard'da "AI Sağlayıcıları" durum kartı
- **Test (geçti):** 53 test — noop reddi, Ollama üretim/hata/health, `/no_think`
  enjeksiyonu, boş yanıt reddi, ComfyUI graph enjeksiyonu, tam akış (mock),
  checkpoint health. **Gerçek Ollama:** `qwen3:30b` ile Türkçe slogan üretildi.
  ComfyUI erişilebilir ama **checkpoint yüklü değil** → dürüst rapor.
- **Karar:** Ollama `think=false`/`enable_thinking` bu modelde çalışmadı; çalışan
  yöntem `/api/chat` + ` /no_think` + sınırsız `num_predict` oldu.

#### Kalan Phase 2 modülleri

- **2.2 Brief oluşturucu:** tur verisinden brief; **tur gerçekleri değiştirilmez**. ✅ TAMAMLANDI
  - [x] `schemas/brief.py`: katı JSON şeması (`CampaignBrief`)
  - [x] `services/brief.py`: tur gerçeklerinden prompt, JSON çıkarma (code fence
        toleransı), şema doğrulama; AI çıktı hatası → 502
  - [x] **Celery arka plan görevi** + `ai_jobs` (kuyruk→çalışıyor→başarılı/hatalı)
  - [x] API: `POST …/campaigns/{id}/brief` (202 + job_id), `GET …/brief`,
        `GET /jobs/{id}`, `GET /jobs`
  - [x] Web: kampanyada "Brief Üret" + canlı ilerleme + brief görünümü (ana mesaj,
        sloganlar, konseptler, reklam metni, hashtag'ler)
  - **Test (geçti):** 61 test (JSON çıkarma, şema doğrulama/red, iş başarı/hata,
    uç nokta kuyruklama). **Gerçek uçtan uca:** `qwen3:30b` ile Kapadokya turu
    brief'i üretildi; destinasyon/fiyat/tarih/dahil hizmetler **aynen korundu**.
  - Not: `brief` üretimi şu an senkron worker görevi; **SSE ile canlı akış** ve
    görsel üretimi (2.3) için ortak iş altyapısı hazır.
- **2.3 Görsel üretim:** ComfyUI adapter; workflow enjeksiyonu; `ai_jobs` + ilerleme.
- **2.4 Tasarım şablonları:** Template Engine; logo/başlık/görsel/fiyat/tarih/CTA alanları. ✅ TAMAMLANDI
  - [x] **Tema sistemi**: palette (`@primary`, `@text`…) tabanlı düzen; **6 seçilebilir
        tema** (Erova Kırmızı, Akdeniz Mavi, Zümrüt Yeşil, Gece Moru, Sıcak Turuncu, Altın)
  - [x] **Pillow render motoru**: hero (cover+gölge), script başlık, ana başlık,
        alt başlık bandı, tarih çipleri, vurgu bandı, fiyat kutusu, logo, iletişim barı
  - [x] `composed` medya origin'i; `designs` + `media_files` kaydı
  - [x] API: `GET /templates`, `POST /templates/seed`, `GET /templates/{id}/preview.png`,
        `POST /projects/{id}/designs/render` (tur verisi + tema → gerçek post)
  - [x] **Tasarım Stüdyosu** arayüzü (`/studio`): tema galerisi (canlı önizleme
        küçük resimleri), proje/tur seçimi, alan override'ları, sonuç önizlemesi
  - **Test (geçti):** 70 test — tema idempotent seed, PNG üretimi, design/composed
        media, preview, render endpoint. **Gerçek render:** Erova projesi için post
        üretildi (7.750₺, tarihler, iletişim barı doğru).
  - [x] **Katmanlı SVG çıktısı** (her element ayrı isimli katman: Zemin/Hero/Blok/Metin/
        Tarih/İletişim) — VectorCraft + PhotoCraft'ta düzenlenebilir ara belge; PNG ise
        yayın için. Fontlar SVG'ye gömülür (Türkçe + ₺).
  - [x] **Palet override** (stüdyoda renk düzenleme) + **11 tema** (poster/sade/bölünmüş)
  - [x] Tasarım detayında "Katmanlı SVG indir" + "Vektörde düzenle"
  - Hedef stil: [`docs/DESIGN_LANGUAGE.md`](docs/DESIGN_LANGUAGE.md).
  - Not: Hero şimdilik geçici gradyan; ComfyUI modeli inince AI hero ile test edilecek.
- **2.5 Format uyarlama:** 1080×1080 (kare), 1080×1920 (story/reels), 1920×1080
  (YouTube) ve 1080×1350 (post). ✅ TAMAMLANDI
  - [x] `FORMATS` + `adapt_layout`: dikey/karede oransal yerleşim; **yatayda** içerik sol
        yarıya, hero sağ yarıya, arka plan bloğu eklenir
  - [x] Render orana duyarlı ölçekleme (`min(w/1080, h/1350)`), iletişim barı yarı-genişlik
  - [x] API: `GET /templates/formats`; render/preview `format_id` kabul eder
  - [x] Web: Tasarım Stüdyosu'nda **çıktı boyutu** seçici (canlı önizleme + kaydet)
  - **Test (geçti):** 75 test; gerçek render: kare/story/landscape boyutları doğrulandı.
- **2.6 Quality Control:** logo, renk, font, Türkçe karakter, tarih/fiyat, ölçü,
  okunabilirlik. ✅ TAMAMLANDI
  - [x] `services/qc.py`: 11 kontrol — hero kaynağı, logo, başlık, **fiyat doğruluğu
        (tur verisiyle)**, **çıkış tarihleri sayısı**, destinasyon, iletişim, ölçü, palet,
        Türkçe karakter (mojibake), metin taşması
  - [x] API: `GET /designs/{id}/qc` (pass/warn/fail + revizyon önerileri)
  - [x] Web: tasarım detayında **Kalite Kontrol** paneli
  - **Test (geçti):** 78 test; gerçek tasarımda QC: 9 geçti, 2 uyarı (hero placeholder,
        logo yok), 0 hata.
- **Metin katmanı:** AI görselindeki yazı kullanılmaz; metin ayrı katman olarak basılır.

**Test:** Aynı tur için post/story/ad üret; QC raporu; bozuk çıktı revizyon önerisi.

---

## PHASE 3 — CAMPAIGN & CATALOG

- **3.1 One-Click Campaign Generator:** ✅ TAMAMLANDI
  - [x] `services/oneclick` + Celery görevi: tek arka plan işiyle **brief → AI hero →
        format başına tasarım (portrait/story/square) → caption**; `ai_jobs` ile
        adım adım ilerleme (10% → 35% → 55-85% → 92% → 100)
  - [x] API: `POST /projects/{id}/campaigns/{id}/one-click` (202 + job_id)
  - [x] Web: kampanyada **"Tek Tıkla"** butonu (canlı ilerleme + sonuç)
  - **Test (geçti):** birim (mock) + **gerçek uçtan uca**: Ollama brief + ComfyUI
        hero + 3 tasarım + caption üretildi.
- **3.2 Reklam metinleri / slogan:** ✅ (brief içinde) + **paylaşım metni (caption)**:
  deterministik tur verisinden; fiyat/tarih/dahil-hariç garantili. TRY→₺.
- **3.3 Sosyal medya üretimi:** post + story + reels kapağı
- **3.4 Broşür ve katalog:** çok sayfalı, tablo, fiyat listesi
- **3.5 PDF export:** **Türkçe font gömme** + glyph testleri

**Test:** Uçtan uca kampanya; PDF'te `ı İ ğ ş ç ö ü` doğru; aşamalar arası geri dönüş.

---

## PHASE 4 — MOTION STUDIO

- **4.1 Storyboard:** ✅ TAMAMLANDI — `services/storyboard` + `video_gen` Celery görevi;
  tur+brief'ten sahne sahne plan (index, kamera hareketi, süre, ekran metni, İngilizce
  görsel prompt); `videos.timeline`'a kaydedilir. `POST …/videos/storyboard`, `/videos` UI.
- **4.2 Video sağlayıcı adapter'ı:** ✅ iskelet — `VideoProvider` arayüzü + `NoopVideoProvider`
  (sahte üretim yok); `GET /providers/status` video durumunu raporlar. Gerçek sağlayıcı
  (yerel/bulut) eklendiğinde takılır.
- **4.3 Sahne üretimi + kamera hareketleri:** storyboard sahnelerinin görsel/video üretimi
  (hero görsel → fotoğraftan video); sağlayıcı bağlanınca `video_gen` işine bağlanır.
- **4.4 Tipografi animasyonları + geçişler**
- **4.5 Harita animasyonları, seslendirme, müzik**

**Test:** Storyboard → sahneler → önizleme; her sahne ayrı iş.

---

## PHASE 5 — CUSTOM VIDEO EDITOR

- **5.1 Editor UI iskeleti:** React, preview + timeline
- **5.2 Track sistemi:** video / image / audio / text
- **5.3 Scene manager + klip kesme/sıralama**
- **5.4 Metin ve geçiş efektleri**
- **5.5 Ses + hız değiştirme**
- **5.6 Basit keyframe animasyonları**
- **5.7 Aspect ratio + Export**
- **5.8 FFmpeg render worker:** ayrı kuyruk, ilerleme, iptal

**Test:** JSON proje formatı → FFmpeg render → çıktı doğrulama (süre, çözünürlük,
fps, ses). Türkçe metin overlay testi.

---

## ONAY AKIŞI (Approval) ✅ TAMAMLANDI

Yayın kapısı: hiçbir tasarım onay olmadan yayımlanmaz.

- [x] `services/approval.py`: onaya gönder (mevcut pending'i yeniden kullanır),
      onayla/reddet (durum + `decided_at` + not), audit kaydı
- [x] Konu durumu senkron: tasarım `review` → `approved`/`rejected`
- [x] API: `POST /approvals`, `POST /approvals/{id}/approve|reject`,
      `GET /approvals` (durum filtresi), `GET /approvals/{id}`
- [x] Web: **Onaylar** sayfası (bekleyen + karara bağlananlar); tasarım detayında
      "Onaya gönder" / "Onay bekliyor" / "Onaylandı ✓"
- **Test (geçti):** 82 test; gerçek akış: gönder → onayla → tasarım `approved`.

---

## CRAFT APPS ENTEGRASYONU

ArtCraft Crafting Apps ekosisteminin (VectorCraft, PhotoCraft, DesignCraft, PdfCraft,
FilmCraft…) entegrasyonu. Detay: [`docs/INTEGRATION_CRAFT.md`](docs/INTEGRATION_CRAFT.md).

Kararlar: kaynaktan derle (debrand), tüm ekosistem, önce plan → sonra Kademe A.

- **Kademe A — Web gömme (P1):** VectorCraft + PhotoCraft web build → `craft-web` servisi →
  `/editors` hub + `CraftEditorFrame` + bağlamsal butonlar
- **Kademe B — Headless CLI/MCP:** worker'da `craft-cli` ile SVG/PDF/aksiyon üretimi
- **Kademe C — Dosya köprüsü:** tasarım → SVG/PSD/.vectorcraft; düzenlenen dosyayı geri içe alma
- **Kademe D — Yol haritası:** Phase 5 video → FilmCraft; katalog/PDF → DesignCraft + PdfCraft

**UX kararı:** Editörler **ayrı bir bölüm değil, pipeline'a dokunmuş** — domain gruplu
sidebar (Editörler adası yok), bağlamsal "burada düzenle" (Medya/Tasarım/Marka varlığı),
tam ekran `CraftWorkspace` (kaynak indir + "içe al" → kütüphaneye yeni sürüm), birleşik
`Medya` merkezi.

---

## Riskler ve Bağımlılıklar

| Bağımlılık | Etki | Durum |
| --- | --- | --- |
| Docker Desktop | Tüm çalıştırma/test | ✅ kuruldu |
| Ollama (qwen3:30b) | Phase 2 metin | ✅ çalışıyor |
| ComfyUI + checkpoint | Phase 2 görsel | ⏳ checkpoint iniyor (RealVisXL) |
| Video AI sağlayıcısı | Phase 4 | Karar bekliyor |
| Rust derleme kaynakları (RAM) | Craft build | Değerlendirilecek |

---

## Çalışma Protokolü

1. Modül başında yapılacaklar açıklanır.
2. Kod yazılır.
3. Testler çalıştırılır, hatalar düzeltilir.
4. Tamamlanan iş dokümante edilir.
5. **Sonraki modüle geçmeden kullanıcı onayı istenir.**
