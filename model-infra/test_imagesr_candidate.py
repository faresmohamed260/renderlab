"""Offline gate for the pinned candidate. Does not imply ComfyUI or GPU qualification."""
import json
import unittest
import tempfile,hashlib,sys
from unittest.mock import patch
import pack_runtime
from pathlib import Path
from jsonschema import Draft202012Validator

ROOT=Path(__file__).resolve().parent.parent/"workflow-registry"
MODEL=ROOT/"models"/"kandinsky-imagesr-2"
APP=ROOT/"apps"/"kandinsky-imagesr-upscale"
def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

class ImageSRCandidateTests(unittest.TestCase):
    def test_exact_control_contract(self):
        form=read(MODEL/"form.json")
        Draft202012Validator(read(ROOT/"schema/form.schema.json")).validate(form)
        fields={f["id"]:f for f in form["modes"][0]["fields"]}
        self.assertEqual(set(fields),{"image","scale","creativity"})
        self.assertEqual([o["value"] for o in fields["scale"]["options"]],["x1","x2","x4"])
        self.assertEqual(fields["scale"]["default"],"x4")
        self.assertEqual([fields["creativity"][k] for k in ("min","max","step","default")],[0,8,1,4])
        self.assertEqual(fields["creativity"]["scaleLabels"],["Faithful","Balanced","Creative"])
    def test_native_graph_and_bundle(self):
        manifest=read(APP/"app.json")
        Draft202012Validator(read(ROOT/"schema/app.schema.json")).validate(manifest)
        self.assertEqual(manifest["status"],"ready")
        graph=read(APP/"workflow.api.json")
        for field in manifest["inputs"]:
            for binding in field["bind"]:self.assertIn(binding["field"],graph[binding["node"]]["inputs"])
        bundle=read(MODEL/"bundle.json")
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
    def test_canonical_registration(self):
        self.assertEqual(read(MODEL/"model.json")["workflows"],["kandinsky-imagesr-upscale"])
        self.assertFalse((ROOT/"candidates"/"kandinsky-imagesr-2").exists())

    def test_nested_pack_destinations_and_pins(self):
        pack=pack_runtime.load_pack(ROOT/"packs","kandinsky-imagesr-2")
        dest=[pack_runtime.model_spec(m) for m in pack["models"]]
        self.assertEqual(len(set(dest)),5)
        self.assertIn(("bundles/kandinsky-imagesr-2/vae","diffusion_pytorch_model.safetensors"),dest)
        self.assertIn(("bundles/kandinsky-imagesr-2/transformer","diffusion_pytorch_model.safetensors"),dest)
        self.assertEqual(pack_runtime.custom_node_specs(ROOT/"packs")["https://github.com/kandinskylab/kandinsky-image-sr.git"][1],"comfyui")
        m=pack["models"][0]
        for update in ({"dir":"bundles/../escape"},{"dir":"bundles/other/sub"},{"sha256":""},{"file":"../model_index.json"}):
            with self.assertRaises(ValueError):pack_runtime.model_spec({**m,**update})

    def test_checksum_staging_and_existing_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);src=root/"fixture";src.write_bytes(b"abc")
            m={"repo":"a/b","file":"vae/config.json","revision":"a"*40,"dir":"bundles/example/vae","gb":3e-9,"sha256":hashlib.sha256(b"abc").hexdigest()}
            pack={"pack":"example","models":[m]}
            commits=[]
            with patch("huggingface_hub.hf_hub_download",return_value=str(src)):
                r=pack_runtime.ensure_models(pack,root,commit=lambda:commits.append(True))
                self.assertFalse(r["failed"]);self.assertEqual(len(commits),1)
                dest=root/m["dir"]/"config.json";self.assertEqual(dest.read_bytes(),b"abc")
                dest.write_bytes(b"xyz")
                r=pack_runtime.ensure_models(pack,root,commit=lambda:commits.append(True))
                self.assertTrue(r["failed"]);self.assertEqual(dest.read_bytes(),b"xyz");self.assertEqual(len(commits),1)
                dest.unlink();src.write_bytes(b"xyz")
                r=pack_runtime.ensure_models(pack,root,commit=lambda:commits.append(True))
                self.assertTrue(r["failed"]);self.assertFalse(dest.exists())

if __name__=="__main__":unittest.main()