# DESIGN FORMULA — Turizm Post Tasarımı

Araştırmaya dayalı, "tasarımcı elinden çıkmış" sonuç veren kural seti. Kaynaklar:
Nielsen Norman Group (grid, tipografi, renk, görsel), Adobe & 4over4 (poster
hiyerarşisi), W3C WCAG (kontrast), Instagram 2026 güvenli alan (safe zone) rehberleri.

---

## 0. Altın kural
Tasarım şansa güzel görünmez; **grid + hiyerarşi + renk + tutarlılık** ile güzel
görünür (NN/g). Her karar bilinçli olur.

---

## 1. Kanvas ve Güvenli Alan (safe zone)

| Format | Boyut | Kenar boşluğu | Not |
| --- | --- | --- | --- |
| Feed Post (4:5) | 1080×1350 | her yan **90 px** (~%8) | Profil gridi 3:4'e kırpar; kritik içerik 90 px içinde kalsın |
| Kare (1:1) | 1080×1080 | 90 px | |
| Story/Reels (9:16) | 1080×1920 | üst **%14** (269 px), alt **%35** (672 px), yan **%6** (65 px) | Üst/alt UI öğeleri metni keser |
| YouTube (16:9) | 1920×1080 | ~%6 | |

**Kural:** Kritik metin/logo **güvenli alan içinde**; kenardan en az %6–%8 içeride.

---

## 2. Hiyerarşi — tam 3 seviye (NN/g, Adobe)

1. **Primary (kanca):** Destinasyon + duygusal tırnak (en büyük, en yüksek kontrast). Örn. "DOĞU EKSPRESİ".
2. **Secondary (bağlam):** Tarih / destinasyon / süre (orta boy).
3. **Tertiary (ayrıntı):** Fiyat, dahil olanlar, iletişim (küçük).

**Yasak:** 3'ten fazla tip ölçüsü. Küçük farklar "düz" görünür; **cesur farklar** hiyerarşi kurar.
**Tarama deseni:** Z- veya F-deseni; görsel **merkez/alt-orta** yerleşir.

---

## 3. Tipografi sistemi

- **Modüler ölçek oranı 1.25–1.333** (ör. 24 → 30 → 38 → 48 → 60 → 76).
- **En fazla 3 ölçü** görünür.
- **Kişilik için 2 font:** başlık = güçlü display (Oswald), gövde = nötr (Inter),
  üst başlık/kanca = el yazısı (Dancing Script). 2'den fazla aile kullanma.
- **Minimum okunurluk:** gövde ≥ 24–30 px (telefonda zoom'suz okunmalı).
- **Satır aralığı:** başlık 1.05–1.15; uzun metinde leading artır.
- Türkçe karakterler + ₺ için **font kapsaması doğrulanır**.

---

## 4. Renk (NN/g, WCAG)

- **2 renk + 1 aksan** (60-30-10): temel (fotoğraf/koyu), marka rengi, aksan.
- **Kontrast (WCAG):** gövde ≥ **4.5:1**, büyük metin ≥ **3:1**. Metin her zaman
  görsel üzerinde **scrim (degrade/gölge)** ile okunur.
- Neonsuz, doygunluğu kontrollü tonlar. Marka paleti sabit; **estetik tema değişebilir**.

---

## 5. Grid ve boşluk

- **8 px ritmi** (boşluklar 8'in katı) → düzenli nefes.
- Kenarlara **hizalama**; ortak sol/orta eksen.
- Gruplama (yakınlık) ile ilgili öğeler bir arada; gruplar arası daha çok boşluk.
- Üçte bir kuralı: görselin odak noktası üçte-bir çizgisinde.

---

## 6. Görsel (imagery)

- **Hero fotoğraf** tek ve güçlü; odak (tren/manzara) **üçte-bir** noktasında.
- Metin bölgesine **top/bottom scrim** (koyu degrade) → okunabilirlik.
- Metin asla fotoğrafın içine AI ile basılmaz; **ayrı tasarım katmanı** olur.

---

## 7. Bileşen "bölgeleri" (Erova poster)

Üstten alta, güvenli alan içinde:

```
[ script title ]    duygusal tırnak (Dancing Script)   y≈0.07
[ ANA BAŞLIK ]      destinasyon (Oswald, kalın, ≤2 satır) y≈0.13
[ aksan çizgisi ]   kısa marka rengi çizgi               y≈0.20
[ alt başlık bandı] tarih/destinasyon (Inter)            y≈0.25
[ tarih çipleri ]   1..N                                y≈0.33
[ vurgu bandı ]     "bu sezon yalnızca 3 tarihte!"       y≈0.42
[ fiyat kutusu ]    süre + fiyat (en görünür 3. seviye)   y≈0.56
[ logo ]                                                y≈0.84
[ iletişim barı ]   Tel/WhatsApp                        y≈0.92
```

Story (9:16) için içerik **üst %14 + alt %35 dışında** kalan banda sıkıştırılir.

---

## 8. Kalite kontrol listesi (QC ile bağlantılı)

- [ ] Tüm kritik metin güvenli alanda (kenar ≥ %8 / story kuralı)
- [ ] En fazla 3 tip ölçüsü; min gövde ≥ 24 px
- [ ] Kontrast ≥ 4.5:1 (gövde), ≥ 3:1 (büyük) — scrim var
- [ ] 2 font ailesi + 1 el yazısı; Türkçe + ₺ doğru
- [ ] Fiyat/tarih **tur verisiyle** birebir
- [ ] Marka rengi aksanı; logo güvenli alanda
- [ ] Boşluklar 8 px ritmi; hizalama tutarlı
- [ ] Tek odaklı hero; metin taşması yok

---

## 9. Uygulama notu
Bu formül; `templates.py` şablon düzenine (koordinatlar), `template_render.py`
(scrim, aksan, otomatik sığdırma) ve `qc.py` (kontrast/ölçü/taşma kontrolleri)
olarak yansıtılır. Portre/kare/story/youtube uyarlamaları bu boşluk ve güvenli
alan kurallarına göre yapılır.
