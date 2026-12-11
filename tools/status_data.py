"""Read-only RenderLab status collection for the local status dashboard.

The repository checklist (docs/architecture/AUTH-READINESS.md) is the single
source of truth for milestones. Everything else is observed live: git, GitHub
CI, Modal apps/containers and local qualification relays. Nothing here writes,
deploys, dispatches or prints secret values; journal entries expose event
names only.
"""
from __future__ import annotations

import json
import re
import socket
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKLIST = ROOT / "docs/architecture/AUTH-READINESS.md"
HANDOFF = ROOT / "HANDOFF.md"
UI_MAP = ROOT / "docs/architecture/UI-BACKEND-MAP.md"
AUTH_RUNTIME = Path("B:/homelab/renderlab-inference/auth-runtime")
MODAL_CLI = Path("B:/homelab/renderlab-inference/security-venv/Scripts/modal.exe")
NORMAL_APPS = {"renderlab-render"}  # one setup (2026-12-11): Modal only renders; everything else is on Oracle

WORKSTREAMS = {
    "A": "Core features & accounts",
    "B": "Infrastructure & reliability",
    "E": "Email & integration",
    "P": "Platform gaps (audit)",
    "U": "UI features (Stitch)",
}
STATUS_WORDS = (("complete", "done"), ("in progress", "active"), ("remaining", "todo"))


@dataclass
class Milestone:
    id: str
    task: str
    status: str  # done | active | todo
    order: int | None
    detail: str

    @property
    def stream(self) -> str:
        return self.id[0]


@dataclass
class Check:
    name: str
    level: str  # ok | warn | bad | unknown
    summary: str
    detail: str = ""
    link: str = ""


@dataclass
class Snapshot:
    milestones: list[Milestone] = field(default_factory=list)
    checkpoint_date: str = ""
    checkpoint_lead: str = ""
    checkpoint_next: str = ""
    checks: list[Check] = field(default_factory=list)
    actions: list[str] = field(default_factory=list)


def _cell_status(text: str) -> str:
    low = text.lower()
    for word, status in STATUS_WORDS:
        if word in low:
            return status
    return "todo"


def _strip_md(text: str) -> str:
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    return text.replace("**", "").replace("`", "").strip()


def parse_checklist(markdown: str) -> list[Milestone]:
    """Parse rows of the 'Active to-do list' table: | ID | Task | Status | Order / acceptance |."""
    section = markdown.split("## Active to-do list", 1)
    if len(section) < 2:
        return []
    body = section[1].split("\n## ", 1)[0]
    out = []
    for line in body.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 4 or not re.fullmatch(r"[A-Z]\d+[a-z]?", cells[0]):
            continue
        detail = _strip_md(cells[3])
        m = re.match(r"(\d+)\s*[—-]\s*", detail)
        order = int(m.group(1)) if m else None
        out.append(Milestone(cells[0], _strip_md(cells[1]), _cell_status(cells[2]), order,
                             detail[m.end():] if m else detail))
    return out


def parse_handoff(markdown: str) -> tuple[str, str, str]:
    """Return (date, lead sentence, next action) of the current checkpoint."""
    m = re.search(r"^## Current checkpoint\s*-\s*(\S+)\s*\n+(.+?)(?:\n\n|\Z)", markdown, re.M | re.S)
    if not m:
        return "", "", ""
    para = _strip_md(m.group(2))
    lead = re.split(r"(?<=\.)\s", para, 1)[0]
    nxt = re.search(r"Next:\s*(.+?\.)(?:\s|$)", para)
    return m.group(1), lead, nxt.group(1) if nxt else ""


@dataclass
class Pause:
    item: str
    since: str
    why: str
    resumes: str


def parse_pauses(markdown: str) -> list[Pause]:
    """Parse rows of the '## Paused work' table: | Item | Since | Why | Resumes when |."""
    section = markdown.split("## Paused work", 1)
    if len(section) < 2:
        return []
    out = []
    for line in section[1].split("\n## ", 1)[0].splitlines():
        cells = [_strip_md(c) for c in line.strip().strip("|").split("|")]
        if len(cells) < 4 or not cells[0] or cells[0] in ("Item",) or set(cells[0]) <= set("-: "):
            continue
        out.append(Pause(*cells[:4]))
    return out


def parse_owner_actions(markdown: str) -> list[str]:
    """Bullets of the '## Waiting on owner' section: steps only the owner can take (shown as Your move)."""
    section = markdown.split("## Waiting on owner", 1)
    if len(section) < 2:
        return []
    return [_strip_md(line.strip()[2:]) for line in section[1].split("\n## ", 1)[0].splitlines()
            if line.strip().startswith("- ") and line.strip()[2:].strip()]


UI_STATES = (("🟢", "covered"), ("🟠", "backend_missing"), ("🔵", "ui_missing"), ("⚪", "ui_only"))


@dataclass
class UiItem:
    area: str
    element: str
    state: str  # covered | backend_missing | ui_missing | ui_only
    backend: str
    note: str


def parse_ui_map(markdown: str) -> list[UiItem]:
    """Parse rows of the '## Map' table: | Area | UI element | Status | Backend | Note |."""
    section = markdown.split("## Map", 1)
    if len(section) < 2:
        return []
    out = []
    for line in section[1].split("\n## ", 1)[0].splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 5:
            continue
        state = next((s for icon, s in UI_STATES if cells[2].startswith(icon)), None)
        if state:
            out.append(UiItem(cells[0], _strip_md(cells[1]), state, _strip_md(cells[3]), _strip_md(cells[4])))
    return out


def _run(cmd: list[str], timeout: int = 20) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=timeout,
                           encoding="utf-8", errors="replace")
        return p.returncode, p.stdout.strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, str(e)


def git_check(fetch: bool = True) -> Check:
    if fetch:
        _run(["git", "fetch", "--quiet"], timeout=30)
    rc, branch = _run(["git", "rev-parse", "--abbrev-ref", "HEAD"])
    if rc:
        return Check("Code (git)", "unknown", "git not readable")
    _, dirty = _run(["git", "status", "--porcelain"])
    _, counts = _run(["git", "rev-list", "--left-right", "--count", "HEAD...@{u}"])
    ahead, behind = (counts.split() + ["?", "?"])[:2]
    _, last = _run(["git", "log", "-1", "--format=%h · %s · %cr"])
    problems = []
    if dirty:
        problems.append(f"{len(dirty.splitlines())} uncommitted file(s)")
    if ahead not in ("0", "?"):
        problems.append(f"{ahead} commit(s) not pushed")
    if behind not in ("0", "?"):
        problems.append(f"{behind} new commit(s) on GitHub not pulled")
    level = "warn" if problems else "ok"
    summary = ", ".join(problems) if problems else f"{branch} clean and in sync with GitHub"
    return Check("Code (git)", level, summary, f"Latest commit: {last}")


def ci_check() -> Check:
    rc, out = _run(["gh", "run", "list", "-L", "12", "--json",
                    "workflowName,conclusion,status,displayTitle,url,headSha"])
    if rc:
        return Check("Automated tests (CI)", "unknown", "GitHub CLI unavailable")
    runs = json.loads(out or "[]")
    latest = {}
    for r in runs:
        latest.setdefault(r["workflowName"], r)
    if not latest:
        return Check("Automated tests (CI)", "unknown", "No runs found")
    failed = [n for n, r in latest.items() if r["status"] == "completed" and r["conclusion"] != "success"]
    running = [n for n, r in latest.items() if r["status"] != "completed"]
    if failed:
        level, summary = "bad", "Failing: " + ", ".join(failed)
    elif running:
        level, summary = "warn", "Running: " + ", ".join(running)
    else:
        level, summary = "ok", f"All {len(latest)} checks passed"
    first = next(iter(latest.values()))
    return Check("Automated tests (CI)", level, summary, f"For: {first['displayTitle']}", first["url"])


def modal_check() -> Check:
    if not MODAL_CLI.exists():
        return Check("Cloud (Modal)", "unknown", "Modal CLI not found")
    rc, apps_out = _run([str(MODAL_CLI), "app", "list", "--json"], timeout=40)
    rc2, cont_out = _run([str(MODAL_CLI), "container", "list", "--json"], timeout=40)
    if rc or rc2:
        return Check("Cloud (Modal)", "unknown", "Modal not reachable")
    # Modal 1.7.0 renamed the list JSON keys (State -> state, Description -> description).
    apps = [a for a in json.loads(apps_out or "[]") if a.get("State", a.get("state")) not in ("stopped",)]
    containers = json.loads(cont_out or "[]")
    # A starting or stopping test app can have no name yet; show its ID instead of crashing.
    names = {a.get("Description", a.get("description")) or a.get("App ID", a.get("app_id")) or "(unnamed app)"
             for a in apps}
    extra = sorted(n for n in names if n not in NORMAL_APPS)
    missing = sorted(NORMAL_APPS - names)
    summary = f"{len(apps)} app(s) live, {len(containers)} container(s) running"
    level = "ok"
    notes = []
    if extra:
        level = "warn"
        notes.append("Unexpected app(s): " + ", ".join(extra))
    if missing:
        level = "bad"
        notes.append("Missing: " + ", ".join(missing))
    busy = containers  # idle = no containers; any container is a render in progress
    if busy:
        level = "warn" if level == "ok" else level
        notes.append("Containers running = GPU/CPU work in progress (costs money)")
    return Check("Cloud (Modal)", level, summary, "; ".join(notes) or "Normal: only the GPU render app, no containers while idle")


ORACLE_HEALTH = "https://79-72-92-247.sslip.io/health"  # the live API on the Oracle host


def oracle_check() -> Check:
    """Live API reachable (Oracle host: API, job writer, prompt writer)."""
    from urllib.request import urlopen
    try:
        with urlopen(ORACLE_HEALTH, timeout=6) as r:
            ok = r.status == 200 and b'"ok"' in r.read(200)
    except OSError:
        ok = False
    if ok:
        return Check("Servers (Oracle)", "ok", "API up", "API, job writer and prompt writer on the Oracle host")
    return Check("Servers (Oracle)", "bad", "API not answering", "Check the Oracle servers (renderlab-api)")

ORACLE_SSH_KEY = Path("B:/homelab/renderlab-inference/oracle/renderlab-oracle")
ORACLE_HOSTS = {"api": "79.72.92.247", "prompt": "145.241.222.74"}
KEEP_BUSY_REPORT = ("sudo env STATE_DIRECTORY=/var/lib/private/renderlab-keepbusy "
                    "python3 /opt/renderlab/ops/keep_busy.py --report")
BACKUP_STATE = ('echo "$(systemctl show renderlab-backup.service -p Result --value) '
                '$(date -d "$(systemctl show renderlab-backup.service -p ExecMainExitTimestamp --value)" +%s 2>/dev/null || echo 0)"')


def safety_level(backup_result: str, backup_age_h: float, reports: dict) -> tuple[str, str, str]:
    """B4 + B5 verdict: (level, summary, detail). reports = {host: keep_busy --report dict or None}."""
    notes, level = [], "ok"
    if backup_result != "success" or backup_age_h > 2:
        level = "bad"
        notes.append(f"Backup problem: last run {backup_result or 'unknown'}, {backup_age_h:.0f} h ago")
    else:
        notes.append(f"Backup {backup_age_h * 60:.0f} min ago")
    for host, r in reports.items():
        if not r or not r.get("samples"):
            level = "bad"
            notes.append(f"{host}: keep-busy not reporting")
            continue
        days, p = r["days"], r["p95_cpu"]
        if p <= 20 and days >= 1:
            level = "bad"
            notes.append(f"{host}: CPU p95 {p}% at/below Oracle's 20% idle line")
        elif days < 7:
            level = "warn" if level == "ok" else level
            notes.append(f"{host}: p95 {p}% ({days} of 7 days)")
        else:
            notes.append(f"{host}: p95 {p}% over 7 days")
    summary = {"ok": "Backups fresh, servers above the idle line",
               "warn": "Backups fresh; keep-busy still building its 7-day record",
               "bad": "Needs attention"}[level]
    return level, summary, " · ".join(notes)


def safety_check() -> Check:
    """B4 (history backup freshness) and B5 (keep-busy 7-day CPU p95) on the Oracle servers, over SSH."""
    if not ORACLE_SSH_KEY.exists():
        return Check("Server safety (Oracle)", "unknown", "SSH key not found on this PC")
    ssh = ["ssh", "-i", str(ORACLE_SSH_KEY), "-o", "BatchMode=yes", "-o", "ConnectTimeout=8"]
    reports, backup_result, backup_age_h = {}, "", 1e9
    for name, host in ORACLE_HOSTS.items():
        cmd = (BACKUP_STATE + "; " if name == "api" else "") + KEEP_BUSY_REPORT
        rc, out = _run(ssh + [f"ubuntu@{host}", cmd], timeout=30)
        lines = out.splitlines()
        if name == "api" and lines:
            parts = (lines.pop(0).split() + ["", "0"])[:2]
            backup_result = parts[0]
            backup_age_h = (time.time() - int(parts[1])) / 3600 if parts[1].isdigit() and int(parts[1]) else 1e9
        try:
            reports[name] = json.loads(lines[-1]) if rc == 0 and lines else None
        except ValueError:
            reports[name] = None
    level, summary_text, detail = safety_level(backup_result, backup_age_h, reports)
    return Check("Server safety (Oracle)", level, summary_text, detail)


def collect(fetch: bool = True, include_modal: bool = True) -> Snapshot:
    snap = Snapshot()
    snap.milestones = parse_checklist(CHECKLIST.read_text(encoding="utf-8"))
    snap.checkpoint_date, snap.checkpoint_lead, snap.checkpoint_next = parse_handoff(
        HANDOFF.read_text(encoding="utf-8"))
    snap.checks.append(git_check(fetch))
    snap.checks.append(ci_check())
    if include_modal:
        snap.checks.append(modal_check())
        snap.checks.append(safety_check())
    snap.checks.append(oracle_check())
    snap.actions = parse_owner_actions(CHECKLIST.read_text(encoding="utf-8"))
    return snap


def summary(fetch: bool = False, include_modal: bool = False) -> str:
    """Compact text of exactly what the dashboard shows; agents run this every turn to verify it."""
    snap = collect(fetch=fetch, include_modal=include_modal)
    ms = snap.milestones
    icon = {"done": "G", "active": "O", "todo": "-"}
    lines = [f"Overall {sum(m.status == 'done' for m in ms)}/{len(ms)}"]
    for key, name in WORKSTREAMS.items():
        group = [m for m in ms if m.stream == key]
        lines.append(f"{key} {sum(m.status == 'done' for m in group)}/{len(group)} {name}")
    upcoming = sorted((m for m in ms if m.status != "done"), key=lambda m: (m.status != "active", m.order or 99))
    lines.append("Next: " + " > ".join(f"{m.id}{'*' if m.status == 'active' else ''}" for m in upcoming))
    lines.append(f"Latest update ({snap.checkpoint_date}): {snap.checkpoint_lead}")
    lines += [f"[{c.level}] {c.name}: {c.summary}" for c in snap.checks]
    lines += [f"Paused: {p.item} (since {p.since}; resumes when {p.resumes})"
              for p in parse_pauses(CHECKLIST.read_text(encoding="utf-8"))]
    lines += [f"Your move: {a}" for a in snap.actions] or ["Your move: nothing waiting"]
    ui = parse_ui_map(UI_MAP.read_text(encoding="utf-8")) if UI_MAP.exists() else []
    counts = {s: sum(i.state == s for i in ui) for _, s in UI_STATES}
    lines.append("UI map: " + " ".join(f"{icon}{counts[s]}" for icon, s in UI_STATES))
    lines.append(f"Statuses: {' '.join(icon[m.status] + m.id for m in ms)}")
    return "\n".join(lines)


if __name__ == "__main__":
    import sys
    live = "--live" in sys.argv
    print(summary(fetch=live, include_modal=live))
