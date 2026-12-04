"""R6: owner-approved tool organization. Design-only navigation, existing screens."""
from pathlib import Path
import re,html
ROOT=Path(__file__).resolve().parent
PREV=ROOT.parent/"shell-r5"
NAMES=("explore","studio","library","create-image","remove-background","enhance-upscale")
LABELS={"explore":"Explore","studio":"Edit Image","library":"Library","create-image":"Create Image","remove-background":"Remove Background","enhance-upscale":"Enhance & Upscale"}
ICONS={"create-image":"auto_awesome","studio":"edit","remove-background":"content_cut","enhance-upscale":"zoom_out_map"}
explore=(PREV/"explore.html").read_text(encoding="utf-8")
imgs=re.findall(r'<img\b[^>]*src="([^"]+)"[^>]*>',explore)
assert len(imgs)>=3
edit_imgs=re.findall(r'<img\b[^>]*src="([^"]+)"[^>]*>',(PREV/"studio.html").read_text(encoding="utf-8"))
edit_photo=next(i for i in edit_imgs if i.startswith("https://"))
CSS="""
.rl-r6-nav{display:flex;flex-direction:column;gap:4px}
.rl-r6-entry{display:flex;width:100%;align-items:center;gap:10px;min-height:38px;padding:8px 10px;border:0;border-radius:12px;background:transparent;color:#989BA6;text-decoration:none;text-align:left;font-size:13px;font-weight:500;cursor:pointer}
.rl-r6-entry:hover,.rl-r6-entry[aria-expanded=true]{background:#22252D;color:#F5F5F7}
.rl-r6-entry[aria-current],.rl-r6-entry.rl-r6-active{background:linear-gradient(105deg,rgba(124,58,237,.30),rgba(168,85,247,.13) 48%,#102B35)!important;color:#67E8F9!important;box-shadow:inset 2px 0 #A855F7,inset 0 0 0 1px rgba(168,85,247,.34)}
.rl-r6-entry .material-symbols-outlined{font-size:19px}
.rl-r6-entry .rl-r6-chevron{margin-left:auto;font-size:16px}
.rl-r6-entry[aria-current] .material-symbols-outlined,.rl-r6-active .material-symbols-outlined{color:#C5A6FF}
.rl-r6-nav-divider{height:1px;margin:10px 6px 7px;background:#292C36}
.rl-r6-nav-label{font-size:10px;color:#989BA6;font-weight:600;padding:2px 10px 4px;letter-spacing:.07em}
.rl-r6-popup{position:fixed;left:212px;top:156px;width:min(540px,calc(100vw - 228px));max-height:calc(100vh - 180px);overflow:auto;z-index:90;padding:16px;border-radius:24px;background:#15171D;border:1px solid #292C36;box-shadow:0 20px 60px #000b;color:#F5F5F7}
.rl-r6-popup[hidden]{display:none!important}
.rl-r6-popup h2{font-size:13px;font-weight:600;color:#C4C5CD;margin:0 0 10px}
.rl-r6-popup h3{font-size:12px;font-weight:500;color:#989BA6;margin:0 0 8px}
.rl-r6-tiles,.rl-r6-columns{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.rl-r6-tile{display:block;overflow:hidden;background:#080B10;border:1px solid #292C36;border-radius:14px;color:#F5F5F7;text-decoration:none;font-size:14px;font-weight:600}
.rl-r6-tile img{display:block;width:100%;height:104px;object-fit:cover}
.rl-r6-tile span{display:block;padding:10px 12px}
.rl-r6-tile:hover,.rl-r6-option:hover{background:#22252D;border-color:#737985}
.rl-r6-line{height:1px;background:#292C36;margin:14px 0}
.rl-r6-option{display:flex;align-items:center;gap:9px;text-decoration:none;color:#F5F5F7;padding:8px 7px;border-radius:9px;font-size:13px;line-height:19px;border:1px solid transparent}
.rl-r6-option .material-symbols-outlined{font-size:18px;color:#C5A6FF}
.rl-r6-option small{display:block;color:#989BA6;font-size:11px}
.rl-r6-review{display:block;padding:9px 10px;border:1px solid #292C36;border-radius:12px;margin-bottom:8px}
.rl-r6-review strong{font-size:14px;font-weight:600;color:#F5F5F7;display:block}
.rl-r6-review small{font-size:11px;color:#989BA6}
.rl-r6-tool{display:flex;align-items:center;gap:10px;color:#F5F5F7;font-size:16px;font-weight:600;line-height:24px;padding:2px 0 8px;border-bottom:1px solid #292C36}
.rl-r6-tool .material-symbols-outlined{color:#C5A6FF;font-size:20px}
.rl-r6-popup :focus-visible,.rl-r6-entry:focus-visible{outline:2px solid #67E8F9;outline-offset:2px}
"""
def icon(v):return f'<span class="material-symbols-outlined" aria-hidden="true">{v}</span>'
def entry(name,ico,active=False):
 return f'<a class="rl-r6-entry" href="{name}.html"'+(' aria-current="page"' if active else '')+f'>{icon(ico)}<span>{LABELS[name]}</span></a>'
def trigger(name,ico,active=False):
 return f'<button class="rl-r6-entry'+(' rl-r6-active' if active else '')+f'" type="button" data-rl-menu="{name.lower()}" aria-expanded="false" aria-controls="rl-menu-{name.lower()}">{icon(ico)}<span>{name}</span><span class="material-symbols-outlined rl-r6-chevron" aria-hidden="true">chevron_right</span></button>'
def option(name,ico,label=None,detail=""):
 return f'<a class="rl-r6-option" href="{name}.html">{icon(ico)}<span>{html.escape(label or LABELS[name])}'+(f'<small>{detail}</small>' if detail else '')+'</span></a>'
def tile(name,img):
 return f'<a class="rl-r6-tile" href="{name}.html"><img alt="" src="{html.escape(img,quote=True)}"/><span>{LABELS[name]}</span></a>'
def review(name):
 return f'<div class="rl-r6-review"><strong>{name}</strong><small>Release review required</small></div>'
MENUS=f'''
<section class="rl-r6-popup" id="rl-menu-image" aria-label="Image navigation" hidden>
<div class="rl-r6-tiles">{tile("create-image",imgs[1])}{tile("studio",edit_photo)}</div>
<div class="rl-r6-line"></div><div class="rl-r6-columns"><div><h3>Features</h3>
{option("remove-background","content_cut")}{option("enhance-upscale","zoom_out_map")}
</div><div><h3>Models</h3>
{option("create-image","auto_awesome","FIBO 2.0","Create / Edit · Lite / Full")}
{option("remove-background","content_cut","BiRefNet","Remove Background")}
{option("enhance-upscale","zoom_out_map","Kandinsky ImageSR 2.0","Enhance & Upscale")}
</div></div></section>
<section class="rl-r6-popup" id="rl-menu-apps" aria-label="Specialized apps navigation" hidden>
<h2>Specialized apps</h2><div class="rl-r6-columns"><div><h3>Products &amp; Fashion</h3>{review("Product Photography")}{review("Ghost Mannequin")}</div><div><h3>Lighting</h3>{review("Image Relighting")}<h3>Enhancement</h3>{review("Faithful Upscale")}</div></div></section>
'''
JS="""
<script>
(()=>{const buttons=[...document.querySelectorAll('[data-rl-menu]')],panels=[...document.querySelectorAll('.rl-r6-popup')];
let current=null;
function show(name){current=name;for(const b of buttons)b.setAttribute('aria-expanded',String(b.dataset.rlMenu===name));for(const p of panels){p.hidden=p.id!=='rl-menu-'+name;if(!p.hidden){const b=buttons.find(b=>b.dataset.rlMenu===name);const rect=b.getBoundingClientRect();p.style.top=Math.max(16,Math.min(rect.top,innerHeight-p.offsetHeight-16))+'px';}}}
for(const b of buttons)b.addEventListener('click',()=>show(current===b.dataset.rlMenu?null:b.dataset.rlMenu));
document.addEventListener('click',e=>{if(!e.target.closest('[data-rl-menu],.rl-r6-popup'))show(null)});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&current){const b=buttons.find(b=>b.dataset.rlMenu===current);show(null);b?.focus()}});
const initial=new URLSearchParams(location.search).get('menu')||document.body.dataset.rlInitialMenu;if(['image','apps'].includes(initial))show(initial);
})();
</script>
"""
def build(n):
 s=(PREV/f"{n}.html").read_text(encoding="utf-8")
 nav='<nav aria-label="Primary navigation" class="rl-r6-nav">'+entry("explore","explore",n=="explore")+entry("library","photo_library",n=="library")+'<div class="rl-r6-nav-divider"></div><div class="rl-r6-nav-label">CREATIVE TOOLS</div>'+trigger("Image","image",n not in ("explore","library"))+trigger("Apps","grid_view")+'</nav>'
 s,k=re.subn(r'<nav\b[^>]*>.*?</nav>',lambda _:nav,s,count=1,flags=re.S);assert k==1,n
 if n not in ("explore","library"):
  s,k=re.subn(r'<h1 class="rl-shell-title">Studio</h1>',f'<h1 class="rl-shell-title">{html.escape(LABELS[n])}</h1>',s,count=1);assert k==1,n
  start,end={"studio":("<!-- 1. App Switch -->","<!-- 2. References -->"),"create-image":("<!-- App Switcher -->","<!-- Instruction Textarea -->"),"remove-background":("<!-- 1. App Switcher Dropdown -->","<!-- 2. Reference Section -->"),"enhance-upscale":("<!-- App Switcher -->","<!-- References Section -->")}[n]
  i=s.index(start);j=s.index(end,i)
  s=s[:i]+s[j:]
  if n=="create-image":
   s,k=re.subn(r'// App Switcher\s+const appBtn.*?(?=// Quality Segmented Control)','',s,count=1,flags=re.S);assert k==1
 s=s.replace("</head>",'<style id="rl-nav-r6">'+CSS+'</style></head>',1)
 assert "</body>" in s
 return s.replace("</body>",MENUS+JS+"</body>",1)
def menu_screen(name):
 return build("explore").replace("<body ",f'<body data-rl-initial-menu="{name}" ',1)
if __name__=="__main__":
 for n in NAMES:
  (ROOT/f"{n}.html").write_text(build(n),encoding="utf-8")
  print(n,"R6 generated")

 for n in ("image","apps"):
  (ROOT/f"{n}-menu.html").write_text(menu_screen(n),encoding="utf-8")
