"""Explicit isolated A10G qualification. No production scratch/history writes."""
import json,sys,tempfile,subprocess,time,threading,hashlib,os
from pathlib import Path
from urllib.request import Request,urlopen
import modal
COMFY="/opt/ComfyUI"
ROOT=Path(__file__).resolve().parent.parent
CANDIDATE=ROOT/"workflow-registry/candidates/kandinsky-imagesr-2"
models=modal.Volume.from_name("renderlab-models",environment_name="main")
app=modal.App("renderlab-imagesr-gpu-qualification")
if modal.is_local():
    from modal_app import base_image,install_custom_nodes
    image=(install_custom_nodes(base_image,CANDIDATE/"packs")
        .env({"HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1"})
        .add_local_file(str(CANDIDATE/"workflow.api.json"),"/candidate/graph.json")
        .add_local_file(str(CANDIDATE/"packs/kandinsky-imagesr-2.json"),"/candidate/pack.json")
        .add_local_file(str(ROOT/"model-infra/pack_runtime.py"),"/candidate/pack_runtime.py"))
else:image=modal.Image.debian_slim(python_version="3.12")

@app.function(image=image,gpu="A10G",cpu=2,memory=16384,volumes={"/models":models},timeout=2400,max_containers=1,scaledown_window=5)
def qualify():
    from PIL import Image,ImageDraw
    import numpy as np
    sys.path.insert(0,"/candidate")
    from pack_runtime import model_spec,checksum
    pack=json.loads(Path("/candidate/pack.json").read_text())
    for m in pack["models"]:
        folder,name=model_spec(m);path=Path("/models")/folder/name
        assert path.stat().st_size==round(m["gb"]*1e9) and checksum(path)==m["sha256"]
    base=json.loads(Path("/candidate/graph.json").read_text())
    gpu=subprocess.check_output(["nvidia-smi","--query-gpu=name,memory.total","--format=csv,noheader"],text=True).strip()
    def request(path,body=None):
        req=Request("http://127.0.0.1:8188"+path,data=json.dumps(body).encode() if body is not None else None,headers={"Content-Type":"application/json"})
        with urlopen(req,timeout=45) as r:return json.load(r)
    cases=[(s,c,257,193) for s in (1,2,4) for c in (0,4,8)]+[(4,8,1024,1024)]
    results=[]
    with tempfile.TemporaryDirectory() as scratch:
        p=Path(scratch)
        for n in ("input","output","user"):(p/n).mkdir()
        for w,h in {(w,h) for _,_,w,h in cases}:
            a=np.zeros((h,w,3),np.uint8)
            a[:,:,0]=np.linspace(10,210,w,dtype=np.uint8)[None,:]
            a[:,:,1]=np.linspace(20,220,h,dtype=np.uint8)[:,None]
            a[:,:,2]=96
            im=Image.fromarray(a);d=ImageDraw.Draw(im)
            d.rectangle((w//4,h//4,3*w//4,3*h//4),outline="white",width=2)
            d.text((w//3,h//2),"RenderLab",fill="white")
            im.save(p/"input"/f"source-{w}-{h}.png")
        with (p/"comfy.log").open("w") as log:
            proc=subprocess.Popen([sys.executable,f"{COMFY}/main.py","--listen","127.0.0.1","--port","8188","--input-directory",str(p/"input"),"--output-directory",str(p/"output"),"--user-directory",str(p/"user"),"--disable-auto-launch"],cwd=COMFY,stdout=log,stderr=subprocess.STDOUT)
            try:
                deadline=time.monotonic()+600
                while time.monotonic()<deadline:
                    if proc.poll() is not None:raise RuntimeError("ComfyUI exited")
                    try:request("/object_info");break
                    except OSError:time.sleep(1)
                else:raise TimeoutError("Startup")
                for s,c,w,h in cases:
                    peak=[0];halt=threading.Event()
                    def sample():
                        while not halt.is_set():
                            try:peak[0]=max(peak[0],int(subprocess.check_output(["nvidia-smi","--query-gpu=memory.used","--format=csv,noheader,nounits"],text=True).strip()))
                            except Exception:pass
                            halt.wait(.5)
                    sampler=threading.Thread(target=sample,daemon=True);sampler.start()
                    graph=json.loads(json.dumps(base));tag=f"s{s}-c{c}-{w}x{h}"
                    graph["1"]["inputs"]["image"]=f"source-{w}-{h}.png"
                    graph["3"]["inputs"].update(scale=f"x{s}",creativity=c)
                    graph["4"]["inputs"]["filename_prefix"]=tag
                    start=time.monotonic()
                    try:
                        job=request("/prompt",{"prompt":graph})["prompt_id"]
                        until=time.monotonic()+600
                        while time.monotonic()<until:
                            item=request("/history/"+job).get(job)
                            if item:break
                            time.sleep(.5)
                        else:raise TimeoutError("GPU case timeout")
                        assert item["status"]["status_str"]=="success",item["status"]
                        output=p/"output"/item["outputs"]["4"]["images"][0]["filename"]
                        with Image.open(output) as im:
                            assert im.size==(w*s,h*s),(tag,im.size)
                            assert im.mode=="RGB",im.mode
                            im.verify()
                        data=output.read_bytes()
                        row={"scale":s,"creativity":c,"input":[w,h],"output":[w*s,h*s],"mode":"RGB","seconds":round(time.monotonic()-start,2),"peakVramMiB":peak[0],"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"status":"ok","job":job}
                        results.append(row);print("PASS",json.dumps(row),flush=True)
                        output.unlink()
                    finally:halt.set();sampler.join(timeout=5)
            except Exception:
                print((p/"comfy.log").read_text(errors="replace")[-16000:],flush=True)
                raise
            finally:
                proc.terminate()
                try:proc.wait(timeout=15)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
    return {"gpu":gpu,"configuredGpu":"A10G","cases":results,"allPassed":len(results)==len(cases),"offline":True}

@app.local_entrypoint()
def main(execute:bool=False,output:str=""):
    if not execute:print("Dry run: 9 odd-size cases plus 1MP x4 limit case");return
    if not output or Path(output).exists():raise ValueError("New evidence path required")
    r=qualify.remote()
    Path(output).write_text(json.dumps(r,indent=2),encoding="utf-8")
    print("GPU qualification",r["gpu"],len(r["cases"]),r["allPassed"],flush=True)