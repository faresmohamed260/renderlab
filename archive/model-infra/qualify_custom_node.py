"""Isolated third-party node installation and execution with production installer."""
import json, subprocess, sys, tempfile, time
from pathlib import Path
from urllib.request import Request, urlopen
import modal
ROOT=Path(__file__).resolve().parent
COMFY="/opt/ComfyUI"
app=modal.App("renderlab-custom-node-qualification")
if modal.is_local():
    from modal_app import base_image,install_custom_nodes
    image=install_custom_nodes(base_image,ROOT/"qualification/custom-node-pack")
else:
    image=modal.Image.debian_slim(python_version="3.12")

@app.function(image=image,cpu=4,memory=8192,timeout=300)
def qualify():
    from PIL import Image
    path=COMFY+"/custom_nodes/image-resize-comfyui"
    assert subprocess.check_output(["git","-C",path,"rev-parse","HEAD"],text=True).strip()=="ae5888637742ff1668b6cd32954ba48d81dbd39d"
    def fetch(endpoint,body=None):
        req=Request("http://127.0.0.1:8188"+endpoint,data=json.dumps(body).encode() if body is not None else None,headers={"Content-Type":"application/json"})
        with urlopen(req,timeout=10) as res:return json.load(res)
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        for name in ("input","output","user"):(root/name).mkdir()
        Image.new("RGB",(512,384),(210,30,60)).save(root/"input/source.png")
        with (root/"comfy.log").open("w") as log:
            proc=subprocess.Popen([sys.executable,COMFY+"/main.py","--cpu","--listen","127.0.0.1","--port","8188","--disable-auto-launch","--input-directory",str(root/"input"),"--output-directory",str(root/"output"),"--user-directory",str(root/"user")],cwd=COMFY,stdout=log,stderr=subprocess.STDOUT)
            try:
                deadline=time.monotonic()+120
                while True:
                    if proc.poll() is not None:raise RuntimeError("ComfyUI exited")
                    try:
                        schema=fetch("/object_info/ImageResize")
                        break
                    except OSError:
                        if time.monotonic()>deadline:raise
                        time.sleep(1)
                assert "ImageResize" in schema
                graph={"1":{"class_type":"LoadImage","inputs":{"image":"source.png"}},"2":{"class_type":"ImageResize","inputs":{"pixels":["1",0],"action":"resize only","smaller_side":0,"larger_side":0,"scale_factor":0.5,"resize_mode":"any","side_ratio":"4:3","crop_pad_position":0.5,"pad_feathering":0}},"3":{"class_type":"SaveImage","inputs":{"images":["2",0],"filename_prefix":"qualified"}}}
                queued=fetch("/prompt",{"prompt":graph})
                job=queued["prompt_id"]
                deadline=time.monotonic()+60
                while time.monotonic()<deadline:
                    entry=fetch("/history/"+job).get(job)
                    if entry:
                        assert entry["status"]["status_str"]=="success",entry["status"]
                        outputs=list((root/"output").glob("qualified*.png"))
                        assert len(outputs)==1
                        with Image.open(outputs[0]) as im:assert im.size==(256,192)
                        print("PASS: pinned third-party ImageResize installed, discovered, executed; 512x384 -> 256x192 CPU PNG",flush=True)
                        return
                    time.sleep(1)
                raise TimeoutError("Custom node execution did not finish")
            finally:
                proc.terminate()
                try:proc.wait(timeout=15)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
@app.local_entrypoint()
def main(execute:bool=False):
    if execute:qualify.remote()
    else:print("Dry run: isolated MIT custom node, no secrets, no state volumes")
