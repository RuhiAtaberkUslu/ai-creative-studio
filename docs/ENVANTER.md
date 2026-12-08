# ENVANTER — AI CREATIVE STUDIO

> Bu dosya, **mevcut kodun gerçek durumunu** listeler. Uydurma özellik yok; yalnızca
> repoda/çalışan API'de olan şeyler. Güncelleme: 2026-12-08 · commit `3899266`.

---

## 0) Sistem nedir
Özel, modüler **AI turizm kreatif platformu** (Erova Travel → SaaS hedefi).
Brief'ten katmanlı tasarım + motion video + onay + (kapalı) yayın + istatistik akışı.

**Teknoloji:** Next.js 16.5 (App Router, React 19) · FastAPI (Python) · PostgreSQL ·
Redis/Celery (+beat) · FFmpeg · ComfyUI (yerel görsel) · Ollama (yerel metin/görü) ·
OpenRouter (bulut, video — kapalı) · VectorCraft (katmanlı editör).
**Çalıştırma:** Docker Compose (api, worker, beat, web, postgres, redis, craft-web).

---

## 1) Mimari katmanlar
- **Sağlayıcı katmanı** (`app/providers/`): metin, görsel, video, görü. Anahtar yoksa
  "not configured" döner, sahte çıktı üretmez.
- **Servis katmanı** (`app/services/`): brief, tasarım, caption, motion, QC, onay,
  yayın, istatistik, marka hafızası, agent orkestrasyonu…
- **Veri katmanı** (`app/models/`, 22 tablo).
- **API katmanı** (`app/api/v1/`, **96 uç**).
- **Zamanlanmış işler** (Celery beat + worker).
- **Arayüz** (18 sayfa + 32 bileşen).

---

## 2) Çalışan sağlayıcılar / durum

| Alan | Sağlayıcı | Durum (şu an) |
|---|---|---|
| Metin | `ollama` (yerel `qwen3:30b`) · `openrouter` (bulut) | ✅ Ollama aktif |
| Görü (vision) | `ollama` (`qwen2.5vl:7b`) | ✅ aktif (marka çıkarımı) |
| Görsel | `comfyui` (yerel) | ✅ aktif (`COMFYUI_ENABLED=true`) |
| Video | `openrouter` (Veo) | ⛔ **KAPALI** (`VIDEO_ENABLED=false`) |
| Yayın | `upload-post` (önerilen) · `meta` (yedek) | ⚙️ test profili bağlı; **ana anahtar** kontrollü |
| İstatistik | `upload-post` (salt-okuma) | ✅ aktif (`ANALYTICS_ENABLED=true`) |

---

## 3) Özellikler (yetenek listesi)

### İçerik üretimi
- **Brief üretimi** (LLM; `think` modu) — kampanya → yapılandırılmış brief.
- **Görsel üretimi** — ComfyUI iş akışları (`realvis_xl_txt2img`), arka plan = gerçek + AI karışımı.
- **Katmanlı tasarım** — PNG + **SVG** + **ORA** (Photoshop/vektör/editörde düzenlenebilir).
- **Şablon & tema** — çok formatlı (post/story/reel kapağı/reklam), format uyarlama.
- **Caption** — deterministik (gerçek veriden; telefon, çıkış şehirleri, hitap sen/siz).
- **QC / ön kontrol** — tasarım kalite kontrol ucu.
- **Motion video (Reels)** — storyboard → sahneler → gerçek MP4 (1080×1920), kapanış kartı.
- **One-Click** — kampanyadan uçtan uca üretim (tek çağrı).
- **"Yeniden üret"** — tasarım/versiyon varyantı.

### Marka
- **Marka kaydı** + **varlıklar** (logo/renk/foto arşivi), birincil varlık.
- **Marka rehberi** (renk/font/logo/tipografi/ton).
- **Marka hafızası** — beğeni/ret/içgörü/rehber notları (prompt'a kontrollü girer).
- **Marka sesi profili** (tone/özet/yap-yapma; draft→approved editör).
- **Referanstan marka çıkarımı** — Instagram + site → ses/kimlik taslağı (yerel vision).

### Agent / orkestrasyon
- **Hibrit planlama** — LLM plan + kod doğrulama + 1 onarım turu (dry-run başlangıç).
- **İcra** — plana göre tasarım/video/caption üretip onaya gönderir.
- **Haftalık planlama** (beat; `AGENT_WEEKLY_ENABLED` — şu an kapalı).

### Onay yaşam döngüsü
- **Durumlar:** in_review → changes_requested → approved → scheduled → published/failed.
- **Aksiyonlar:** onayla / reddet / **düz dille değişiklik iste** / yeniden gönder / zamanla / yayınla.

### Yayın (kontrollü)
- **Upload-Post** (Meta app/Page/app review **gerekmez**; dosya doğrudan yüklenir).
- **Meta Graph** yedeği (container → media_publish).
- **Kill-switch:** `PUBLISHING_ENABLED` (varsayılan **kapalı**) + **canlı hesap koruması**
  (`PUBLISHING_TEST_USER` dolu iken farklı profil → `403 publishing_live_blocked`).
- **Zamanlayıcı:** her 5 dk (`publish_due`), yalnız bayrak açıkken.

### İstatistik / Öğrenme (Faz 2)
- **Per-post metrik toplayıcı** (salt-okuma): beğeni, yorum, erişim, görüntüleme, gösterim,
  kaydetme, paylaşım, etkileşim, profil ziyareti (+ Instagram gönderi linki).
- **Hesap özeti** (toplam görüntüleme/gösterim).
- **Panel** `/analytics` + "Metrikleri yenile".
- **Öğrenme:** gerçek metrikten (etkileşim > 0) marka hafızasına içgörü; `brand_context`'e girer.
- **Zamanlanmış toplama:** her 6 saat (`analytics-collect`).

### Kurulum & altyapı
- **Kurulum sihirbazı** `/setup` (işletme/site/Instagram) + **Erova seed**.
- **Çok-kiracılı** (tenant) temeli; sağlayıcı seçimi kiracı bazlı.
- **Sağlayıcı sağlık kontrolleri** (`/providers/status`).
- **İş kuyruğu** (`/jobs`) + audit log.

### Gelişmiş / editör
- **VectorCraft** (katmanlı tasarım editörü) — `/studio`, `/workspace/[app]`.
- **Medya kitaplığı** — yükleme, thumbnail, silme, IG JPEG dönüşümü.

---

## 4) Akışlar (uçtan uca)

1. **Kurulum:** `/setup` → işletme+site+IG → marka oluştur → (opsiyonel) seed/çıkarım → marka sesi onayı.
2. **İçerik:** proje+tur oluştur → brief → (görsel üret) → tasarım render (katmanlı) → QC → onaya gönder.
3. **One-Click:** kampanya → tek çağrıyla brief+görsel+tasarım+caption → onay.
4. **Video:** storyboard → sahne üretimi → motion render → MP4 → onay.
5. **Agent:** run oluştur → plan (dry-run) → icra → kalemler onaya düşer.
6. **Onay:** onayla/değişiklik iste/zamanla → (kapalı) yayına hazır.
7. **Yayın:** (kill-switch açık + test profili) JPEG/REELS → Instagram; sonuç `meta`'da.
8. **İstatistik:** yayın sonrası `request_id` ile metrik topla → snapshot → panel + hafıza içgörüsü.

---

## 5) API uçları (96 · gruplu)

- **health (1):** `/health`
- **tenants (5):** CRUD + default
- **brands (16):** CRUD, assets, guideline, memory, voice, references
- **projects (24):** proje/tur/kampanya CRUD; brief, caption, one-click, render,
  images/generate, videos/storyboard, versions
- **templates (5):** liste, formatlar, seed, preview (png)
- **designs (5):** liste/detay, qc, regenerate, delete
- **videos (4):** liste/detay, scene patch, render
- **media (7):** upload, liste/detay, content, thumbnail, ig.jpg, delete
- **approvals (11):** submit, approve/reject/request-changes/resubmit/schedule/publish/publish-meta/fail
- **agent (5):** runs CRUD, plan, execute
- **calendar (1), dashboard (1), providers (2), jobs (2), setup (2)**
- **analytics (4):** summary, approvals/{id}, collect, collect-due

---

## 6) Veri modeli (22 tablo)
agents: `agent_runs` · `ai_jobs` · `ai_usage` · `approvals` · `audit_logs` · `versions`
içerik: `designs` · `videos` · `media_files` · `export_jobs` · `templates`
proje: `projects` · `tours` · `campaigns` · `calendar_items`
marka: `brands` · `brand_assets` · `brand_guidelines` · `brand_memory_items` · `brand_voice_profiles`
platform: `tenants` · `performance_snapshots`
**Alembic head:** `k8f9a0b1c2d3`

---

## 7) Zamanlanmış görevler (Celery beat)
| Görev | Sıklık | Koşul |
|---|---|---|
| `agent.weekly_planning` | Pazartesi 09:00 | `AGENT_WEEKLY_ENABLED` (kapalı) |
| `publishing.publish_due` | 5 dk | `PUBLISHING_ENABLED` (test profili açık) |
| `analytics.collect_due` | 6 saat | `ANALYTICS_ENABLED=true` |

Ayrıca kuyruk görevleri: brief, imagegen, storyboard, motion, oneclick, brand_extract,
agent plan/execute (worker).

---

## 8) Arayüz (18 sayfa + 32 bileşen)
**Sayfalar:** Panel `/` · Kurulum `/setup` · İçerik Stüdyosu `/content` · Takvim `/calendar` ·
Onaylar `/approvals` · **İstatistik `/analytics`** · Marka `/brands`,`/brands/[id]` ·
Medya `/media` · Projeler `/projects`,`/projects/[id]` · Tasarımlar `/designs`,`/designs/[id]` ·
Videolar `/videos`,`/videos/[id]` · Tasarım Stüdyosu `/studio` · Yönetici `/admin` · `/workspace/[app]`.

**Öne çıkan bileşenler:** `agent-panel`, `analytics-refresh`, `approval-actions`,
`setup-wizard`, `brand-voice-editor`, `brand-reference-extractor`, `image-generator`,
`motion-render-button`, `scene-controls`, `preview-drawer`, `craft-workspace`, `studio-sidebar`.

---

## 9) Yapılandırma bayrakları (şu anki durum)

| Bayrak | Varsayılan | Şu an | Anlam |
|---|---|---|---|
| `AUTH_ENABLED` | false | false | yalnız localhost |
| `COMFYUI_ENABLED` | true | true | yerel görsel üretimi |
| `VIDEO_ENABLED` | **false** | false | bulut video (Veo) |
| `COST_TRACKING_ENABLED` | true | true | maliyet takibi |
| `AGENT_WEEKLY_ENABLED` | false | false | haftalık otomatik planlama |
| `AGENT_REEL_GENERATE_SCENES` | true | true | reel: sahne başına AI görsel |
| `BRIEF_THINK` | true | true | brief düşünme modu |
| `META_ENABLED` | false | false | Meta yayın yedeği |
| `PUBLISHING_ENABLED` | **false** | **true (yalnız test)** | yayın ana anahtarı |
| `PUBLISHING_TEST_USER` | "" | `test_prof` | canlı profil koruması |
| `ANALYTICS_ENABLED` | true | true | salt-okuma metrik toplama |

---

## 10) Bilinçli KISITLAR / korumalar
- ⛔ **Canlı Erova IG** (`erovatravel`) **korunuyor**: `PUBLISHING_TEST_USER` dolu iken
  başka profil → `403 publishing_live_blocked`. Kural kök `AGENTS.md`'de.
- ⛔ **Video üretimi kapalı** (`VIDEO_ENABLED=false`).
- ⛔ **Veo/OpenRouter video** kimliği boş (kullanılmıyor).
- ⛔ **`META_ENABLED=false`**; Meta yolu yalnız yedek.
- 🔎 İstatistik **salt-okuma**; hiçbir yazma çağrısı yapmaz.
- 🚫 Anahtar yoksa sağlayıcı "not configured"; **sahte çıktı üretilmez**.

---

## 11) Durum özeti
- **Bitti:** Faz 0 düzeltmeleri · P1 kiracı · P2 metin · P3 hafıza · P4 onay ·
  Agent (plan+icra+gerçek Reels) · P5 takvim · P6a/P6b · P7 kurulum+marka çıkarımı+ses ·
  P8 yayın (Upload-Post, **test profilinde gerçek post doğrulandı**) · **Faz 2 F2a/F2b**
  (istatistik paneli + hafıza içgörüsü).
- **Kısmi:** F2c (içgörüler `brand_context`'te; plan entegrasyonu derinleştirilebilir).
- **Kalan:** Faz 3 SaaS (tenant izolasyonu, faturalama, Meta App Review, yönetim paneli) ·
  UI cila U3/U4 · Track 7 AI Düzen Üreticisi (en sona).

---

## 12) Sonra eklenenler (güncelleme)
- **Faz A (agentic):** M1 beyin çekirdeği (`account_strategies`, `agent_decisions`,
  algılama, gerekçeli plan, `/strategy`, `/agent/decisions`, `/agent` Kontrol Odası) ·
  M2 İçerik Direktörü (L0/L1/L2, `POST /agent/direct`, günlük beat).
- **Faz B (sohbet):** B1 chat çekirdeği (`chat_sessions`, `chat_messages`, tool-calling,
  `/api/v1/chat`, `/chat`, `tools_registry`, `services/holidays` — Nager.Date) ·
  B2 sohbetten aksiyon (toplu onay `/approvals/bulk-approve`, revizyon/yayınlanmasın,
  ek istek `content_requests` + `/api/v1/requests`, plan düzenleme `remove_plan_task`).
- Yeni API grupları: `strategy`, `agent`, `analytics`, `chat`, `requests`.
- Yeni tablolar: `account_strategies`, `agent_decisions`, `chat_sessions`, `chat_messages`,
  `content_requests`, `performance_snapshots`.


## 13) DE-AGENTIFY (2026-12-08) — güncel durum
**Yön değişikliği:** agentic tamamen KALDIRILDI; sistem **manuel araç** oldu
(tek operatör, çoklu firma = tenant hafıza ayrımı korunur; SaaS yok).

- **Silinenler:** agent (orkestratör/direktör/planner/decisions/tools_registry),
  strateji/otonomi, öz-değerlendirme, araç çağıran chatbot, otomatik topluluk
  cevabı + triyaj otomatiği, öğrenme ağırlıkları, SaaS izleri; tablolar
  `agent_runs`/`agent_decisions`/`account_strategies` düşürüldü (migration
  q3d4e5f6a7b8). `calendar_items.agent_run_id/task_index` kaldırıldı.
- **Yeni manuel yüzeyler:** `/produce` (tur şablonu + **ek prompt** + opsiyonel
  AI hero → tasarım → onaya), takvim **sürükle-bırak** (öğe taşıma PATCH
  `/calendar/{id}` + kitaplıktan gün bırakma POST `/calendar`), `/community`
  (yorum/DM: **AI taslak** → insan düzenler/onaylar → gönder (kapılı)),
  `/chat` (tavsiye sohbeti, **işlem yapmaz**).
- **AI kalır:** üretimde ek prompt + ComfyUI hero (insan yasağı), topluluk AI
  taslağı, tavsiye sohbeti, kurulum/marka çıkarımı, istatistik toplayıcı.
- **Korunanlar:** onay yaşam döngüsü + yayın kill-switch, tenant, katmanlı
  çıktı, istatistik. Testler: 121 yeşil.
