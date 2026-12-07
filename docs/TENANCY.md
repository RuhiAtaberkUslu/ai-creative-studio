# ÇOK KİRACILILIK (TENANT) — P1

Faz 1 / P1 teslimatı: çok kiracılı yapının iskeleti. Amaç, ileride SaaS'a
geçerken veriyi kiracıya göre ayırabilmek; şimdilik tek kiracı (Erova) aktiftir.

## Kavramlar

- **Tenant:** bir işletme/acente (ör. `erova` = Erova Travel). Her marka ve proje
  bir kiracıya aittir.
- **provider_settings:** kiracı düzeyinde **yönetici** ayarı (metin/görsel/video
  sağlayıcı seçimi ve model adları). **Anahtar TUTULMAZ**; anahtarlar yalnızca
  ortam değişkeni/kasada. Uç kullanıcıya gösterilmez.

## Veri modeli

- Yeni tablo: **`tenants`** (`name`, `slug` (tekil), `plan`, `status`,
  `provider_settings` JSONB, `meta` JSONB, `id`, timestamps).
- Şu tablolara `tenant_id` (nullable FK → `tenants.id`, `ON DELETE SET NULL`,
  indeksli) eklendi: `brands`, `projects`, `media_files`, `ai_jobs`, `designs`,
  `videos`, `approvals`.
- `tours` / `campaigns` projeden, `brand_assets` / `brand_guidelines` markadan
  kiracıyı devralır.

## Backfill

Migration (`d1f0a2b3c4d5`) mevcut tüm satırları varsayılan kiracıya bağlar:

- Varsayılan kiracı: id `00000000-0000-0000-0000-0000000000e0`, slug `erova`,
  ad `Erova Travel`.

## Davranış

- Yeni **proje** ve **marka** oluşturulurken varsayılan kiracı atanır
  (`app/services/tenant.py::default_tenant_id`).
- Yeni **medya** ve **iş (job)** kayıtları projeden kiracı türetir; yoksa
  varsayılan kiracıya düşer.
- Sağlayıcı fabrikaları (`text_provider_from_settings` / `image_provider_from_settings`)
  kiracının `provider_settings` alanına göre seçim yapar; iş çalıştırıcıları
  (`brief`, `storyboard`, `oneclick`, `motion`, `imagegen`) kiracı ayarını okur.
  Seçim **yönetici** düzeyindedir; uç kullanıcıya gösterilmez. (P2)

## API

- `GET /api/v1/tenants` — listeler
- `GET /api/v1/tenants/default` — varsayılan kiracı (yoksa oluşturur)
- `GET /api/v1/tenants/{id}`
- `POST /api/v1/tenants` — oluşturur
- `PATCH /api/v1/tenants/{id}` — ad/plan/status/provider_settings/meta günceller
