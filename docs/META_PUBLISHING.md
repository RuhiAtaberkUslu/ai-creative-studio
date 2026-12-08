# YAYIN (INSTAGRAM) KURULUMU — P8

> ## ⛔ ÖNCE OKU — CANLI HESAP KORUMASI
> **Erova Travel Instagram hesabı aktif kullanımda.** `PUBLISHING_ENABLED=false`
> (varsayılan) iken yayın servisi **hata verir (403)** ve **hiçbir paylaşım/taslak**
> yapılmaz. Bu bayrak **yalnızca kullanıcı açıkça "yayınla" dediğinde** ve bilinçli
> olarak açılır. Ayrıntı: kök `AGENTS.md`.

İki yol var. **Önerilen: Upload-Post** (Meta uygulaması/Page/app review **gerekmez**).
Değerler yalnızca `.env`'e yazılır (sohbete **yazma**).

## YOL 1 — Upload-Post (kolay, önerilen)
1. `https://app.upload-post.com` → üye ol (ücretsiz: ayda 10 gönderi, kredi kartı yok).
2. **Connect → Instagram** → hesabını bağla.
3. Panelden **API Key** ve **profile/user adını** (ör. `erova`) al.
4. `.env`:
   ```
   UPLOAD_POST_API_KEY=<api key>
   UPLOAD_POST_USER=erova
   ```
5. `docker compose up -d api worker beat`
6. Arayüzde onaylı içerikte **Yayınla** → Instagram'a gider. Medya **doğrudan dosya**
   yüklenir → public URL/tünel **gerekmez**.

API: `POST https://api.upload-post.com/api/upload_photos` (görsel) / `/api/upload` (video),
başlık `Authorization: Apikey <key>`. Sağlayıcı: `app/services/upload_post.py`.

---

## YOL 2 — Meta (Facebook Login) — yedek
Kod tarafı hazırdır; Upload-Post yapılandırılmazsa bu yol denenir.
`graph.facebook.com` üzerinden container → status → `media_publish` akışı.
Aşağıdaki değerler `.env`'e yazılır.


## Ön koşullar
1. **Instagram hesabı Business** ✅ (Story için de şart).
2. Bir **Facebook Sayfası** (Erova için) ve IG hesabı o sayfaya **bağlı** olmalı.

## Meta paneli adımları
1. https://developers.facebook.com → uygulamanı aç.
2. **Products → Instagram** ekle (Facebook Login ile).
3. **Facebook Login for Business** ekle.
4. **Permissions**: `instagram_basic`, `instagram_content_publish`, `pages_read_engagement`
   (+ sayfaları listelemek için `pages_show_list`).
5. Uygulamaya kendi **Facebook hesabını tester/admin** ekle.
6. **Graph API Explorer** ile:
   - Önce **User token** al (yukarıdaki izinlerle).
   - Sayfa token'ı için: `GET /me/accounts` → Erova sayfasını bul → o sayfanın **Page access token**'ını al
     (uzun ömürlü olması için User token'ı **long-lived**'e çevir, sonra sayfa token'ı üret).
   - **IG Business Account ID**: `GET /{page-id}?fields=instagram_business_account` → dönen `id`.
7. `.env` dosyasına yaz:
   ```
   META_ENABLED=true
   META_ACCESS_TOKEN=<Page access token>
   META_IG_USER_ID=<instagram_business_account id>
   META_PAGE_ID=<page id>
   META_GRAPH_HOST=graph.facebook.com
   META_API_VERSION=v23.0
   PUBLIC_MEDIA_BASE_URL=<public taban adres>
   ```
   `PUBLIC_MEDIA_BASE_URL` şu an yerel test için tünel adresi:
   `https://programmers-mike-triangle-varying.trycloudflare.com`

## Akış (kod)
```
POST /approvals/{id}/publish-meta   →  container oluştur → durum poll → media_publish
zamanlanmış içerikler               →  Celery beat (her 5 dk) otomatik yayınlar
```
- **Tasarım (post):** PNG → **JPEG** (`/media/{id}/ig.jpg`) → Meta'ya verilir.
- **Video:** MP4 → `media_type=REELS`.
- **AI şeffaflığı:** `is_ai_generated=true`.

## Kurallar / kısıtlar
- Medya **herkese açık URL**'de olmalı (Meta kendisi indirir).
- Görselde **yalnızca JPEG**; video MP4/H264 (9:16 önerilir).
- **24 saatte 100 yayın** limiti.
- Story **Business** hesap ister.
- **SaaS** için Advanced Access + App Review + Business Verification gerekir (Faz 3).

## Test
1. Panelden token/ID al, `.env`'e yaz, `docker compose up -d api worker beat`.
2. Arayüzde bir onayı **Onayla** → **Yayınla (Meta)**.
3. Başarılıysa durum **Yayınlandı** ve IG media id görünür; hata olursa **düz dilde** gösterilir.
