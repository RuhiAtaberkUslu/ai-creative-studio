# tooling/craft — Crafting Apps build pipeline

ArtCraft **Crafting Apps**'i (VectorCraft, PhotoCraft, …) kaynaktan derleyip **debrand**
eden ve web (WASM) build'lerini üreten araçlar. Detay: `docs/INTEGRATION_CRAFT.md`.

## Dosyalar
- `build.sh` — klonla → debrand → trunk(Docker) → `dist/craft-web/<app>/`
- `Dockerfile.builder` — rust + wasm32 + trunk + craft-i18n; `--target export` ile statik çıktı
- `debrand.py` — marka dizinini siler, marka adlarını nötrler (kod adlarına dokunmaz)
- `nginx.conf` — `craft-web` servisi (wasm MIME, gzip, önbellek, iframe izni)
- `apps.yaml` — uygulama envanteri
- `vendor/` — klonlanan kaynaklar (git dışı)

## Kullanım
```bash
# tüm P1 (VectorCraft + PhotoCraft)
tooling/craft/build.sh

# tek uygulama
tooling/craft/build.sh vectorcraft
```

Build bittikten sonra:
```bash
docker compose up -d craft-web
# http://localhost:8081/vectorcraft/  ve  /photocraft/
```

## Notlar
- Derleme **uzun ve ağırdır** (Rust + LTO). Docker **cargo/trunk cache** kullanır; tekrar
  derlemeler hızlıdır. RAM yetersizse `SIGKILL` görülür → builder'a RAM/swap verin.
- `docs/brand/` gibi marka varlıkları kaldırılır; `LICENSE-MIT`, `LICENSE-APACHE`, `NOTICE`
  **korunur** (lisans gereği).
- Web build'ler tarayıcı tabanlıdır (aç: dosya seçici, kaydet: indirme) ve iframe ile gömülür.
  Otomatik dosya enjeksiyonu gerekirse **headless CLI/MCP** (Kademe B) kullanılır.
