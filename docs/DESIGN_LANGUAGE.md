# DESIGN LANGUAGE — Erova Travel Post Şablonu

Bu belge, sisteme alınan **gerçek örnek postu** (Erova Travel, Doğu Ekspresi /
Kars-Erzurum Turu) temel alınarak hazırlanmıştır. Amaç: Template Engine (Modül
2.4), format uyarlama (2.5) ve Quality Control'ün (2.6) uyacağı hedef stil.

Referans görsel: `brand_assets` içinde `Erova Travel` markasına bağlı,
`kind=liked`, `role=dogu-ekspresi-ornek-post` (1272×1684).

---

## 1. Poster Kompozisyonu (yukarıdan aşağı)

| Bölge | İçerik | Örnek |
| --- | --- | --- |
| Üst script başlık | Kısa, duygusal üst başlık | "Kış Masalı Gibi" |
| Ana başlık | Büyük, kalın, konturlu/gölgeli | "DOĞU EKSPRESİ" |
| Alt başlık bandı | Kırmızı yuvarlak bant, beyaz script | "Kars – Erzurum Turu" |
| Tarih çipleri | 3 adet kırmızı kutu, gün+ay+yıl | "09 OCAK 2027" · "23 OCAK" · "06 ŞUBAT" |
| Vurgu bandı | Kırmızı yuvarlak bant | "bu sezon yalnızca 3 özel tarihte!" |
| Fiyat kutusu | Kırmızı kutu: süre + fiyat | "2 GÜN 1 GECE" + "7.750₺" |
| Logo alanı | Marka logosu (+ varsa belge rozeti) | "EROVA TRAVEL" + TÜRSAB 18485 |
| İletişim barı | Koyu kırmızı bant, telefon + WhatsApp | 📞 0850 303 01 60 · 💬 0532 490 16 16 |
| Arka plan | Sinematik hero fotoğraf (metin YOK) | Karlı manzara, tren, figürler |

### Renk paleti (örnekten)
- **Ana kırmızı**: ~`#D32F2F` / `#E03131` (bantlar, tarih/fiyat kutuları)
- **Beyaz**: başlık ve metinler
- **Lacivert/koyu**: kontur ve gölgeler
- **Gökyüzü gradyanı**: mavi → turuncu (gün doğumu/batımı)
- Arka plan fotoğrafı: sıcak-soğuk kontrast (kar + altın ışık)

### Tipografi
- Ana başlık: kalın, condensed sans + kontur
- Script vurgular: el yazısı font (üst başlık, alt başlık)
- Bilgi kutuları: kalın sans, büyük punto

---

## 2. Post Açıklaması (caption) Yapısı

Örnek açıklamadan çıkarılan iskelet:

1. **Kanca satırı** (emoji + tur adı): `🚂 KARS-ERZURUM TURU 2 GÜN 1 GECE KONAKLAMALI`
2. **Başlık + vurgu**: `🚂 DOĞU EKSPRESİ'NİN BÜYÜSÜ BU SEZON YALNIZCA 3 TARİHTE!`
3. **Çıkış tarihleri**: gün + ay + haftanın günü
4. **Fiyat + kapora**: `Kişi başı: 7.750₺` / `(3.500₺ kapora ile kayıt…)`
5. **Önemli not**: `🔴 NOT: …` (örn. tren segmenti, konaklama tipi)
6. **Gezilecek yerler**: `🗺️` + madde listesi
7. **Dahil olanlar**: `✅` + madde listesi
8. **Dahil olmayanlar**: `❌` + madde listesi
9. **Rezervasyon**: `📞` / `📱` iletişim

---

## 3. Template Engine Eşlemesi (Modül 2.4 için)

Şablonda bulunması gereken **düzenlenebilir alanlar** (mevcut `templates.layout`
JSONB yapısı bunu karşılar):

```
logo            → marka birincil logosu
script_title    → üst script başlık
title           → ana başlık
subtitle        → alt başlık bandı
date_chips[]    → 1..N tarih kutusu (dinamik)
emphasis        → vurgu bandı metni
price_block     → { duration, price, currency }
hero_image      → AI/gerçek fotoğraf (metinsiz)
contact         → { phone, whatsapp }
badge           → (opsiyonel) TÜRSAB vb.
```

### Kesin kurallar
- **Metin asla AI görselinin içinde üretilmez.** Tüm başlık, tarih, fiyat, telefon
  ve logo **ayrı tasarım katmanları** olarak basılır (bkz. `designs.layers`).
- Tur gerçekleri (tarih, fiyat, dahil/hariç) şablona **yalnızca kaydedilen tur
  verisinden** akar; AI bunları değiştiremez.
- Türkçe karakterler (ı İ ğ ş ç ö ü ₺) doğru fontlarla gömülmelidir.
- Tarih/fiyat bandı ile logo/iletişim barı marka rengini (kırmızı) kullanır.

---

## 4. Notlar
- Örnekte tarihler **2027** olarak basılmış, açıklama metninde yıl yok. Bu tür
  tutarsızlıklar Quality Control'ün (2.6) yakalayacağı örnek bir risktir.
- Bu şablon; Instagram Post (1080×1350), Story/Reels (1080×1920) ve yazdırılabilir
  broşür boyutlarına uyarlanacak şekilde parametrik tasarlanacaktır.
