"""Editable D5 design specimens, original brand artwork embedded as resized copies."""
from pathlib import Path
from PIL import Image
from io import BytesIO
import base64, html, json, xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parent
T=json.loads((ROOT.parent.parent/"studio/design-system/tokens.json").read_text())
C=T["colors"]["dark"]
def art(p,limit,crop=False):
    im=Image.open(p)
    if crop and im.mode=="RGBA":im=im.crop(im.getbbox())
    im.thumbnail(limit,Image.Resampling.LANCZOS)
    f=BytesIO(); im.save(f,"PNG" if im.mode=="RGBA" else "JPEG",quality=86,optimize=True)
    return "data:image/"+("png" if im.mode=="RGBA" else "jpeg")+";base64,"+base64.b64encode(f.getvalue()).decode()
MARK=art(ROOT/"assets/mark.png",(300,160),True)
BG=art(ROOT/"assets/background.png",(1440,810))
PHOTO=art(ROOT.parent/"studio-design-system/assets/desert.jpg",(900,700))
PHOTO2=art(ROOT.parent/"studio-design-system/assets/terrain.jpg",(400,400))
class Board:
    def __init__(self,title,h=900):
        self.title=title;self.h=h;self.p=['<defs><linearGradient id="spectrum"><stop stop-color="#A855F7"/><stop offset=".45" stop-color="#7C3AED"/><stop offset="1" stop-color="#22D3EE"/></linearGradient><linearGradient id="glass" x2="0" y2="1"><stop stop-color="#252832"/><stop offset="1" stop-color="#111319"/></linearGradient></defs>']
        self.rect(0,0,1440,h,"canvas","none",0)
    def rect(self,x,y,w,h,f="surface",s="border",r=12,sw=1):
        self.p.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{C.get(f,f)}" stroke="{C.get(s,s)}" stroke-width="{sw}"/>')
    def text(self,x,y,s,n=14,b=400,c="text",a="start"):
        self.p.append(f'<text x="{x}" y="{y}" font-size="{n}" font-weight="{b}" fill="{C.get(c,c)}" text-anchor="{a}">{html.escape(s)}</text>')
    def line(self,x,y,X,Y,c="border",w=1):
        self.p.append(f'<path d="M{x} {y}L{X} {Y}" stroke="{C.get(c,c)}" stroke-width="{w}" fill="none"/>')
    def img(self,x,y,w,h,src,r=14,fit="slice"):
        k=f"clip{len(self.p)}"; self.p.append(f'<defs><clipPath id="{k}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}"/></clipPath></defs><image x="{x}" y="{y}" width="{w}" height="{h}" href="{src}" preserveAspectRatio="xMidYMid {fit}" clip-path="url(#{k})"/>')
    def btn(self,x,y,w,s,primary=False):
        self.rect(x,y,w,42,"accent" if primary else "inset","none" if primary else "border",12)
        self.text(x+w/2,y+26,s,14,600,"onAccent" if primary else "text","middle")
    def shell(self,active):
        self.rect(12,12,184,self.h-24,"surface","border",22)
        self.img(27,29,38,24,MARK,0,"meet");self.text(74,47,"RenderLab",17,600)
        self.text(28,91,"WORKSPACE",10,600,"muted")
        for i,n in enumerate(("Explore","Studio","Library")):
            y=107+i*46
            if n==active:
                self.rect(22,y,164,40,"selected","none",12);self.rect(22,y+10,3,20,"accent","none",2)
            self.text(42,y+25,n,14,600 if n==active else 400,"onSelected" if n==active else "secondary")
        self.line(28,self.h-100,180,self.h-100);self.text(30,self.h-72,"Settings",14,500,"secondary");self.text(30,self.h-43,"Private workspace",11,400,"muted")
        self.text(222,43,active,15,600);self.btn(1210,20,120,"Activity");self.rect(1344,20,42,42,"inset","border",21);self.text(1365,47,"R",15,600,"text","middle")
    def save(self,n):
        svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="1440" height="{self.h}" viewBox="0 0 1440 {self.h}" role="img"><title>{self.title}</title><g font-family="Inter,Segoe UI,Arial,sans-serif">{"".join(self.p)}</g></svg>'
        ET.fromstring(svg); (ROOT/(n+".svg")).write_text(svg,encoding="utf-8")
def explore():
    b=Board("Interference — Explore")
    b.shell("Explore")
    b.img(220,76,1188,249,BG,24)
    b.text(256,129,"IMAGE STUDIO",11,600,"accent")
    b.text(256,178,"Create. Edit. Transform.",40,600)
    b.text(256,210,"Your images. Your direction.",16,400,"secondary")
    b.btn(256,237,164,"Create Image",True)
    b.text(222,373,"Creative tools",24,600)
    b.text(1405,373,"4 core tools",13,500,"muted","end")
    b.rect(220,394,1188,240,"surface","border",22)
    for i,(n,d,img) in enumerate([("Create Image","Generate from an idea",PHOTO),("Edit Image","Transform a reference",PHOTO2),("Remove Background","Isolate your subject",MARK),("Enhance & Upscale","Refine image details",PHOTO)]):
        x=240+(i%2)*590;y=414+(i//2)*106
        b.rect(x,y,556,90,"inset","border",16)
        b.img(x+10,y+10,88,70,img,10,"meet" if img==MARK else "slice")
        b.text(x+114,y+35,n,17,600);b.text(x+114,y+58,d,13,400,"muted")
        b.rect(x+498,y+25,38,38,"surface","border",19);b.text(x+517,y+49,"↗",17,500,"accent","middle")
    b.text(222,678,"Specialized tools",23,600)
    for i,(n,d) in enumerate([("Product Photography","Studio style"),("Image Relighting","Lighting preset"),("Ghost Mannequin","Garment source"),("Faithful Upscale","Preserve detail")]):
        x=220+i*300
        b.rect(x,700,288,132,"surface","border",18);b.rect(x+16,716,36,36,"inset","border",12)
        b.text(x+34,740,["◈","☀","◇","↗"][i],19,600,"accent","middle")
        b.text(x+16,778,n,15,600);b.text(x+16,800,d,12,400,"secondary");b.text(x+16,818,"Release review",10,500,"muted")
    b.text(222,874,"D5 visual specimen • reference photos and existing brand assets, not generated results.",12,400,"muted")
    b.save("explore")
def studio():
    b=Board("Interference — Studio")
    b.shell("Studio")
    b.text(222,100,"Edit Image",30,600);b.text(1406,97,"Draft • not submitted",13,500,"muted","end")
    b.rect(220,123,336,740,"surface","border",22)
    b.text(242,154,"Edit Image",16,600);b.text(534,154,"Switch  ›",13,500,"accent","end")
    b.line(242,173,534,173)
    b.text(242,201,"References",13,600);b.text(534,201,"1 / 4",12,500,"muted","end")
    b.img(242,215,104,94,PHOTO,12)
    b.rect(356,215,80,94,"inset","controlBorder",12);b.text(396,253,"+",23,400,"secondary","middle");b.text(396,277,"Add",12,500,"secondary","middle")
    b.btn(242,322,292,"Edit mask")
    b.text(242,393,"Instruction",13,600)
    b.rect(242,407,292,110,"inset","controlBorder",12)
    b.text(256,434,"Warm the light and deepen",14);b.text(256,456,"the shadows.",14)
    b.text(242,547,"Variant",13,600)
    b.rect(242,560,292,44,"inset","border",22)
    b.rect(246,564,142,36,"url(#glass)","controlBorder",18);b.text(317,587,"Lite",14,600,"text","middle");b.text(460,587,"Full",14,500,"muted","middle")
    b.text(242,635,"Batch count",13,600)
    b.rect(242,648,292,42,"inset","border",12)
    b.text(258,675,"−",18);b.text(388,675,"1",14,600,"text","middle");b.text(518,675,"+",18,500,"text","end")
    b.text(242,724,"Advanced settings",13,500,"secondary");b.text(534,724,"›",20,500,"secondary","end")
    b.line(242,758,534,758);b.btn(242,779,292,"Generate",True)
    b.rect(574,123,834,740,"canvas","border",22)
    b.text(598,155,"Source preview",14,600)
    b.img(601,181,780,568,PHOTO,6,"meet")
    b.rect(886,204,250,44,"url(#glass)","controlBorder",22);b.text(1011,231,"Fit    ·    100%    ·    +",14,600,"text","middle")
    b.text(600,778,"Reference photography • no generation yet",12,400,"muted")
    b.rect(600,799,782,46,"surface","border",14);b.text(618,828,"Ready to create",14,600);b.text(1364,828,"No active job",12,500,"muted","end")
    b.text(222,890,"D5 composition study • actual controls and archive status remain server-authoritative.",12,400,"muted")
    b.save("studio")
def system():
    b=Board("Interference — design language",1000)
    b.img(32,32,86,46,MARK,0,"meet");b.text(135,61,"Interference",34,600);b.text(1404,61,"D5 / DESIGN LANGUAGE",12,600,"muted","end")
    b.text(32,110,"True black. Spectral identity. Tactile materials.",20,500,"secondary")
    for i,(n,v) in enumerate([("True black","#000000"),("Ink","#080B10"),("Raised","#15171D"),("Cyan","#22D3EE"),("Violet","#7C3AED"),("Purple","#A855F7")]):
        x=32+i*234;b.rect(x,140,216,83,v,"controlBorder",16);b.text(x,246,n,14,600);b.text(x,267,v,12,400,"muted")
    b.rect(32,296,666,344,"surface","border",24);b.text(54,330,"Typography + controls",22,600)
    b.text(54,378,"Your creative workspace",31,600);b.text(54,408,"System sans · 14px body · 4px spacing",14,400,"secondary")
    b.btn(54,435,254,"Generate",True);b.btn(322,435,254,"Download")
    b.rect(54,496,522,44,"inset","controlBorder",12);b.text(68,523,"Describe your image",14,400,"secondary")
    b.rect(54,556,254,46,"inset","border",23);b.rect(58,560,123,38,"url(#glass)","controlBorder",19);b.text(119,585,"Lite",14,600,"text","middle");b.text(244,585,"Full",14,400,"muted","middle")
    b.rect(322,556,254,46,"selected","accent",23);b.text(449,585,"Selected tool",14,600,"onSelected","middle")
    b.rect(714,296,694,344,"surface","border",24);b.text(736,330,"Materials",22,600)
    b.img(736,349,650,218,BG,18)
    b.rect(758,373,260,54,"url(#glass)","controlBorder",27);b.text(888,406,"Fit     100%     +",14,600,"text","middle")
    b.rect(1050,450,312,90,"#15171D","controlBorder",22);b.text(1070,480,"✓  Verified result",15,600,"success");b.text(1070,506,"Open in Library",13,400,"secondary")
    b.text(736,595,"Opaque fallback • glass reserved for floating controls",13,400,"secondary")
    b.rect(32,658,1376,294,"surface","border",24);b.text(54,693,"Morphing activity & notification",22,600)
    for i,(title,w,h) in enumerate([("Compact",140,44),("Expanding",250,65),("Expanded",352,96)]):
        x=54+i*445;b.text(x,733,title,13,500,"muted");b.rect(x,752,w,h,"url(#glass)","controlBorder",h/2 if i<2 else 24)
        b.text(x+18,780,"●  "+("Working" if i<2 else "Generation complete"),14,600,"accent" if i<2 else "success")
        if i==2:b.text(x+18,808,"View verified result in Library",13,400,"secondary")
    b.text(54,918,"Spring geometry, continuous radius and shared selection • no fake progress • reduced motion supported",14,400,"secondary")
    b.save("foundations")
if __name__=="__main__":
    explore();studio();system()
    print("Generated 3 editable SVG specimens")
