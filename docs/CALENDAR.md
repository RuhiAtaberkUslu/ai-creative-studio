# İÇERİK TAKVİMİ + OTOMATİK ŞABLON SEÇİMİ — P5

## Takvim (`calendar_items`)
Bir içerik görevinin hangi gün üretileceğini tutar. **Agent planı oluşunca kendini
doldurur.**

- Alanlar: `kind`, `format`, `scheduled_for` (tarih), `status`, `source`,
  `tour_id`, `agent_run_id`, `task_index`, `design_id`, `approval_id`, `note`.
- `status`: `planned → draft → in_review → scheduled → published / failed`
  (onay akışına P4 bağlanır).
- **Doldurma:** `orchestrator.plan_run` → `calendar.materialize_from_run`
  (idempotent; aynı çalışma için tekrar üretmez).
- **Bağlama:** icra edilince (`execute_run`) ilgili öğe `design_id`/`approval_id`
  ile eşleşir ve `in_review` olur.

API: `GET /api/v1/calendar?project_id=&date_from=&date_to=`

## Otomatik şablon seçimi (`agent/tools.select_template`)
Akıllı ama kurala dayalı (rastgele değil):
1. Projenin markasına **özel** şablon (`Template.brand_id`) varsa onu seç.
2. Yoksa **marka adı ile şablon adı** token eşleşmesi (ör. "Erova" → "Erova Kırmızı").
3. Hiçbiri yoksa ilk şablon.

## Arayüz
- **Takvim** (`/calendar`): güne göre içerikler + durum + `aç` (tasarım/onay).
  Boşsa İçerik Stüdyosu'na yönlendirir.
- Menüde **İçerik** grubu: İçerik Stüdyosu · Takvim · Onaylar.

## Kapsam dışı (sonraki)
- Haftalık otomatik plan zaten `weekly_planning_task` (agent) ile geliyor;
  `AGENT_WEEKLY_ENABLED=true` yapılınca takvim her hafta kendini doldurur.
- Sürükle-bırak takvim, saat bazlı zamanlama, çok proje filtresi (sonra).
