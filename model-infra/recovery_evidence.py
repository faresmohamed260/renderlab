"""Durable evidence for output-bearing jobs; no provider-specific asset URL required."""
import hashlib
import re
from pathlib import Path, PurePosixPath

JOB = re.compile(r"[0-9a-fA-F-]{36}")
EPOCH = re.compile(r"[0-9a-f]{32}")
SHA = re.compile(r"[0-9a-f]{64}")
MAX_FILE = 256 * 1024 * 1024
MAX_TOTAL = 512 * 1024 * 1024

def safe_relative(name, folder=""):
    if not isinstance(name,str) or not name or "/" in name or "\\" in name or name in (".",".."):
        raise ValueError("Invalid output name")
    if not isinstance(folder,str) or "\\" in folder or folder.startswith("/") or any(p in (".","..","") for p in folder.split("/") if folder):
        raise ValueError("Invalid output subfolder")
    if any(ord(c)<32 or c==":" for c in name+folder):
        raise ValueError("Invalid output path")
    return str(PurePosixPath(folder)/name)

def file_digest(path):
    h=hashlib.sha256()
    size=0
    with path.open("rb") as src:
        for chunk in iter(lambda:src.read(1024*1024),b""):
            size+=len(chunk)
            if size>MAX_FILE:raise ValueError("Recovery file exceeds limit")
            h.update(chunk)
    if size==0:raise ValueError("Empty output")
    return size,h.hexdigest()

def build_manifest(job, history, output_dir, epoch):
    """Match exact prompt, node and filename against ComfyUI's native history.
    No inference from filesystem enumeration, proxy URL or ambiguous name.
    """
    jid=job.get("id")
    if not isinstance(jid,str) or not JOB.fullmatch(jid) or not EPOCH.fullmatch(epoch or "") or job.get("status")!="succeeded":
        raise ValueError("Invalid success identity")
    entry=history.get(jid)
    if not isinstance(entry,dict) or entry.get("status",{}).get("status_str")!="success" or entry["status"].get("completed") is not True:
        raise ValueError("Native success not proven")
    messages=entry["status"].get("messages",[])
    if not any(isinstance(m,list) and len(m)==2 and m[0]=="execution_success" and isinstance(m[1],dict) and m[1].get("prompt_id")==jid for m in messages):
        raise ValueError("Native completion identity not proven")
    native=entry.get("outputs",{})
    records=[]
    total=0
    output_dir=Path(output_dir)
    if output_dir.is_symlink():raise ValueError("Symlink output root")
    for item in job.get("outputs",[]):
        if item.get("type") not in ("image","video","audio"):continue
        if item.get("job_id")!=jid:raise ValueError("Output job mismatch")
        node=item.get("node_id")
        name=item.get("name")
        if not isinstance(node,str):raise ValueError("Invalid node ID")
        candidates=[]
        for group in native.get(node,{}).values():
            if not isinstance(group,list):continue
            for candidate in group:
                if isinstance(candidate,dict) and candidate.get("filename")==name:
                    candidates.append(candidate)
        if len(candidates)!=1:raise ValueError("Ambiguous native output")
        candidate=candidates[0]
        # Non-output artifacts (input/temporary previews) are not recoverable final media.
        if candidate.get("type","output")!="output":continue
        relative=safe_relative(name,candidate.get("subfolder",""))
        path=output_dir/relative
        for part in [path,*path.parents]:
            if part==output_dir:break
            if part.is_symlink():raise ValueError("Symlink output path")
        if not path.is_file():raise ValueError("Output missing")
        size,digest=file_digest(path)
        total+=size
        if total>MAX_TOTAL:raise ValueError("Recovery total exceeds limit")
        records.append({"node_id":node,"name":name,"type":item["type"],"content_type":item.get("content_type") or "application/octet-stream","path":relative,"size_bytes":size,"sha256":digest})
    if not records:raise ValueError("No final media")
    return {"version":1,"job_id":jid,"epoch":epoch,"outputs":records}

def materialize_manifest(manifest, receipt, claim, read_file, destination):
    """Verify committed evidence and streamed bytes before handing them to the CPU history writer."""
    jid=claim.get("job_id")
    epoch=claim.get("scratch_epoch")
    if (claim.get("phase")!="accepted" or not isinstance(jid,str) or not JOB.fullmatch(jid)
        or not isinstance(epoch,str) or not EPOCH.fullmatch(epoch)
        or manifest.get("version")!=1 or manifest.get("job_id")!=jid or manifest.get("epoch")!=epoch
        or receipt.get("id")!=jid or receipt.get("status")!="succeeded"):
        raise ValueError("Recovery identity mismatch")
    rows=manifest.get("outputs")
    if not isinstance(rows,list) or not rows:raise ValueError("Empty evidence")
    total=0
    verified=[]
    seen=set()
    for index,item in enumerate(rows):
        if not isinstance(item,dict):raise ValueError("Invalid evidence")
        name=item.get("name")
        raw=item.get("path")
        if not isinstance(raw,str):raise ValueError("Invalid evidence path")
        parent=raw.rpartition("/")[0]
        relative=safe_relative(name,parent)
        if raw!=relative or relative in seen:raise ValueError("Duplicate or invalid evidence path")
        seen.add(relative)
        if not any(o.get("job_id")==jid and o.get("node_id")==item.get("node_id") and o.get("name")==name and o.get("type")==item.get("type") and o.get("content_type")==item.get("content_type") for o in receipt.get("outputs",[])):
            raise ValueError("Output identity mismatch")
        size=item.get("size_bytes")
        sha=item.get("sha256")
        if type(size) is not int or not 0<size<=MAX_FILE or not isinstance(sha,str) or not SHA.fullmatch(sha):
            raise ValueError("Invalid output checksum")
        total+=size
        if total>MAX_TOTAL:raise ValueError("Recovery total exceeds limit")
        target=Path(destination)/str(index)
        digest=hashlib.sha256()
        length=0
        with target.open("xb") as out:
            for chunk in read_file(relative):
                length+=len(chunk)
                if length>size:raise ValueError("Output length mismatch")
                digest.update(chunk);out.write(chunk)
        if length!=size or digest.hexdigest()!=sha:raise ValueError("Output checksum mismatch")
        verified.append({**item,"local_file":str(target)})
    return {"id":jid,"status":"succeeded","started_at":receipt.get("started_at"),"completed_at":receipt.get("completed_at"),"outputs":verified}
