#!/usr/bin/env bash
# Crafting Apps web build'i: klonla → debrand → trunk (Docker builder) → dist/craft-web/<app>.
#
# Kullanım:
#   tooling/craft/build.sh                 # tüm P1 uygulamalar
#   tooling/craft/build.sh vectorcraft      # tek uygulama
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
REPO_ROOT="$(cd "$ROOT/../.." && pwd)"
VENDOR="$ROOT/vendor"
DIST="$REPO_ROOT/dist/craft-web"

APPS=("$@")
if [ ${#APPS[@]} -eq 0 ]; then
  APPS=(vectorcraft photocraft)
fi

mkdir -p "$VENDOR" "$DIST"

for app in "${APPS[@]}"; do
  src="$VENDOR/$app"
  if [ ! -d "$src/.git" ]; then
    echo ">> klonlanıyor: $app"
    git clone --depth 1 "https://github.com/storytold/$app" "$src"
  fi

  echo ">> debrand: $app"
  python3 "$ROOT/debrand.py" "$src"

  out="$DIST/$app"
  rm -rf "$out"
  mkdir -p "$out"

  echo ">> derleniyor (trunk/wasm): $app  (uzun sürebilir)"
  DOCKER_BUILDKIT=1 docker build \
    -f "$ROOT/Dockerfile.builder" \
    --target export \
    --output "type=local,dest=$out" \
    --build-arg "APP_WEB_DIR=apps/${app}-web" \
    --build-arg "CARGO_BUILD_JOBS=${CARGO_BUILD_JOBS:-2}" \
    "$src"

  if [ -f "$out/index.html" ]; then
    echo ">> TAMAM: $app -> $out"
  else
    echo ">> HATA: $app derlemesi index.html üretmedi" >&2
    exit 1
  fi
done
