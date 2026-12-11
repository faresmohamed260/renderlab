"""Full-system RenderLab architecture picture, colored live from the release checklist.

Layout is fixed and hand-curated; each box's status comes from milestone IDs in
docs/architecture/AUTH-READINESS.md, so the picture recolors itself as milestones move.
Run `python tools/architecture.py` to refresh docs/visuals/system-architecture-status.svg.
"""
from __future__ import annotations

import sys
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import status_data as sd  # noqa: E402

OUT = sd.ROOT / "docs/visuals/system-architecture-status.svg"
W, H = 760, 980

# (x, y, w, h, title, subtitle, milestone IDs or "live")
BOXES = [
    (40, 92, 216, 58, "Stitch web app", "Stitch design · E2 · U1-U10", ["E2", "U1", "U2", "U3", "U4", "U5", "U6", "U7", "U8", "U9", "U10"]),
    (272, 92, 216, 58, "Trusted API clients", "Python · TypeScript · REST", "live"),
    (504, 92, 216, 58, "Email (Resend)", "Signup / recovery codes", ["E1", "E2"]),
    (40, 186, 332, 58, "Supabase Auth", "Email · Google · TOTP MFA", "live"),
    (388, 186, 332, 58, "Account linking & settings", "Linking · Google+MFA · settings", ["A7", "A8", "A9"]),
    (64, 310, 196, 58, "Receipts & jobs", "Submit · poll · list", "live"),
    (282, 310, 196, 58, "Batch stop & deletion", "Owner-scoped · verified", ["B1a"]),
    (500, 310, 196, 58, "Retry & reconnect", "Worker loss · queue", ["B1b"]),
    (64, 384, 314, 40, "PostgreSQL receipts v2", "", "live"),
    (394, 384, 302, 40, "Public production API · B2", "", ["B2"]),
    (40, 476, 680, 58, "Creative app layer", "8 apps · 7 workflows · templates · durable batch", ["A1", "A2", "A3", "A4", "A5", "A6"]),
    (64, 600, 304, 58, "Model preparation", "Model-owned inputs", "live"),
    (392, 600, 304, 58, "Managed history", "Durable run / recovery · archive", "live"),
    (40, 702, 332, 58, "ComfyUI GPU worker · A10G (live path)", "FIBO · BiRefNet · Kandinsky · max 1 worker", "live"),
    (40, 782, 216, 58, "Private R2", "Verified media bytes", "live"),
    (272, 782, 216, 58, "Modal volumes", "Weights · state · metadata", "live"),
    (504, 782, 216, 58, "Media speed-ups", "Direct links · thumbnails · B3", ["B3"]),
    (40, 896, 128, 58, "Library reads", "P1 · skip the line", ["P1"]),
    (178, 896, 128, 58, "Alerts", "P2 · health · metrics", ["P2"]),
    (316, 896, 128, 58, "Heartbeat", "P3 · worker loss", ["P3"]),
    (454, 896, 128, 58, "Queue & events", "P4 · P5 · progress", ["P4", "P5"]),
    (592, 896, 128, 58, "DB backups", "P6 · owner decision", ["P6"]),
    # Appended (not inserted) so LINKS box indexes stay valid.
    (388, 702, 332, 58, "GPU render pools · P4", "One pool per model · up to N GPUs · not live yet", ["P4"]),
    (500, 384, 196, 40, "Oracle always-on host · P7", "", ["P7"]),
]
# Section frames: (x, y, w, h, label)
FRAMES = [
    (24, 72, 712, 186, "CLIENTS · IDENTITY"),
    (40, 276, 680, 164, "PROTECTED API HOST · MODAL CPU"),
    (40, 562, 680, 112, "MODAL · CPU"),
    (24, 868, 712, 100, "PLATFORM GAPS · ENTERPRISE AUDIT 2026-12-09"),
]
LINKS = [  # (x1, y1, x2, y2, follows status of box index)
    (148, 150, 148, 186, 0), (380, 150, 380, 276, 1), (612, 150, 612, 186, 2),
    (206, 244, 206, 276, 3), (380, 440, 380, 476, 5), (216, 534, 216, 562, 10),
    (544, 534, 544, 562, 10), (216, 674, 216, 702, 11), (544, 674, 544, 702, 12),
    (148, 760, 148, 782, 13), (300, 760, 300, 782, 13), (612, 760, 612, 782, 16),
]
STYLE = {  # fill, stroke, title, subtitle, dash
    "done": ("#1f3a28", "#2ea043", "#f0f6f2", "#c6d4cb", ""),
    "active": ("#3d2f14", "#d29922", "#fbf3e2", "#e2cfa6", ""),
    "todo": ("#2b2b2b", "#8b949e", "#d0d7de", "#9aa4ad", "5 4"),
}


def box_status(source, by_id: dict[str, str]) -> str:
    if source == "live":
        return "done"
    states = [by_id.get(i, "todo") for i in source]
    if all(s == "done" for s in states):
        return "done"
    if all(s == "todo" for s in states):
        return "todo"
    return "active"


def render(milestones=None) -> str:
    if milestones is None:
        milestones = sd.parse_checklist(sd.CHECKLIST.read_text(encoding="utf-8"))
    by_id = {m.id: m.status for m in milestones}
    statuses = [box_status(b[6], by_id) for b in BOXES]
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H + 56}" width="100%" '
           'font-family="Segoe UI, Inter, Arial, sans-serif" role="img">',
           '<title>RenderLab system architecture and build status</title>',
           f'<rect x="0" y="0" width="{W}" height="{H + 56}" rx="18" fill="#2b2b2b"/>',
           '<text x="24" y="44" fill="#f0f6f2" font-size="20" font-weight="600">RenderLab system architecture</text>',
           '<text x="736" y="44" fill="#9aa4ad" font-size="12" text-anchor="end">Colors follow the release checklist</text>']
    for x, y, w, h, label in FRAMES:
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="none" stroke="#3d4a42" stroke-width="1"/>')
        out.append(f'<text x="{x + w / 2}" y="{y + 16}" fill="#3fb950" font-size="12" letter-spacing="1" text-anchor="middle">{label}</text>')
    for x1, y1, x2, y2, src in LINKS:
        dash = ' stroke-dasharray="5 4"' if statuses[src] == "todo" else ""
        out.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#8b949e" stroke-width="1.2"{dash}/>')
    for (x, y, w, h, title, sub, _), st in zip(BOXES, statuses):
        fill, stroke, tc, sc, dash = STYLE[st]
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" stroke="{stroke}" stroke-width="1.4"{dash_attr}/>')
        ty = y + (h / 2 + 5 if not sub else 24)
        out.append(f'<text x="{x + w / 2}" y="{ty}" fill="{tc}" font-size="15" font-weight="600" text-anchor="middle">{escape(title)}</text>')
        if sub:
            out.append(f'<text x="{x + w / 2}" y="{y + 44}" fill="{sc}" font-size="12" text-anchor="middle">{escape(sub)}</text>')
    ly = H + 22
    for i, (st, label) in enumerate((("done", "Live and qualified"), ("active", "Partly done / being built"), ("todo", "Planned"))):
        fill, stroke, _, _, dash = STYLE[st]
        lx = 150 + i * 190
        dash_attr = f' stroke-dasharray="3 2"' if dash else ""
        out.append(f'<rect x="{lx}" y="{ly}" width="16" height="16" rx="4" fill="{fill}" stroke="{stroke}" stroke-width="1.4"{dash_attr}/>')
        out.append(f'<text x="{lx + 24}" y="{ly + 13}" fill="#c6d4cb" font-size="13">{label}</text>')
    out.append("</svg>")
    return "\n".join(out)


if __name__ == "__main__":
    OUT.write_text(render() + "\n", encoding="utf-8")
    print(f"wrote {OUT.relative_to(sd.ROOT)}")
