"""Localize a Stitch HTML export and check that RenderLab brand assets survived.

Stitch keeps brand images only when the screen being edited already embeds
them as data URIs. This tool:

1. verifies the exported HTML still embeds the exact repo background and mark
   (fails if Stitch substituted its own images);
2. replaces those data URIs with the repo-relative asset paths;
3. downloads every remaining remote image (Stitch-generated media) into
   <out-dir>/media/<slug-of-alt>.<ext> so the record never depends on
   expiring Stitch URLs.

Usage:
  python tools/stitch_localize.py EXPORT.html OUT.html --assets DIR [--media-dir DIR]

`--assets` must contain background.jpg and mark.png. Exit code 1 if a brand
asset is missing from the export. Treat downloaded media as design
illustrations, not RenderLab outputs.
"""
from __future__ import annotations

import argparse
import base64
import re
import sys
import urllib.request
from pathlib import Path

BRAND = {"background.jpg": "image/jpeg", "mark.png": "image/png"}


def slug(text: str) -> str:
    text = text.replace("&amp;", "and")
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "image"


def sniff(data: bytes) -> str:
    if data[:4] == b"\x89PNG":
        return "png"
    if data[8:12] == b"WEBP":
        return "webp"
    return "jpg"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("export")
    ap.add_argument("out")
    ap.add_argument("--assets", required=True)
    ap.add_argument("--media-dir", default=None, help="default: <out dir>/media")
    a = ap.parse_args()

    html = Path(a.export).read_text(encoding="utf-8")
    out = Path(a.out)
    assets = Path(a.assets)
    media = Path(a.media_dir) if a.media_dir else out.parent / "media"
    rel_assets = Path("assets") if assets.resolve() == (out.parent / "assets").resolve() else assets

    missing = []
    for name, mime in BRAND.items():
        uri = f"data:{mime};base64," + base64.b64encode((assets / name).read_bytes()).decode()
        if uri not in html:
            missing.append(name)
        html = html.replace(uri, (rel_assets / name).as_posix())
    if missing:
        print(f"FAIL: Stitch dropped or changed brand assets: {', '.join(missing)}", file=sys.stderr)
        return 1

    media.mkdir(parents=True, exist_ok=True)
    cache: dict[str, str] = {}
    used: set[str] = set()

    def localize(m: re.Match) -> str:
        tag = m.group(0)
        src_m = re.search(r'src="(https?://[^"]+)"', tag)
        if not src_m:
            return tag
        src = src_m.group(1)
        if src not in cache:
            alt = re.search(r'alt="([^"]*)"', tag)
            base = slug(alt.group(1) if alt else "image")
            name, n = base, 2
            while name in used:
                name, n = f"{base}-{n}", n + 1
            used.add(name)
            data = urllib.request.urlopen(src, timeout=60).read()
            path = media / f"{name}.{sniff(data)}"
            path.write_bytes(data)
            cache[src] = path.relative_to(out.parent).as_posix()
            print(f"media: {cache[src]} ({len(data)} bytes)")
        return tag.replace(src, cache[src])

    html = re.sub(r"<img[^>]*>", localize, html)
    out.write_text(html, encoding="utf-8")
    print(f"OK: brand assets intact, {len(cache)} media files localized -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
