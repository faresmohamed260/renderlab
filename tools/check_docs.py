"""Check local Markdown destinations/heading anchors and editable SVG XML.
No network, runtime services, credentials or external dependencies.
"""
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote, urlsplit
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
MD_LINK = re.compile(r"\]\(<?([^\s)>]+)>?(?:\s+\"[^\"]*\")?\)")
HEADING = re.compile(r"^#{1,6}\s+(.+?)\s*#*\s*$", re.M)

def slug(s):
    return re.sub(r"[^\w\s-]", "", s.lower()).replace(" ", "-")

def without_code(s):
    return re.sub(r"(?ms)^```.*?^```[^\n]*", "", s)

def anchors(p):
    out, counts = set(), {}
    for h in HEADING.findall(without_code(p.read_text(encoding="utf-8-sig"))):
        key = slug(h.strip())
        n = counts.get(key, 0)
        out.add(key if n == 0 else f"{key}-{n}")
        counts[key] = n + 1
    return out

def main():
    files = subprocess.check_output(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=ROOT).decode("utf-8").split("\0")
    paths = sorted({ROOT / f for f in files if f and f.endswith((".md", ".svg"))})
    errors, links, svg_count, md_count, readme_count = [], 0, 0, 0, 0
    for p in paths:
        if not p.is_file():
            continue
        if p.suffix == ".svg":
            svg_count += 1
            try:
                root = ET.parse(p).getroot()
                if root.tag != "{http://www.w3.org/2000/svg}svg":
                    raise ValueError("Not an SVG root")
            except (ET.ParseError, ValueError) as e:
                errors.append(f"{p.relative_to(ROOT)}: {e}")
            continue
        md_count += 1
        body = without_code(p.read_text(encoding="utf-8-sig"))
        if p.name.lower() == "readme.md":
            readme_count += 1
            figures = re.findall(r"!\[[^\]]*\]\(([^\s)]+)\)", body)
            if not any(not urlsplit(f).scheme and (p.parent / unquote(urlsplit(f).path)).is_file() and Path(urlsplit(f).path).suffix.lower() in {".svg", ".png", ".jpg", ".jpeg", ".webp"} for f in figures):
                errors.append(f"{p.relative_to(ROOT)}: README requires a relevant local inline figure")
        for raw in MD_LINK.findall(body):
            link = urlsplit(raw)
            if link.scheme or link.netloc:
                continue
            links += 1
            target = (p.parent / unquote(link.path)).resolve() if link.path else p
            if target.is_dir() and (target / "README.md").exists():
                target = target / "README.md"
            if not target.exists():
                errors.append(f"{p.relative_to(ROOT)}: missing {raw}")
            elif link.fragment and target.suffix.lower() == ".md":
                if unquote(link.fragment) not in anchors(target):
                    errors.append(f"{p.relative_to(ROOT)}: missing heading {raw}")
    for e in errors:
        print(e)
    print(f"{md_count} Markdown pages, {links} local links, {svg_count} SVGs, {readme_count} visual READMEs; {len(errors)} errors")
    return bool(errors)

if __name__ == "__main__":
    sys.exit(main())