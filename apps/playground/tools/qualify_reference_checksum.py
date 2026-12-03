import base64,hashlib,json,os,sys,time,uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/"model-infra"))
import action_bridge as a,history_bridge as h,history_app as ha
import modal
if "--execute" not in sys.argv:
    print("Dry run: one synthetic BiRefNet job, no replay")
    raise SystemExit(0)
key=str(uuid.uuid4())
a.OWNER="qualification-checksum-"+key
a.ROOT=a.ROOT/"qualification"
original=Path(__file__).with_name("p6-ref-0.png").read_bytes()
payload={"modelId":"birefnet","modeId":"birefnet-remove-background","variant":"full","values":{},"files":{"image":[{"name":"synthetic.png","type":"image/png","data":base64.b64encode(original).decode()}]}}
journal=Path(os.environ["CHECKSUM_EVIDENCE"])
journal.write_text(json.dumps({"key":key,"owner":a.OWNER}),encoding="utf-8")
print("Synthetic owner/action",a.OWNER,key,flush=True)
v=a.submit(key,payload)
for i in range(70):
    v,_=a.status(key)
    print("Phase",v["phase"],v["runId"],v["jobId"],flush=True)
    if v["phase"]=="succeeded":break
    if v["phase"] in ("failed","canceled","uncertain","recoverable"):raise RuntimeError("Inspect same action; no replay")
    time.sleep(2)
else:raise RuntimeError("Deadline; do not replay")
history,claims=h.volumes()
e=h.owned(history,v["runId"])
assert len(e["inputs"])==1
assert e["inputs"][0]["size_bytes"]==len(original)
assert e["inputs"][0]["sha256"]==hashlib.sha256(original).hexdigest()
f=e["inputs"][0]["file"]
assert base64.b64decode(h.read_media(history,claims,e["id"],f)["data_base64"])==original
print("PASS live input history manifest and R2 bytes",e["id"],flush=True)
output=base64.b64decode(h.read_media(history,claims,e["id"],e["outputs"][0]["file"])["data_base64"])
ch,claim=ha.read_claim(a.OWNER,key)
receipt=a.read_json(claims,"receipts/"+v["jobId"]+".json")
manifest=a.read_json(claims,"recovery/"+v["jobId"]+".json")
assert claim["job_id"]==receipt["id"]==manifest["job_id"]==v["jobId"]
assert len(manifest["outputs"])==1 and manifest["outputs"][0]["sha256"]==hashlib.sha256(output).hexdigest()
journal.write_text(json.dumps({"key":key,"owner":a.OWNER,"job":v["jobId"],"run":e["id"],"gatewayKey":ha.gateway_key(a.OWNER,key),"claimHash":ch,"claim":claim,"receipt":receipt,"manifest":manifest,"image":base64.b64encode(original).decode(),"output":base64.b64encode(output).decode()}),encoding="utf-8")
print("PASS captured real committed GPU evidence and exact archived bytes",v["jobId"],flush=True)
assert h.delete(history,claims,e["id"])["deleted"]
print("PASS synthetic native cleanup",flush=True)
