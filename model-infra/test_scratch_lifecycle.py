"""Whole-batch reclamation regression tests: no Modal calls or real media."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from submission_keys import atomic_json
from scratch_lifecycle import ScratchBatch

JOB = "11111111-1111-1111-1111-111111111111"
OTHER = "22222222-2222-2222-2222-222222222222"
class ScratchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.claims = self.root/"submission-keys"
        self.receipts = self.root/"receipts"
        self.claims.mkdir()
        self.receipts.mkdir()
        self.acks = {}
        self.batch = ScratchBatch(self.root,self.claims,self.receipts,self.acks.get)
        self.epoch = self.batch.ensure()
        self.legacy = self.root/"output"/"old.png"
        self.legacy.parent.mkdir()
        self.legacy.write_bytes(b"legacy")
        self.working = self.batch.path/"input"/"shared.png"
        self.working.parent.mkdir()
        self.working.write_bytes(b"shared")
        self.commits = 0

    def tearDown(self):
        self.tmp.cleanup()

    def commit(self):
        self.commits += 1

    def claim(self,key,job=JOB,status="accepted",epoch=None):
        atomic_json(self.claims/(key+".json"),{"phase":status,"job_id":job,"scratch_epoch":epoch or self.epoch})
    def receipt(self,job=JOB,status="succeeded",outputs=None):
        atomic_json(self.receipts/(job+".json"),{"id":job,"status":status,"outputs":outputs or []})
    def ack(self,key,job=JOB,status="succeeded",epoch=None):
        self.acks[job]={"claim":key,"job_id":job,"epoch":epoch or self.epoch,"status":status,"outputs":[{"file":"out-01.png","size_bytes":4,"sha256":"a"*64}] if status=="succeeded" else []}

    def test_all_jobs_acknowledged_only_then_reclaim(self):
        self.claim("a")
        self.claim("b",OTHER)
        self.receipt()
        self.ack("a")
        self.assertFalse(self.batch.reclaim(self.commit)[0])
        self.assertTrue(self.working.exists())
        self.receipt(OTHER)
        self.ack("b",OTHER)
        self.assertEqual(self.batch.reclaim(self.commit),(True,"reclaimed"))
        self.assertFalse(self.batch.path.exists())
        self.assertTrue(self.legacy.exists())
        self.assertTrue((self.receipts/(JOB+".json")).exists())
        self.assertTrue((self.claims/"a.json").exists())
        self.assertNotEqual(self.batch.ensure(),self.epoch)

    def test_ambiguous_submission_retained(self):
        self.claim("a",status="reserved")
        self.assertEqual(self.batch.ready(),(False,"submission_unresolved"))
        self.assertTrue(self.working.exists())

    def test_unacknowledged_and_wrong_epoch_retained(self):
        self.claim("a"); self.receipt()
        self.assertEqual(self.batch.ready(),(False,"archive_unacknowledged"))
        self.ack("a",epoch="0"*32)
        self.assertFalse(self.batch.reclaim(self.commit)[0])
        self.assertTrue(self.working.exists())

    def test_failed_with_partial_outputs_retained(self):
        self.claim("a"); self.receipt(status="failed",outputs=[{"type":"image"}]); self.ack("a",status="failed")
        self.assertEqual(self.batch.ready(),(False,"partial_output_retained"))
        self.receipt(status="failed")
        self.assertTrue(self.batch.reclaim(self.commit)[0])

    def test_refused_and_legacy_claims_do_not_block_new_batch(self):
        self.claim("a",status="refused")
        self.claim("b",OTHER,epoch="0"*32)
        self.assertTrue(self.batch.reclaim(self.commit)[0])
        self.assertTrue(self.legacy.exists())

    def test_restart_retains_pending_and_retries_cleanup(self):
        self.claim("a"); self.receipt()
        resumed=ScratchBatch(self.root,self.claims,self.receipts,self.acks.get)
        self.assertEqual(resumed.ensure(),self.epoch)
        self.assertFalse(resumed.reclaim(self.commit)[0])
        self.ack("a")
        self.assertTrue(resumed.reclaim(self.commit)[0])

    def test_unverified_manifest_retains_scratch(self):
        self.claim("a"); self.receipt(); self.ack("a")
        self.acks[JOB]["outputs"][0]["sha256"]="invalid"
        self.assertEqual(self.batch.ready(),(False,"archive_manifest_missing"))
        self.assertTrue(self.working.exists())

    def test_interrupted_reclamation_never_reuses_partial_batch(self):
        self.claim("a"); self.receipt(); self.ack("a")
        def fail_after_removal():
            self.commits += 1
            if self.commits == 2:
                raise RuntimeError("simulated commit interruption")
        with self.assertRaises(RuntimeError):
            self.batch.reclaim(fail_after_removal)
        resumed=ScratchBatch(self.root,self.claims,self.receipts,self.acks.get)
        with self.assertRaises(RuntimeError):
            resumed.ensure()
        self.assertTrue(resumed.reclaim(self.commit)[0])
        self.assertNotEqual(resumed.ensure(),self.epoch)
        self.assertTrue(self.legacy.exists())

    def test_abrupt_process_exit_during_retirement(self):
        # The real Python child exits immediately after deleting scratch, before
        # the next commit. This is a filesystem crash test, not a Modal outage.
        script = """
import os, sys
from pathlib import Path
from scratch_lifecycle import ScratchBatch
root = Path(sys.argv[1])
batch = ScratchBatch(root, root/"submission-keys", root/"receipts", lambda job: None)
count = 0
def checkpoint():
    global count
    count += 1
    if count == 2:
        os._exit(91)
batch.reclaim(checkpoint)
"""
        child=subprocess.run([sys.executable,"-c",script,str(self.root)],
            cwd=Path(__file__).resolve().parent)
        self.assertEqual(child.returncode,91)
        self.assertFalse(self.batch.path.exists())
        self.assertTrue(self.batch.marker.exists())
        with self.assertRaises(RuntimeError):
            self.batch.ensure()
        self.assertTrue(self.batch.reclaim(self.commit)[0])
        self.assertNotEqual(self.batch.ensure(),self.epoch)
        self.assertTrue(self.legacy.exists())

    def test_replacement_settles_only_outputless_accepted_job(self):
        self.claim("a")
        self.assertEqual(self.batch.reconcile_interrupted("first", self.commit), "ready")
        self.assertFalse((self.receipts / (JOB + ".json")).exists())
        self.assertEqual(self.batch.reconcile_interrupted("second", self.commit), "interrupted_settled")
        from submission_keys import load_json
        receipt = load_json(self.receipts / (JOB + ".json"))
        self.assertEqual(receipt["error"]["code"], "worker_interrupted")
        self.assertEqual(receipt["outputs"], [])
        self.assertEqual(self.batch.ready(), (False, "archive_unacknowledged"))
        self.ack("a", status="failed")
        self.assertEqual(self.batch.reclaim(self.commit), (True, "reclaimed"))
        self.assertTrue(self.legacy.exists())

    def test_existing_legacy_batch_without_worker_is_settled(self):
        self.claim("a")
        self.assertEqual(self.batch.reconcile_interrupted("new-worker", self.commit, prior_exists=True),
                         "interrupted_settled")
        from submission_keys import load_json
        self.assertEqual(load_json(self.receipts / (JOB + ".json"))["status"], "failed")

    def test_replacement_keeps_possible_output(self):
        self.claim("a")
        self.batch.reconcile_interrupted("first", self.commit)
        output = self.batch.path / "output" / "image.png"
        output.parent.mkdir()
        output.write_bytes(b"partial")
        self.assertEqual(self.batch.reconcile_interrupted("second", self.commit), "output_retained")
        self.assertFalse((self.receipts / (JOB + ".json")).exists())
        self.assertEqual(self.batch.ready(), (False, "job_not_terminal"))

    def test_replacement_keeps_ambiguous_claim(self):
        self.claim("a", status="reserved")
        self.batch.reconcile_interrupted("first", self.commit)
        self.assertEqual(self.batch.reconcile_interrupted("second", self.commit), "submission_unresolved")
        self.assertFalse((self.receipts / (JOB + ".json")).exists())

    def test_ambiguous_batch_quarantined_without_losing_files(self):
        self.claim("a",status="reserved")
        output=self.batch.path/"output"/"partial.png"
        output.parent.mkdir();output.write_bytes(b"partial")
        self.assertEqual(self.batch.quarantine(self.commit,"output_retained"),(True,"quarantined"))
        dest=self.root/"quarantine"/self.epoch/"scratch-v1"
        self.assertEqual((dest/"output/partial.png").read_bytes(),b"partial")
        self.assertTrue((self.claims/"a.json").is_file())
        self.assertEqual(self.batch.reclaim_quarantined(self.commit),[(self.epoch,"operator_review_required")])
        self.assertFalse(self.batch.marker.exists())
        new_epoch=self.batch.ensure()
        self.assertNotEqual(new_epoch,self.epoch)
        self.assertTrue(self.batch.ready()[0])
        self.assertTrue(self.legacy.exists())

    def test_quarantine_resumes_after_committed_move(self):
        self.claim("a",status="reserved")
        def fail_after_move():
            self.commits+=1
            if self.commits==2:raise RuntimeError("crash after relocation")
        with self.assertRaises(RuntimeError):self.batch.quarantine(fail_after_move,"submission_unresolved")
        self.assertFalse(self.batch.ready()[0])
        with self.assertRaises(RuntimeError):self.batch.ensure()
        self.assertEqual(self.batch.quarantine(self.commit,"submission_unresolved"),(True,"quarantined"))
        self.assertTrue((self.root/"quarantine"/self.epoch/"scratch-v1/input/shared.png").is_file())
        self.assertNotEqual(self.batch.ensure(),self.epoch)

    def test_legacy_unacknowledged_success_not_quarantined(self):
        self.claim("a");self.receipt()
        self.assertEqual(self.batch.quarantine(self.commit,"output_retained"),(False,"legacy_success_requires_original_paths"))
        self.assertEqual(self.batch.current(),self.epoch)
        self.assertTrue(self.working.is_file())

    def test_quarantine_reclaim_only_after_verified_ack(self):
        self.claim("a")
        self.receipt()
        evidence=self.root/"recovery"/(JOB+".json")
        output=self.batch.path/"output"/"image.png";output.parent.mkdir();output.write_bytes(b"result")
        atomic_json(evidence,{"epoch":self.epoch,"job_id":JOB,"outputs":[{"path":"image.png","node_id":"8","name":"image.png","size_bytes":4,"sha256":"a"*64}]})
        self.assertTrue(self.batch.quarantine(self.commit,"output_retained")[0])
        dest=self.root/"quarantine"/self.epoch
        self.assertEqual(self.batch.reclaim_quarantined(self.commit),[(self.epoch,"archive_unacknowledged")])
        self.assertTrue((dest/"scratch-v1").is_dir())
        self.ack("a")
        self.acks[JOB]["outputs"][0].update(node="8",name="image.png",sha256="b"*64)
        self.assertEqual(self.batch.reclaim_quarantined(self.commit),[(self.epoch,"archive_evidence_mismatch")])
        self.acks[JOB]["outputs"][0]["sha256"]="a"*64
        self.assertEqual(self.batch.reclaim_quarantined(self.commit),[(self.epoch,"reclaimed")])
        self.assertFalse((dest/"scratch-v1").exists())
        self.assertEqual(self.batch.reclaim_quarantined(self.commit),[])

    def test_empty_batch_can_be_reclaimed(self):
        self.assertTrue(self.batch.reclaim(self.commit)[0])
        self.assertEqual(self.commits,3)


class AckTests(unittest.TestCase):
    def test_ack_requires_accepted_matching_claim_and_verified_manifest(self):
        from unittest.mock import patch
        from history_app import acknowledge_archive
        from submission_keys import load_json
        request={"action":"run","owner":"synthetic","key":"test"}
        claim={"phase":"accepted","job_id":JOB,"scratch_epoch":"a"*32}
        output={"file":"out-01.png","size_bytes":8,"sha256":"b"*64}
        result={"id":"synthetic","job":JOB,"status":"succeeded","outputs":[output]}
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)
            commits=[]
            with patch("history_app.read_claim",return_value=("c"*64,claim)):
                self.assertTrue(acknowledge_archive(request,result,path,lambda:commits.append(True)))
                ack=load_json(path/(JOB+".json"))
                self.assertEqual(ack["epoch"],claim["scratch_epoch"])
                self.assertEqual(ack["outputs"],[output])
                self.assertEqual(commits,[True])
                with self.assertRaises(RuntimeError):
                    acknowledge_archive(request,{**result,"outputs":[{"file":"bad.png"}]},path,lambda:None)
                with self.assertRaises(RuntimeError):
                    acknowledge_archive(request,{**result,"job":OTHER},path,lambda:None)
                self.assertFalse(acknowledge_archive(request,{**result,"status":"archive_pending"},path,lambda:None))

if __name__ == "__main__":
    unittest.main()
