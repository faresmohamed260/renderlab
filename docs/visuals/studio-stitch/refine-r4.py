"""Brand-only changes to the exact visible Stitch nodes. Keep original layouts and content."""
from pathlib import Path
from PIL import Image
from io import BytesIO
import base64,re
ROOT=Path(__file__).resolve().parent
ASSETS=ROOT.parent/"studio-interference"/"assets"
def uri(name,size,fmt):
    im=Image.open(ASSETS/name)
    if name=="mark.png" and im.mode=="RGBA": im=im.crop(im.getbbox())
    im.thumbnail(size,Image.Resampling.LANCZOS)
    b=BytesIO()
    im.convert("RGB" if fmt=="JPEG" else "RGBA").save(b,fmt,quality=92,optimize=True)
    return "data:image/"+("jpeg" if fmt=="JPEG" else "png")+";base64,"+base64.b64encode(b.getvalue()).decode()
MARK=uri("mark.png",(144,84),"PNG")
BACKGROUND=uri("background.png",(1920,1080),"JPEG")
COMMON="""
:root{--rl-brand-purple:#A855F7;--rl-brand-violet:#7C3AED;--rl-brand-cyan:#22D3EE}
aside{border-color:#292C36!important}
nav a[aria-current="page"]{
 background:linear-gradient(105deg,rgba(124,58,237,.30) 0%,rgba(168,85,247,.13) 48%,#102B35 100%)!important;
 color:#67E8F9!important;
 box-shadow:inset 2px 0 #A855F7,inset 0 0 0 1px rgba(168,85,247,.34);
}
nav a[aria-current="page"] .material-symbols-outlined{color:#C5A6FF!important}
aside nav a:not([aria-current="page"]):hover{box-shadow:inset 0 0 0 1px rgba(124,58,237,.35)}
aside [data-rl-brand-mark]{background:transparent!important;border-color:transparent!important;overflow:visible!important}
"""
def patch(n):
    s=(ROOT/f"{n}-live-before.html").read_text(encoding="utf-8")
    if n in ("explore","library"):
        title='Reserved slot: RenderLab two-lobed purple and cyan interference-wave logo' if n=="explore" else 'RenderLab Interference two-lobed purple/cyan interference-wave mark'
        pattern=rf'(<div\b[^>]*title="{re.escape(title)}"[^>]*>)(.*?)</div>'
        def mark(m):
            op=m[1].replace('title="'+title+'"','title="RenderLab Interference" data-rl-brand-mark="true"')
            return op+f'<img src="{MARK}" alt="" style="width:100%;height:100%;object-fit:contain;display:block" /></div>'
        s,k=re.subn(pattern,mark,s,count=1,flags=re.S)
        assert k==1,n
    css=COMMON
    if n=="explore":
        # No dimension, padding, grid or text changes. Existing supplied image is the hero surface.
        css+=f'''
.rl-hero-card.rl-hero-spectral{{
 background:linear-gradient(90deg,rgba(0,0,0,.80) 0%,rgba(0,0,0,.46) 39%,rgba(0,0,0,.05) 72%),url("{BACKGROUND}") center 64% / cover no-repeat!important;
 border-color:#7C3AED!important;
 box-shadow:inset 0 0 0 1px rgba(168,85,247,.16);
}}
.rl-hero-spectral::before,.rl-hero-spectral::after{{display:none!important}}
.rl-hero-card h1{{text-shadow:0 1px 12px #000}}
.rl-hero-card p{{text-shadow:0 1px 6px #000;color:#F5F5F7!important}}
'''
    if n=="studio":
        css+='''
[role="tab"][aria-selected="true"]{
 background:linear-gradient(110deg,rgba(124,58,237,.29),rgba(168,85,247,.15),#102B35)!important;
 box-shadow:inset 0 0 0 1px rgba(168,85,247,.65);
 color:#F5F5F7!important;
}
'''
    if n=="library":
        def status(m):
            v=m[0];partial="3 of 4 verified" in v
            return v.replace("bg-[#102B35]","bg-[#322718]" if partial else "bg-[#142A1C]").replace("text-[#67E8F9]","text-[#FFD079]" if partial else "text-[#77E29B]")
        s,k=re.subn(r'<span[^>]*>\s*(?:<span[^>]*>[^<]+</span>\s*)?(?:Verified|3 of 4 verified)\s*</span>',status,s)
        assert k==7,k
    assert "</head>" in s
    return s.replace("</head>",'<style id="rl-approved-brand-r4">'+css+'</style></head>',1)
if __name__=="__main__":
    for n in ("explore","studio","library"):
        (ROOT/f"{n}-r4.html").write_text(patch(n),encoding="utf-8")
        print(n,"brand-only HTML generated")
