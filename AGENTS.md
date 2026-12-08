# AGENTS.md — Proje Kuralları

## ⛔ KESİN YASAK: Canlı sosyal medya paylaşımı
**Erova Travel Instagram hesabı AKTİF KULLANIMDAKİ gerçek bir hesaptır.**

- **Hiçbir içerik paylaşılmayacak**, **taslağa (draft) bile alınmayacak**, Instagram /
  Meta / Upload-Post üzerinden **hiçbir yazma çağrısı yapılmayacak.**
- Meta Graph API `POST /{ig}/media` (container) ve `POST /{ig}/media_publish`, ve
  Upload-Post `POST /api/upload*` uçları **çağrılmaz** — ne otomatik, ne test, ne
  "deneme", ne pilot.
- Yayınla ilgili **kod yazılabilir/incelenebilir**, ancak **çalıştırılmaz**; hiçbir
  gerçek harici çağrı yapılmaz.
- Bu kural, kullanıcı **açıkça ve bilinçli olarak** "şu içeriği yayınla" diyene kadar
  geçerlidir. "Hazır", "devam", "test et", "hazır mısın" gibi **genel ifadeler bu kuralı
  kaldırmaz.**

**Teknik zorlama:** `PUBLISHING_ENABLED=false` (varsayılan). Bu bayrak açık değilken
yayın servisi (`app/services/publishing.py`) **hata verir** ve hiçbir yazma çağrısı
yapılmaz. Zamanlayıcı görevi (`publish_due`) de bu bayrağa bağlıdır.

### İstisna: yalnızca TEST profili
Kullanıcı, test amacıyla **`test_prof`** (Instagram `raulindustrys` — test hesabı)
profilinde yayın akışının denenmesine açıkça izin verdi. Bu durumda:
- `UPLOAD_POST_USER=test_prof` ve `PUBLISHING_TEST_USER=test_prof` olur.
- **Canlı hesap `erova` / Instagram `erovatravel` ASLA** yayına açılmaz; `PUBLISHING_TEST_USER`
  dolu iken farklı profil → `403 publishing_live_blocked`.
- Bu istisna **yalnızca test profilini** kapsar; canlı hesap kuralı yürürlükte kalır.

## Diğer ilkeler
- **Uydurma veri/rakam yok**; doğrulanmayan her değer «doğrulanmalı» kalır.
- **Görsel üretiminde İNSAN YASAĞI**: hiçbir AI üretiminde insan/figür/yüz olmaz.
  Sağlayıcı seviyesinde zorunlu (`app/services/image_policy.py`).
- Sağlayıcı anahtarları yalnızca `.env`/kasa; **kodda/DB'de düz metin anahtar olmaz**.
- Sunucuya kurulum yalnızca **açık onayla**; başka sitelere/dosyalara dokunulmaz.
- Her parça: test + gerçek doğrulama + commit; çalışan özellikler bozulmaz.
