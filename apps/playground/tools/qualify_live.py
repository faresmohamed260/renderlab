"""Opt-in one synthetic FIBO live/cancel qualification; never resubmit."""
import json,time,uuid
import sys
if "--execute" not in sys.argv:
    print("Dry run: explicitly pass --execute for one paid synthetic Modal job.")
    raise SystemExit(0)
import action_bridge as a
key=str(uuid.uuid4());a.OWNER="qualification-playground-"+key;a.ROOT=a.ROOT/"qualification"
print("Synthetic owner/action",a.OWNER,key,flush=True)
payload={"modelId":"fibo-2","modeId":"generate","variant":"lite","values":{"vgl_json":'{"short_description":"A red cube on a white background."}',"width":1024,"height":1024,"steps":8,"seed":uuid.uuid4().int%2147483646+1},"files":{}}
v=a.submit(key,payload);print("Dispatched",v["phase"],flush=True)
seen=False
for _ in range(45):
    v,active=a.status(key)
    print("Phase",v["phase"],v["runId"],v["jobId"],bool(active),flush=True)
    if active and not seen:
        seen=True
        live=a.relay(key,"live")
        print("Live event window",{"progress":live.get("progress"),"preview":bool(live.get("preview")),"queue":live.get("queue")},flush=True)
        cancel=a.relay(key,"cancel")
        print("Cancel response",cancel,flush=True)
    if v["phase"] in a.TERMINAL:
        print("Committed terminal",v["phase"],"owned active observed",seen,flush=True)
        if v["phase"]=="succeeded":a.media(key,v["outputs"][0]["file"])
        assert a.native().remote({"action":"delete","owner":a.OWNER,"id":v["runId"]}) is True
        print("Synthetic cleanup complete",flush=True)
        break
    if v["phase"] in ("uncertain","recoverable"):raise RuntimeError("Inspect original call; never replay")
    time.sleep(2)
else:raise RuntimeError("Observation deadline; preserve action")
