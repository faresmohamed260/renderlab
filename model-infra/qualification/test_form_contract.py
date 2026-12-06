import base64,io,unittest
from PIL import Image
from form_catalog import catalog
from form_validate import validate
def picture(name="source.png"):
    b=io.BytesIO();Image.new("RGB",(64,64),"red").save(b,"PNG")
    return {"name":name,"type":"image/png","data":base64.b64encode(b.getvalue()).decode()}
def request(mode="generate",**kw):
    return {"modelId":"fibo-2","modeId":mode,"variant":"lite","values":{"instruction":"A red cube"},"files":{},**kw}
class ContractTests(unittest.TestCase):
    def test_catalog(self):
        c=catalog();self.assertEqual(len(c["models"]),3)
        self.assertEqual(sum(len(mode["workflowIds"]) for m in c["models"] for mode in m["modes"]),7)
        self.assertNotIn("secrets",str(c));self.assertNotIn("preparation.py",str(c))
        fibo=next(m for m in c["models"] if m["id"]=="fibo-2")
        edit=next(m for m in fibo["modes"] if m["id"]=="edit")
        lite=next(v for v in edit["variants"] if v["id"]=="lite")
        self.assertEqual(lite["qualification"],"verified");self.assertTrue(lite["note"].startswith("4/4"))
        full=next(v for v in edit["variants"] if v["id"]=="full")
        self.assertEqual(full["qualification"],"verified");self.assertTrue(full["note"].startswith("4/4"))
    def test_generation(self):
        self.assertEqual(validate(request())["workflowId"],"fibo-generate")
        self.assertEqual(validate(request(values={},files={"inspiration":[picture()]}))["originalCount"],1)
        self.assertTrue(validate(request(values={"vgl_json":'{"short_description":"cube"}'}))["valid"])
    def test_edit_counts(self):
        for n in range(1,5):
            self.assertEqual(validate(request("edit",files={"images":[picture(str(i)+".png") for i in range(n)]}))["workflowId"],"fibo-edit-"+str(n))
    def test_mask(self):
        self.assertEqual(validate(request("edit",files={"images":[picture()],"mask":[picture("mask.png")]}))["originalCount"],2)
        with self.assertRaises(ValueError):validate(request("edit",files={"images":[picture(),picture()],"mask":[picture()]}))
    def test_birefnet(self):
        p={"modelId":"birefnet","modeId":"birefnet-remove-background","variant":"full","values":{},"files":{"image":[picture()]}}
        self.assertEqual(validate(p)["workflowId"],"birefnet-remove-background")
        with self.assertRaises(ValueError):validate({**p,"variant":"lite"})
    def test_rejections(self):
        for p in [request(values={}),request(values={"instruction":"x","width":1536,"height":1536}),request(values={"instruction":"x","seed":-1}),request(values={"instruction":"x","width":257}),request(values={"instruction":"x","steps":9}),request(values={"instruction":"x","prefix":"x"}),request(values={"vgl_json":"[]"}),request(values={"vgl_json":"{}"}),request("edit"),request(files={"images":[picture()]}),request(files={"inspiration":[{**picture(),"type":"image/jpeg"}]}),request(files={"inspiration":[{**picture(),"data":"bad"}]}),request(values={"vgl_json":'{"x":1}'},files={"inspiration":[picture()]})]:
            with self.subTest(payload=str(p)[:80]):
                with self.assertRaises(ValueError):validate(p)
    def test_full_lite_boundary_parameters(self):
        for variant in ("full","lite"):
            for steps,seed,width,height in ((1,1,256,256),(8,2147483647,1536,1024)):
                p=request(variant=variant,values={"instruction":"A cube","steps":steps,"seed":seed,"width":width,"height":height})
                self.assertTrue(validate(p)["valid"])
            for count in range(1,5):
                for steps in (1,8):
                    self.assertEqual(validate(request("edit",variant=variant,values={"instruction":"Edit","steps":steps},files={"images":[picture(str(i)+".png") for i in range(count)]}))["workflowId"],"fibo-edit-"+str(count))
    def test_batch_capability_and_count(self):
        for mode in ("generate","edit"):
            p=request(mode,batchCount=4,files={"images":[picture()]} if mode=="edit" else {})
            r=validate(p,dispatch=True)
            self.assertEqual(r["batch_count"],4);self.assertEqual(r["mode_id"],mode)
        for n in (0,5,True,2.5,"4"):
            with self.assertRaises(ValueError):validate(request(batchCount=n))
        c=catalog();b=next(m for m in c["models"] if m["id"]=="birefnet")
        self.assertNotIn("batch",b["modes"][0])
        with self.assertRaises(ValueError):validate({"modelId":"birefnet","modeId":b["modes"][0]["id"],"variant":"full","values":{},"files":{},"batchCount":2})
        self.assertNotIn("batch_count",validate(request(batchCount=1),dispatch=True))
    def test_imagesr_form(self):
        p={"modelId":"kandinsky-imagesr-2","modeId":"upscale","variant":"full","values":{},"files":{"image":[picture()]}}
        result=validate(p,dispatch=True)
        self.assertEqual(result["inputs"]["values"],{"scale":"x4","creativity":4})
        for s in ("x1","x2","x4"):
            for c in range(9):
                r=validate({**p,"values":{"scale":s,"creativity":c}},dispatch=True)
                self.assertEqual(r["inputs"]["values"],{"scale":s,"creativity":c})
        for values in ({"scale":"x3"},{"creativity":-1},{"creativity":9},{"creativity":4.5},{"creativity":True}):
            with self.assertRaises(ValueError):validate({**p,"values":values})
        for change in ({"variant":"lite"},{"batchCount":2},{"files":{}}):
            with self.assertRaises(ValueError):validate({**p,**change})
if __name__=="__main__":unittest.main()
