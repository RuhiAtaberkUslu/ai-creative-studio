# syntax=docker/dockerfile:1
# Crafting Apps web derleyicisi (VectorCraft / PhotoCraft ve sonrası).
# Model: PhotoCraft'ın resmi/community Dockerfile'ı (trunk + wasm32 + craft-i18n).
#
# Kullanım:
#   docker build -f tooling/craft/Dockerfile.builder --target export \
#     --output type=local,dest=dist/craft-web/<app> \
#     --build-arg APP_WEB_DIR=apps/<app>-web \
#     tooling/craft/vendor/<app>

ARG RUST_VERSION=1.99
FROM rust:${RUST_VERSION}-slim-bookworm AS builder
ARG TRUNK_VERSION=0.21.14
ARG APP_WEB_DIR=apps/vectorcraft-web
ARG CARGO_BUILD_JOBS=2

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/* \
    && rustup target add wasm32-unknown-unknown

RUN set -eu; \
    case "$(uname -m)" in \
        x86_64) arch=x86_64 ;; \
        aarch64) arch=aarch64 ;; \
        *) echo "desteklenmeyen mimari" >&2; exit 1 ;; \
    esac; \
    url="https://github.com/trunk-rs/trunk/releases/download/v${TRUNK_VERSION}"; \
    cd /tmp; \
    curl --proto '=https' -fsSL --retry 3 "$url/trunk-${arch}-unknown-linux-musl.tar.gz" -o trunk.tgz; \
    tar -xzf trunk.tgz -C /usr/local/bin trunk; \
    trunk --version

WORKDIR /src
COPY . .

RUN --mount=type=cache,target=/usr/local/cargo/registry \
    --mount=type=cache,target=/src/target \
    --mount=type=cache,target=/root/.cache/trunk \
    set -eux; \
    if [ -f craft-i18n.rev ]; then \
      rev="$(tr -d '[:space:]' < craft-i18n.rev)"; \
      mkdir -p /opt/craft-i18n; \
      curl --proto '=https' -fsSL --retry 3 \
        "https://codeload.github.com/storytold/craft-i18n/tar.gz/$rev" \
        | tar -xz --strip-components=1 -C /opt/craft-i18n; \
    fi; \
    cd "$APP_WEB_DIR"; \
    CRAFT_I18N_DIR=/opt/craft-i18n CRAFT_I18N_REQUIRED=0 \
      CARGO_BUILD_JOBS="$CARGO_BUILD_JOBS" \
      trunk build --release --locked; \
    test -s /src/dist/web/index.html

FROM scratch AS export
COPY --from=builder /src/dist/web/ /
