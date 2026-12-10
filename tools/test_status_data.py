"""Offline tests for the status dashboard parsers (no network, git or cloud)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import status_data as sd  # noqa: E402
import architecture  # noqa: E402

CHECKLIST = """# Title
## Active to-do list
| ID | Task | Status | Remaining order / acceptance |
|---|---|---|---|
| A1 | App architecture | 🟢 Complete | [evidence](x.md) |
| A7 | Account linking | ⚪ Remaining | 2 — Keep linking disabled. |
| B1b | Execution reliability | 🟠 In progress | 1 — Queue open. |
| E1 | Password recovery | 🟢 Complete (QA) | [Live](#x) |

## Historical
| A9 | Not a milestone | ⚪ Remaining | 9 — ignored |
"""

HANDOFF = """# Handoff
## Current checkpoint - 2026-12-08

B1b partial qualification: worker passed. Next: sign in and verify both receipts. [Evidence](x).

Older paragraph.
"""


class ParserTests(unittest.TestCase):
    def test_checklist_rows_only_from_active_section(self):
        ms = sd.parse_checklist(CHECKLIST)
        self.assertEqual([m.id for m in ms], ["A1", "A7", "B1b", "E1"])
        self.assertEqual([m.status for m in ms], ["done", "todo", "active", "done"])
        self.assertEqual([m.order for m in ms], [None, 2, 1, None])
        self.assertEqual(ms[2].stream, "B")
        self.assertEqual(ms[1].detail, "Keep linking disabled.")

    def test_owner_actions_section(self):
        md = "## Waiting on owner\n\nIntro.\n\n- **B3**: approve the migration\n- \n- Create token\n\n## Paused work\n- not this\n"
        self.assertEqual(sd.parse_owner_actions(md), ["B3: approve the migration", "Create token"])
        self.assertEqual(sd.parse_owner_actions("# none"), [])

    def test_paused_work_table(self):
        md = CHECKLIST + """
## Paused work
| Item | Since | Why | Resumes when |
|---|---|---|---|
| Stitch prompts C-E | 2026-12-09 | Stitch daily limit | Limit resets |

## Other
| X | y | z | w |
"""
        ps = sd.parse_pauses(md)
        self.assertEqual([(p.item, p.resumes) for p in ps], [("Stitch prompts C-E", "Limit resets")])
        self.assertEqual(sd.parse_pauses(CHECKLIST), [])

    def test_repository_checklist_parses(self):
        ms = sd.parse_checklist(sd.CHECKLIST.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(ms), 10)
        self.assertTrue({m.stream for m in ms} <= set(sd.WORKSTREAMS))

    def test_handoff_checkpoint(self):
        date, lead, nxt = sd.parse_handoff(HANDOFF)
        self.assertEqual(date, "2026-12-08")
        self.assertEqual(lead, "B1b partial qualification: worker passed.")
        self.assertEqual(nxt, "sign in and verify both receipts.")


UI_MAP = """# Map doc
| Key | Meaning |
|---|---|
| 🟢 Covered | legend row is ignored |

## Map
| Area | UI element | Status | Backend | Note |
|---|---|---|---|---|
| Studio | Prompt box | 🟢 Covered | `app_run` | |
| Library | Folders | 🟠 Backend missing | none | needs store |
| Auth | Sign-in page | 🔵 UI missing | Supabase | |
| Studio | Zoom | ⚪ UI only | | |
"""


class UiMapTests(unittest.TestCase):
    def test_rows_only_from_map_section(self):
        items = sd.parse_ui_map(UI_MAP)
        self.assertEqual([i.state for i in items], ["covered", "backend_missing", "ui_missing", "ui_only"])
        self.assertEqual(items[0].backend, "app_run")
        self.assertEqual(items[1].note, "needs store")

    def test_repository_map_parses(self):
        items = sd.parse_ui_map(sd.UI_MAP.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(items), 20)
        states = {i.state for i in items}
        self.assertIn("covered", states)
        self.assertLessEqual(states, {"covered", "backend_missing", "ui_missing", "ui_only"})


class ArchitectureTests(unittest.TestCase):
    def test_box_status_rules(self):
        by_id = {"A1": "done", "A7": "todo", "B1b": "active"}
        self.assertEqual(architecture.box_status("live", by_id), "done")
        self.assertEqual(architecture.box_status(["A1"], by_id), "done")
        self.assertEqual(architecture.box_status(["A7"], by_id), "todo")
        self.assertEqual(architecture.box_status(["A1", "A7"], by_id), "active")
        self.assertEqual(architecture.box_status(["B1b"], by_id), "active")

    def test_every_mapped_id_exists_in_checklist(self):
        ids = {m.id for m in sd.parse_checklist(sd.CHECKLIST.read_text(encoding="utf-8"))}
        for box in architecture.BOXES:
            if box[6] != "live":
                self.assertTrue(set(box[6]) <= ids, box[4])

    def test_committed_svg_is_current(self):
        self.assertEqual(architecture.OUT.read_text(encoding="utf-8").strip(), architecture.render().strip(),
                         "Run python tools/architecture.py to refresh the committed SVG")


class ModalCheckTests(unittest.TestCase):
    def test_unnamed_app_does_not_crash(self):
        """A test app that is starting or stopping can be listed with no name (dashboard crash 2026-12-10)."""
        import json
        apps = [{"app_id": "ap-x", "description": None, "state": "ephemeral"}] + [
            {"app_id": f"ap-{n}", "description": n, "state": "deployed"} for n in sd.NORMAL_APPS]
        real_run, real_exists = sd._run, sd.MODAL_CLI
        try:
            sd._run = lambda cmd, timeout=0: (0, json.dumps(apps if "app" in cmd else []))
            sd.MODAL_CLI = Path(__file__)
            check = sd.modal_check()
        finally:
            sd._run, sd.MODAL_CLI = real_run, real_exists
        self.assertEqual(check.level, "warn")
        self.assertIn("ap-x", check.detail)


if __name__ == "__main__":
    unittest.main()
