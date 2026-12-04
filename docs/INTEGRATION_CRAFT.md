# CRAFT APPS ENTEGRASYON PLANI

ArtCraft **Crafting Apps** ekosisteminin (saf Rust, MIT/Apache-2.0) AI Creative Studio'ya
entegrasyonu. Kararlar: **kaynaktan derle (debrand / markasız)**, **tüm ekosistem**,
**önce plan → sonra Kademe A**.

---

## 1. Amaç

Kendi yazacağımız ağır editörleri (video montaj, vektör, katmanlı görsel, sayfa düzeni)
sıfırdan geliştirmek yerine, olgun açık kaynak Crafting Apps'i sisteme **gömerek** ve
**programatik olarak sürerek** kullanmak. Böylece:

- "Şablonla üretilen tasarımla elle oynama" gerçek bir editörle mümkün olur.
- Video/katalog/PDF gibi karmaşık modüller için hazır motorlara dayanırız.
- Tüm ekosistem aynı konvansiyonu paylaşır (Rust, egui, WASM, MCP/CLI).

---

## 2. Uygulama Envanteri ve Modül Eşlemesi

| App | İş | Bizdeki karşılığı | Öncelik |
| --- | --- | --- | --- |
| **VectorCraft** | Vektör illüstrasyon (Illustrator) | Şablon/poster düzenleme, SVG üretimi | **P1** |
| **PhotoCraft** | Katmanlı görsel düzenleme (Photoshop) | AI/gerçek görsel rötuş, PSD | **P1** |
| **DesignCraft** | Sayfa düzeni / yayıncılık (InDesign) | **Catalog Builder** (broşür/katalog) | **P2** |
| **PdfCraft** | PDF okuma/düzenleme/koruma | PDF çıktı yönetimi, birleştirme | **P2** |
| **FilmCraft** | Video düzenleme, renk, ses | **PHASE 5 Video Editor** karşılığı | **P2** |
| **EffectCraft** | Motion graphics & VFX | PHASE 4 Motion Studio | P3 |
| **SoundCraft** | Ses kayıt/düzenleme | Video seslendirme/müzik | P3 |
| **LightCraft** | Fotoğraf kitaplığı & RAW | Gerçek fotoğraf yönetimi | P3 |
| **DeckCraft** | Sunumlar | PDF sunum alternatifi | P3 |
| **WordCraft** | Kelime işlem | Metin/reklam dokümanı | P4 |
| **FigCraft** | Arayüz tasarımı | (opsiyonel) | P4 |
| **GridCraft** | Hesap tablosu | Fiyat tabloları/kampanya dataları | P4 |
| **TextureCraft** | 3B doku boyama | (opsiyonel) | P4 |
| **CADCraft** | Bilgisayar destekli tasarım | (opsiyonel) | P4 |
| **SolidCraft** | Parametrik 3B CAD (community) | (opsiyonel) | P4 |
| **Craft Anything** | Araç inceleme | Referans/öğrenme | — |

> P1 = ilk; P2 = katalog/PDF/video için kritik; sonrası sıralı.

---

## 3. Mimari — Üç Katman

```
                         AI Creative Studio
   ┌───────────────────────────────────────────────────────────────┐
   │  web (Next.js)                                                 │
   │   /editors            → Editör hub'ı (kartlar)                 │
   │   /editors/<app>      → CraftEditorFrame (iframe + ince bar)   │
   └───────────────┬───────────────────────────────┬───────────────┘
                   │ iframe (cross-origin OK)       │ REST/upload
         ┌─────────▼──────────┐          ┌──────────▼─────────────┐
         │ craft-web (nginx)  │          │ api (FastAPI)          │
         │  /craft/vectorcraft│          │  media_files / designs │
         │  /craft/photocraft │          └──────────┬─────────────┘
         │  /craft/designcraft│                     │
         └────────────────────┘          ┌──────────▼─────────────┐
                                         │ worker (Celery)        │
   KATMAN A: Web embed (WASM)            │  craft-cli headless    │
   KATMAN B: Headless CLI/MCP  ◄────────-│  vectorcraft-cli run…  │
   KATMAN C: Dosya köprüsü              │  photocraft-cli batch… │
                                         └────────────────────────┘
```

### Katman A — Web embed (WASM)
- Her app, release/Trunk ile **statik site** olarak derlenir; bir nginx konteyneri (veya
  Next.js `public/`) altında **path prefix** ile servis edilir (`/craft/<app>/`).
- Bizim Next.js arayüzünde **iframe** ile gömülür (cross-origin çalışır).
- iframe kuralları: `allow="fullscreen; clipboard-read; clipboard-write"`,
  `sandbox` gerekirse `allow-scripts allow-same-origin allow-downloads allow-popups`.
  `X-Frame-Options: DENY` ve kısıtlayıcı `frame-ancestors` **yok**.
- Renderer: WebGPU → yoksa WebGL2; `?webgl` / `?cpu` bayrakları desteklenir.
- Dosya G/Ç **tarayıcı tabanlı**: Aç = dosya seçici, Kaydet/Dışa = indirme. Sunucu tarafı
  belge deposu yok. (Bu, otomasyonu Katman B'ye taşımamızın nedeni.)
- Fontlar: `fonts/manifest.txt` ile eklenebilir (Türkçe/₺ için ek fontlar ekleriz).

### Katman B — Headless CLI / MCP (worker)
- `vectorcraft-cli run --in X --export out.pdf|svg|png` → şablon/poster ihracı, PDF üretimi.
- `photocraft-cli run ... --cmd ... --out ...` ve `photocraft-cli batch --actions ...` →
  görsellere toplu aksiyon (renk/ölçek/format).
- MCP sunucusu → ajanlar (brief→tasarım) editörü tıpkı insan gibi sürebilir.
- Bu işler `ai_jobs` + Celery ile yürütülür (mevcut altyapı).

### Katman C — Dosya köprüsü (format interchange)
- Bizim tasarımları, editörde açılabilecek formatlarda üretiriz: **SVG** (VectorCraft),
  **PSD/PNG** (PhotoCraft).
- İleri aşama: `.vectorcraft` (JSON) veya DesignCraft/DeckCraft belge formatı üretip
  doğrudan açılabilir şablon sağlamak; düzenlenen dosyayı **geri içe alıp** kütüphaneye
  kaydetmek.
- Her içe alma `media_files` (origin=`uploaded`/`composed`) + `designs` ile izlenir.

---

## 4. Build & Debrand Pipeline

**Ortak konvansiyon:** hepsi saf Rust + egui + Trunk (web) + `craft-libs`/`craft-fonts`/
`craft-i18n` paylaşımlı kaynakları kullanır.

### 4.1 Konum ve yapı
```
tooling/craft/
  build.sh                 # parametrik: app adı, hedef (web|cli), sürüm
  debrand.py               # marka/isim/ikon temizleme
  apps.yaml                # her app: repo, hedefler, ikon, isim eşlemesi
  patches/                 # app başına yama (isim/ikon/logo)
vendor/craft/              # klonlanan kaynaklar (gitignore)
dist/craft-web/<app>/      # üretilen statik siteler
dist/craft-cli/<app>/      # üretilen CLI binary'leri (linux)
```

### 4.2 Build adımları (app başına)
1. `git clone` (pinli commit/tag) → `vendor/craft/<app>`.
2. **Debrand**: `docs/brand/*` kaldır; app adı/ikon/pencere başlığı/About ve i18n
   stringlerindeki "ArtCraft/VectorCraft/PhotoCraft…" → nötr/özel ad; `LICENSE-MIT`,
   `LICENSE-APACHE`, `NOTICE` **korunur** (lisans gereği).
3. **Web build**: `cargo xtask bundle` benzeri / `trunk build --release`
   (veya repo kökündeki web `Dockerfile`). Çıktı `dist/craft-web/<app>/`.
4. **CLI build**: `cargo build --release -p <app>-cli` (hedef: Linux amd64, worker için).
5. Çıktıyı konteynere kopyala.

### 4.3 Servis (docker-compose)
- **craft-web** servisi: nginx; `dist/craft-web/*` mount edilir; `/craft/<app>/` path'leri.
  Doğru başlıklar: `.wasm` = `application/wasm`, hashli parçalar `immutable`,
  `index.html`/`js`/`parts.txt` `no-cache`. (COOP/COEP gerekmez.)
- **worker** imajına CLI binary'leri eklenir (`dist/craft-cli/*` → PATH).

### 4.4 Kaynak gereksinimleri (gerçekçi)
- İlk Rust/Wasm derlemesi **ağırdır**: çok sayıda bağımlılık + LTO; app başına **onlarca
  dakika**, yüksek RAM. Container'a yeterli RAM/swap verilmeli (SIGKILL = RAM yetersiz).
- Cargo registry/target **cache'lenmeli** (tekrar derlemeler hızlı olsun).
- 16 app'in tamamını bir kerede derlemek gerçekçi değil → **P1 ile başla**, sıralı ekle.

---

## 5. UX / Bilgi Mimarisi — Editörler pipeline'a DOKUNMUŞ (ada değil)

İlke: Crafting Apps **ayrı bir "Editörler" adası değil**, boru hattının bir yeteneğidir.
Editör **her zaman bir varlık bağlamında** açılır ve çıktısı **aynı kütüphaneye yeni
sürüm** olarak döner. Kullanıcı "modül değiştirdiğini" hissetmez; aynı akışın içinde
düzenler.

### 5.1 Navigasyon (domain odaklı, ada yok)
```
Kontrol      Dashboard
Marka        Brand Intelligence
Üretim       Projeler & Turlar · Tasarım Stüdyosu · Tasarımlar
Kitaplık     Medya  (birleşik varlık merkezi)
```
Ayrı bir "Editörler" bölümü **yoktur**. Editör, ihtiyaç anında çağrılır.

### 5.2 Bağlamsal "burada düzenle" (her yerde)
- **Medya** (görsel): "Studio Photo'da düzenle"
- **Tasarım**: "Vektörde düzenle" (SVG export → Studio Vector) · "Görselde düzenle"
- **Marka varlığı** (logo): "Vektörde düzenle"
- **Proje**: "DesignCraft'ta katalog sayfası" (ileri aşama)

### 5.3 Çalışma alanı (workspace) — pipeline'a ait
- Tam ekran **çalışma alanı**; üstte **ince, bağlamsal bar** (`CraftWorkspace`):
  - nereden gelindiği ("← Tasarımlar / <ad>"),
  - **1) Kaynağı indir** (varlığı hatırlar),
  - **2) Bitirince "İçe al ve kaydet"** → `media_files`'a yeni **sürüm** + `versions` +
    (opsiyonel) onay akışına düşer,
  - "Kütüphaneye git".
- Editör çıktısı **pipeline'ın parçası** olur: galerilerde, sürümlerde, onaylarda görünür.
  Ayrı bir "export dosyası" değildir.

### 5.4 Tek varlık merkezi: Medya (`/media`)
- Tüm görseller, AI çıktıları ve tasarımlar tek ızgarada; her kartta bağlamsal editör
  eylemleri. Kütüphane **tek doğruluk kaynağıdır**.

### 5.5 Sınır (dürüst not, çözümüyle)
- Web gömmede tarayıcı, dosyayı editöre **otomatik enjekte** edemez (dosya seçici).
  Bunu sorunsuz hissettirmek için: kaynak varlık indirilebilir + dönüş "İçe al" ile tek
  akışa bağlanır. Enjeksiyonsuz tam otomasyon **Katman B (CLI/MCP)** ile olur ve arka
  planda `ai_jobs` olarak yürür.

---

## 6. Kademelendirme

### Kademe A — Web gömme (P1: VectorCraft + PhotoCraft)
- [ ] `tooling/craft/` (build.sh, debrand.py, apps.yaml) iskeleti
- [ ] VectorCraft + PhotoCraft **kaynaktan derle + debrand** (web)
- [ ] `craft-web` nginx servisi + docker-compose
- [ ] `CraftEditorFrame` bileşeni + `/editors` hub + `/editors/<app>`
- [ ] Sidebar gruplandırma + bağlamsal butonlar (media/design)
- [ ] Doğrulama: iframe'de açılış, dosya açma/kaydetme, geri içe alma (media_files)
- **Çıkış:** P1 iki editör, tarayıcıdan sorunsuz açılıp kaydediyor.

### Kademe B — Headless CLI/MCP (worker)
- [ ] CLI binary'leri worker imajına; `ai_jobs` entegrasyonu
- [ ] Uçlar: `POST …/designs/{id}/export.svg|pdf`, `POST …/media/{id}/actions`
- [ ] MCP sunucusu kaydı (opsiyonel, ajanlar için)

### Kademe C — Dosya köprüsü
- [ ] Tasarım → SVG/PSD üretimi; `.vectorcraft`/DesignCraft formatı (ileri)
- [ ] Düzenlenen dosyayı geri içe alma akışı + sürüm kaydı

### Kademe D — Yol haritası değişimi (stratejik)
- [ ] Phase 5 (video) → **FilmCraft**; Catalog/PDF → **DesignCraft + PdfCraft**
- [ ] Motion → **EffectCraft**; ses → **SoundCraft**
- [ ] Planın ilgili modüllerini bu app'lerle revize et

---

## 7. Riskler

| Risk | Etki | Önlem |
| --- | --- | --- |
| Kaynaktan derleme ağır/uzun | Gecikme | Cache, P1 ile başla, sıralı ekle |
| Debrand (i18n/ikon/isim) dağınık | İş yükü | Otomatik yama + app başına kontrol |
| Web'de otomatik dosya enjeksiyonu yok | Otomasyon sınırı | Katman B (CLI/MCP) |
| Alpha durumda araçlar | Beklenmedik hatalar | P1'de doğrula, düşük bağımlılıkla başla |
| RAM yetersizliği (LTO) | Derleme çöker | Builder RAM/swap; `CARGO_BUILD_JOBS` ayarı |
| Marka hukuku | Yasal | Trademark'ları kaldır; NOTICE/lisans koru |

---

## 8. Lisans ve Marka

- Kod: **MIT OR Apache-2.0** → ticari/özel kullanım serbest; `LICENSE-*` ve `NOTICE` korunur.
- **"ArtCraft" adı, wordmark ve logoları lisans dışıdır.** Fork/uyarlamalarda kaldırılmalı,
  yerine kendi markamız konur. (Bu yüzden debrand zorunlu.)
- Bundle fontlar kendi açık lisanslarına tabidir (ör. SIL OFL).

---

## 9. Sıradaki Adım

Kullanıcı onayıyla **Kademe A** başlar: P1 (VectorCraft + PhotoCraft) web build + debrand +
`craft-web` servisi + `/editors` arayüzü. Bu plandan sonra kod üretimine geçilir.
