"""Reproduce the locally refined R3 design-only HTML from the raw Stitch R2 exports."""
from pathlib import Path
from PIL import Image
from io import BytesIO
import base64
import re
import sys

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT.parent / "studio-interference" / "assets"

def uri(name, size, fmt):
    im = Image.open(ASSETS / name)
    if name == "mark.png" and im.mode == "RGBA":
        im = im.crop(im.getbbox())
    im.thumbnail(size, Image.Resampling.LANCZOS)
    stream = BytesIO()
    im.convert("RGB" if fmt == "JPEG" else "RGBA").save(stream, fmt, quality=85, optimize=True)
    return "data:image/" + ("jpeg" if fmt == "JPEG" else "png") + ";base64," + base64.b64encode(stream.getvalue()).decode()

def build(name):
    mark = uri("mark.png", (144, 84), "PNG")
    bg = uri("background.png", (1440, 810), "JPEG")
    s = (ROOT / (name + "-r2.html")).read_text(encoding="utf-8")
    if name == "library":
        pattern = r'<div\b[^>]*title="RenderLab Interference two-lobed purple/cyan interference-wave mark"[^>]*></div>'
    else:
        pattern = r'<div\b[^>]*aria-label="Reserved (?:brand mark|RenderLab mark) slot"[^>]*></div>'
    s, k = re.subn(pattern, f'<img src="{mark}" alt="" style="width:36px;height:26px;object-fit:contain;flex-shrink:0" />', s, count=1)
    assert k == 1, name
    if name == "explore":
        s, k = re.subn(r'<span[^>]*>Owner background slot[^<]*</span>', '', s, count=1)
        assert k == 1
        s = s.replace("Private AI image studio for controlled generation, editing, and clean production workflows on a true black canvas.", "Create, edit and refine images in one private workspace.")
        s = s.replace("</head>", f'<style>.rl-hero-card.rl-hero-spectral{{background:linear-gradient(90deg,rgba(0,0,0,.84),rgba(0,0,0,.12)),url("{bg}") center 57%/cover!important;min-height:178px}} .rl-hero-spectral::before,.rl-hero-spectral::after{{display:none!important}}</style></head>')
    s = s.replace("</head>", '<style>body{user-select:auto!important} button:focus-visible,a:focus-visible{outline:2px solid #67E8F9;outline-offset:3px}</style></head>')
    for label, glyph in (("Activity", "notifications"), ("Account", "account_circle")):
        pattern = rf'<button\b[^>]*>\s*<span\b[^>]*>{glyph}</span>(?:\s*<span>{label}</span>)?\s*</button>'
        new = f'<button type="button" aria-label="{label}" class="rl-shared-utility"><span class="material-symbols-outlined" aria-hidden="true">{glyph}</span><span>{label}</span></button>'
        s, k = re.subn(pattern, new, s, count=1)
        assert k == 1, (name, label)
    s = s.replace("</head>", '<style>.rl-shared-utility{display:inline-flex;align-items:center;gap:7px;padding:7px 12px;border:1px solid #292C36;border-radius:12px;background:#080B10;color:#C4C5CD;font-size:13px;font-weight:500;white-space:nowrap}.rl-shared-utility .material-symbols-outlined{font-size:18px}.rl-shared-utility:hover{background:#22252D;color:#F5F5F7}</style></head>')
    if name == "studio":
        s = s.replace('max-w-full max-h-full w-auto h-auto object-contain rounded-[18px]', 'w-full max-h-full h-auto object-contain rounded-[18px]')
        s = s.replace("Source Preview", "Source preview · sample")
    if name == "library":
        s = s.replace("Failed / Skipped", "Skipped")
        s = re.sub(r'(<span[^>]*class=")([^"]*)("[^>]*>\s*3 of 4 verified\s*</span>)', lambda m: m[1] + re.sub(r'text-\[#(?:22D3EE|67E8F9)\]|bg-\[#102B35\]', lambda x: 'text-[#FFD079]' if x[0].startswith('text') else 'bg-[#322718]', m[2]) + m[3], s, count=1)
    return s

if __name__ == "__main__":
    for name in ("explore", "studio", "library"):
        target = ROOT / (name + "-r3.html")
        if "--write" in sys.argv:
            target.write_text(build(name), encoding="utf-8")
        expected = target.read_text(encoding="utf-8")
        assert build(name) == expected, name
        print(name, "exact HTML reproduction verified")
