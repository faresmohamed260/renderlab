"""RenderLab project status dashboard (local, read-only).

Run with tools/status-dashboard.ps1. Milestones come from the authoritative
checklist in the repository; health tiles are observed live. Nothing on this
page writes, deploys or reveals secrets.
"""
from __future__ import annotations

import sys
import time
from html import escape
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

sys.path.insert(0, str(Path(__file__).resolve().parent))
import status_data as sd  # noqa: E402
import architecture  # noqa: E402

REPO_URL = "https://github.com/faresmohamed260/renderlab"
STATUS_ICON = {"done": "🟢", "active": "🟠", "todo": "⚪"}
STATUS_TEXT = {"done": "Complete", "active": "In progress", "todo": "Remaining"}
UI_STATE = {
    "covered": ("🟢", "Covered"),
    "backend_missing": ("🟠", "Backend missing"),
    "ui_missing": ("🔵", "UI missing"),
    "ui_only": ("⚪", "UI only"),
}
LEVEL = {
    "ok": ("🟢", "OK", "#2e9d5b"),
    "warn": ("🟠", "Attention", "#d9822b"),
    "bad": ("🔴", "Problem", "#d64545"),
    "unknown": ("⚪", "Unknown", "#8a8f98"),
}

st.set_page_config(page_title="RenderLab status", page_icon="🧭", layout="wide")
st.markdown(
    """
    <style>
      .block-container {padding-top: 1.6rem; max-width: 1200px;}
      .card {border-radius: 14px; padding: 16px 18px; border: 1px solid rgba(128,128,128,.25);
             background: rgba(128,128,128,.06); height: 100%;}
      .card h4 {margin: 0 0 4px 0; font-size: 1.05rem;}
      .muted {opacity: .7; font-size: .85rem;}
      .big {font-size: 2.1rem; font-weight: 700; line-height: 1.1;}
      .bar {height: 10px; border-radius: 6px; background: rgba(128,128,128,.2); overflow: hidden; margin: 8px 0 4px;}
      .bar > span {display: block; height: 100%; border-radius: 6px;}
      .action {border-left: 6px solid #d9822b; background: rgba(217,130,43,.12); border-radius: 10px;
               padding: 12px 16px; font-size: 1.05rem; margin-bottom: 6px;}
      .calm {border-left: 6px solid #2e9d5b; background: rgba(46,157,91,.10); border-radius: 10px;
             padding: 12px 16px; font-size: 1.05rem;}
      .pause {border-left: 6px solid #5b7bd6; background: rgba(91,123,214,.10); border-radius: 10px;
              padding: 10px 16px; margin-top: 6px;}
      .step {padding: 8px 12px; border-radius: 10px; margin-bottom: 6px; border: 1px solid rgba(128,128,128,.2);}
      .step.now {border: 2px solid #d9822b; background: rgba(217,130,43,.08);}
      .tag {font-size: .72rem; font-weight: 700; padding: 2px 8px; border-radius: 999px; margin-left: 6px;
            background: #d9822b; color: white;}
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data(ttl=300, show_spinner=False)
def modal_cached():
    return sd.modal_check()


@st.cache_data(ttl=300, show_spinner=False)
def safety_cached():
    return sd.safety_check()


@st.cache_data(ttl=55, show_spinner=False)
def git_cached():
    return sd.git_check(fetch=True)


@st.cache_data(ttl=55, show_spinner=False)
def ci_cached():
    return sd.ci_check()


def bar(pct: float, color: str) -> str:
    return f'<div class="bar"><span style="width:{pct:.0f}%;background:{color}"></span></div>'


@st.fragment(run_every=60)
def dashboard():
    # Fast, local data first so the page paints immediately; slow network checks fill in last.
    snap = sd.Snapshot()
    snap.milestones = sd.parse_checklist(sd.CHECKLIST.read_text(encoding="utf-8"))
    snap.checkpoint_date, snap.checkpoint_lead, snap.checkpoint_next = sd.parse_handoff(
        sd.HANDOFF.read_text(encoding="utf-8"))
    snap.actions = sd.parse_owner_actions(sd.CHECKLIST.read_text(encoding="utf-8"))
    ms = snap.milestones

    # Heartbeat for the page watchdog below (epoch seconds of this refresh).
    st.markdown(f'<div id="rl-heartbeat" data-ts="{int(time.time())}" style="display:none"></div>', unsafe_allow_html=True)
    head_l, head_r = st.columns([3, 1])
    head_l.markdown("## 🧭 RenderLab status")
    head_r.markdown(f'<div class="muted" style="text-align:right;padding-top:14px">Updated {time.strftime("%H:%M:%S")} · auto every 60s</div>',
                    unsafe_allow_html=True)

    # 1. Your action (the one thing that matters to you right now)
    if snap.actions:
        for a in snap.actions:
            st.markdown(f'<div class="action">👉 <b>Your move:</b> {escape(a)}</div>', unsafe_allow_html=True)
    else:
        st.markdown('<div class="calm">✅ <b>Nothing waiting on you.</b></div>', unsafe_allow_html=True)
    for p in sd.parse_pauses(sd.CHECKLIST.read_text(encoding="utf-8")):
        st.markdown(f'<div class="pause">⏸️ <b>Paused:</b> {escape(p.item)} <span class="muted">since {escape(p.since)}</span>'
                    f'<br><span class="muted">Why: {escape(p.why)} · Resumes when: {escape(p.resumes)}</span></div>',
                    unsafe_allow_html=True)
    if snap.checkpoint_lead:
        st.markdown(f'<div class="muted" style="margin-top:8px">📝 <b>Latest update</b> '
                    f'({escape(snap.checkpoint_date)}): {escape(snap.checkpoint_lead)}</div>',
                    unsafe_allow_html=True)
    st.write("")

    # 2. Progress
    done = sum(m.status == "done" for m in ms)
    active = sum(m.status == "active" for m in ms)
    total = len(ms) or 1
    cols = st.columns([1.3] + [1] * len(sd.WORKSTREAMS))
    with cols[0]:
        st.markdown(
            f'<div class="card"><h4>Overall</h4><div class="big">{done} / {total}</div>'
            f'{bar(100 * done / total, "#2e9d5b")}'
            f'<div class="muted">🟢 {done} done · 🟠 {active} active · ⚪ {total - done - active} left</div></div>',
            unsafe_allow_html=True)
    for col, (key, name) in zip(cols[1:], sd.WORKSTREAMS.items()):
        group = [m for m in ms if m.stream == key]
        d = sum(m.status == "done" for m in group)
        n = len(group) or 1
        col.markdown(
            f'<div class="card"><h4>{key} · {escape(name)}</h4><div class="big">{d}/{len(group)}</div>'
            f'{bar(100 * d / n, "#4c78d8")}'
            f'<div class="muted">{"".join(STATUS_ICON[m.status] for m in group)}</div></div>',
            unsafe_allow_html=True)
    st.write("")

    # 3. Road ahead + health
    left, right = st.columns([1, 1])
    with left:
        st.markdown("#### 🛣️ Road ahead")
        upcoming = sorted((m for m in ms if m.status != "done"),
                          key=lambda m: (m.status != "active", m.order or 99))
        for i, m in enumerate(upcoming, 1):
            now = m.status == "active"
            tag = '<span class="tag">NOW</span>' if now else ""
            st.markdown(f'<div class="step {"now" if now else ""}">{i}. {STATUS_ICON[m.status]} '
                        f'<b>{m.id}</b> — {escape(m.task)}{tag}</div>', unsafe_allow_html=True)
        st.markdown('<div class="step">🏁 Production ready</div>', unsafe_allow_html=True)
    with right:
        st.markdown("#### 🩺 Health right now")
        health = st.empty()

    # 4. Architecture picture, recolored from the checklist on every refresh
    st.write("")
    st.markdown("#### 🗺️ System map")
    st.markdown(f'<div style="max-width:900px;margin:auto">{architecture.render(ms)}</div>',
                unsafe_allow_html=True)

    # 5. UI <-> backend map (from docs/architecture/UI-BACKEND-MAP.md)
    st.write("")
    st.markdown("#### 🧩 UI ↔ backend map (Stitch design)")
    ui = sd.parse_ui_map(sd.UI_MAP.read_text(encoding="utf-8")) if sd.UI_MAP.exists() else []
    if ui:
        ucols = st.columns(len(UI_STATE))
        for col, (state, (icon, label)) in zip(ucols, UI_STATE.items()):
            col.markdown(f'<div class="card"><h4>{icon} {label}</h4>'
                         f'<div class="big">{sum(i.state == state for i in ui)}</div></div>',
                         unsafe_allow_html=True)
        for state, (icon, label) in UI_STATE.items():
            rows = [i for i in ui if i.state == state]
            if not rows:
                continue
            with st.expander(f"{icon} {label} ({len(rows)})", expanded=state in ("backend_missing", "ui_missing")):
                st.dataframe([{"Area": i.area, "UI element": i.element, "Backend": i.backend, "Note": i.note}
                              for i in rows], hide_index=True, use_container_width=True)
        st.markdown(f'<div class="muted">From <a href="{REPO_URL}/blob/main/docs/architecture/UI-BACKEND-MAP.md" '
                    f'target="_blank">UI-BACKEND-MAP.md</a>, the read-only audit of the Stitch design.</div>',
                    unsafe_allow_html=True)
    else:
        st.info("No UI map yet.")

    # 6. Master list
    st.write("")
    st.markdown("#### 📋 Master to-do list")
    st.dataframe(
        [{"ID": m.id, "Task": m.task, "Status": f"{STATUS_ICON[m.status]} {STATUS_TEXT[m.status]}"} for m in ms],
        hide_index=True, use_container_width=True, height=36 * (len(ms) + 1) + 4)

    # 5. Details, folded away on purpose
    with st.expander("🔎 Latest checkpoint (details)"):
        st.markdown(f"**{snap.checkpoint_date}** — {snap.checkpoint_lead}")
        if snap.checkpoint_next:
            st.markdown(f"**Next (from handoff):** {snap.checkpoint_next}")
        st.markdown(f"[Checklist]({REPO_URL}/blob/main/docs/architecture/AUTH-READINESS.md) · "
                    f"[Handoff]({REPO_URL}/blob/main/HANDOFF.md) · [Repository]({REPO_URL})")
    with st.expander("ℹ️ Where this comes from"):
        st.markdown(
            "- **Milestones**: the repository checklist, the same file every agent (Claude or GPT) must update.\n"
            "- **Health**: checked live from git, GitHub, Modal and this PC every minute (Modal every 5 min).\n"
            "- Nobody types numbers into this page, so if an agent claims progress that isn't in the "
            "checklist or on GitHub, it won't show here.")

    # Slow checks last (git fetch, GitHub CI, Modal), rendered into the reserved health slot.
    with health.container():
        with st.spinner("Checking GitHub and Modal…"):
            snap.checks = [git_cached(), ci_cached(), modal_cached(), sd.oracle_check(), safety_cached()]
        for c in snap.checks:
            icon, label, color = LEVEL[c.level]
            link = f' · <a href="{escape(c.link)}" target="_blank">open</a>' if c.link else ""
            st.markdown(
                f'<div class="step" style="border-left:6px solid {color}">{icon} <b>{escape(c.name)}</b> '
                f'<span class="muted">({label})</span><br>{escape(c.summary)}'
                f'<div class="muted">{escape(c.detail)}{link}</div></div>',
                unsafe_allow_html=True)


# Page watchdog: if the tab stops receiving refreshes (PC sleep, dropped connection, server restart),
# reload it so it never shows stale status. Fresh = heartbeat younger than 3 minutes.
WATCHDOG = """<script>
const top_ = window.parent;
setInterval(() => {
  const hb = top_.document.getElementById("rl-heartbeat");
  const age = hb ? Date.now() / 1000 - Number(hb.dataset.ts) : Infinity;
  if (age > 180) {
    fetch(top_.location.origin + "/_stcore/health", {cache: "no-store"}).then(r => { if (r.ok) top_.location.reload(); }).catch(() => {});
  }
}, 30000);
</script>"""
components.html(WATCHDOG, height=0)
dashboard()
