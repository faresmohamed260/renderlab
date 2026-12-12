"""Offline tests for the P4 GPU render worker logic (render_worker.py) and pool app boundaries."""
import hashlib
import json
import tempfile
import threading
import unittest
from pathlib import Path

from render_worker import (BundleError, isolate_outputs, start_decision, Slots, check_input, manifest, output_files, output_name,
                           parse_bundle, render_key, staged_key)

TASK = "a" * 32


def bundle(**over):
    value = {"version": 1, "task": TASK, "graph": {"1": {"class_type": "LoadImage", "inputs": {"image": "input-0.png"}}},
             "inputs": [{"name": "input-0.png", "sha256": hashlib.sha256(b"img").hexdigest(), "size": 3}]}
    value.update(over)
    return json.dumps(value).encode()


class BundleTests(unittest.TestCase):
    def test_valid(self):
        graph, inputs = parse_bundle(TASK, bundle())
        self.assertIn("1", graph)
        self.assertEqual(check_input(inputs[0], b"img"), b"img")

    def test_rejects(self):
        bad = [
            ("other task", TASK, bundle(task="b" * 32)),
            ("bad task id", "../x", bundle()),
            ("extra field", TASK, bundle(owner="x")),
            ("version", TASK, bundle(version=2)),
            ("empty graph", TASK, bundle(graph={})),
            ("node not dict", TASK, bundle(graph={"1": "x"})),
            ("path name", TASK, bundle(inputs=[{"name": "../etc/passwd", "sha256": "0" * 64, "size": 1}])),
            ("dup name", TASK, bundle(inputs=[{"name": "input-0.png", "sha256": "0" * 64, "size": 1}] * 2)),
            ("bad hash", TASK, bundle(inputs=[{"name": "input-0.png", "sha256": "x", "size": 1}])),
            ("huge", TASK, bundle(inputs=[{"name": "input-0.png", "sha256": "0" * 64, "size": 10 ** 9}])),
            ("not json", TASK, b"{"),
            ("too big", TASK, b" " * (2 * 1024 * 1024 + 1)),
        ]
        for label, task, raw in bad:
            with self.subTest(label), self.assertRaises(BundleError):
                parse_bundle(task, raw)

    def test_outputs_isolated_per_task(self):
        graph = {"1": {"class_type": "LoadImage", "inputs": {"image": "input-0.png"}},
                 "6": {"class_type": "SaveImage", "inputs": {"filename_prefix": "background-removal"}}}
        isolate_outputs(graph, TASK)
        self.assertEqual(graph["6"]["inputs"]["filename_prefix"], "r-" + TASK)
        with self.assertRaises(BundleError):
            isolate_outputs({"1": {"class_type": "LoadImage", "inputs": {}}}, TASK)

    def test_input_hash_checked(self):
        _, inputs = parse_bundle(TASK, bundle())
        with self.assertRaises(BundleError):
            check_input(inputs[0], b"tampered")

    def test_keys(self):
        self.assertEqual(staged_key(TASK), f"v1/staged/{TASK}/request.json")
        self.assertEqual(render_key(TASK, "manifest.json"), f"v1/renders/{TASK}/manifest.json")


class OutputTests(unittest.TestCase):
    def test_outputs_confined_and_ordered(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "sub").mkdir()
            entry = {"outputs": {"9": {"images": [{"filename": "b.png", "subfolder": "", "type": "output"}]},
                                 "4": {"images": [{"filename": "a.png", "subfolder": "sub", "type": "output"},
                                                  {"filename": "t.png", "subfolder": "", "type": "temp"}]}}}
            files = output_files(entry, d)
            self.assertEqual([(n, f.name) for n, f in files], [("4", "a.png"), ("9", "b.png")])
            with self.assertRaises(BundleError):
                output_files({"outputs": {"1": {"images": [{"filename": "../../x.png", "subfolder": "",
                                                            "type": "output"}]}}}, d)

    def test_names_and_manifest(self):
        self.assertEqual(output_name(0, "/x/ComfyUI_0001_.png"), ("out-00.png", "image/png"))
        with self.assertRaises(BundleError):
            output_name(0, "/x/a.exe")
        m = manifest(TASK, "fibo-2", [(render_key(TASK, "out-00.png"), "image/png", b"abc", "9", "x_00001_.png")],
                     started=1.0, completed=2.0, worker="ta-1")
        self.assertEqual(m["outputs"][0]["sha256"], hashlib.sha256(b"abc").hexdigest())
        self.assertEqual(m["status"], "succeeded")
        self.assertEqual((m["outputs"][0]["node"], m["outputs"][0]["name"]), ("9", "x_00001_.png"))


class StartRecordTests(unittest.TestCase):
    def test_moved_input_is_not_rendered_again(self):
        self.assertEqual(start_decision(404, b"", "ta-1"), "fresh")
        self.assertEqual(start_decision(200, b'{"worker": "ta-1"}', "ta-1"), "fresh")
        self.assertEqual(start_decision(200, b'{"worker": "ta-0"}', "ta-1"), "restarted")
        self.assertEqual(start_decision(200, b"garbage", "ta-1"), "restarted")
        with self.assertRaises(RuntimeError):
            start_decision(503, b"", "ta-1")


class SlotTests(unittest.TestCase):
    def test_one_render_per_slot(self):
        slots = Slots(2)
        a, b = slots.acquire(), slots.acquire()
        self.assertNotEqual(a, b)
        with self.assertRaises(TimeoutError):
            slots.acquire(timeout=0.05)
        threading.Timer(0.05, slots.release, (a,)).start()
        self.assertEqual(slots.acquire(timeout=2), a)
        with self.assertRaises(ValueError):
            Slots(0)


class FailureNoteTests(unittest.TestCase):
    """Owner 2026-12-11: failures reported natively (ComfyUI /history, Modal re-run), codes only."""
    def test_note_codes_and_node_type(self):
        from render_worker import failure_note, read_failure
        self.assertEqual(failure_note("timed_out"), {"error": "timed_out"})
        self.assertEqual(failure_note("render_error", "KSampler"), {"error": "render_error", "node_type": "KSampler"})
        self.assertEqual(failure_note("render_error", "/root/secret prompt?"), {"error": "render_error"})
        with self.assertRaises(ValueError):
            failure_note("anything")
        self.assertEqual(read_failure(b'{"error":"no_output"}'), {"error": "no_output"})
        for bad in (None, b"", b"[]", b'{"error":"x"}', b"not json"):
            self.assertIsNone(read_failure(bad))

    def test_comfy_error_node(self):
        from render_worker import comfy_error_node
        entry = {"status": {"status_str": "error", "messages": [
            ["execution_start", {"prompt_id": "p"}],
            ["execution_error", {"prompt_id": "p", "node_id": "7", "node_type": "VAEDecode",
                                 "exception_message": "CUDA out of memory at /root/x"}]]}}
        self.assertEqual(comfy_error_node(entry), "VAEDecode")
        self.assertIsNone(comfy_error_node({"status": {"messages": "odd"}}))
        self.assertIsNone(comfy_error_node(None))

    def test_worker_reports_failures_and_pool_limit(self):
        src = (Path(__file__).resolve().parent / "render_pool_app.py").read_text(encoding="utf-8")
        for required in ('self._failed(task, "gpu_stopped", status="interrupted")', 'self._failed(task, "timed_out")',
                         "/interrupt", "deadline = time.monotonic() + limit",
                         'self._failed(task, code, node=node)',
                         'self._failed(task, "no_output")', "def render(self, task: str, limit: int = RENDER_LIMIT)"):
            self.assertIn(required, src)
        self.assertNotIn("exception_message", src)  # ComfyUI's free text never leaves the GPU
        hist = (Path(__file__).resolve().parent / "history_app.py").read_text(encoding="utf-8")
        self.assertIn('return int(pool.get("render_limit_seconds") or 60)', hist)
        self.assertNotIn("limit: int = modal.parameter", src)  # R2: never a pool/snapshot parameter


class PoolAppBoundaryTests(unittest.TestCase):
    def test_worker_boundaries(self):
        src = (Path(__file__).resolve().parent / "render_pool_app.py").read_text(encoding="utf-8")
        for required in ('modal.App("renderlab-render")', "retries=0", "restrict_modal_access=True",
                         "models.read_only()", '"renderlab-r2-render"', "manifest.json"):
            self.assertIn(required, src)
        for forbidden in ("psycopg", "renderlab-history-state", "renderlab-inference-state", "renderlab-r2\"",
                          "RENDERLAB_AUTH_JOB_DSN", "requires_proxy_auth", "web_server", "asgi_app"):
            self.assertNotIn(forbidden, src)

    def test_snapshot_never_captures_secrets_or_identity(self):
        """Fast GPU start: what runs before the memory snapshot is shared by every restored container."""
        import ast
        tree = ast.parse((Path(__file__).resolve().parent / "render_pool_app.py").read_text(encoding="utf-8"))
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Render")
        methods = {f.name: f for f in cls.body if isinstance(f, ast.FunctionDef)}

        def snap_flag(f):
            for d in f.decorator_list:
                if isinstance(d, ast.Call) and ast.unparse(d.func) == "modal.enter":
                    return {k.arg: ast.unparse(k.value) for k in d.keywords}.get("snap")
        self.assertEqual(snap_flag(methods["start_comfy"]), "True")
        self.assertEqual(snap_flag(methods["attach"]), "False")
        before = ast.unparse(methods["start_comfy"])
        # R3: the one allowed read is the snapshot marker (which task ran this hook); it is never an identity.
        marker = "self.snap_task = os.environ.get('MODAL_TASK_ID')"
        self.assertIn(marker, before)
        before = before.replace(marker, "")
        for forbidden in ("environ", "Signer", "MODAL_TASK_ID", "self.worker", "self.r2", "uuid", "Slots"):
            self.assertNotIn(forbidden, before)
        after = ast.unparse(methods["attach"])
        for required in ("Signer", "self.worker", "uuid.uuid4()", "Slots"):
            self.assertIn(required, after)
        worker_line = next(l for l in after.splitlines() if "self.worker =" in l)
        self.assertNotIn("snap_task", worker_line)


class WarmupGraphTests(unittest.TestCase):
    def test_fibo_warmup_matches_template_and_lite_weights(self):
        import json
        from render_warmup import warmup_graph
        reg = Path(__file__).resolve().parent.parent / "workflow-registry"
        template = json.loads((reg / "apps/fibo-generate/workflow.api.json").read_text(encoding="utf-8"))
        lite = json.loads((reg / "lite/variants.json").read_text(encoding="utf-8"))
        graph = warmup_graph("fibo-2")
        self.assertEqual({k: v["class_type"] for k, v in graph.items()}, {k: v["class_type"] for k, v in template.items()})
        files = json.dumps(lite)
        self.assertIn(graph["1"]["inputs"]["unet_name"], files)
        self.assertIn(graph["2"]["inputs"]["clip_name"], files)
        self.assertEqual(graph["3"]["inputs"], template["3"]["inputs"])
        self.assertIsNone(warmup_graph("birefnet"))

if __name__ == "__main__":
    unittest.main()
