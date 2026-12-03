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
        c=catalog();self.assertEqual(len(c["models"]),2)
        self.assertEqual(sum(len(mode["workflowIds"]) for m in c["models"] for mode in m["modes"]),6)
        self.assertNotIn("secrets",str(c));self.assertNotIn("preparation.py",str(c))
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
if __name__=="__main__":unittest.main()
