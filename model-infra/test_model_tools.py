"""Freefield adapter regression tests: no GPU, no network credentials."""
import asyncio
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
import gateway
import pack_runtime
import submission_keys

class ModelManagerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.old=(gateway.TOKEN,gateway.RECEIPTS,gateway.CLAIMS,submission_keys.CLAIMS)
        gateway.TOKEN="test"
        gateway.RECEIPTS=Path(self.tmp.name)/"receipts"
        gateway.CLAIMS=submission_keys.CLAIMS=Path(self.tmp.name)/"claims"
        self.busy=False
        self.frees=0
        self.upstream=TestServer(web.Application())
        async def queue(_):
            return web.json_response({"queue_running":[["active"]] if self.busy else [],"queue_pending":[]})
        async def free(request):
            self.assertEqual(await request.json(),{"unload_models":True,"free_memory":True})
            self.frees+=1
            return web.json_response({})
        async def folders(_): return web.json_response(["checkpoints"])
        async def files(_): return web.json_response(["test.safetensors"])
        async def stats(_): return web.json_response({"devices":[]})
        self.upstream.app.router.add_get("/queue",queue)
        self.upstream.app.router.add_post("/free",free)
        self.upstream.app.router.add_get("/models",folders)
        self.upstream.app.router.add_get("/models/checkpoints",files)
        self.upstream.app.router.add_get("/system_stats",stats)
        await self.upstream.start_server()
        self.env=patch.dict(os.environ,{"RENDERLAB_COMFY_URL":str(self.upstream.make_url("")).rstrip("/")})
        self.env.start()
        self.client=TestClient(TestServer(gateway.make_app(lambda:None,lambda j:None)))
        await self.client.start_server()
    async def asyncTearDown(self):
        await self.client.close()
        await self.upstream.close()
        self.env.stop()
        gateway.TOKEN,gateway.RECEIPTS,gateway.CLAIMS,submission_keys.CLAIMS=self.old
        self.tmp.cleanup()
    async def prepare(self,name,model,auth=True):
        r=await self.client.post("/models/prepare",json={"app":name,"models":model},
            headers={"Authorization":"Bearer test"} if auth else {})
        return r.status,await r.json()
    async def test_unauthorized(self):
        self.assertEqual((await self.prepare("a","a",False))[0],401)
    async def test_switch_same_and_busy(self):
        self.assertFalse((await self.prepare("a","a"))[1]["freed"])
        self.assertFalse((await self.prepare("a2","a"))[1]["freed"])
        self.busy=True
        self.assertTrue((await self.prepare("b","b"))[1]["skipped"])
        self.assertEqual(self.frees,0)
        self.busy=False
        self.assertTrue((await self.prepare("b","b"))[1]["freed"])
        self.assertEqual(self.frees,1)
    async def test_retired_routes_return_404(self):
        headers={"Authorization":"Bearer test"}
        for method,path in (("POST","/freefield/prepare"),("GET","/freefield/status"),("GET","/freefield/models")):
            response=await self.client.request(method,path,headers=headers)
            self.assertEqual(response.status,404)

    async def test_inventory(self):
        r=await self.client.get("/models/inventory",headers={"Authorization":"Bearer test"})
        self.assertEqual((await r.json())["folders"],{"checkpoints":["test.safetensors"]})

class PackTests(unittest.TestCase):
    def test_inventory_and_pins(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            pack={"pack":"test","models":[{"repo":"a/b","file":"vae/x.safetensors","revision":"a"*40,"dir":"vae","gb":3e-9}]}
            self.assertFalse(pack_runtime.inspect_pack(pack,root)["ready"])
            (root/"vae").mkdir()
            (root/"vae/x.safetensors").write_bytes(b"123")
            self.assertTrue(pack_runtime.inspect_pack(pack,root)["ready"])
            (root/"vae/x.safetensors").write_bytes(b"12")
            self.assertEqual(pack_runtime.inspect_pack(pack,root)["files"][0]["status"],"size_mismatch")
            pack["models"][0]["revision"]="main"
            with self.assertRaises(ValueError): pack_runtime.inspect_pack(pack,root)
    def test_node_pins_and_conflicts(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"one.json"
            c={"repo":"https://github.com/example/test.git","commit":"a"*40}
            p.write_text(json.dumps({"custom_nodes":[c]}))
            self.assertEqual(pack_runtime.custom_nodes(d),{c["repo"]:c["commit"]})
            (Path(d)/"two.json").write_text(json.dumps({"custom_nodes":[{**c,"commit":"b"*40}]}))
            with self.assertRaises(ValueError):pack_runtime.custom_nodes(d)
            (Path(d)/"two.json").unlink()
            p.write_text(json.dumps({"custom_nodes":[{**c,"repo":"https://github.com/x/y;bad"}]}))
            with self.assertRaises(ValueError):pack_runtime.custom_nodes(d)
    def test_unsafe_paths_rejected(self):
        m={"repo":"a/b","file":"../x.safetensors","revision":"a"*40,"dir":"vae"}
        with self.assertRaises(ValueError):pack_runtime.model_spec(m)
        m["file"]="x.pt"
        with self.assertRaises(ValueError):pack_runtime.model_spec(m)

if __name__=="__main__":unittest.main()
