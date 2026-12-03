"""Reclaim a whole Comfy scratch batch only after durable history acknowledgments.
No per-file reference counts, no R2 credentials on GPU, no legacy media deletion.
One worker/one scratch batch. Missing or ambiguous evidence always retains it.
"""
import re
import shutil
import uuid
from pathlib import Path
from submission_keys import atomic_json, load_json

JOB = re.compile(r"[0-9a-fA-F-]{36}")
EPOCH = re.compile(r"[0-9a-f]{32}")

class ScratchBatch:
    def __init__(self, state_root, claims, receipts, read_ack):
        self.root = Path(state_root)
        self.path = self.root / "scratch-v1"
        self.marker = self.root / "scratch-epoch.json"
        self.claims = Path(claims)
        self.receipts = Path(receipts)
        self.read_ack = read_ack

    def current(self):
        value = load_json(self.marker)
        if value is None:
            if self.path.exists():
                raise RuntimeError("Scratch directory without epoch marker; retain for review")
            return None
        epoch = value.get("epoch")
        if not isinstance(epoch, str) or not EPOCH.fullmatch(epoch):
            raise RuntimeError("Invalid scratch epoch")
        return epoch

    def ensure(self):
        epoch = self.current()
        if epoch is None:
            epoch = uuid.uuid4().hex
            atomic_json(self.marker, {"epoch": epoch})
        if any(load_json(self.marker).get(k) for k in ("reclaiming","quarantining")):
            raise RuntimeError("Interrupted scratch retirement; retry before starting worker")
        self.path.mkdir(exist_ok=True)
        return epoch

    def reconcile_interrupted(self, worker, commit, prior_exists=False):
        """On a replacement worker, close jobs with no saved output or receipt.

        An old worker can no longer render once Modal starts this replacement.
        Any output, existing acknowledgment, or ambiguous claim leaves the
        batch untouched. The receipt is committed before history may see it.
        """
        marker = load_json(self.marker)
        if marker is None:
            return "no_batch"
        previous = marker.get("worker")
        if marker.get("quarantining"):
            return "resume_quarantine"
        if marker.get("reclaiming"):
            return "reclaiming"
        replaced = (previous is not None or prior_exists) and previous != worker
        if replaced:
            output = self.path / "output"
            if output.is_symlink() or (output.exists() and any(output.rglob("*"))):
                return "output_retained"
            pending = []
            for path in sorted(self.claims.glob("*.json")):
                claim = load_json(path)
                if not isinstance(claim, dict):
                    return "invalid_claim"
                if claim.get("scratch_epoch") != marker["epoch"]:
                    continue
                if claim.get("phase") == "reserved":
                    return "submission_unresolved"
                if claim.get("phase") != "accepted":
                    continue
                job = claim.get("job_id")
                if not isinstance(job, str) or not JOB.fullmatch(job):
                    return "invalid_claim"
                if load_json(self.receipts / (job + ".json")) is None:
                    if self.read_ack(job) is not None:
                        return "archive_unacknowledged"
                    pending.append(job)
            for job in pending:
                atomic_json(self.receipts / (job + ".json"),
                            {"id": job, "status": "failed", "outputs": [],
                             "error": {"message": "Generation interrupted", "code": "worker_interrupted"}})
            if pending:
                commit()
        # Commit the new worker identity before it can accept submissions.
        if previous != worker:
            atomic_json(self.marker, {**marker, "worker": worker})
            commit()
        return "interrupted_settled" if replaced and pending else "ready"

    def quarantine(self, commit, reason):
        """Preserve an unresolved prior epoch under its own directory.
        Call only before any local writers start. No content is discarded.
        Resume a committed relocation after interruption before opening new scratch.
        Legacy successful unacknowledged jobs without recovery evidence stay in place.
        """
        epoch=self.current()
        if epoch is None:return False,"no_batch"
        marker=load_json(self.marker)
        if marker.get("reclaiming"):return False,"reclaiming"
        parent=self.root/"quarantine"
        dest=parent/epoch
        archived=dest/"scratch-v1"
        for path in (parent,dest,archived,self.path):
            if path.is_symlink():raise RuntimeError("Unexpected scratch symlink")
        if not marker.get("quarantining"):
            if reason not in ("output_retained","submission_unresolved","archive_unacknowledged"):
                return False,"not_eligible"
            # Legacy success without a durable manifest still needs the old proxy paths.
            for path in sorted(self.claims.glob("*.json")):
                claim=load_json(path)
                if not isinstance(claim,dict):return False,"invalid_claim"
                if claim.get("scratch_epoch")!=epoch or claim.get("phase")!="accepted":continue
                job=claim.get("job_id")
                if not isinstance(job,str) or not JOB.fullmatch(job):return False,"invalid_claim"
                receipt=load_json(self.receipts/(job+".json"))
                if isinstance(receipt,dict) and receipt.get("status")=="succeeded":
                    ack=self.read_ack(job)
                    if isinstance(ack,dict) and ack.get("job_id")==job and ack.get("epoch")==epoch and ack.get("claim")==path.stem and ack.get("status")=="succeeded" and ack.get("outputs"):continue
                    evidence=load_json(self.root/"recovery"/(job+".json"))
                    if not isinstance(evidence,dict) or evidence.get("epoch")!=epoch or evidence.get("job_id")!=job or not evidence.get("outputs"):
                        return False,"legacy_success_requires_original_paths"
            if archived.exists():raise RuntimeError("Quarantine already exists")
            keys=[]
            proven=set()
            complete=True
            for path in sorted(self.claims.glob("*.json")):
                claim=load_json(path)
                if not isinstance(claim,dict) or claim.get("scratch_epoch")!=epoch:continue
                keys.append(path.stem)
                if claim.get("phase")=="refused":continue
                if claim.get("phase")!="accepted":
                    complete=False;continue
                job=claim.get("job_id")
                receipt=load_json(self.receipts/(job+".json")) if isinstance(job,str) and JOB.fullmatch(job) else None
                if not isinstance(receipt,dict) or receipt.get("id")!=job:
                    complete=False;continue
                if receipt.get("status")=="succeeded":
                    evidence=load_json(self.root/"recovery"/(job+".json"))
                    if not isinstance(evidence,dict) or evidence.get("epoch")!=epoch or evidence.get("job_id")!=job:
                        complete=False;continue
                    for o in evidence.get("outputs",[]):
                        if isinstance(o,dict) and isinstance(o.get("path"),str):proven.add(o["path"])
                        else:complete=False
                elif receipt.get("status") not in ("failed","canceled") or receipt.get("outputs"):
                    complete=False
            output=self.path/"output"
            files=list(output.rglob("*")) if output.is_dir() else []
            actual={f.relative_to(output).as_posix() for f in files if f.is_file()}
            complete=complete and bool(keys) and actual==proven and not any(f.is_symlink() for f in files)
            marker={**marker,"quarantining":True,"reason":reason,"claims":keys,"auto_reclaim":complete}
            atomic_json(self.marker,marker)
            commit()
        dest.mkdir(parents=True,exist_ok=True)
        if self.path.exists():
            if archived.exists():raise RuntimeError("Both scratch locations exist; retain both")
            self.path.rename(archived)
        elif not archived.is_dir():
            raise RuntimeError("Quarantine source missing; retain marker")
        atomic_json(dest/"manifest.json",{"epoch":epoch,"reason":marker.get("reason"),"state":"retained","claims":marker.get("claims",[]),"auto_reclaim":marker.get("auto_reclaim") is True})
        commit()
        self.marker.unlink()
        commit()
        return True,"quarantined"

    def ready(self):
        epoch = self.current()
        if epoch is None:
            return False, "no_batch"
        if load_json(self.marker).get("quarantining") is True:
            return False,"resume_quarantine"
        if load_json(self.marker).get("reclaiming") is True:
            return True, "resume_reclamation"
        return self.ready_epoch(epoch)

    def ready_epoch(self, epoch, require_claim=False):
        count=0
        for path in sorted(self.claims.glob("*.json")):
            claim = load_json(path)
            if not isinstance(claim, dict):
                return False, "invalid_claim"
            if claim.get("scratch_epoch") != epoch:
                continue
            count+=1
            phase = claim.get("phase")
            if phase == "refused":
                continue
            job = claim.get("job_id")
            if phase != "accepted" or not isinstance(job, str) or not JOB.fullmatch(job):
                return False, "submission_unresolved"
            receipt = load_json(self.receipts / (job + ".json"))
            if not isinstance(receipt, dict) or receipt.get("id") != job or receipt.get("status") not in {"succeeded","failed","canceled"}:
                return False, "job_not_terminal"
            ack = self.read_ack(job)
            if not isinstance(ack, dict) or ack.get("job_id") != job or ack.get("claim") != path.stem or ack.get("epoch") != epoch or ack.get("status") != receipt["status"]:
                return False, "archive_unacknowledged"
            if receipt["status"] == "succeeded":
                if not isinstance(ack.get("outputs"), list) or not ack["outputs"] or any(
                    not isinstance(o, dict) or type(o.get("size_bytes")) is not int or o["size_bytes"] <= 0
                    or not isinstance(o.get("sha256"),str) or not re.fullmatch(r"[0-9a-f]{64}",o["sha256"])
                    for o in ack["outputs"]):
                    return False, "archive_manifest_missing"
                evidence=load_json(self.root/"recovery"/(job+".json"))
                if evidence is not None:
                    if not isinstance(evidence,dict) or evidence.get("epoch")!=epoch or evidence.get("job_id")!=job or not isinstance(evidence.get("outputs"),list):
                        return False,"recovery_evidence_invalid"
                    def signature(o, node):
                        return (o.get(node),o.get("name"),o.get("size_bytes"),o.get("sha256"))
                    if not evidence["outputs"] or any(not isinstance(o,dict) for o in evidence["outputs"]):
                        return False,"recovery_evidence_invalid"
                    expected=[signature(o,"node_id") for o in evidence["outputs"]]
                    acknowledged=[signature(o,"node") for o in ack["outputs"]]
                    # Match each verified archive to the original committed output;
                    # preserve scratch if any file is absent, different or ambiguous.
                    if len(expected)!=len(acknowledged) or any(expected.count(x)!=acknowledged.count(x) for x in expected):
                        return False,"archive_evidence_mismatch"
            elif receipt.get("outputs"):
                return False, "partial_output_retained"
        if require_claim and not count:return False,"no_claim_evidence"
        return True, "verified"

    def reclaim_quarantined(self,commit):
        """Reclaim only fully proven archived epochs; preserve unknown ones.
        Keep a compact audit manifest after removal and resume interrupted deletion.
        """
        parent=self.root/"quarantine"
        if not parent.exists():return []
        if parent.is_symlink():raise RuntimeError("Unexpected quarantine symlink")
        results=[]
        for dest in sorted(parent.iterdir()):
            if dest.is_symlink() or not dest.is_dir() or not EPOCH.fullmatch(dest.name):
                raise RuntimeError("Invalid quarantine directory")
            manifest=dest/"manifest.json"
            metadata=load_json(manifest)
            if not isinstance(metadata,dict) or metadata.get("epoch")!=dest.name:
                # A currently interrupted relocation must be resumed first.
                results.append((dest.name,"invalid_manifest"));continue
            status=metadata.get("state")
            if status=="reclaimed":continue
            if status not in ("retained","reclaiming"):
                results.append((dest.name,"invalid_state"));continue
            path=dest/"scratch-v1"
            if path.is_symlink():raise RuntimeError("Unexpected scratch symlink")
            if status=="retained":
                if metadata.get("auto_reclaim") is not True:
                    results.append((dest.name,"operator_review_required"));continue
                current=[]
                for claim_path in sorted(self.claims.glob("*.json")):
                    claim=load_json(claim_path)
                    if isinstance(claim,dict) and claim.get("scratch_epoch")==dest.name:current.append(claim_path.stem)
                if current!=metadata.get("claims"):
                    results.append((dest.name,"claim_set_changed"));continue
                ready,reason=self.ready_epoch(dest.name,require_claim=True)
                if not ready:
                    results.append((dest.name,reason));continue
                atomic_json(manifest,{**metadata,"state":"reclaiming"})
                commit()
            if path.exists():shutil.rmtree(path)
            commit()
            atomic_json(manifest,{**metadata,"state":"reclaimed"})
            commit()
            results.append((dest.name,"reclaimed"))
        return results

    def reclaim(self, commit):
        """Only call before Comfy starts or after both child processes stop.
        Commit the verified retirement decision before deletion, then commit
        removal before dropping the epoch marker. Never reuse a partial batch.
        """
        ready, reason = self.ready()
        if not ready:
            return False, reason
        if self.path.is_symlink():
            raise RuntimeError("Unexpected scratch symlink")
        atomic_json(self.marker, {"epoch":self.current(),"reclaiming":True})
        commit()
        if self.path.exists():
            shutil.rmtree(self.path)
        commit()
        self.marker.unlink()
        commit()
        return True, "reclaimed"
