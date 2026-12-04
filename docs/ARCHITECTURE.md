# ARCHITECTURE — AI Creative Studio

Bu belge; teknik mimariyi, teknoloji doğrulamasını, modüller arası iletişimi ve
riskli noktaları tanımlar.

---

## 1. Genel Mimari

Sistem, Docker Compose ile tek makinede çalışan **servis yönelimli bir monorepo**
olarak tasarlanır. Bileşenler:

```
                    ┌────────────────────────┐
   Tarayıcı  ─────► │  web (Next.js)         │  :3000
                    │  Creative Studio UI    │
                    └───────────┬────────────┘
                                │ REST / SSE
                    ┌───────────▼────────────┐
                    │  api (FastAPI)         │  :8000
                    │  REST + job orkestra   │
                    └───┬───────────┬────────┘
                        │           │
              ┌─────────▼──┐   ┌────▼─────────┐
              │ PostgreSQL │   │ Redis (broker)│
              └────────────┘   └────┬─────────┘
                                    │
                          ┌─────────▼──────────┐
                          │ workers (Celery)   │
                          │ medya / AI / render│
                          └───┬───────┬────────┘
                              │       │
                   ┌──────────▼─┐  ┌──▼──────────┐
                   │ FFmpeg     │  │ ComfyUI /   │
                   │ Pillow     │  │ AI providers│
                   └────────────┘  └─────────────┘
```

- **web** hiçbir zaman veritabanına doğrudan erişmez; yalnızca **api** ile konuşur.
- **api** istek doğrular, veritabanı işlemini yapar; uzun süren işleri **worker**'a
  devreder ve `ai_job` kaydı döndürür.
- **worker**'lar medya ve AI işlerini yürütür; ilerlemeyi `ai_jobs.progress`
  alanına yazar ve Redis üzerinden yayınlar.
- **web**, `GET /api/v1/jobs/{id}/events` (SSE) ile canlı ilerleme dinler.

### Neden bu ayrım?
- Arayüz yeniden yüklenmeden uzun üretimler çalışır (kural 6, 17).
- Render/AI yükü API'yi bloke etmez.
- Sağlayıcılar değişse bile çekirdek iş akışı bozulmaz (kural 13).

---

## 2. Teknoloji Doğrulaması

| Seçim | Doğrulama | Not / Alternatif |
| --- | --- | --- |
| Next.js App Router | Uygun | Sunucu bileşenleri + client etkileşimli editör alanları |
| FastAPI + Pydantic v2 | Uygun | Async endpoint, tip güvenli şemalar |
| SQLAlchemy 2.0 | Uygun | 2.0 style, `Mapped[]` tipleri |
| PostgreSQL 16 | Uygun | JSONB (itinerary, layout, params), Enum tipleri |
| Redis + Celery | Uygun | Video render uzun sürebilir; ayrı kuyruk önerilir |
| FFmpeg | Zorunlu | Video editörün render motoru |
| Pillow / OpenCV | Uygun | Görsel üretim, ölçekleme, kalite kontrol |
| Yerel FS → S3 | Uygun | `StorageBackend` arayüzü ile soyutlama |

**Gereksiz karmaşıklıktan kaçınma:** İlk sürümde Kubernetes, mesaj karmaşıklığı,
mikroservis bölünmesi **yoktur**. Modüller tek API içinde servis katmanı olarak
ayrılır; yalnızca worker ayrı süreçtir.

---

## 3. Klasör ve Katman Yapısı (api)

```
apps/api/app/
├── main.py              # FastAPI app, router kaydı, exception handler
├── core/
│   ├── config.py        # Pydantic Settings (.env)
│   ├── logging.py       # Yapılandırılmış log (hassas veri maskeleme)
│   ├── errors.py        # Domain hataları + HTTP eşleme
│   └── security.py      # require_auth dependency (env ile kapatılabilir)
├── db/
│   ├── base.py          # DeclarativeBase, ortak mixin'ler
│   └── session.py       # Engine + session factory
├── models/              # SQLAlchemy modelleri (tablo başına bir dosya)
├── schemas/             # Pydantic request/response şemaları
├── api/v1/              # Router'lar (brands, assets, projects, ...)
├── services/            # İş mantığı (modüller arası bağımsız)
├── providers/           # AI adapter'ları (base + implementasyonlar)
├── storage/             # StorageBackend (local / s3)
└── tasks/               # Celery görevleri
```

Katman kuralı: `api → services → models`. Router içinde iş mantığı **yazılmaz**;
router yalnızca doğrular ve service çağırır. Provider'lar yalnızca service
katmanından çağrılır.

---

## 4. Provider (AI) Adapter Mimarisi

```
providers/
├── base.py              # Provider arayüzleri + ProviderNotConfigured
├── text/
│   ├── base.py
│   └── noop.py          # yapılandırılmamışsa NotConfigured döner
├── image/
│   ├── base.py
│   └── comfyui.py       # yerel ComfyUI HTTP entegrasyonu
└── video/
    ├── base.py
    └── noop.py
```

Kurallar:
- Sağlayıcı anahtarı/URL'i yoksa adapter **`ProviderNotConfigured`** fırlatır.
  API bunu 409/422 ile döner ve **asla sahte çıktı üretmez** (prensipler 12, 18).
- Her çağrı bir `ai_job` kaydı doğurur; sağlayıcı, model, süre ve maliyet
  `ai_usage` tablosuna yazılır (maliyet takibi).
- Yeni sağlayıcı eklemek = yeni bir dosya; çekirdek kod değişmez.

### ComfyUI entegrasyonu (görsel)
- ComfyUI, docker dışında host'ta çalışır; `host.docker.internal:8188`.
- `infra/comfyui/workflows/*.json` iş akışı şablonları tutulur.
- Worker, workflow JSON'una parametreleri (prompt, seed, boyut) enjekte eder,
  `/prompt` ile kuyruğa atar, `/history` ile sonucu toplar.

---

## 5. Medya ve Depolama

- Tüm dosyalar `media_files` tablosunda kayıtlıdır: yol, mime, boyut, **origin**.
- `origin` ∈ { `original`, `uploaded`, `ai_generated`, `export` } → orijinal vs
  AI ayrımı garantilenir (prensip 5, güvenlik 5).
- `StorageBackend` arayüzü: `save`, `open`, `delete`, `url`. İlk sürüm `local`.
- Yüklemelerde: MIME + uzantı doğrulaması, boyut limiti, checksum (SHA-256).
- Küçük önizlemeler `thumbs/` altına, Pillow ile üretilir.

---

## 6. Modüller Arası İletişim

| İletişim | Yöntem |
| --- | --- |
| web ↔ api | REST (`/api/v1`) + SSE (iş ilerlemesi) |
| api ↔ worker | Redis + Celery görev kuyruğu |
| api/worker ↔ DB | Tek PostgreSQL; servis katmanı üzerinden |
| worker ↔ AI | Provider adapter'ları |
| worker ↔ medya | FFmpeg / Pillow / OpenCV |
| modüller ↔ modüller | Ortak `media_files`, `projects`, `ai_jobs`; doğrudan birbirlerini çağırmazlar |

**Ortak veri merkezi:** `projects` bir proje şemsiyesidir; `tours`, `campaigns`,
`designs`, `video_projects` bu şemsiyeye bağlanır. Tüm üretimler `ai_jobs` ve
`approvals` ile izlenir.

---

## 7. Arka Plan İş Akışı (örnek)

```
POST /api/v1/campaigns/{id}/generate
  → service job oluşturur (status=queued) ve Celery'ye gönderir
  → API 202 + { job_id } döner
  → worker: status=running, progress günceller (SSE yayını)
  → worker: provider çağrısı, çıktıyı storage'a yazar, media_files kaydı açar
  → worker: status=succeeded, result + usage yazılır
  → web: SSE ile ilerlemeyi gösterir, tamamlanınca önizleme sunar
  → kullanıcı onaylar → approvals kaydı → export
```

Yeniden deneme: Celery `max_retries` + üstel bekleme; kalıcı hata `failed` olur
ve hata mesajı kullanıcıya gösterilir (güvenlik: sınırlı otomatik yeniden deneme).

---

## 8. Riskli Teknik Noktalar ve Önlemler

| # | Risk | Önlem |
| --- | --- | --- |
| R1 | Docker Desktop kurulu değil → çalıştırma/test bloke | Kullanıcı Docker Desktop'ı kurmalı; compose dosyaları önceden hazırlanır |
| R2 | Metin AI sağlayıcısı belirsiz → brief üretilemez | Adapter `disabled`; metin sağlayıcısı seçilince açılır. Sahte üretim yok |
| R3 | ComfyUI'ye konteynerden erişim | `host.docker.internal` + Mac'te `dns` gözüyle doğrulama |
| R4 | Video render CPU/GPU yoğun, uzun sürer | Ayrı `render` kuyruğu, ilerleme, iptal, job adım raporu |
| R5 | PDF'te Türkçe karakter bozulması | Font subset gömme (Inter/DejaVu), `ı İ ğ ş ç ö ü` testleri |
| R6 | AI görsellerinde bozuk yazı | Metin **asla** görsel içinde üretilmez; ayrı katman olarak basılır |
| R7 | Maliyet kontrolsüz büyüme | `ai_usage` tablosu + iş öncesi tahmin + limit uyarısı |
| R8 | Şema evrimi (JSONB alanlar) | Pydantic şemaları + Alembic sürümleri + `Versions` snapshot |
| R9 | Orijinal dosyaların AI ile ezilmesi | `origin` alanı + değiştirilemez orijinal politikası |
| R10 | Uzun görevde kullanıcı geri bildirimsiz kalır | SSE ilerleme + aşama listesi + iptal butonu |

---

## 9. Güvenlik

- API anahtarları yalnızca `.env`; kod ve logta asla görünmez.
- Loglarda hassas alanlar maskelenir.
- Yükleme doğrulaması (MIME, boyut, uzantı, checksum).
- Onaysız yayımlama yok; dışa aktarımlar `approvals` ile bağlantılı.
- Erişim şu an yalnızca localhost; `AUTH_ENABLED` ile auth katmanı devreye alınabilir.
- İşlem geçmişi: `audit_logs` + `versions`.

---

## 10. Açık Karar Noktaları (kullanıcı onayı bekleyen)

1. **Metin AI sağlayıcısı** (brief, slogan, reklam metni için) — Phase 2 öncesi netleşmeli.
2. **Video üretim sağlayıcısı** — Phase 4 öncesi netleşmeli (yerel mi, bulut mu).
3. **Doğal dil işleme dili** — içerik Türkçe üretilecek; sağlayıcının Türkçe kalitesi test edilmeli.
