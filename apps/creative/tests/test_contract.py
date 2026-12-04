"""Synthetic app definitions only. No production registrations or inference."""
import copy
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from jsonschema import ValidationError

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/"model-infra"))
from creative_apps import APP_ROOT, REGISTRY, catalog, validate_manifest, strict_read
from model_forms import model_form, read
from preparation_contract import catalog as models

def fixture(model="fibo-2",mode="generate",workflows=("fibo-generate",),variants=("lite","full"),default="lite"):
    return {"version":1,"id":"contract-fixture","name":"Synthetic creative app","description":"A contract-only test fixture.",
            "category":"image","status":"ready","defaultImplementation":"primary",
            "implementations":[{"id":"primary","modelId":model,"modeId":mode,"workflowIds":list(workflows),
                               "form":"model-mode","variants":list(variants),"defaultVariant":default}]}

class CreativeContractTests(unittest.TestCase):
    def reject(self,manifest,registry=REGISTRY,**kw):
        with self.assertRaises((ValueError,ValidationError)):validate_manifest(manifest,registry,**kw)

    def test_catalog_deterministic_and_empty_fixture(self):
        c=catalog()
        self.assertEqual(c["contractVersion"],1)
        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(catalog(td)["apps"],[])
        self.assertEqual(c,catalog())
        self.assertRegex(c["catalogRevision"],r"^[0-9a-f]{64}$")

    def test_registered_apps_cover_existing_workflows(self):
        expected={"create-image":("fibo-2","generate",["fibo-generate"],["lite","full"],"lite"),
                  "edit-image":("fibo-2","edit",[f"fibo-edit-{i}" for i in range(1,5)],["lite","full"],"lite"),
                  "remove-background":("birefnet","birefnet-remove-background",["birefnet-remove-background"],["full"],"full"),
                  "enhance-upscale":("kandinsky-imagesr-2","upscale",["kandinsky-imagesr-upscale"],["full"],"full")}
        apps={a["id"]:a for a in catalog()["apps"] if "template" not in a}
        self.assertEqual(set(apps),set(expected))
        covered=set()
        for aid,(mid,mode,wids,variants,default) in expected.items():
            app=apps[aid];self.assertEqual(app["status"],"ready")
            self.assertEqual(len(app["implementations"]),1)
            impl=app["implementations"][0]
            self.assertEqual((impl["modelId"],impl["modeId"],impl["workflowIds"],impl["variants"],impl["defaultVariant"]),(mid,mode,wids,variants,default))
            self.assertEqual(impl["id"],app["defaultImplementation"])
            self.assertFalse(covered.intersection(wids));covered.update(wids)
        self.assertEqual(covered,{w for m in models().values() for w in m["workflows"]})

    def test_four_capabilities_inherit_canonical_forms(self):
        cases=[fixture(),fixture(mode="edit",workflows=tuple(f"fibo-edit-{i}" for i in range(1,5))),
               fixture("birefnet","birefnet-remove-background",("birefnet-remove-background",),("full",),"full"),
               fixture("kandinsky-imagesr-2","upscale",("kandinsky-imagesr-upscale",),("full",),"full")]
        for manifest in cases:
            with self.subTest(model=manifest["implementations"][0]["modelId"],mode=manifest["implementations"][0]["modeId"]):
                projected=validate_manifest(manifest)["implementations"][0]
                model=models()[projected["modelId"]]
                graphs={w:read(REGISTRY/"apps"/w/"app.json") for w in model["workflows"]}
                mode=next(m for m in model_form(REGISTRY,model,graphs)["modes"] if m["id"]==projected["modeId"])
                self.assertEqual(projected["fields"],mode["fields"])
                self.assertEqual(projected["constraints"],mode["constraints"])
                self.assertEqual(projected["batch"],mode.get("batch"))
                self.assertEqual(projected["outputKinds"],["image"])
                self.assertNotIn("secrets",projected)
                self.assertNotIn("preprocessor",projected)
        fields={f["id"]:f for f in validate_manifest(cases[-1])["implementations"][0]["fields"]}
        self.assertEqual(fields["creativity"]["max"],8)
        self.assertEqual([v["value"] for v in fields["scale"]["options"]],["x1","x2","x4"])

    def test_multiple_implementations_keep_distinct_forms(self):
        app=fixture()
        other=fixture("birefnet","birefnet-remove-background",("birefnet-remove-background",),("full",),"full")["implementations"][0]
        other["id"]="secondary";app["implementations"].append(other)
        result=validate_manifest(app)
        self.assertEqual(len(result["implementations"]),2)
        self.assertNotEqual(result["implementations"][0]["fields"],result["implementations"][1]["fields"])

    def test_wrong_references(self):
        for k,v in (("modelId","missing"),("modeId","missing"),("workflowIds",["birefnet-remove-background"]),
                    ("workflowIds",["fibo-edit-1"]),("workflowIds",["fibo-generate","fibo-edit-1"])):
            app=fixture();app["implementations"][0][k]=v;self.reject(app)
        self.reject(fixture(mode="edit",workflows=("fibo-edit-1",)))
        app=fixture();app["defaultImplementation"]="missing";self.reject(app)

    def test_variants_and_duplicates(self):
        self.reject(fixture("birefnet","birefnet-remove-background",("birefnet-remove-background",),("lite",),"lite"))
        self.reject(fixture(variants=("full",),default="lite"))
        self.assertEqual(validate_manifest(fixture(variants=("full",),default="full"))["implementations"][0]["defaultVariant"],"full")
        app=fixture();app["implementations"].append(copy.deepcopy(app["implementations"][0]));self.reject(app)
        app["implementations"][1]["id"]="secondary";self.reject(app)

    def test_reject_untrusted_or_duplicated_execution_configuration(self):
        for k,v in (("id","../escape"),("id","schema"),("id","app\n"),("name"," "),("version",2),("category","audio"),("secret","value"),("owner","caller")):
            app=fixture();app[k]=v;self.reject(app)
        for k,v in (("form","custom"),("fields",[]),("workflow",{}),("endpoint","https://example.test"),("pack","other"),("id","bad\n")):
            app=fixture();app["implementations"][0][k]=v;self.reject(app)
        self.reject(fixture(),folder_id="wrong")

    def test_ready_requires_ready_workflows(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)/"registry";shutil.copytree(REGISTRY,root,ignore=shutil.ignore_patterns("node_modules",".git","__pycache__"))
            path=root/"apps/fibo-generate/app.json"
            graph=read(path);graph["status"]="draft";path.write_text(json.dumps(graph),encoding="utf-8")
            self.reject(fixture(),root)
            app=fixture();app["status"]="draft"
            self.assertEqual(validate_manifest(app,root)["status"],"draft")

    def test_catalog_folder_and_revision(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);folder=root/"contract-fixture";folder.mkdir();path=folder/"app.json"
            app=fixture();path.write_text(json.dumps(app),encoding="utf-8")
            first=catalog(root);self.assertEqual(first["apps"][0]["id"],app["id"])
            app["description"]="Changed";path.write_text(json.dumps(app),encoding="utf-8")
            self.assertNotEqual(first["catalogRevision"],catalog(root)["catalogRevision"])
            path.unlink()
            with self.assertRaises(ValueError):catalog(root)

    def test_invalid_inherited_form_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)/"registry"
            shutil.copytree(REGISTRY,root,ignore=shutil.ignore_patterns("node_modules",".git","__pycache__"))
            path=root/"models/fibo-2/form.json"
            form=read(path);form["modes"][0]["fields"].append(copy.deepcopy(form["modes"][0]["fields"][0]))
            path.write_text(json.dumps(form),encoding="utf-8")
            self.reject(fixture(),root)

    def test_duplicate_json_keys_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"app.json";path.write_text('{"id":"a","id":"b"}',encoding="utf-8")
            with self.assertRaises(ValueError):strict_read(path)

if __name__=="__main__":unittest.main()