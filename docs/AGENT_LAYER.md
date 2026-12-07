# AGENT KATMANI (ORKESTRATÖR) — TASARIM

> Durum: **öneri** (uygulanmadı). Kod, onaydan sonra ve parça parça yazılır.
> Amaç, roadmap'teki "hiçbir şey bilmeyen biri; sistem marka dilini çıkarır,
> takvimi doldurur" vizyonunu **karar veren bir döngü** ile karşılamak. Ama
> roadmap'in ilkeleri korunur: **uydurma veri yok, onaysız yayın yok, anahtarlar
> yalnızca ortam/kasada, sağlayıcı seçimi yöneticide**.

## 1. Neden / Ne
Şu an parçalar var ama aralarında **karar veren bir orkestratör yok**:
provider soyutlaması (P2), marka hafızası (P3), onay akışı (P4). Agent katmanı
bunları bir **hedef → plan → araç → değerlendirme → düzeltme** döngüsüyle
birleştirir.

## 2. Döngü (agentic loop)

```
      ┌───────────────────────────────────────────────────────────┐
      │  HEDEF (ör. "Bu hafta Erova için 4 içerik")               │
      └───────────────┬───────────────────────────────────────────┘
                      ▼
   1) PERCEIVE   facts + marka hafızası + takvim + (varsa) performans
                      ▼
   2) PLAN        LLM → yapılandırılmış plan (görev listesi, JSON)
                      ▼
   3) ACT         araçları çağır (brief, tasarım, video, caption)
                      ▼
   4) EVALUATE    QC + marka-uyum kontrolü; başarısızsa sınırlı RETRY
                      ▼
   5) HAND OFF    içerikleri oluştur → ONAY kuyruğuna gönder (yayın YOK)
                      ▼
   6) LEARN       onay/ret + (Faz 2) insights → marka hafızasına yaz
```

## 3. Bileşenler

### 3.1 `AgentRun` (yeni model)
Çalışmayı kalıcı ve **devam ettirilebilir** kılar.
- `tenant_id`, `project_id`, `goal` (metin), `trigger` (`manual`/`schedule`/`event`)
- `status`: `planning | running | waiting_approval | done | failed`
- `plan` (JSON: görev listesi), `steps` (JSON: adım günlüğü), `error`
- `budget` (maks. görev/görsel sayısı), `provider` (kullanılan)

### 3.2 Orkestratör servisi (`app/agent/orchestrator.py`)
- `plan(run)`: facts + marka + takvim'i toplar, LLM'den **yapılandırılmış plan**
  ister (json_format). Plan = görev listesi:
  `{kind: poster|story|reel|caption|ad, tour_id, format, template_hint, scheduled_for, note}`.
- `execute(run)`: her görevi araç kayıt defterindeki ilgili araca yönlendirir.
- `evaluate(results)`: `qc` + marka-uyum; sorun varsa **sınırlı** retry (ör. 1).
- `finalize(run)`: üretilen içerikleri **onaya** gönderir (P4).

### 3.3 Araç kayıt defteri (`app/agent/tools.py`)
LLM'in çağırabileceği, **mevcut servisleri saran** tipli araçlar:
- `get_brand_context`, `list_tours`, `list_calendar`
- `generate_brief`, `render_design`, `generate_storyboard`, `render_video`, `build_caption`
- `submit_for_approval`
- (Faz 2) `get_performance`
Her araç: girdi/çıktı şeması + yetki + maliyet etiketi. Araç **uydurmaz**; yalnızca
gerçek servisleri çağırır.

### 3.4 Bellek
- **Marka hafızası** (P3, mevcut): ses + beğeni/ret.
- **Performans** (Faz 2): `performance_snapshots` (yayın sonrası erişim/etkileşim).
- **Çalışma günlüğü**: `AgentRun.steps` (denetim + tekrar üretilebilirlik).

### 3.5 İnsan döngüde (HITL)
Agent **yalnızca taslak üretir ve onaya sunar**. Yayın onay sonrası (P8). Kullanıcı
tek tıkla / düz cümleyle değişiklik ister → not marka hafızasına girer → sonraki
turda agent bunu dikkate alır (öğrenme).

## 4. Karar mekanizması (planlama tarzı)
İki seçenek; hibrit öneriliyor:
- **A (önerilen): Yapılandırılmış plan.** LLM tek seferde plan JSON'u üretir;
  orkestratör araçları **belirleyici** biçimde çalıştırır. Basit, denetlenebilir,
  yerel modelle de stabil.
- **B: Function-calling ajan.** LLM her adımda hangi aracı çağıracağına karar
  verir (çok adımlı, daha esnek, daha pahalı/kırılgan; yerel modelde zayıf).
- Hibrit: plan LLM'den; yürütme belirleyici. Karmaşık kararlar (ör. sahne kaynağı,
  başlık tonu) LLM'e, akış kontrolü orkestratöre.

## 5. Otonomi seviyeleri
- **L0 (şimdilik): Taslak + onay kuyruğu.** Agent üretir, insan onaylar. (Varsayılan.)
- **L1: Kısmi otonomi.** Onaylanmış şablonlarla benzer içerikleri ön-onaylı üretir
  (yine yayın yok, ama "önerilen" olarak işaretli).
- **L2: Yayın.** Onaylıysa zamanında yayınlar. (Roadmap: yayın yalnızca onaydan
  sonra; agent asla tek başına yayın yapmaz → L2 yalnızca P8 + açık onayla.)

## 6. Guardrail'ler
- **Onaysız yayın yok**; agent yalnızca onaya gönderir.
- **Uydurma veri yok**: facts serializer; gerçek olmayan fiyat/tarih üretilmez.
- **Bütçe**: çalışma başına maks. görev/görsel/token; aşılırsa durur.
- **Anahtarlar**: yalnızca ortam/kasa; agent kiracı provider ayarını okur.
- **Sınırlı retry + görünür hata**: başarısızlık düz dilde raporlanır.
- **Denetim**: her adım `AgentRun.steps` + `audit_logs`.

## 7. Tetikleyiciler
- **Manuel**: "Bu haftayı planla" (buton).
- **Zamanlı**: Celery beat ile haftalık (P5 takvimi ile birleşir).
- **Olay**: onay/ret veya insights geldiğinde öğrenme güncellemesi (Faz 2).

## 8. Mevcut parçalarla ilişki
| Parça | Rol |
|---|---|
| P2 provider soyutlaması | Planlama/üretim için metin/görsel sağlayıcısı |
| P3 marka hafızası | PERCEIVE girdisi + LEARN çıktısı |
| P4 onay akışı | HAND OFF hedefi (durum makinesi) |
| P5 takvim | PLAN girdisi/çıktısı (ne, ne zaman) |
| P6 poster/story/Reels | ACT araçları |
| P8 Meta yayın | Onay sonrası yürütücü |
| Faz 2 insights | LEARN girdisi |

## 9. Uygulama sırası (önerilen, parça parça)
1. **İskelet + dry-run planlayıcı**: `AgentRun` + `plan()` (yalnızca plan üretir,
   hiçbir şey üretmez). Gözlemlenebilir, güvenli.
2. **Araç kayıt defteri + ilk araçlar**: `render_design` + `build_caption` uçtan uca
   → onaya gönder.
3. **Değerlendirme + sınırlı retry** (QC + marka-uyum).
4. **Takvim entegrasyonu** (P5) + zamanlı tetikleyici.
5. **Öğrenme** (onay/ret zaten bağlı; insights Faz 2).

## 10. Kararlar (onaylandı)
- **Planlama tarzı: HİBRİT.** LLM yapılandırılmış plan üretir (içerik tipi, tur,
  format, tarih, yaratıcı not); orkestratör planı **gerçek veriye karşı doğrular**
  ve **bir kez kendini onarır** (hataları LLM'e geri verip düzeltir), sonra
  araçları **belirleyici** çalıştırır. Böylece "akıllı" ama denetlenebilir.
- **İlk kapsam: DRY-RUN.** `AgentRun` + `plan()` yalnızca plan üretir; içerik
  üretmez. Gözlemlenebilir ve güvenli başlangıç.
- **Otonomi: L0** (yalnızca taslak/plan → onay). Yayın yok.
- **Tetikleyici: manuel + zamanlı** (haftalık Celery beat ile dry-run planlama).

## 11. Uygulama durumu
**Parça 1 (TAMAMLANDI):**
- `agent_runs` modeli + migration `g4c5d6e7f8a9`
- `app/agent/planner.py` (HİBRİT: LLM planı + kod doğrulama + **1 kendini onarma turu**)
- `app/agent/orchestrator.py` (dry-run `plan_run`; içerik üretmez)
- API: `POST/GET /agent/runs`, `POST /agent/runs/{id}/plan`
- Celery: `plan_content_task` + haftalık `weekly_planning_task` (beat, `AGENT_WEEKLY_ENABLED`)
- Testler + canlı doğrulama (Ollama ile gerçek plan)

**Sıradaki parçalar:** araç kayıt defteri + `render_design`/`build_caption` (ACT) →
`evaluate` + sınırlı retry → takvim (P5) entegrasyonu → öğrenme (Faz 2).

**Parça 2 (TAMAMLANDI):**
- `app/agent/tools.py` (araç kayıt defteri + `render_design`/`build_caption` sarmalayıcıları)
- `orchestrator.execute_run` (ACT): tasarım/video/caption üretir, **onaya gönderir**;
  `evaluate_design` (QC) + **1 sınırlı retry**; `reel` → **gerçek MP4**
  (storyboard + motion, zengin mod `generate_scenes=true`)
- API `POST /agent/runs/{id}/execute` + Celery `execute_content_task`
- Canlı doğrulandı: plan → icra → 2 tasarım onaya gitti, caption üretildi, reel atlandı

