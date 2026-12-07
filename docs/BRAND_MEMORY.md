# MARKA HAFIZASI (BRAND MEMORY) — P3

Markanın sesini ve tercihlerini öğrenip üretime **kontrollü** biçimde yansıtan
katman. Uç kullanıcı bu teknik alanları görmez; brief/storyboard çalıştırıcıları
bağlamı kendileri okur.

## Modeller

- **`brand_memory_items`**: kısa notlar.
  - `kind`: `like` (beğenilen) | `reject` (kaçınılacak) | `insight` | `guideline`
  - `text`, `weight` (öncelik), `source` (`manual`/`approval`/`guideline`/`audit`)
- **`brand_voice_profiles`**: marka sesi (marka başına **tek** kayıt).
  - `language` (varsayılan `tr`), `tone`, `summary`, `do_list`, `dont_list`
  - `status`: `draft` | `approved`

## Prompt'a giren bağlam

`app/services/brand_memory.py::brand_context(db, brand_id)` üretir:

- **Ses profili yalnızca `status = approved` ise** girer (taslak madde prompt'a
  sızmaz; yönetici onaylar).
- **`like` / `reject` örnekleri** her zaman girer (açıkça eklenmiş sinyaller).
- Uzunluk sınırlıdır: örnekler kısaltılır, toplam `max_chars` (varsayılan 1200).

Blok örneği:

```
MARKA SESİ (uy):
- Ton: Samimi ve güven veren
- Yap: Net fiyat ver; Liste biçimli caption
- Yapma: Abartılı ifadeler
- Beğenilen örnekler: "Net fiyat ve tarih"
- Kaçınılacaklar: "Agresif satış dili"
```

## Nereye bağlı

- `brief.generate_brief(..., brand_context=...)`
- `storyboard.generate_storyboard(..., brand_context=...)`
- `oneclick` (brief adımı)
- Kaynak: `project.brand_id` → `brand_context`

## Yaşam döngüsü

- Marka oluşturulunca **boş (draft) ses profili** doğar (`ensure_seed_profile`);
  uydurma içerik yazılmaz.
- Onaylar (beğeni/ret) ve rehber (`brand_guidelines.tone_of_voice`) ileride
  `brand_memory_items`'a işlenir (Faz 2).

## API (yönetici düzeyi)

- `GET  /api/v1/brands/{brand_id}/memory?kind=`
- `POST /api/v1/brands/{brand_id}/memory`
- `GET  /api/v1/brands/{brand_id}/voice`
- `PATCH /api/v1/brands/{brand_id}/voice`
