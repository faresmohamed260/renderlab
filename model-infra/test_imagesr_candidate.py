"""Offline gate for the pinned candidate. Does not imply ComfyUI or GPU qualification."""
import json
import unittest
from pathlib import Path
from jsonschema import Draft202012Validator

ROOT=Path(__file__).resolve().parent.parent/"workflow-registry"
CANDIDATE=ROOT/"candidates"/"kandinsky-imagesr-2"
def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

class ImageSRCandidateTests(unittest.TestCase):
    def test_exact_control_contract(self):
        form=read(CANDIDATE/"form.json")
        Draft202012Validator(read(ROOT/"schema/form.schema.json")).validate(form)
        fields={f["id"]:f for f in form["modes"][0]["fields"]}
        self.assertEqual(set(fields),{"image","scale","creativity"})
        self.assertEqual([o["value"] for o in fields["scale"]["options"]],["x1","x2","x4"])
        self.assertEqual(fields["scale"]["default"],"x4")
        self.assertEqual([fields["creativity"][k] for k in ("min","max","step","default")],[0,8,1,4])
        self.assertEqual(fields["creativity"]["scaleLabels"],["Faithful","Balanced","Creative"])
    def test_native_graph_and_bundle(self):
        manifest=read(CANDIDATE/"app.json")
        Draft202012Validator(read(ROOT/"schema/app.schema.json")).validate(manifest)
        self.assertEqual(manifest["status"],"draft")
        graph=read(CANDIDATE/"workflow.api.json")
        for field in manifest["inputs"]:
            for binding in field["bind"]:self.assertIn(binding["field"],graph[binding["node"]]["inputs"])
        bundle=read(CANDIDATE/"bundle.json")
        self.assertEqual(graph["2"]["class_type"],"LoadKandinskyImageSR")
        self.assertEqual(graph["2"]["inputs"]["model"],"/models/"+bundle["destination"])
        self.assertEqual(graph["3"]["class_type"],"KandinskyImageSRUpscale")
        self.assertEqual(graph["3"]["inputs"]["scale"],"x4")
        self.assertEqual(graph["3"]["inputs"]["creativity"],4)
        self.assertEqual(graph["4"]["inputs"]["images"],["3",0])
        self.assertRegex(bundle["revision"],r"^[a-f0-9]{40}$")
        self.assertRegex(bundle["node"]["commit"],r"^[a-f0-9]{40}$")
        self.assertEqual(sum(f["bytes"] for f in bundle["files"]),8097600164)
        self.assertEqual(len({f["path"] for f in bundle["files"]}),5)
    def test_not_advertised_as_live(self):
        self.assertFalse((ROOT/"models"/"kandinsky-imagesr-2").exists())
        self.assertFalse((ROOT/"apps"/"kandinsky-imagesr-upscale").exists())

if __name__=="__main__":unittest.main()