"""FIBO qualification on Modal using synthetic data and manual VGL.

Requires local operator credentials. No Gemini calls are made by this test.
Each test creates one real paid render; reruns are intentional.
"""
import argparse
import base64
import io
import json
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit
import requests
import modal
from PIL import Image, ImageDraw

p=argparse.ArgumentParser()
p.add_argument("--secret-file",type=Path,required=True)
p.add_argument("--proxy-secret-file",type=Path,required=True)
p.add_argument("--mode",choices=["generate","single","multi","mask","all"],default="all")
p.add_argument("--gemini",action="store_true",help="Use real Gemini writer instead of manual VGL; requires configured secret.")
args=p.parse_args()
headers={**json.loads(args.proxy_secret_file.read_text()),"Authorization":"Bearer "+json.loads(args.secret_file.read_text())["RENDERLAB_INFERENCE_TOKEN"]}
cpu=modal.Function.from_name("renderlab-inference","prepare_fibo",environment_name="main").get_web_url().rstrip("/")
gpu=modal.Cls.from_name("renderlab-inference","Inference",environment_name="main")().serve.get_web_url().rstrip("/")
session=requests.Session()
session.headers.update(headers)
def url(base,path):
    target=path if path.startswith("https://") else base+path
    assert urlsplit(target).scheme=="https" and urlsplit(target).netloc==urlsplit(base).netloc
    return target
def req(method,base,path,**kwargs):
    res=session.request(method,url(base,path),timeout=(60,240),allow_redirects=False,**kwargs)
    if not res.ok:
        print("HTTP",res.status_code,"on",urlsplit(res.url).path[:120],flush=True)
        try:
            e=res.json().get("error")
            print("Error:",str(e)[:600],flush=True)
        except Exception:
            pass
        raise RuntimeError("API request failed")
    return res
def image(kind):
    im=Image.new("RGB",(512,512),"white")
    draw=ImageDraw.Draw(im)
    if kind=="source":
        draw.rectangle((60,150,240,360),fill="red")
    elif kind=="ref":
        draw.ellipse((140,120,380,360),fill="blue")
    elif kind=="mask":
        im=Image.new("L",(512,512),0)
        ImageDraw.Draw(im).rectangle((45,135,260,375),fill=255)
    b=io.BytesIO(); im.save(b,"PNG")
    return base64.b64encode(b.getvalue()).decode()

def run(mode):
    if mode=="generate":
        payload={"mode":"generate","width":512,"height":512,"instruction":"A red cube on a white studio background.","vgl_json":{"short_description":"A red cube on a white studio background."}}
    elif mode=="single":
        payload={"mode":"edit","images":[image("source")],"instruction":"Change the red rectangle to green.","vgl_json":{"short_description":"Green rectangle on white","edit_instruction":"Change the red rectangle to green."}}
    elif mode=="multi":
        payload={"mode":"edit","images":[image("source"),image("ref")],"instruction":"Keep the red rectangle from <image_1> and add the blue circle from <image_2> on the right.","vgl_json":{"short_description":"Red rectangle and blue circle on white","edit_instruction":"Keep the red rectangle from <image_1> and add the blue circle from <image_2> on the right."}}
    else:
        payload={"mode":"edit","images":[image("source")],"mask":image("mask"),"instruction":"Replace the masked rectangle with a yellow triangle.","vgl_json":{"short_description":"Yellow triangle on white","edit_instruction":"Replace the masked rectangle with a yellow triangle."}}
    if args.gemini:
        payload.pop("vgl_json")
    payload.update(seed=42,steps=4)
    start=time.monotonic()
    prep=req("POST",cpu,"/prepare",json=payload).json()
    assert prep["vgl_writer"]==("gemini" if args.gemini else "manual")
    print("PASS",mode,"prepared",len(prep["uploads"]),"assets; writer",prep["vgl_writer"],prep.get("vgl_model"),flush=True)
    graph=prep["workflow"]
    for i,asset in enumerate(prep["uploads"],1):
        raw=base64.b64decode(asset["data_base64"],validate=True)
        res=req("POST",gpu,"/api/v2/assets",files={"file":(asset["file_path"],raw,asset["content_type"])},
                data={"file_path":asset["file_path"],"content_type":asset["content_type"]},
                headers={"Idempotency-Key":str(uuid.uuid4())}).json()
        name=res["file_path"]
        assert isinstance(name,str) and name.endswith(".png") and "/" not in name and "\\" not in name
        # Content deduplication can resolve an upload to a previous filename.
        graph[f"image-{i}"]["inputs"]["image"]=name
    key=str(uuid.uuid4())
    job=req("POST",gpu,"/api/v2/jobs",json={"workflow":graph},headers={"Idempotency-Key":key}).json()
    print("Submitted",mode,job["id"],flush=True)
    deadline=time.monotonic()+600
    while job["status"] not in ("succeeded","failed","canceled","expired") and time.monotonic()<deadline:
        time.sleep(2)
        job=req("GET",gpu,"/api/v2/jobs/"+job["id"]).json()
    if job["status"]!="succeeded":
        print("FAILED",mode,job["status"],str(job.get("error",""))[:500],flush=True)
        raise RuntimeError("Render failed")
    result=req("GET",gpu,job["outputs"][0]["url"]).content
    with Image.open(io.BytesIO(result)) as im:
        im.verify()
    with Image.open(io.BytesIO(result)) as im:
        print("PASS",mode,"render",im.size,len(result),"bytes",round(time.monotonic()-start,1),"s end-to-end",flush=True)

print("CPU health",req("GET",cpu,"/health").json(),flush=True)
for mode in (["generate","single","multi","mask"] if args.mode=="all" else [args.mode]):
    run(mode)
