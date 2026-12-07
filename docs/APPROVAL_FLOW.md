# ONAY AKIŞI (APPROVAL LIFECYCLE) — P4

İçeriğin (tasarım/video/kampanya) onaydan yayına kadar izlediği durum makinesi.
Onaysız hiçbir içerik yayımlanmaz. Uç kullanıcı yalnızca onaylar ya da düz bir
cümleyle değişiklik ister.

## Durumlar (`approvals.state`)

```
draft → in_review → approved → scheduled → published
             ↕                                   ↘
      changes_requested                          failed
```

- `in_review`: onay bekliyor
- `changes_requested`: revizyon istendi (not zorunlu)
- `approved`: onaylandı
- `scheduled`: zamanlandı
- `published`: yayınlandı
- `failed`: yayın hatası (`error` alanında)

## Geçişler ve kurallar

| Aksiyon | Geçiş | Kural |
|---|---|---|
| submit | → `in_review` | — |
| approve | → `approved` | yalnızca `in_review`/`changes_requested` iken |
| request-changes | → `changes_requested` | **not zorunlu** |
| resubmit | → `in_review` | `changes_requested`/`failed`/`draft` iken |
| schedule | → `scheduled` | yalnızca `approved` iken |
| publish | → `published` | `scheduled`/`approved` iken |
| fail | → `failed` | hata metni ile |

`status` alanı (pending/approved/rejected) geriye dönük uyumluluk için korunur;
karar anında `state` ile birlikte güncellenir.

## Marka hafızasına besleme

- **Onayla** + not → marka hafızasına `like` kaydı.
- **Değişiklik iste** (not) → `reject` kaydı.

Not (comment/note) boşsa hafızaya kayıt düşülmez. Böylece bir sonraki üretim
beğeni/tercihleri marka bağlamı olarak kullanır (bkz. `docs/BRAND_MEMORY.md`).

## API

- `GET  /api/v1/approvals?state=&status=&subject_type=`
- `POST /api/v1/approvals` — onaya gönder
- `POST /api/v1/approvals/{id}/approve` `{comment?, reviewer?}`
- `POST /api/v1/approvals/{id}/reject` `{comment?, reviewer?}` (kısayol: changes_requested)
- `POST /api/v1/approvals/{id}/request-changes` `{note, reviewer?}`
- `POST /api/v1/approvals/{id}/resubmit`
- `POST /api/v1/approvals/{id}/schedule` `{scheduled_at?}`
- `POST /api/v1/approvals/{id}/publish`
- `POST /api/v1/approvals/{id}/fail` `{error}`

## Arayüz

`/approvals` sayfası durumu gösterir; **Onayla / Değişiklik iste / Yeniden gönder**
butonlarını sunar.
