# UYGULAMA PLANI — AI Creative Studio (manuel sosyal medya aracı)

Bu dosya, `YOL_HARITASI.md` (ürün planı) ile fiilî kodun tek haritasıdır:
**neyi yaptık**, **ne kaldı**, **hangi sırayla**, **hangi kararlar gerekli**.
Boyutlar: S (küçük) · M (orta) · L (büyük). Her parça: test + gerçek doğrulama + commit.

İlkeler (değişmez): uydurma veri yok · **onaysız yayın yok** · anahtarlar yalnızca
ortam/kasada · sağlayıcı seçimi yöneticide · ücretli test yalnızca açık onayla ve sonda.

---

## A. TAMAMLANDANLAR ✅

**Temel platform (Faz 1 altyapı)**
- FastAPI + SQLAlchemy + Celery + Postgres/Redis + Next.js; Docker yığını; migration (alembic).
- Provider deseni: metin (Ollama, OpenRouter), görsel (ComfyUI), video (OpenRouter, kapalı).
- Marka/tur/kampanya/medya/proje modelleri + API + panel.

**İçerik üretimi**
- Brief (Ollama, JSON), storyboard (Ollama, JSON), görsel üretimi (ComfyUI RealVisXL).
- Şablon/tema motoru (11 tema), format uyarlama (4:5, 1:1, 9:16, 16:9), QC.
- Katmanlı çıktılar: PNG + katmanlı SVG + ORA.
- Motion Studio: kinetik tipografi, geçişler, karışık medya, haritasız, marka kartları.
- Tek-Tıkla Kampanya; deterministik caption.
- VectorCraft editörü (katmanlı SVG/ORA düzenleme) canlı.

**Faz 0 (düzeltmeler — roadmap)**
- Facts serializer (düz metin, `repr` yok) · gün/gece düzeltmesi · koşullu caption emojisi.
- Veo kapalı (`VIDEO_ENABLED=false`) + ai_video hatası loglanır.
- Ollama: `format(json)`, `num_ctx`, `top_p`, `top_k`.
- Hero promptundan Türkçe ad çıkarıldı · `camera_movement` bağlandı · `scene.request` + "auto" arşiv.

**Faz 1 (Erova MVP — kısmi)**
- **P1** Çok kiracılı + marka iskeleti (`tenants`, `tenant_id`, `/tenants`).
- **P2** OpenRouter metin + kiracı bazlı sağlayıcı seçimi.
- **P3** Marka hafızası + ses profili + prompt entegrasyonu.
- **P4** Onay yaşam döngüsü (durum makinesi) + revizyon + marka hafızasına like/reject.
- **Agent P1** Dry-run planlayıcı (HİBRİT: LLM plan + kod doğrulama + 1 onarım turu) + beat.
- **Agent P2** Araç kayıt defteri + icra (ACT): tasarım/caption → onaya gönder.
- **P5** İçerik takvimi (kendini doldurma) + otomatik şablon seçimi (`/calendar`).
- **P6a** Agent `reel` → 9:16 Reels kapağı.
- **UI** Sade menü + İçerik Stüdyosu (`/content`) + Yönetici (`/admin`) + onay görseli.

---

## B. KALAN İŞLER

### Track 1 — İçerik üretimi derinleştirme
| ID | İş | Boyut | Bağımlılık | Not |
|---|---|---|---|---|
| P6b | **Gerçek Reels videosu**: reel → storyboard → motion MP4 → onay | M | Agent P2, Motion | ✅ TAMAMLANDI — zengin mod (`generate_scenes=true`); gerçek MP4 (1080×1920) onaya gider |
| P6c | Poster **cila**: Erova poster düzenini bire bir (rozet/şerit) | S–M | — | İsteğe bağlı |
| P6d | **Çıktı yönetimi**: tasarım detayında "yeniden üret", versiyon | S | UI | |

### Track 2 — Kurulum & marka çıkarımı (P7)
| ID | İş | Boyut | Bağımlılık | Not |
|---|---|---|---|---|
| P7a | **Kurulum sihirbazı** (düz dil: işletme, site, Instagram) | M | P1 | ✅ TAMAMLANDI (`/setup`) |
| P7b | **Otomatik marka çıkarımı** (Instagram + site → ses profili taslağı) | L | P7a, P3 | Erişim kısıtlı; **yedek: Erova seed**; kişi adı yok |
| P7c | **Erova seed** içe aktarma (marka hafızası yedeği) | S | P3 | ✅ TAMAMLANDI (`POST /setup/seed`) |
| P7d | Çıkarım özeti onayı (kabul/düzelt) — marka sesi editörü | M | P7b | ✅ TAMAMLANDI (Marka sesi editörü: onayla/taslak) |

### Track 3 — Yayın (P8)
| ID | İş | Boyut | Bağımlılık | Not |
|---|---|---|---|---|
| P8a | **Meta Graph API** yayın servisi (container → publish) | L | P4 | ⛔ **KAPALI** — Erova IG canlı; `PUBLISHING_ENABLED=false`. Yalnızca açık onayla. (Upload-Post yolu hazır, o da kapalı.) |
| P8b | **Herkese açık medya depolama** (imzalı/güvenli URL) | M | S3/benzeri | Seçim gerekli |
| P8c | **Zamanlayıcı** (Celery beat; scheduled → publish) | M | P8a | Onaylıysa yayın |
| P8d | Kota/hata yönetimi + düz dilde durum | M | P8a | |

### Track 4 — Öğrenme (Faz 2)
| ID | İş | Boyut | Bağımlılık | Not |
|---|---|---|---|---|
| F2a | **Insights toplayıcı** (`performance_snapshots`) | M | P8a | ✅ TAMAMLANDI — Upload-Post salt-okuma; per-post metrik + hesap özeti; `/analytics` paneli; Celery beat (6 saat) |
| F2b | **Hafıza güncelleme** (beğeni/ret + insights → ağırlık) | M | P3, F2a | ✅ (insights→hafıza: etkileşim>0 ise gerçek metrikten içgörü; beğeni/ret zaten P3'te) |
| F2c | **Prompt/plan entegrasyonu** (en iyi/kötü örnekler, kontrollü) | S–M | F2b | ◐ Kısmî — içgörüler `brand_context`'e eklendi (brief/üretimi besler) |

### Track 6 — UI cila
| ID | İş | Boyut | Bağımlılık | Not |
|---|---|---|---|---|
| U1 | Takvim: aylık ızgara + güne tıkla + önizleme/drawer | M | P5 | ✅ TAMAMLANDI (ajanda/sürükle-bırak kaldı) |
| U2 | Tasarım detayı: önizleme, etiketler, yeniden üret | M | P4 | ✅ TAMAMLANDI |
| U3 | Mobil/erişilebilirlik + boş durumlar + tutarlı dil | M | — | |
| U4 | İçerik Stüdyosu: adım adım sihirbaz hissi, ilerleme | S–M | — | |

### Track 7 — AI Düzen Üreticisi (şema tabanlı) — EN SONA
**Karar:** AI, **hem post hem video** için **yeni düzen** üretir; **izinli bloklarla serbest**
(güvenli alan + WCAG kontrast + 3 hiyerarşi + taşma kurallarına zorunlu). Metni **motor**
basar; gerçekler yalnızca tur verisinden (facts). Geçersizse **hazır şablona düşer**.

| ID | İş | Boyut | Bağımlılık | Not |
|---|---|---|---|---|
| AL1 | Düzen şeması + doğrulayıcı (izinli öğeler, güvenli alan, kontrast, taşma) | M | P6 | |
| AL2 | LLM "düzen tasarımcısı" (post): marka+brief → düzen JSON → 1 düzeltme turu | M | AL1 | |
| AL3 | `template_render` gelen düzeni çizer (PNG + katmanlı SVG/ORA) | M | AL1 | VectorCraft’ta düzenlenebilir |
| AL4 | Video kompozisyon üretimi (öğe yerleşimi + varyant + geçiş) → motion | M | AL1 | |
| AL5 | Fallback (geçersizse hazır şablon) + QC bağlantısı | S | AL3 | |
| AL6 | UI: "AI düzen" anahtarı + sonuç önizleme | S–M | AL3 | |

---

### Track 8 — Agentic Döngü (Faz A) — BEYİN
**Amaç:** Ajanı "tek-atışlık görev üretici"ten **döngüsel yönetici**ye çevirmek:
algıla → karar ver (gerekçeli) → uygula → değerlendir → öğren → tekrar. Kalıcı
strateji + gözetim + olay tetikleme + otonomi seviyeleri (yayın hep kapılı).

| ID | İş | Boyut | Bağımlılık | Not |
|---|---|---|---|---|
| A1 | **Beyin çekirdeği**: `account_strategies` + `agent_decisions` + algılama + gerekçeli plan | M | P3, F2a | ✅ TAMAMLANDI — `/strategy`, `/agent/decisions`, `/agent` Kontrol Odası (M1) |
| A2 | **İçerik Direktörü**: günlük beat döngüsü (perceive→decide→act), kapalı döngü | L | A1 | ✅ TAMAMLANDI — `director` (L0/L1/L2), `POST /agent/direct`, günlük beat (`AGENT_DIRECTOR_ENABLED`) |
| A3 | **Analist + Öğrenme**: yayın sonrası 24s/72s/7g skor → ağırlık güncelle | L | F2a, A1 | M3 |
| A4 | **Olay tetikleme**: yeni tur / tarih yaklaştı / performans düştü / boş takvim | M | A1 | M4 |
| A5 | **Kontrol Odası (tam)**: sıradaki aksiyonlar, KPI trendi, öğrendikleri | M | A1, A3 | M5 |
| A6 | **Otonomi L1/L2** uygulaması (üret/zamanla; yayın kapılı) | M | A2 | M6 |
### Track 9 — Sohbet/Asistan (Faz B) — ÇEKİRDEK
**Amaç:** Müşterinin doğal dille konuştuğu **chatbot**, yazdığımız tüm modülleri
**araç (tool)** olarak kullanır. Sohbetten çıkmadan göster/onayla/ekle. Oturumlar
**senkron** (kanonik durum ortak). Gizli döngü: mesaj → LLM(tool-calling) → araç → gerçek sonuç → cevap + **inline kartlar**.

| ID | İş | Boyut | Bağımlılık | Not |
|---|---|---|---|---|
| B1 | **Chat çekirdeği**: session/message + tool-calling (Ollama/OpenRouter) + araç defteri + sohbet ekranı | L | A1 | ✅ TAMAMLANDI — `/chat`, `tools_registry`, `/api/v1/chat`; inline: durum/onay/özel günler/kararlar/plan |
| B2 | **Inline aksiyonlar (tam)**: planı sohbetten düzenle, toplu onay, "değiştir/yayınlanmasın", revizyon kutusu, ek istek formu | M | B1 | ✅ TAMAMLANDI — toplu onay (`/approvals/bulk-approve`), değiştir/yayınlanmasın, revizyon, ek istek (`ContentRequest`) + `/api/v1/requests`; plan düzenleme sohbetten (`remove_plan_task`) |
| B3 | **Toplantı/oturum**: gündem + sözel durum özeti + briefing dosyası; kararları hafızaya | M | B1, A1 | |
| B4 | **Ses kaydı → transcript** (Whisper; yerel) | S–M | B1 | sonraya bırakıldı |
| B5 | **E-posta bildirimleri** (durum/briefing) | S | B1 | |
| B6 | **Topluluk/DM yönetimi** (yorum/DM → **insan onaylı taslak**) | M | B1 | önce test hesabı; yazma kapılı |
| B7 | **Çok-kiracılı** asistan (her müşterinin kendi oturumu/planı) | M | B1 | SaaS çekirdeği |

---

## C. ÖNERİLEN UYGULAMA SIRASI
0. **Track 0** (P0a–P0f): karar kaynaklı küçük işler (telefon, hitap, çıkış şehirleri, hashtag, think, gerçek foto).
1. **P6b** Gerçek Reels videosu (agent’ı motion’a bağla) — içerik üretimini tamamlar.
2. **U2 + U1** Tasarım detayı ve takvim ajandası (görünür değer).
3. **P7a → P7c** Kurulum sihirbazı + Erova seed (marka çıkarımı P7b’ye zemin).
4. **P7b/P7d** Otomatik marka çıkarımı + özet onayı.
5. **P8b → P8a → P8c** Yayın yolu (depolama → Meta → zamanlayıcı).
6. **F2a → F2b → F2c** Öğrenme halkası.
7. **F3a → F3b/F3c → F3d** SaaS.
8. **U3/U4** Sürekli UI cila.
9. **AL1 → AL6** AI Düzen Üreticisi (şema tabanlı; en son).

---

## D. KARARLAR (onaylandı)
1. **Telefon (kanonik):** `0850 303 01 60`. Tüm caption/afişlerde bu kullanılır.
2. **Hitap:** **Kitle bazlı otomatik** — genç/kampanya → “sen”, premium/50+ → “siz”.
3. **Çıkış şehirleri:** Sabit liste → **Taşova · Erbaa · Niksar · Tokat**.
4. **Hashtag:** **Yalnızca Reels/reklam** için üretilir; normal post/caption’da yok.
5. **Poster birincil mi:** **Hayır** — poster/story/reels **çok formatlı** eş ağırlıklı.
6. **Yasak ifade:** **Kısıt yok** (uydurma yok, gerçekler korunur).
7. **Gerçek foto arşivi:** **Evet** — kendi fotoğrafları yüklenip arka plan olarak kullanılabilir.
8. **Brief think modu:** **Denensin** (`think=True` opsiyonu; kalite ölçülür).
9. **destination_en:** **Gerek yok** (görsel promptları zaten İngilizce üretiliyor).
10. **Barındırma:** **Şimdilik ertele** (yerel/Docker; sunucuya kurulum ayrı onayla).
11. **Onaylayıcı:** **Tek kişi** (rol sistemi gerekmiyor).
12. **Instagram erişimi (P7b):** **Son N gönderi + bio**.

### Track 0 — Kararlardan doğan küçük işler ✅ (TAMAMLANDI)
| ID | İş | Durum |
|---|---|---|
| P0a | Kanonik telefon varsayılanı (`0850 303 01 60`) — facts/design/caption/motion | ✅ |
| P0b | Hitap kuralı: kitleye göre sen/siz (brief + storyboard prompt) | ✅ |
| P0c | Çıkış şehirleri sabit listesi (Taşova·Erbaa·Niksar·Tokat) facts’te | ✅ |
| P0d | Hashtag kuralı: yalnızca Reels/reklam (brief) | ✅ |
| P0e | Brief `think=True` opsiyonu (Ollama `think` parametresi) | ✅ |
| P0f | Yüklenen gerçek fotoğrafı hero olarak kullanma (design + agent/motion arşiv) | ✅ |


---

## E. KABUL KRİTERLERİ (özet — roadmap’ten)
- Teknik bilgisi olmayan biri, sihirbaz sonrası ~10 dakikada ilk onaylanabilir içeriğe ulaşır.
- Arayüzde prompt/model/anahtar görünmez.
- Marka sesi Instagram + siteden çıkarılır; özet kabul/düzeltmeye açık.
- Takvim kendini doldurur; şablon otomatik seçilir.
- Onayla ya da düz cümleyle değişiklik iste; **onaysız yayın yok**.
- Onaylı içerik zamanı gelince yayımlanır; hata düz dilde görünür ve tekrar denenebilir.
- Aynı iş yerel ve (yönetici ayarı değişince) bulut metin sağlayıcısıyla çalışır.

## YENİ YÖN (2026-12-08) — DE-AGENTIFY
Karar: **agentic tamamen kaldırıldı.** Bu, kullanıcının kendi yönettiği bir
**manuel araçtır**; çoklu müşteri firması tenant bazında ayrılır (hafıza/marka
izolasyonu) ama **SaaS değildir** (faturalama/public kayıt yok).

- ❌ Silinenler: agent orkestratör/direktör/planlayıcı, karar günlüğü, strateji/
  otonomi, öz-değerlendirme, araç çağıran chatbot, otomatik topluluk cevabı,
  öğrenme ağırlıkları, SaaS izleri.
- ✅ Kalan AI: **(1)** üretimde ek prompt + AI arka plan (ComfyUI, insan yasağı),
  **(2)** toplulukta **AI taslak** (insan onaylar), **(3)** tavsiye sohbeti
  (işlem yapmaz), **(4)** kurulum/marka çıkarımı.
- ✅ Manuel akış: Üretim (tur şablonu + ek prompt) → Onaylar → Yayın (kapılı) →
  İstatistik. Takvim: sürükle-bırak taşıma + kitaplıktan bırakma.
- ✅ Tenant: firma bazlı hafıza/marka ayrımı korunur (çok müşteri, tek operatör).
