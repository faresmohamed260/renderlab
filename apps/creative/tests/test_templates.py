"""A6 compiler and canonical routing regressions. No cloud calls."""
import base64,copy,io,json,sys,tempfile,unittest
from pathlib import Path
from PIL import Image
from jsonschema import ValidationError
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/"model-infra"))
from creative_apps import APP_ROOT,REGISTRY,catalog,strict_read,SCHEMA
from creative_templates import compile_template
from creative_routing import resolve
from creative_execution import AppActions

def upload():
    b=io.BytesIO();Image.new("RGB",(64,64),"red").save(b,"PNG")
    return {"name":"source.png","type":"image/png","data":base64.b64encode(b.getvalue()).decode()}

def req(a="faithful-upscale",values=None,files=None,**kw):
    return {"appId":a,"values":values or {},"files":{"source":[upload()]} if files is None else files,**kw}

class Templates(unittest.TestCase):
    def setUp(self):
        self.catalog=catalog()
        self.bases={a["id"]:a for a in self.catalog["apps"] if "template" not in a}
        self.templates={a["id"]:a for a in self.catalog["apps"] if "template" in a}
        self.schema=strict_read(SCHEMA.with_name("template.schema.json"))
        self.src=strict_read(APP_ROOT/"product-photography/template.json")
    def compile(self,t=None,bases=None):
        return compile_template(self.src if t is None else t,self.bases if bases is None else bases,self.schema,"product-photography")
    def reject(self,t):
        with self.assertRaises((ValueError,ValidationError)):self.compile(t)
    def invalid(self,p):
        with self.assertRaises(ValueError):resolve(p)
    def test_registered_templates_are_deterministic_and_inherit(self):
        self.assertEqual(set(self.templates),{"product-photography","image-relighting","ghost-mannequin","faithful-upscale"})
        self.assertEqual(self.catalog,catalog())
        for a in self.templates.values():
            i=a["implementations"][0]
            b=self.bases[a["template"]["baseApp"]]["implementations"][0]
            for k in ("id","modelId","modeId","workflowIds","variants","defaultVariant","batch","formVersion"):
                self.assertEqual(i[k],b[k],k)
            self.assertEqual(a["status"],"ready")
    def test_all_presets_resolve_and_keep_distinct_app_identity(self):
        for aid,a in self.templates.items():
            controls=[c for c in a["template"]["controls"] if "choices" in c]
            cases=[{}] if not controls else [{controls[0]["id"]:o["value"]} for o in controls[0]["choices"]]
            for v in cases:
                p=req(aid,v)
                r=resolve(p)
                self.assertEqual(r["appId"],aid)
                self.assertEqual(r["workflowId"],"kandinsky-imagesr-upscale" if aid=="faithful-upscale" else "fibo-edit-1")
                self.assertEqual(r["modelRequest"]["originals"][0]["data_base64"],p["files"]["source"][0]["data"])
                self.assertEqual(r["catalogRevision"],self.catalog["catalogRevision"])
    def test_prompt_and_settings_are_bound_not_user_overridable(self):
        a=self.templates["product-photography"]
        r=resolve(req("product-photography",{"style":"editorial","seed":43},variant="full",batchCount=2))
        i=r["modelRequest"]["inputs"]
        self.assertEqual(i["instruction"],a["template"]["controls"][1]["choices"][1]["bind"])
        self.assertEqual(i["steps"],4);self.assertEqual(i["seed"],43)
        self.assertEqual(r["modelRequest"]["batch_count"],2)
        for k,v in (("instruction","override"),("steps",8),("vgl_json","{}"),("width",512),("style","unknown"),("seed",True)):
            self.invalid(req("product-photography",{k:v}))
    def test_faithful_upscale_defaults_and_override_rejections(self):
        self.assertEqual(resolve(req())["modelRequest"]["inputs"]["values"],{"scale":"x2","creativity":0})
        self.assertEqual(resolve(req(values={"scale":"quadruple"}))["modelRequest"]["inputs"]["values"],{"scale":"x4","creativity":0})
        self.invalid(req(values={"creativity":8}))
        self.invalid(req(variant="lite"));self.invalid(req(batchCount=2))
    def test_media_and_transport_limits(self):
        for p in (req("ghost-mannequin",files={}),req("ghost-mannequin",files={"source":[upload(),upload()]}),
                  req("ghost-mannequin",files={"images":[upload()]}),req("ghost-mannequin",files={"source":[{**upload(),"data":"bad"}]}),
                  req("ghost-mannequin",values={"source":"wrong"}),req(files={"scale":[upload()]})):
            self.invalid(p)
    def test_no_base_chain_or_draft_escalation(self):
        for k in ("not-found","product-photography","ghost-mannequin"):
            self.reject({**self.src,"baseApp":k})
        base=copy.deepcopy(self.bases);base["edit-image"]["status"]="draft"
        with self.assertRaises(ValueError):self.compile(bases=base)
        self.assertEqual(self.compile({**self.src,"status":"draft"},base)["status"],"draft")
    def test_bad_identity_and_extra_fields(self):
        for k,v in (("id","wrong"),("id","product-photography\n"),("implementationId","unknown"),("workflowIds",[]),("endpoint","bad"),("name"," ")):
            self.reject({**self.src,k:v})
    def test_invalid_fixed_targets_and_values(self):
        for fixed in ({"steps":9},{"steps":True},{"images":"bad"},{"unknown":1},{"vgl_json":"{}"},{"mask":"bad"},{"steps":4,"instruction":"duplicate"}):
            self.reject({**self.src,"fixed":fixed})
    def test_invalid_bindings_choices_and_media(self):
        for k,v in (("target","mask"),("target","unknown"),("maxCount",4),("default","bad")):
            t=copy.deepcopy(self.src)
            # 4 is valid for FIBO, test beyond declared canonical maximum separately.
            if k=="maxCount":v=5
            t["controls"][0][k]=v;self.reject(t)
        for edit in ("duplicate-id","duplicate-target","missing-required","bad-choice","bad-default"):
            t=copy.deepcopy(self.src)
            if edit=="duplicate-id":t["controls"][1]["id"]="source"
            elif edit=="duplicate-target":t["controls"][2]["target"]="instruction"
            elif edit=="missing-required":t["controls"].pop(0)
            elif edit=="bad-choice":t["controls"][1]["choices"][0]["bind"]=3
            else:t["controls"][1]["default"]="bad"
            self.reject(t)
    def test_catalog_revision_changes_on_template_change(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            for a in self.bases:
                f=root/a;f.mkdir();(f/"app.json").write_bytes((APP_ROOT/a/"app.json").read_bytes())
            f=root/"product-photography";f.mkdir();p=f/"template.json";p.write_text(json.dumps(self.src),encoding="utf-8")
            old=catalog(root)["catalogRevision"]
            self.src["controls"][1]["choices"][0]["bind"]="New studio prompt"
            p.write_text(json.dumps(self.src),encoding="utf-8")
            self.assertNotEqual(old,catalog(root)["catalogRevision"])
            with self.assertRaises(ValueError):resolve(req("product-photography",catalogRevision=old),app_root=root)
            (f/"app.json").write_text("{}",encoding="utf-8")
            with self.assertRaises(ValueError):catalog(root)
    def test_durable_template_reservation_uses_template_identity(self):
        with tempfile.TemporaryDirectory() as td:
            sent=[];a=AppActions(td,lambda:None,REGISTRY,APP_ROOT)
            p={"action":"app_run","owner":"alice","key":"a6-test","request":req()}
            r=a.handle(p,lambda x:sent.append(x))
            self.assertEqual(r["status"],"reserved")
            self.assertEqual(r["route"]["appId"],"faithful-upscale")
            self.assertEqual(sent[0]["creative"],r["route"])
            self.assertEqual(sent[0]["inputs"]["values"],{"scale":"x2","creativity":0})
            self.assertEqual(a.handle(p,lambda x:self.fail("replayed")),r)
            with self.assertRaises(ValueError):a.handle({**p,"request":req(values={"scale":"quadruple"})},lambda x:self.fail("replayed"))
            self.assertIsNone(a.handle({"action":"app_get","owner":"bob","key":"a6-test"},lambda x:None))
if __name__=="__main__":unittest.main()