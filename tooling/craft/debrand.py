#!/usr/bin/env python3
"""Crafting Apps debrand aracı.

MIT/Apache-2.0 kodu serbest, ancak **ArtCraft/VectorCraft/PhotoCraft marka ve logoları
lisans dışıdır** ve fork/uyarlamalarda kaldırılmalıdır. Bu araç:

- `docs/brand/` (marka varlıkları) dizinini kaldırır,
- doküman/README metinlerindeki marka adlarını nötr hâle getirir,
- marka logo/ikon referanslarını temizler.

Kod (crate/kimlik) adları DEĞİŞTİRİLMEZ — bunlar lisansı etkilemez ve derlemeyi bozar.

Kullanım: python3 debrand.py <repo_dizini>
"""

from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

TEXT_SUFFIXES = {".md", ".txt", ".html", ".json", ".toml", ".ftl", ".po", ".pot"}

# Görünür marka adları → nötr/özel ad (doküman/metinlerde).
REPLACEMENTS = [
    (re.compile(r"\bArtCraft\b"), "AI Creative Studio"),
    (re.compile(r"\bVectorCraft\b"), "Studio Vector"),
    (re.compile(r"\bPhotoCraft\b"), "Studio Photo"),
    (re.compile(r"getartcraft\.com"), "local"),
]


def remove_brand_assets(repo: Path) -> int:
    removed = 0
    for candidate in (repo / "docs" / "brand",):
        if candidate.exists():
            shutil.rmtree(candidate)
            removed += 1
    return removed


def scrub_text(repo: Path) -> int:
    changed = 0
    for path in repo.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        if "/target/" in str(path) or "/.git/" in str(path):
            continue
        try:
            original = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        text = original
        for pattern, repl in REPLACEMENTS:
            text = pattern.sub(repl, text)
        if text != original:
            path.write_text(text, encoding="utf-8")
            changed += 1
    return changed


def main() -> int:
    if len(sys.argv) != 2:
        print("kullanım: debrand.py <repo_dizini>", file=sys.stderr)
        return 2
    repo = Path(sys.argv[1]).resolve()
    if not repo.is_dir():
        print(f"dizin yok: {repo}", file=sys.stderr)
        return 2
    removed = remove_brand_assets(repo)
    changed = scrub_text(repo)
    print(f"debrand: {repo.name} | marka dizini silindi: {removed} | metin güncellendi: {changed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
