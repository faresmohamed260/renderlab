import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from recovery_evidence import build_manifest, materialize_manifest
from history_app import committed_recovery

JOB="11111111-1111-1111-1111-111111111111"
EPOCH="a"*32
DATA=b"synthetic-output-bytes"

class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.output=self.root/"output"
        self.output.mkdir()
        self.file=self.output/"image.png"
        self.file.write_bytes(DATA)
        self.job={"id":JOB,"status":"succeeded","outputs":[{"job_id":JOB,"node_id":"8","name":"image.png","type":"image","content_type":"image/png"}]}
        self.history={JOB:{"status":{"status_str":"success","completed":True,"messages":[["execution_success",{"prompt_id":JOB}]]},
                           "outputs":{"8":{"images":[{"filename":"image.png","subfolder":"","type":"output"}]}}}}
        self.claim={"phase":"accepted","job_id":JOB,"scratch_epoch":EPOCH}
    def tearDown(self):
        self.tmp.cleanup()
    def evidence(self):
        return build_manifest(self.job,self.history,self.output,EPOCH)
    def test_committed_copy_survives_loss_of_native_history(self):
        manifest=self.evidence()
        self.assertEqual(manifest["outputs"][0]["sha256"],hashlib.sha256(DATA).hexdigest())
        dst=self.root/"restore";dst.mkdir()
        result=materialize_manifest(manifest,self.job,self.claim,lambda path:[(self.output/path).read_bytes()],dst)
        self.assertEqual(Path(result["outputs"][0]["local_file"]).read_bytes(),DATA)
    def test_ambiguous_or_wrong_prompt_rejected(self):
        self.history[JOB]["outputs"]["8"]["images"].append({"filename":"image.png","subfolder":"other","type":"output"})
        with self.assertRaises(ValueError): self.evidence()
        self.history[JOB]["outputs"]["8"]["images"].pop()
        self.history[JOB]["status"]["messages"][0][1]["prompt_id"]="unrelated"
        with self.assertRaises(ValueError): self.evidence()
    def test_traversal_and_corrupt_bytes_rejected(self):
        manifest=self.evidence()
        dst=self.root/"restore";dst.mkdir()
        with self.assertRaises(ValueError):materialize_manifest(manifest,self.job,self.claim,lambda path:[b"wrong"],dst)
        manifest["outputs"][0]["path"]="../image.png"
        with self.assertRaises(ValueError):materialize_manifest(manifest,self.job,self.claim,lambda path:[DATA],dst)
    def test_wrong_epoch_refused(self):
        manifest=self.evidence()
        with self.assertRaises(ValueError):materialize_manifest(manifest,self.job,{**self.claim,"scratch_epoch":"b"*32},lambda path:[DATA],self.root)
    def test_cpu_volume_adapter_and_old_epoch(self):
        evidence=self.evidence()
        files={"recovery/"+JOB+".json":json.dumps(evidence).encode(),
               "receipts/"+JOB+".json":json.dumps(self.job).encode(),
               "scratch-epoch.json":json.dumps({"epoch":EPOCH}).encode(),
               "scratch-v1/output/image.png":DATA}
        class Volume:
            def read_file(self,path):
                if path not in files:raise FileNotFoundError(path)
                return iter([files[path]])
        dst=self.root/"restore";dst.mkdir()
        with patch("history_app.read_claim",return_value=("claim",self.claim)):
            result=committed_recovery("owner","key",dst,Volume())
            self.assertEqual(Path(result["outputs"][0]["local_file"]).read_bytes(),DATA)
            files["scratch-epoch.json"]=json.dumps({"epoch":"b"*32}).encode()
            with self.assertRaises((ValueError,FileNotFoundError)):committed_recovery("owner","key",dst,Volume())
            files["quarantine/"+EPOCH+"/manifest.json"]=json.dumps({"epoch":EPOCH,"state":"retained"}).encode()
            files["quarantine/"+EPOCH+"/scratch-v1/output/image.png"]=DATA
            other=self.root/"restore2";other.mkdir()
            result=committed_recovery("owner","key",other,Volume())
            self.assertEqual(Path(result["outputs"][0]["local_file"]).read_bytes(),DATA)
            del files["recovery/"+JOB+".json"]
            self.assertIsNone(committed_recovery("owner","key",dst,Volume()))
