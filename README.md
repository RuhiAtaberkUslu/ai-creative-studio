# AI CREATIVE STUDIO

**Your Private AI-Powered Tourism Creative Department.**

Turizm şirketine özel, modüler ve yapay zekâ destekli bir kreatif üretim platformu.
Amaç; sosyal medya görsellerinden reklam kreatiflerine, motion tasarımlardan
özel video editörüne ve PDF kataloglara kadar profesyonel bir tasarım
departmanının işlerini tek kişinin yönetebildiği, yarı otomatik bir stüdyo kurmak.

> Bu proje bir oyuncak değildir. Gerçekten çalışan, test edilmiş ve
> sürdürülebilir bir üretim yazılımı hedeflenir. Çalışmayan buton, sahte
> dashboard verisi veya işlevsiz modül üretilmez.

---

## 1. Proje Vizyonu

Tek bir tur/tatil paketi bilgisi girildiğinde sistem otomatik olarak:

- Instagram gönderisi, Story ve Reels içerikleri
- Meta ve Google reklam kreatifleri
- Tur tanıtım videoları ve motion graphics
- Animasyonlu haritalar
- Broşür, katalog ve PDF sunumlar
- Reklam metinleri ve sloganlar

üretir; hepsi **marka kimliğine uygun** biçimde. Sistem **yarı otomatik**tir:
AI üretir, insan onaylar. Onay olmadan hiçbir çıktı yayımlanmaz.

---

## 2. Geliştirme Prensipleri

1. Modüler ve ölçeklenebilir mimari.
2. Okunabilir ve sürdürülebilir kod; tek dosyada devasa bileşen yok.
3. Modüller birbirinden bağımsız geliştirilebilir.
4. **API anahtarları kaynak kodda tutulmaz — yalnızca `.env`.**
5. Bütün kritik işlemlerde hata yönetimi.
6. Uzun üretimler arka plan görevi (worker) olarak çalışır.
7. Kullanıcı projeleri ve üretilen dosyalar kalıcıdır.
8. Proje geçmişi ve sürüm kaydı tutulur.
9. Gereksiz ücretli servise bağımlılık yok; açık kaynak öncelikli.
10. AI sağlayıcıları **adapter** mimarisiyle değiştirilebilir.
11. Her aşamada test; çalışan özellik bozulmadan ilerlenir.
12. **Yapılandırılmamış sağlayıcı sahte üretim yapmaz** (`NotConfigured`).

---

## 3. Teknoloji Yığını (doğrulanmış)

| Katman | Teknoloji | Gerekçe |
| --- | --- | --- |
| Frontend | Next.js (App Router) + React + TypeScript + Tailwind CSS | Modern, modüler, büyük ekranlı çalışma alanları için uygun |
| Backend | Python 3.12 + FastAPI + Pydantic v2 | Tip güvenli REST, async, hızlı |
| ORM / Migration | SQLAlchemy 2.0 + Alembic | Şema yönetimi ve sürümleme |
| Veritabanı | PostgreSQL 16 | JSONB, ilişkisel bütünlük |
| Kuyruk | Redis 7 + Celery | Uzun süreli üretim/render görevleri |
| Medya | FFmpeg + Pillow + OpenCV | Video/render, görsel işleme |
| AI | Adapter mimarisi (ComfyUI + opsiyonel metin/video sağlayıcıları) | Sağlayıcı bağımsızlığı |
| Depolama | Yerel dosya sistemi → ileride S3 uyumlu | Basit başlangıç, taşınabilirlik |
| Geliştirme | Git + Docker + Docker Compose | Tekrarlanabilir ortam |

Teknoloji doğrulama notları ve alternatif değerlendirmeleri:
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

---

## 4. Klasör Yapısı

```
AISocialMediaManagmentPipeline/
├── apps/
│   ├── web/                 # Next.js arayüz (Creative Studio UI)
│   ├── api/                 # FastAPI backend, models, providers, services
│   └── workers/             # Celery worker'lar + FFmpeg render motoru
├── packages/
│   └── contracts/           # Web ↔ API paylaşılan JSON şemaları / tipler
├── infra/
│   ├── docker/              # Dockerfile yardımcıları, init scriptleri
│   ├── ffmpeg/              # Render şablonları / filtre grafikleri
│   └── comfyui/workflows/   # ComfyUI iş akışı JSON'ları
├── docs/                    # Mimari, şema, karar kayıtları
├── data/                    # Yerel medya deposu (repoya girmez)
│   ├── originals/           # Kullanıcı yüklemeleri / gerçek fotoğraflar
│   ├── generated/           # AI ile üretilen dosyalar
│   ├── exports/             # PDF / video / zip dışa aktarımlar
│   ├── thumbs/              # Küçük önizlemeler
│   └── fonts/               # Gömülecek fontlar (Türkçe karakter desteği)
├── docker-compose.yml
├── .env.example
├── README.md
└── DEVELOPMENT_PLAN.md
```

**Altın kural:** `data/originals/` altındaki orijinal dosyalar **asla**
`data/generated/` altındaki AI çıktılarıyla ezilmez. Her medya kaydının
`origin` alanı (`original` / `uploaded` / `ai_generated` / `export`) vardır.

---

## 5. Hızlı Başlangıç

> **Ön koşul:** Docker Desktop kurulu ve çalışıyor olmalıdır.

```bash
# 1) Ortam dosyasını hazırla
cp .env.example .env

# 2) Servisleri ayağa kaldır (postgres, redis, api, web, worker)
docker compose up --build

# 3) İlk kurulumdan sonra veritabanı migration'ları
docker compose exec api alembic upgrade head
```

- Web arayüzü: http://localhost:3000
- API dokümantasyonu: http://localhost:8000/docs
- API sağlık kontrolü: http://localhost:8000/api/v1/health

Yerel ComfyUI kullanılıyorsa Docker'dan `host.docker.internal:8188` üzerinden
erişilir (`.env` içinde `COMFYUI_BASE_URL`).

### Demo verisi (geliştirme)

Arayüzü dolu görmek için gerçek (temizlenebilir) demo kayıtları oluşturabilirsin:

```bash
docker compose exec api python -m scripts.seed_demo          # oluştur
docker compose exec api python -m scripts.seed_demo --reset  # temizle
```

Bu bir sahte dashboard değildir; veritabanına gerçek marka/proje/tur/kampanya/medya
kayıtları ekler ve `--reset` ile tamamen silinebilir.

---

## 6. Geliştirme Aşamaları (özet)

| Faz | Kapsam |
| --- | --- |
| **PHASE 1 — Foundation** | Altyapı, Dashboard, Veritabanı, Brand Intelligence, Asset Library, Proje/Tur yönetimi |
| PHASE 2 — AI Design | Adapter sistemi, brief oluşturucu, görsel üretim, şablonlar, format uyarlama, QC |
| PHASE 3 — Campaign & Catalog | One-Click Campaign, reklam metinleri, sosyal üretim, broşür/katalog, PDF export |
| PHASE 4 — Motion Studio | Storyboard, video sağlayıcıları, sahne üretimi, animasyon, harita animasyonu |
| PHASE 5 — Custom Video Editor | Timeline, track'ler, sahne yöneticisi, ses, metin, geçiş, keyframe, FFmpeg render |

Detaylı faz → görev kırılımı: [`DEVELOPMENT_PLAN.md`](DEVELOPMENT_PLAN.md).

---

## 7. Dokümantasyon

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — teknik mimari, modül iletişimi, riskler
- [`docs/DATABASE_SCHEMA.md`](docs/DATABASE_SCHEMA.md) — veri modeli ve tablolar
- [`docs/DESIGN_LANGUAGE.md`](docs/DESIGN_LANGUAGE.md) — örnek posttan çıkarılan tasarım dili ve caption yapısı
- [`docs/INTEGRATION_CRAFT.md`](docs/INTEGRATION_CRAFT.md) — Crafting Apps (VectorCraft/PhotoCraft…) entegrasyon planı
- [`DEVELOPMENT_PLAN.md`](DEVELOPMENT_PLAN.md) — fazlar ve teknik görevler

---

## 8. Durum

Proje **PHASE 1 — Foundation** aşamasındadır. İlerleme modül modül, her modül
çalışır ve test edilmiş halde teslim edilir.
