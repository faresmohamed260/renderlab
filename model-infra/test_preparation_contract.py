"""Shared preparation contract regressions, no cloud credentials or GPU."""
import base64
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from preparation_contract import REGISTRY, catalog, prepare_model, qualification_cases, deployment_dependencies
from preparation_api import make_app

class PreparationTests(unittest.TestCase):
    def test_manifest_and_dependencies(self):
        self.assertEqual(catalog()["fibo-2"]["pack"],"fibo-2")
        reqs,secrets=deployment_dependencies()
        self.assertIn("bria-vgl==0.10.2",reqs)
        self.assertEqual(secrets[0]["name"],"renderlab-gemini")
        self.assertEqual({c["app"] for c in qualification_cases()}, {w for m in catalog().values() for w in m["workflows"]})
    def test_birefnet_pass_through(self):
        upload={"input_id":"image","file_path":"source.png","content_type":"image/png","data_base64":"eA=="}
        result=prepare_model("birefnet",{"workflow_id":"birefnet-remove-background","uploads":[upload]})
        self.assertEqual(result["uploads"],[upload])
        self.assertEqual(result["metadata"],{})
        self.assertNotIn("preprocessor",catalog()["birefnet"])
        with self.assertRaises(ValueError):
            prepare_model("birefnet",{"workflow_id":"fibo-generate","uploads":[upload]})
    def test_manual_preparation_contract(self):
        inputs={"mode":"generate","vgl_json":{"short_description":"red cube"},"width":512,"height":512}
        result=prepare_model("fibo-2",inputs)
        self.assertEqual(set(result),{"model_id","workflow_id","values","uploads","metadata"})
        self.assertEqual(result["workflow_id"],"fibo-generate")
        self.assertEqual(result["metadata"]["vgl_writer"],"manual")
        self.assertEqual(result["values"]["width"],512)
    def test_mask_and_explicit_upload_binding(self):
        fixture=REGISTRY/"models/fibo-2/tests/fixtures"
        b64=lambda p:base64.b64encode((fixture/p).read_bytes()).decode()
        result=prepare_model("fibo-2",{"mode":"edit","images":[b64("source.png")],"mask":b64("mask.png"),"vgl_json":{"edit_instruction":"change"}})
        self.assertEqual(result["uploads"][0]["input_id"],"image_1")
        self.assertTrue(result["uploads"][0]["file_path"].endswith(".png"))
    def test_model_without_processor(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            (root/"models/example").mkdir(parents=True)
            (root/"apps/example-workflow").mkdir(parents=True)
            (root/"models/example/model.json").write_text(json.dumps({"id":"example","name":"Example","pack":"example","workflows":["example-workflow"]}))
            (root/"apps/example-workflow/app.json").write_text(json.dumps({"id":"example-workflow","pack":"example","inputs":[{"id":"source","type":"image","required":True},{"id":"prompt","type":"text","required":True}]}))
            upload={"input_id":"source","file_path":"test.png","content_type":"image/png","data_base64":"eA=="}
            inp={"workflow_id":"example-workflow","values":{"prompt":"test"},"uploads":[upload]}
            r=prepare_model("example",inp,root)
            self.assertEqual(r["uploads"][0]["input_id"],"source")
            self.assertEqual(deployment_dependencies(root),([],[]))
            for bad in ([upload,upload],[{**upload,"input_id":"image_1"}],[]):
                with self.assertRaises(ValueError): prepare_model("example",{**inp,"uploads":bad},root)
            with self.assertRaises(ValueError):prepare_model("example",{**inp,"workflow_id":"fibo-generate"},root)
    def test_shared_api(self):
        with patch.dict(os.environ,{"RENDERLAB_INFERENCE_TOKEN":"unit-test"}):
            headers={"Authorization":"Bearer unit-test"}
            payload={"mode":"generate","vgl_json":{"short_description":"test"}}
            with TestClient(make_app()) as client:
                self.assertEqual(client.get("/health").status_code,401)
                self.assertEqual(client.get("/health",headers=headers).json()["service"],"workflow-preparation")
                r=client.post("/prepare",json={"model_id":"fibo-2","inputs":payload},headers=headers)
                self.assertEqual(r.status_code,200)
                self.assertNotIn("workflow",r.json())
                self.assertEqual(client.post("/prepare",json={"model_id":"../x","inputs":{}},headers=headers).status_code,422)
                self.assertEqual(client.post("/prepare",json=payload,headers=headers).status_code,422)

if __name__=="__main__":unittest.main()
