"""A2/A3 offline routing with actual model form/preparation; no inference."""
import base64
import copy
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/"model-infra"))
from creative_apps import catalog, APP_ROOT
from creative_routing import resolve
from preparation_contract import load_processor
from form_validation import validate_mode

def image(name="source.png",color="red",size=(64,64)):
    stream=io.BytesIO()
    Image.new("RGB",size,color).save(stream,"PNG")
    return {"name":name,"type":"image/png","data":base64.b64encode(stream.getvalue()).decode("ascii")}

def request(app="create-image",values=None,files=None,**kw):
    return {"appId":app,"values":({"instruction":"A cube"} if values is None else values),"files":files or {},**kw}

class RoutingTests(unittest.TestCase):
    def reject(self,p,**kw):
        with self.assertRaises(ValueError):resolve(p,**kw)

    def test_create_defaults_and_full_override(self):
        p=request()
        r=resolve(p)
        self.assertEqual((r["appId"],r["implementationId"],r["modelId"],r["modeId"],r["workflowId"],r["variant"]),
                         ("create-image","fibo-2","fibo-2","generate","fibo-generate","lite"))
        self.assertEqual(r["modelRequest"]["inputs"]["width"],1024)
        self.assertEqual(r["modelRequest"]["inputs"]["seed"],42)
        self.assertEqual(resolve({**p,"variant":"full","implementationId":"fibo-2"})["modelRequest"]["variant"],"full")
        self.assertEqual(resolve(p),r)
        self.assertEqual(r["catalogRevision"],catalog()["catalogRevision"])

    def test_edit_all_reference_counts_and_variants(self):
        for v in ("full","lite"):
            for n in range(1,5):
                refs=[image(f"ref-{i}.png",color=c) for i,c in enumerate(("red","blue","green","yellow")[:n])]
                p=request("edit-image",files={"images":refs},variant=v)
                r=resolve(p)
                self.assertEqual(r["workflowId"],f"fibo-edit-{n}")
                self.assertEqual(r["modelRequest"]["inputs"]["images"],[x["data"] for x in refs])
                self.assertEqual([o["data_base64"] for o in r["modelRequest"]["originals"]],[x["data"] for x in refs])
                self.assertEqual(r["modelRequest"]["variant"],v)

    def test_mask_and_inspiration(self):
        r=resolve(request("edit-image",files={"images":[image()],"mask":[image("mask.png","white")]}))
        self.assertEqual(r["workflowId"],"fibo-edit-1")
        self.assertEqual(r["validation"]["originalCount"],2)
        self.reject(request("edit-image",files={"images":[image(),image()],"mask":[image("mask.png","white")]}))
        self.assertEqual(resolve(request(values={},files={"inspiration":[image()]}))["workflowId"],"fibo-generate")

    def test_manual_vgl_preparation_matches_route(self):
        for n in range(5):
            p=request("edit-image" if n else "create-image",values={"vgl_json":json.dumps({"short_description":"A cube"})},files={"images":[image() for _ in range(n)]} if n else {})
            r=resolve(p)
            native=r["modelRequest"]
            proc=load_processor(native["model_id"])
            actual=proc.prepare(native["inputs"],lambda _:self.fail("Manual VGL must not call writer"))
            self.assertEqual(actual["workflow_id"],r["workflowId"])

    def test_remove_background_full_only(self):
        src=image()
        p=request("remove-background",values={},files={"image":[src]})
        r=resolve(p)
        self.assertEqual((r["modelId"],r["workflowId"],r["variant"]),("birefnet","birefnet-remove-background","full"))
        self.assertEqual(r["modelRequest"]["inputs"]["uploads"][0]["data_base64"],src["data"])
        self.reject({**p,"variant":"lite"})
        self.reject({**p,"batchCount":2})

    def test_upscale_all_27_scale_creativity_pairs(self):
        p=request("enhance-upscale",values={},files={"image":[image()]})
        default=resolve(p)
        self.assertEqual(default["modelRequest"]["inputs"]["values"],{"scale":"x4","creativity":4})
        for scale in ("x1","x2","x4"):
            for c in range(9):
                r=resolve({**p,"values":{"scale":scale,"creativity":c}})
                self.assertEqual(r["workflowId"],"kandinsky-imagesr-upscale")
                self.assertEqual(r["modelRequest"]["inputs"]["values"],{"scale":scale,"creativity":c})
        for values in ({"scale":"x3"},{"creativity":-1},{"creativity":9},{"creativity":4.5},{"creativity":True}):
            self.reject({**p,"values":values})
        self.reject({**p,"variant":"lite"})
        self.reject({**p,"batchCount":2})

    def test_batch_contract_unchanged(self):
        for app in ("create-image","edit-image"):
            p=request(app,files={"images":[image()]} if app=="edit-image" else {})
            for n in (1,2,3,4):
                r=resolve({**p,"batchCount":n})
                self.assertEqual(r["batchCount"],n)
                if n==1:self.assertNotIn("batch_count",r["modelRequest"])
                else:
                    self.assertEqual(r["modelRequest"]["batch_count"],n)
                    self.assertEqual(r["modelRequest"]["mode_id"],r["modeId"])
            for n in (0,5,1.5,True,"2"):self.reject({**p,"batchCount":n})

    def test_invalid_identity_and_envelope(self):
        p=request()
        for k,v in (("appId","../create-image"),("appId","not-found"),("implementationId","birefnet"),
                    ("variant","unknown"),("variant",None),("implementationId",None),("workflowId","fibo-edit-1"),
                    ("modelId","fibo-2"),("modeId","edit"),("owner","forged"),("key","forged"),("inputs",{}),
                    ("catalogRevision","stale"),("values",[]),("files",[])):
            self.reject({**p,k:v})
        self.reject({"appId":"create-image","values":{}})
        self.reject([])
        self.assertEqual(resolve({**p,"catalogRevision":catalog()["catalogRevision"]})["workflowId"],"fibo-generate")

    def test_input_rejections(self):
        p=request("edit-image",files={"images":[image()]})
        for files in ({},{"images":[image() for _ in range(5)]},{"images":[{**image(),"data":"bad"}]},
                      {"images":[{**image(),"type":"image/jpeg"}]},{"images":[image("../bad.png")]}):
            self.reject({**p,"files":files})
        for values in ({"instruction":"A cube","width":257},{"instruction":"A cube","steps":9},{"instruction":"A cube","unknown":1}):
            self.reject({**p,"values":values})

    def test_corrupt_pixels_with_valid_checksums_are_rejected_at_submit(self):
        """FMEA F0 (live 2026-12-12): PIL verify() passed a PNG whose compressed pixels were scrambled with valid
        chunk CRCs, so it reached the GPU. The validator now decodes the image fully."""
        import struct, zlib
        stream=io.BytesIO(); Image.new("RGB",(64,64),"red").save(stream,"PNG"); d=bytearray(stream.getvalue())
        i=d.find(b"IDAT"); n=struct.unpack(">I",d[i-4:i])[0]
        bad=bytes(x^0x5A for x in d[i+4:i+4+n]); d[i+4:i+4+n]=bad
        d[i+4+n:i+8+n]=struct.pack(">I",zlib.crc32(b"IDAT"+bad)&0xffffffff)
        src={"name":"x.png","type":"image/png","data":base64.b64encode(bytes(d)).decode("ascii")}
        for app in ("remove-background","enhance-upscale"):
            with self.assertRaisesRegex(ValueError,"Invalid image bytes"):
                resolve(request(app,values={},files={"image":[src]}))
        resolve(request("remove-background",values={},files={"image":[image()]}))  # an intact image still passes

    def test_multiple_implementation_and_app_variant_narrowing(self):
        # Synthetic manifest only: proves explicit/default implementation routing.
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);folder=root/"fixture";folder.mkdir()
            manifest=json.loads((APP_ROOT/"create-image"/"app.json").read_text())
            manifest["id"]="fixture"
            first=manifest["implementations"][0];first["variants"]=["full"];first["defaultVariant"]="full"
            second=json.loads((APP_ROOT/"remove-background"/"app.json").read_text())["implementations"][0]
            manifest["implementations"].append(second)
            path=folder/"app.json";path.write_text(json.dumps(manifest),encoding="utf-8")
            self.assertEqual(resolve(request("fixture"),app_root=root)["variant"],"full")
            self.reject(request("fixture",variant="lite"),app_root=root)
            r=resolve(request("fixture",values={},files={"image":[image()]},implementationId="birefnet"),app_root=root)
            self.assertEqual(r["workflowId"],"birefnet-remove-background")
            manifest["status"]="draft";path.write_text(json.dumps(manifest),encoding="utf-8")
            self.reject(request("fixture"),app_root=root)

    def test_offline_and_legacy_parity(self):
        # Shared validation must preserve the exact legacy submission envelope.
        sys.path.insert(0,str(ROOT/"model-infra/contracts"))
        from form_validate import validate
        cases=[request(),request("edit-image",files={"images":[image(),image("b.png","blue")]},batchCount=4),
               request("remove-background",values={},files={"image":[image()]}),
               request("enhance-upscale",values={"scale":"x2","creativity":8},files={"image":[image()]})]
        with patch("socket.create_connection",side_effect=AssertionError("Network forbidden")):
            for p in cases:
                r=resolve(p)
                legacy={"modelId":r["modelId"],"modeId":r["modeId"],"variant":r["variant"],
                        "values":p["values"],"files":p["files"],"batchCount":r["batchCount"]}
                self.assertEqual(validate(legacy,dispatch=True),r["modelRequest"])
                self.assertEqual(validate(legacy),r["validation"])

    def test_cli_returns_only_non_media_route_facts(self):
        p=request("remove-background",values={},files={"image":[image()]})
        cmd=[sys.executable,str(ROOT/"model-infra/creative_routing.py")]
        r=subprocess.run(cmd,input=json.dumps(p).encode("utf-8-sig"),capture_output=True,check=True)
        body=json.loads(r.stdout)
        self.assertEqual(body["workflowId"],"birefnet-remove-background")
        self.assertNotIn("modelRequest",body)
        self.assertNotIn(p["files"]["image"][0]["data"],str(body))
        bad=subprocess.run(cmd,input=b'{}',capture_output=True)
        self.assertNotEqual(bad.returncode,0)

if __name__=="__main__":unittest.main()