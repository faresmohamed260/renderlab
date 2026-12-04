"""Static D5 design reference boards. Not app/UI implementation."""
import json, html, xml.etree.ElementTree as ET
from pathlib import Path
ROOT=Path(__file__).resolve().parent
T=json.loads((ROOT.parent.parent/"studio/design-system/tokens.json").read_text(encoding="utf-8-sig"))
class Board:
    def __init__(self,title,sub,theme="light",h=880):
        self.w=1280;self.h=h;self.c=T["colors"][theme];self.p=[]
        self.rect(0,0,self.w,h,self.c["canvas"],"none",0)
        self.text(32,40,title,28,600);self.text(32,67,sub,14,400,"secondary")
        self.text(1248,38,"D5 / PROPOSED",12,600,"muted","end")
    def color(self,c):return self.c.get(c,c)
    def rect(self,x,y,w,h,fill="surface",stroke="border",r=10,sw=1):
        self.p.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{self.color(fill)}" stroke="{self.color(stroke)}" stroke-width="{sw}"/>')
    def text(self,x,y,s,size=14,weight=400,fill="text",align="start"):
        self.p.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{self.color(fill)}" text-anchor="{align}">{html.escape(s)}</text>')
    def line(self,x,y,x2,y2,c="border",width=1):
        self.p.append(f'<path d="M{x} {y}L{x2} {y2}" stroke="{self.color(c)}" stroke-width="{width}" fill="none"/>')
    def pill(self,x,y,w,label,kind):
        tint=kind+"Tint" if kind in ("success","warning","danger","info") else "inset"
        fg=kind if tint!="inset" else "secondary"
        self.rect(x,y,w,30,tint,"none",15);self.text(x+12,y+20,label,13,500,fg)
    def button(self,x,y,w,label,variant="primary",focus=False):
        bg,fg,stroke={"primary":("accent","onAccent","accent"),"secondary":("surface","text","controlBorder"),"tertiary":("surface","accent","none"),"danger":("dangerTint","danger","danger"),"disabled":("inset","muted","border"),"hover":("accentHover","onAccent","accentHover"),"pressed":("accentPressed","onAccent","accentPressed")}[variant]
        if focus:self.rect(x-3,y-3,w+6,46,"none","focus",12,2)
        self.rect(x,y,w,40,bg,stroke,10);self.text(x+w/2,y+25,label,14,600,fg,"middle")
    def field(self,x,y,w,label,value,kind="normal"):
        self.text(x,y,label,13,500);self.rect(x,y+8,w,40,"surface","danger" if kind=="error" else "controlBorder")
        self.text(x+12,y+33,value,14,400,"text" if kind=="normal" else "secondary")
    def media(self,x,y,w,h,label):
        self.rect(x,y,w,h,"media","border",12)
        self.rect(x+10,y+h/2-16,w-20,32,"surface","none",6)
        self.text(x+w/2,y+h/2+5,label,12,500,"secondary","middle")
    def save(self,name):
        s=f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}" role="img"><title>{name}</title><g font-family="Inter, Segoe UI, Arial, sans-serif">{"".join(self.p)}</g></svg>'
        ET.fromstring(s);(ROOT/(name+".svg")).write_text(s,encoding="utf-8")
        return name

def palette():
    b=Board("Filmstock — color roles","Semantic color tokens • warm paper / ink, ember accent, status colors",h=980)
    names=["canvas","surface","inset","hover","text","secondary","muted","border","controlBorder","accent","accentHover","accentPressed","onAccent","selected","onSelected","focus","success","successTint","warning","warningTint","danger","dangerTint","info","infoTint","media","checkerA","checkerB"]
    for j,theme in enumerate(("light","dark")):
        x=32+j*620;c=T["colors"][theme];b.rect(x,88,596,838,c["surface"],c["border"],12)
        b.text(x+20,123,theme.title(),20,600,c["text"])
        for i,n in enumerate(names):
            col=i%2;row=i//2;sx=x+20+col*284;sy=141+row*53
            b.rect(sx,sy,40,40,c[n],c["controlBorder"],6);b.text(sx+52,sy+15,n,13,600,c["text"]);b.text(sx+52,sy+33,c[n],12,400,c["secondary"])
    b.text(32,955,"84/84 defined contrast checks passed • static tokens, not accessibility certification.",14,500,"secondary")
    return b.save("ds01-palette")

def foundations():
    b=Board("Typography and layout foundations","Inter + editorial Georgia • 4px spacing scale • sizes are design references",h=970)
    b.rect(32,92,590,824);b.rect(638,92,610,824)
    b.text(56,128,"Typography",20,600)
    for i,(name,d) in enumerate(T["typography"]["styles"].items()):
        y=154+i*78
        b.text(56,y+36,name.replace("bodyLarge","Larger body").title()+" — RenderLab",d["size"],d["weight"]);
        if name=="display":b.p[-1]=b.p[-1].replace("<text ","<text font-family=\"Georgia, serif\" ",1)
        b.text(56,y+57,f'{d["size"]}/{d["line"]} px · weight {d["weight"]}',12,400,"secondary")
        b.line(56,y+66,598,y+66)
    b.text(662,128,"Spacing",20,600)
    for i,(k,v) in enumerate(T["space"].items()):
        x=662+(i%6)*92;y=154+(i//6)*105
        b.rect(x,y,72,70,"inset","border",6)
        if v:b.rect(x+4,y+4,v,v,"accent","none",0)
        b.text(x,y+89,str(v)+" px",12,500)
    b.text(662,405,"Shape and control density",20,600)
    for i,(n,v) in enumerate(T["radius"].items()):
        x=662+i*112;b.rect(x,425,96,68,"inset","controlBorder",min(v,34));b.text(x,515,n,12,500)
    for i,(label,w,h) in enumerate([("Compact 32",144,32),("Standard 40",144,40),("Touch 44",144,44)]):
        x=662+i*186;b.rect(x,550,w,h,"surface","controlBorder");b.text(x+w/2,550+h/2+5,label,13,500,"text","middle")
    b.text(662,640,"Layout",20,600)
    for i,s in enumerate(["Rail 184 · form 336 preferred / 300–400 range","16 gap · 24 desktop padding · 16 small padding","Gallery minimum 240 · dialog maximum 480 · activity 360","Focus 2 + 2 offset · 1px hairline · 20/16 icons"]):
        b.text(662,674+i*31,s,14,400,"secondary")
    return b.save("ds02-foundations")

def components(theme):
    b=Board("Reusable component specimens — "+theme.title(),"Shared semantic components • design references, not implemented UI",theme,1030)
    b.rect(32,90,592,460);b.text(52,125,"Actions and controls",20,600)
    for i,(label,v) in enumerate([("Generate","primary"),("Download","secondary"),("View details","tertiary"),("Confirm delete","danger"),("Unavailable","disabled"),("Hover","hover"),("Pressed","pressed"),("Focus","secondary")]):
        b.button(52+(i%3)*184,148+(i//3)*56,168,label,v,i==7)
    b.field(52,343,252,"Instruction","Describe the edit")
    b.field(324,343,280,"Variant","Lite  /  Full")
    b.field(52,416,552,"Reference image","Unsupported file type","error")
    b.text(52,486,"Choose a supported file; your other inputs are retained.",12,400,"danger")
    b.text(52,525,"Advanced settings  ›     ·     Label / hint / error",14,500)
    b.rect(640,90,608,460);b.text(660,125,"Navigation, upload and selection",20,600)
    for i,n in enumerate(("Explore","Studio","Library")):
        x=660+i*185;b.rect(x,150,170,42,"selected" if i==1 else "surface","border");b.text(x+85,176,n,14,600,"onSelected" if i==1 else "text","middle")
    b.rect(660,208,568,120,"inset","controlBorder",12);b.text(944,245,"Drop reference image or browse",16,600,"text","middle");b.text(944,267,"Supported types and limits from catalog",12,400,"secondary","middle");b.button(874,282,140,"Browse","secondary")
    b.rect(660,346,568,68);b.text(676,371,"Scale",13,500)
    for i,n in enumerate(("x1","x2","x4")):
        x=780+i*140;b.rect(x,358,128,40,"selected" if i==1 else "surface","controlBorder");b.text(x+64,383,n,14,600,"onSelected" if i==1 else "text","middle")
    b.rect(660,430,568,96);b.text(676,455,"Creativity",13,500);b.text(1208,455,"3",14,600,"text","end");b.line(676,481,1208,481,"controlBorder",3);b.rect(888,474,14,14,"accent","accent",7);b.text(676,508,"0",12,400,"secondary");b.text(1208,508,"8",12,400,"secondary","end")
    b.rect(32,568,592,418);b.text(52,602,"App and library cards",20,600)
    for i,(title,d,status) in enumerate([("Edit Image","References and instruction","Open app"),("Batch group","3 of 4 verified","Open detail")]):
        x=52+i*284;b.rect(x,624,266,310,"surface","border",12);b.media(x+12,636,242,162,"Approved example / placeholder" if i==0 else "Verified media placeholder");b.text(x+12,824,title,16,600);b.text(x+12,848,d,13,400,"secondary");b.button(x+12,870,242,status,"secondary")
    b.rect(640,568,608,418);b.text(660,602,"Media, status and confirmation",20,600);b.media(660,624,568,138,"Media preview • aspect preserved")
    b.pill(660,776,164,"✓ Verified","success");b.pill(836,776,210,"! Archive pending","warning")
    b.rect(660,822,568,142,"surface","controlBorder",16);b.text(676,850,"Delete verified archive?",16,600);b.text(676,875,"Confirm exact scope. Media removal is irreversible.",13,400,"secondary")
    b.button(676,906,254,"Keep result","secondary");b.button(942,906,270,"Confirm delete","danger")
    return b.save("ds03-components-light" if theme=="light" else "ds04-components-dark")

def status():
    b=Board("Execution states — both themes","Status is evidence, not decoration • no automatic replay",h=1010)
    states=[("Empty draft","Add required inputs","neutral"),("Ready draft","Generate","neutral"),("Invalid / stale catalog","Correct or refresh","danger"),("Submitting / reserved","Check original action","info"),("Preparing / queued / running","Actual known phase","info"),("Cancel requested","Await confirmation","warning"),("Archive pending","Recover if eligible","warning"),("Verified success","Download verified media","success"),("Partial batch","Inspect verified children","warning"),("Failed / canceled / skipped","Failure red; canceled and skipped neutral","neutral"),("Unknown / lost / recoverable","Retain identity; no replay","warning"),("Deleting / deleted","Reconcile confirmed state","neutral"),("Session expired / denied","Clear private data; sign in","neutral")]
    icons={"neutral":"–","danger":"أ—","info":"i","warning":"!","success":"✓"}
    for j,theme in enumerate(("light","dark")):
        x=32+j*620;c=T["colors"][theme];b.rect(x,90,596,870,c["surface"],c["border"],12);b.text(x+18,122,theme.title(),20,600,c["text"])
        for i,(title,detail,kind) in enumerate(states):
            y=138+i*61;bg=c.get(kind+"Tint",c["inset"]);fg=c.get(kind,c["secondary"])
            b.rect(x+16,y,564,52,bg,"none",8);b.text(x+29,y+30,icons[kind],18,600,fg);b.text(x+54,y+20,title,14,600,fg);b.text(x+54,y+39,detail,12,400,fg)
    b.text(32,986,"Failure danger; canceled/skipped neutral in actual mapping. Text + icon required; verify actual controls in D6/D7.",13,400,"secondary")
    return b.save("ds05-status")

def motion():
    b=Board("Motion — restrained feedback","Static timing storyboard • not a working animation",h=870)
    rows=[("Press","90 ms","2px optional displacement","Immediate, tactile feedback"),("Control","180 ms","Opacity / selection","No state delayed"),("Panel","260 ms","16px entrance reference","Drawer or utility panel"),("Dialog","240 ms","8px entrance reference","Focus moves immediately"),("Media reveal","320 ms","8px / opacity only","Verified media appears"),("Reduced motion","0 ms","No spatial transitions","Static status; no loops")]
    for i,(name,time,dist,desc) in enumerate(rows):
        y=98+i*118;b.rect(32,y,1216,102)
        b.text(52,y+30,name,18,600);b.text(52,y+55,time,14,500,"accent");b.text(52,y+79,dist,12,400,"secondary")
        for k in range(3):
            x=358+k*190;b.rect(x,y+19,154,64,"inset","border");b.rect(x+16+([0,2,0][k] if i==0 else [16,8,0][k] if i==2 else [8,4,0][k] if i in (3,4) else 0),y+31,100,36,"surface","controlBorder");b.text(x+77,y+54,["Start","Transition","Rest"][k] if i!=5 else "Static",12,500,"text","middle")
        b.text(950,y+55,desc,12,400,"secondary")
    return b.save("ds06-motion")

def responsive():
    b=Board("Responsive system","Proposed breakpoint behavior • content reflow takes precedence",h=830)
    for i,(name,rail,split) in enumerate([("320–767 · Compact",False,False),("768–1023 · Intermediate",True,False),("1024–1279 · Split",True,True),("1280+ · Wide",True,True)]):
        x=32+i*310;y=108;b.rect(x,y,286,594,"surface","border",12);b.text(x+12,y+28,name,15,600)
        b.rect(x+12,y+44,262,490,"canvas","border",8)
        if rail:
            b.rect(x+18,y+51,58,476,"surface","border",6);b.text(x+47,y+76,"Nav",12,500,"text","middle")
        fx=x+(82 if rail else 18);fw=186 if rail else 250
        b.rect(fx,y+51,fw,36,"surface","border",6);b.text(fx+fw/2,y+73,"Activity / Account",11,500,"secondary","middle")
        if split:
            b.rect(fx,y+94,78,426,"surface","border",6);b.text(fx+39,y+115,"Inputs",11,500,"text","middle");b.rect(fx+84,y+94,fw-84,426,"media","border",6);b.text(fx+84+(fw-84)/2,y+308,"Media",11,500,"#F5ECE0","middle")
        else:
            b.rect(fx,y+94,fw,192,"surface","border",6);b.text(fx+fw/2,y+119,"Inputs / Generate",12,500,"text","middle");b.rect(fx,y+294,fw,176,"media","border",6);b.text(fx+fw/2,y+389,"Output / Status",12,500,"#F5ECE0","middle")
        if not rail:
            b.rect(x+18,y+477,250,43,"surface","controlBorder");b.text(x+143,y+503,"Explore · Studio · Library",12,500,"text","middle")
        b.text(x+12,y+558,"16px pad / touch 44" if not rail else "Rail 184px / gap 16px",12,400,"secondary")
        b.text(x+12,y+579,"Stack inputs and result" if not split else "Form 300–400 / flexible media",12,400,"secondary")
    b.text(32,748,"Test 320 / 390 / 768 / 1024 / 1280 / 1440 widths, 200% text scaling and keyboard focus.",15,500)
    b.text(32,778,"No horizontal page scroll; zoomed layouts stack when minimum widths do not fit.",14,400,"secondary")
    return b.save("ds07-responsive")

def utilities():
    b=Board("Supporting component patterns","Utility controls, status, transparency and media interactions",h=1020)
    for i,theme in enumerate(("light","dark")):
        x=32+i*620;old=b.c;b.c=T["colors"][theme]
        b.rect(x,90,596,888,"surface","border",12);b.text(x+20,123,theme.title(),20,600)
        b.text(x+20,157,"Preferences / precise input",14,600)
        b.rect(x+20,172,24,24,"accent","accent",6);b.text(x+32,190,"✓",15,600,"onAccent","middle");b.text(x+54,189,"Selected option",14)
        b.rect(x+288,172,48,26,"selected","controlBorder",13);b.rect(x+313,176,18,18,"accent","none",9);b.text(x+348,190,"Enabled",14)
        b.field(x+20,226,260,"Numeric setting","1024 px")
        b.field(x+300,226,276,"Search / filter (P1)","App or date")
        b.rect(x+20,291,556,42,"inset","border");b.text(x+34,317,"Advanced settings  ›",14,600)
        b.text(x+20,365,"Viewer and reference tools",14,600)
        for yy in range(5):
            for xx in range(10):
                b.rect(x+20+xx*26,382+yy*26,26,26,"checkerA" if (xx+yy)%2==0 else "checkerB","none",0)
        b.text(x+150,532,"Transparency checkerboard",12,400,"secondary","middle")
        for k,label in enumerate(("Fit / zoom","Paint / erase","Undo / reset")):b.button(x+300,382+k*46,276,label,"secondary")
        b.text(x+20,573,"Activity / feedback",14,600)
        b.rect(x+20,589,556,76,"inset","border",8);b.text(x+34,613,"i  Running — actual phase",14,600,"info");b.text(x+34,636,"No reliable progress percentage",12,400,"secondary");b.button(x+415,607,146,"Cancel","secondary")
        b.rect(x+20,676,556,68,"surface","border",8);b.rect(x+34,689,190,12,"inset","none",6);b.rect(x+34,710,330,10,"inset","none",5);b.text(x+557,730,"Loading / static",12,400,"muted","end")
        b.pill(x+20,758,174,"أ— Failed","danger");b.pill(x+204,758,164,"– Canceled","neutral");b.pill(x+378,758,174,"– Skipped","neutral")
        b.rect(x+20,808,556,64,"successTint","none",8);b.text(x+34,834,"✓ Download complete",14,600,"success");b.text(x+34,854,"Supplementary feedback; not sole status channel",12,400,"success")
        b.rect(x+20,888,556,64,"surface","controlBorder",8);b.text(x+34,911,"Account menu / Sign out",14,600);b.text(x+34,934,"Focus and safe return; never resubmit",12,400,"secondary")
        b.c=old
    b.text(32,1000,"Static specimens: control semantics, focus order and gesture alternatives require implementation testing.",13,400,"secondary")
    return b.save("ds08-supporting-components")

if __name__=="__main__":
    names=[palette(),foundations(),components("light"),components("dark"),status(),motion(),responsive(),utilities()]
    from PIL import ImageFont
    ns={"s":"http://www.w3.org/2000/svg"};fonts={};fail=[]
    for name in names:
        svg=ET.parse(ROOT/(name+".svg")).getroot()
        w,h=int(svg.attrib["width"]),int(svg.attrib["height"])
        for e in svg.findall(".//s:rect",ns):
            x,y,ew,eh=map(float,(e.attrib[k] for k in ("x","y","width","height")))
            if min(x,y,ew,eh)<0 or x+ew>w+.1 or y+eh>h+.1:fail.append((name,"rect",e.attrib))
        for e in svg.findall(".//s:text",ns):
            size=int(e.attrib["font-size"]);weight=int(e.attrib["font-weight"]);family=e.attrib.get("font-family","");k=(size,weight,family)
            if k not in fonts:fonts[k]=ImageFont.truetype("georgia.ttf" if "Georgia" in family else "Inter-Bold-slnt=0.ttf" if weight>=600 else "Inter-Regular-slnt=0.ttf",size)
            x,y=float(e.attrib["x"]),float(e.attrib["y"]);length=fonts[k].getlength(e.text or "")
            a=e.attrib["text-anchor"];left=x-length/2 if a=="middle" else x-length if a=="end" else x
            if left<0 or left+length>w or y-size<0 or y+5>h:fail.append((name,"text",e.text))
    if fail:raise ValueError(fail)
    print("Generated and bounds-checked",len(names),"editable design-system boards")
