"""Refine fresh Stitch core app drafts to the approved shell and actual app contracts."""
from pathlib import Path
from PIL import Image
from io import BytesIO
import base64,re
ROOT=Path(__file__).resolve().parent
V=ROOT.parent.parent
def uri(p,size,fmt):
 im=Image.open(p)
 if p.name=="subject-reference.jpg":im=im.crop((127,45,436,264))
 if fmt=="PNG" and im.mode=="RGBA":im=im.crop(im.getbbox())
 im.thumbnail(size,Image.Resampling.LANCZOS)
 b=BytesIO();im.convert("RGB" if fmt=="JPEG" else "RGBA").save(b,fmt,quality=92,optimize=True)
 return "data:image/"+("jpeg" if fmt=="JPEG" else "png")+";base64,"+base64.b64encode(b.getvalue()).decode(),im.size
mark,_=uri(V/"studio-interference/assets/mark.png",(144,84),"PNG")
common="""
body{user-select:auto!important}
aside{background:#080B10!important;border:1px solid #292C36!important;border-radius:24px!important}
nav a[aria-current="page"],nav .rl-nav-active{background:linear-gradient(105deg,rgba(124,58,237,.30),rgba(168,85,247,.13) 48%,#102B35)!important;color:#67E8F9!important;box-shadow:inset 2px 0 #A855F7,inset 0 0 0 1px rgba(168,85,247,.34)}
nav a[aria-current="page"] .material-symbols-outlined,nav .rl-nav-active .material-symbols-outlined{color:#C5A6FF!important}
section[class*="w-[336px]"]{background:#080B10!important;border:1px solid #292C36!important;border-radius:12px!important}
button:focus-visible,a:focus-visible{outline:2px solid #67E8F9;outline-offset:3px}
.rl-reference-replace{display:inline-flex;align-items:center;gap:6px;padding:6px 10px;border:1px solid #737985;border-radius:10px;font-size:12px;color:#F5F5F7;background:#15171D}
"""
def patch(n):
 s=(ROOT/f"{n}.html").read_text(encoding="utf-8")
 s,k=re.subn(r'<div\b[^>]*aria-label="RenderLab two-lobed purple and cyan interference-wave logo"[^>]*>\s*</div>',f'<img src="{mark}" alt="" style="width:36px;height:26px;object-fit:contain;flex-shrink:0"/>',s,count=1);assert k==1,n
 if n=="create-image":
  s=s.replace(">Quality</span>",">Variant</span>").replace('max="4096"','max="1536"').replace('step="64"','step="16"')
  s=s.replace('rows="4"></textarea>','rows="4">A quiet architectural courtyard with soft morning light.</textarea>',1)
  s=s.replace("Example values","256–1536 px").replace("Inspiration image (optional, 1 max)","Inspiration (optional)")
  s=s.replace('id="steps-input" placeholder="Default" type="number"','id="steps-input" min="1" max="8" step="1" value="4" type="number"')
  s=s.replace('id="seed-input" placeholder="Auto" type="number"','id="seed-input" min="1" max="2147483647" value="42" type="number"')
  s=s.replace("Ready draft","Ready draft")
 if n in ("remove-background","enhance-upscale"):
  p=ROOT/"subject-reference.jpg" if n=="remove-background" else V/"studio-design-system/assets/terrain.jpg"
  src,(w,h)=uri(p,(1024,1024),"JPEG")
  def replace(m):
   tag=m[0]
   return re.sub(r'src="[^"]+"',f'src="{src}"',tag,count=1)
  s,k=re.subn(r'<img\b[^>]*src="https?://[^"]+"[^>]*>',replace,s)
  assert k==2,(n,k)
  if n=="remove-background":
   s=s.replace("1200 × 896",f"{w} × {h}").replace("1200 Ã— 896",f"{w} × {h}")
  else:
   s=s.replace("rounded-DEFAULT","rounded-[9px]").replace("Source basalt rock macro photograph","Source reference terrain photograph").replace("Source preview Â· sample","Source preview · sample")
   # The generated source thumbnail lacked a replace affordance.
   a=re.search(r'<div class="relative w-24 h-24[^>]*>.*?</div>',s,re.S)
   if a:s=s[:a.end()]+ '<button type="button" class="rl-reference-replace">Replace image</button>'+s[a.end():]
 s=re.sub(r'(<header[^>]*>\s*<h1)[^>]*>.*?</h1>',r'\1 class="text-[30px] leading-[36px] font-semibold tracking-tight text-[#F5F5F7]">Studio</h1>',s,count=1,flags=re.S)
 s=s.replace("</head>",'<style id="rl-core-refinement">'+common+'</style></head>',1)
 return s
if __name__=="__main__":
 for n in ("create-image","remove-background","enhance-upscale"):
  (ROOT/f"{n}-refined.html").write_text(patch(n),encoding="utf-8")
  print(n,"refined")
