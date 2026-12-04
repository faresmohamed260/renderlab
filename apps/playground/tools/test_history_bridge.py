import base64,copy,hashlib,io,unittest,uuid
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import history_bridge as h
import action_bridge as a
from test_action_bridge import Volume

class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.id="20261203-151259105-f47a";self.job=str(uuid.uuid4());self.key=str(uuid.uuid4())
        self.ah=a.key_for(a.OWNER,a.key_for(a.OWNER,self.key))
        self.ck=hashlib.sha256(a.key_for(a.OWNER,self.key).encode()).hexdigest()
        b=io.BytesIO();Image.new("RGB",(2,2),"red").save(b,"PNG");self.bytes=b.getvalue()
        self.file={"file":"out-1.png","name":"result.png","type":"image","node":"6","size_bytes":len(self.bytes),"sha256":hashlib.sha256(self.bytes).hexdigest()}
        self.e={"id":self.id,"app":"fibo-generate","owner":a.OWNER,"actionHash":self.ah,"status":"succeeded","job":self.job,"inputs":[{"file":"input-image.png","name":"source.png","type":"image"}],"outputs":[self.file],"values":{"seed":42,"token":"private"}}
        self.path="runs/"+self.id+"/meta.json"
        self.h=Volume({self.path:self.e,"acks/"+self.job+".json":{"run_id":self.id,"job_id":self.job,"status":"succeeded","claim":self.ck,"epoch":"x","outputs":[self.file]}})
        self.c=Volume({"submission-keys/"+self.ck+".json":{"phase":"accepted","job_id":self.job,"scratch_epoch":"x"}})
        self.p=patch.object(h,"correlations",return_value={self.ah:self.key});self.p.start();self.addCleanup(self.p.stop)
    def test_owned_list_detail_and_redaction(self):
        other=copy.deepcopy(self.e);other.update(id="20261203-151259106-f47b",owner="other");self.h.files["runs/"+other["id"]+"/meta.json"]=other
        self.assertEqual([x["id"] for x in h.list_runs(self.h,self.c)["items"]],[self.id])
        r=h.get_run(self.h,self.c,self.id)
        self.assertTrue(r["canDelete"]);self.assertEqual(r["parameters"],{"seed":42});self.assertEqual(r["actionId"],self.key)
        self.assertNotIn("owner",r);self.assertNotIn("actionHash",r)
        with self.assertRaises(ValueError):h.get_run(self.h,self.c,other["id"])
    def test_ack_and_claim_required(self):
        self.h.files.pop("acks/"+self.job+".json")
        r=h.get_run(self.h,self.c,self.id);self.assertFalse(r["canDelete"]);self.assertFalse(r["outputs"])
        with patch.object(a,"native",side_effect=AssertionError("must not call writer")):
            with self.assertRaises(ValueError):h.delete(self.h,self.c,self.id)
    def test_media_checks(self):
        with patch.object(a,"native") as native:
            native.return_value.remote.return_value={"data_base64":base64.b64encode(self.bytes).decode(),"content_type":"image/png"}
            self.assertEqual(h.read_media(self.h,self.c,self.id,"out-1.png")["content_type"],"image/png")
            self.assertEqual(h.read_media(self.h,self.c,self.id,"input-image.png")["content_type"],"image/png")
            with self.assertRaises(ValueError):h.read_media(self.h,self.c,self.id,"../private")
            self.file["sha256"]="0"*64
            with self.assertRaises(ValueError):h.read_media(self.h,self.c,self.id,"out-1.png")
    def test_guarded_delete(self):
        with patch.object(a,"native") as native:
            native.return_value.remote.return_value=True
            self.assertTrue(h.delete(self.h,self.c,self.id)["deleted"])
            native.return_value.remote.assert_called_once_with({"action":"delete","owner":a.OWNER,"id":self.id})
            self.e["status"]="running"
            with self.assertRaises(ValueError):h.delete(self.h,self.c,self.id)
    def test_recovery_correlation(self):
        self.e["status"]="lost"
        self.assertTrue(h.get_run(self.h,self.c,self.id)["canRecover"])
        self.assertFalse(h.get_run(self.h,self.c,self.id)["canDelete"])
    def test_original_checksum_enforced(self):
        self.e["inputs"][0].update(size_bytes=len(self.bytes),sha256=hashlib.sha256(self.bytes).hexdigest())
        with patch.object(a,"native") as native:
            native.return_value.remote.return_value={"data_base64":base64.b64encode(self.bytes).decode(),"content_type":"image/png"}
            self.assertEqual(h.read_media(self.h,self.c,self.id,"input-image.png")["content_type"],"image/png")
            self.e["inputs"][0]["sha256"]="0"*64
            with self.assertRaises(ValueError):h.read_media(self.h,self.c,self.id,"input-image.png")
            del self.e["inputs"][0]["sha256"]
            self.assertFalse(h.get_run(self.h,self.c,self.id)["inputs"])
    def test_pagination_order_and_owner_filter_across_batches(self):
        self.h.files.clear()
        expected=[]
        for i in range(73):
            e=copy.deepcopy(self.e)
            rid=f"20261203-151259{i:03d}-f47a"
            e.update(id=rid,owner="other" if i%7==0 else a.OWNER,deleted=i%11==0)
            self.h.files["runs/"+rid+"/meta.json"]=e
            if e["owner"]==a.OWNER and not e["deleted"]:expected.append(rid)
        found=[]
        offset=0
        while offset is not None:
            page=h.list_runs(self.h,self.c,offset)
            self.assertLessEqual(len(page["items"]),20)
            found.extend(x["id"] for x in page["items"])
            next_offset=page["nextOffset"]
            self.assertTrue(next_offset is None or next_offset>offset)
            offset=next_offset
        self.assertEqual(found,sorted(expected,reverse=True))
    def test_registry_declared_parameters(self):
        self.e.update(app="kandinsky-imagesr-upscale",values={"scale":"x4","creativity":4,"token":"private","image":"hidden"})
        self.assertEqual(h.get_run(self.h,self.c,self.id)["parameters"],{"scale":"x4","creativity":4})
        self.e["values"].update(scale="x3",creativity=4.5)
        self.assertEqual(h.get_run(self.h,self.c,self.id)["parameters"],{})
    def test_creative_identity_projection_and_legacy(self):
        self.assertNotIn("appId",h.get_run(self.h,self.c,self.id))
        self.e["creative"]={"appId":"create-image","implementationId":"fibo-2","modelId":"fibo-2","modeId":"generate","workflowId":self.e["app"],"variant":self.e.get("variant") or "full","requestHash":"private"}
        r=h.get_run(self.h,self.c,self.id)
        self.assertEqual(r["appId"],"create-image")
        self.assertEqual(r["modelId"],"fibo-2")
        self.assertNotIn("requestHash",r)
        self.e["creative"]["workflowId"]="wrong"
        self.assertNotIn("appId",h.get_run(self.h,self.c,self.id))
if __name__=="__main__":unittest.main()
