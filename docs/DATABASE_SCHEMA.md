# DATABASE SCHEMA — AI Creative Studio

PostgreSQL 16 üzerinde SQLAlchemy 2.0 modelleri ile tanımlanır, Alembic ile
sürümlenir. Aşağıda tablolar, alanlar ve ilişkiler yer alır.

Ortak alanlar tüm tablolarda bulunur:
`id (UUID PK)`, `created_at`, `updated_at`.

---

## 1. Kimlik / Marka

### brands
Markanın kökü. Sistemde tek aktif marka olsa da çok marka desteklenir.
| Alan | Tip | Not |
| --- | --- | --- |
| id | UUID | PK |
| name | text | Marka adı |
| slug | text | Benzersiz |
| is_active | bool | Varsayılan true |
| meta | jsonb | Ek bilgi |

### brand_assets
Markaya bağlı görsel/font varlıkları (logo, alternatif logo, font, referans).
| Alan | Tip | Not |
| --- | --- | --- |
| id | UUID | PK |
| brand_id | FK brands | |
| media_file_id | FK media_files | Dosya |
| kind | enum | `logo`, `alt_logo`, `font`, `reference`, `liked`, `rejected` |
| role | text | Örn. "primary", "light", "dark" |
| is_primary | bool | |

### brand_guidelines
Marka kuralları (renk, tipografi, ton).
| Alan | Tip | Not |
| --- | --- | --- |
| id | UUID | PK |
| brand_id | FK brands (1-1) | |
| colors | jsonb | `[{name, hex, rgb}]` |
| fonts | jsonb | `[{name, role, file_id}]` |
| logo_rules | text | Logo kullanım kuralları |
| typography_rules | text | |
| tone_of_voice | text | |

---

## 2. Medya Merkezi

### media_files
**Merkezî dosya kaydı.** Tüm görsel, video, ses, PDF buradan referanslanır.
| Alan | Tip | Not |
| --- | --- | --- |
| id | UUID | PK |
| storage_key | text | Depodaki yol |
| origin | enum | `original`, `uploaded`, `ai_generated`, `export` |
| category | enum | `image`, `video`, `audio`, `document` |
| mime_type | text | |
| size_bytes | bigint | |
| width / height | int | Görsel/video ise |
| duration_ms | int | Video/ses ise |
| checksum | text | SHA-256 |
| source_provider | text | AI ise sağlayıcı adı |
| project_id | FK projects (nullable) | |
| meta | jsonb | EXIF, prompt, vb. |

**Kural:** `origin=original` kayıtlar hiçbir zaman üzerine yazılmaz.

---

## 3. Proje Şemsiyesi

### projects
Tüm çalışmanın kök kapsayıcısı.
| Alan | Tip | Not |
| --- | --- | --- |
| id | UUID | PK |
| brand_id | FK brands | |
| name | text | |
| project_type | enum | `campaign`, `catalog`, `video`, `single` |
| status | enum | `draft`, `active`, `archived` |
| description | text | |

### tours
Tur/tatil paketi bilgileri (AI bunları **tahmin etmez**, yalnızca kullanır).
| Alan | Tip | Not |
| --- | --- | --- |
| id | UUID | PK |
| project_id | FK projects | |
| name | text | Tur adı |
| destination | text | |
| start_date / end_date | date | |
| duration_days | int | |
| price | numeric | |
| currency | text | Örn. TRY/EUR |
| inclusions | jsonb | Dahil hizmetler |
| exclusions | jsonb | Hariç hizmetler |
| accommodation | jsonb | Konaklama |
| transport | jsonb | Ulaşım |
| itinerary | jsonb | Gün gün program |
| target_audience | jsonb | |
| booking_info | jsonb | |
| campaign_goal | text | |

### campaigns
Tur bazlı kampanya ve üretilen brief.
| Alan | Tip | Not |
| --- | --- | --- |
| id | UUID | PK |
| project_id | FK projects | |
| tour_id | FK tours (nullable) | |
| name | text | |
| status | enum | `draft`, `generating`, `review`, `approved` |
| objective | text | Kampanya amacı |
| brief | jsonb | AI tarafından üretilen brief |
| audience | jsonb | Hedef kitle |

---

## 4. Üretim

### templates
Tekrar kullanılabilir tasarım şablonları.
| Alan | Tip | Not |
| --- | --- | --- |
| id | UUID | PK |
| brand_id | FK brands | |
| name | text | |
| category | enum | `instagram_post`, `story`, `reel_cover`, `ad`, `catalog_page`, `brochure` |
| format | jsonb | `{width, height}` |
| layout | jsonb | Alanlar: logo, title, image, price, date, desc, cta |
| thumbnail_file_id | FK media_files | |

### designs
Üretilen tasarımlar (görsel çıktılar).
| Alan | Tip | Not |
| --- | --- | --- |
| id | UUID | PK |
| project_id | FK projects | |
| campaign_id | FK campaigns (nullable) | |
| template_id | FK templates (nullable) | |
| media_file_id | FK media_files | Nihai çıktı |
| kind | enum | `post`, `story`, `reel_cover`, `ad_meta`, `ad_google` |
| format | jsonb | |
| layers | jsonb | Metin katmanları (görsel üstü ayrı basılır) |
| status | enum | `draft`, `review`, `approved`, `rejected` |

### videos
Video projeleri (Motion Studio + Custom Editor ortak).
| Alan | Tip | Not |
| --- | --- | --- |
| id | UUID | PK |
| project_id | FK projects | |
| title | text | |
| aspect_ratio | text | Örn. 9:16 |
| fps | int | |
| duration_ms | int | |
| timeline | jsonb | Track/clip/keyframe verisi (Phase 5) |
| status | enum | `draft`, `rendering`, `ready` |
| output_file_id | FK media_files | Render çıktısı |

---

## 5. Görev / Onay / Sürüm

### ai_jobs
Tüm arka plan görevleri (AI üretim, render, QC).
| Alan | Tip | Not |
| --- | --- | --- |
| id | UUID | PK |
| project_id | FK projects (nullable) | |
| provider | text | Örn. `comfyui`, `disabled` |
| job_type | enum | `brief`, `image_gen`, `video_gen`, `render`, `qc`, `catalog` |
| status | enum | `queued`, `running`, `succeeded`, `failed`, `cancelled` |
| progress | int | 0-100 |
| stage | text | İnsan-okur aşama adı |
| params | jsonb | Girdi |
| result | jsonb | Çıktı referansları |
| error | text | |
| attempts | int | |
| cost | numeric | |
| started_at / finished_at | timestamptz | |

### ai_usage
Maliyet ve kullanım takibi.
| Alan | Tip | Not |
| --- | --- | --- |
| id | UUID | PK |
| ai_job_id | FK ai_jobs | |
| provider / model | text | |
| operation | text | |
| units | numeric | token/görsel/saniye |
| cost | numeric | |
| currency | text | |

### approvals
Onay akışı.
| Alan | Tip | Not |
| --- | --- | --- |
| id | UUID | PK |
| subject_type | text | `design`, `video`, `campaign`, `export` |
| subject_id | UUID | |
| status | enum | `pending`, `approved`, `rejected` |
| reviewer | text | |
| comment | text | |
| decided_at | timestamptz | |

### versions
Sürüm geçmişi (snapshot).
| Alan | Tip | Not |
| --- | --- | --- |
| id | UUID | PK |
| entity_type | text | Tablo adı |
| entity_id | UUID | |
| version_no | int | |
| snapshot | jsonb | O anki durum |
| change_note | text | |

### export_jobs
Dışa aktarım işleri.
| Alan | Tip | Not |
| --- | --- | --- |
| id | UUID | PK |
| project_id | FK projects | |
| kind | enum | `pdf`, `video`, `zip`, `image` |
| status | enum | `queued`, `running`, `done`, `failed` |
| params | jsonb | |
| output_file_id | FK media_files | |

### audit_logs
İşlem geçmişi.
| Alan | Tip | Not |
| --- | --- | --- |
| id | UUID | PK |
| action | text | |
| entity_type / entity_id | text / UUID | |
| detail | jsonb | |
| created_at | timestamptz | |

---

## 6. İlişki Özeti

```
brands 1─* brand_assets
brands 1─1 brand_guidelines
brands 1─* projects
brands 1─* templates

projects 1─* tours
projects 1─* campaigns
projects 1─* designs
projects 1─* videos
projects 1─* media_files
projects 1─* export_jobs

campaigns 1─* designs
tours 1─* campaigns

ai_jobs 1─* ai_usage
media_files 1─* brand_assets / templates / designs / videos
```

---

## 7. Enum Politikası

PostgreSQL native enum yerine, taşınabilirlik için **VARCHAR + uygulama
seviyesinde doğrulama** (Python `enum` + Pydantic) tercih edilir. Yeni değer
eklemek migration gerektirmez.

---

## 8. Sıradaki Adım

Bu şema Phase 1'de SQLAlchemy modellerine ve ilk Alembic migration'ına
dönüştürülecek. Faz ilerledikçe (özellikle Phase 5 timeline) `videos.timeline`
JSONB yapısı ayrıca şemalanacaktır.
