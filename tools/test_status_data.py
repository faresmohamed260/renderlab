"""Offline tests for the status dashboard parsers (no network, git or cloud)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import status_data as sd  # noqa: E402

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

    def test_repository_checklist_parses(self):
        ms = sd.parse_checklist(sd.CHECKLIST.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(ms), 10)
        self.assertTrue({m.stream for m in ms} <= set(sd.WORKSTREAMS))

    def test_handoff_checkpoint(self):
        date, lead, nxt = sd.parse_handoff(HANDOFF)
        self.assertEqual(date, "2026-12-08")
        self.assertEqual(lead, "B1b partial qualification: worker passed.")
        self.assertEqual(nxt, "sign in and verify both receipts.")


if __name__ == "__main__":
    unittest.main()
