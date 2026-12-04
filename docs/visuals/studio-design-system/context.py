"""D5 visual grammar in context. Static editable specimens, not D6 screens or UI."""
from generate import Board,T,ROOT
from base64 import b64encode
from PIL import ImageFont
import xml.etree.ElementTree as ET
class Specimen(Board):
    def __init__(self,name,theme):
        super().__init__(name,"FILMSTOCK / visual language in context / sample photography, not generated output",theme,920)
        self.p=[]
        self.rect(0,0,1280,920,"canvas","none",0)
        self.theme=theme
    def photo(self,x,y,w,h,name,r=12):
        key=f"clip{len(self.p)}"
        content=b64encode((ROOT/"assets"/(name+".jpg")).read_bytes()).decode("ascii")
        self.p.append(f'<defs><clipPath id="{key}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}"/></clipPath></defs><image x="{x}" y="{y}" width="{w}" height="{h}" preserveAspectRatio="xMidYMid slice" clip-path="url(#{key})" href="data:image/jpeg;base64,{content}"/>')
    def editorial(self,x,y,s,size=48,fill="text"):
        self.text(x,y,s,size,400,fill)
        self.p[-1]=self.p[-1].replace("<text ","<text font-family='Georgia, serif' ",1)
    def mark(self,x,y):
        self.rect(x,y,22,22,"accent","none",6)
        self.line(x+5,y+16,x+16,y+5,"onAccent",2)
        self.line(x+11,y+5,x+16,y+5,"onAccent",2)
        self.line(x+16,y+5,x+16,y+10,"onAccent",2)
    def shell(self,active):
        self.rect(0,0,184,920,"surface","none",0)
        self.line(184,0,184,920)
        self.mark(24,25);self.text(55,43,"RenderLab",20,600)
        self.text(24,94,"WORKSPACE",10,600,"muted")
        for i,label in enumerate(("Explore","Studio","Library")):
            y=110+i*48
            if active==label:
                self.rect(12,y,160,40,"selected","none",10)
                self.rect(12,y+10,3,20,"accent","none",1)
            self.text(32,y+26,label,15,600 if active==label else 400,"onSelected" if active==label else "secondary")
        self.line(24,819,160,819);self.text(24,846,"Private workspace",12,500,"secondary");self.text(24,872,"Settings",14,500)
        self.text(212,41,active,15,600);self.text(1126,41,"Activity",14,500,"secondary");self.rect(1209,20,36,36,"inset","border",18);self.text(1227,43,"R",14,600,"text","middle")
        self.line(184,68,1280,68)
    def caption(self,s):
        self.text(212,904,s,12,500,"secondary")
    def abstract(self,x,y,w,h,kind):
        # Original vector motif, not a model output.
        self.rect(x,y,w,h,"#29221D","none",12)
        if kind=="cut":
            for i in range(6):
                for j in range(4):
                    self.rect(x+i*w/6,y+j*h/4,w/6,h/4,"checkerA" if (i+j)%2 else "checkerB","none",0)
            self.rect(x+w*.37,y+h*.16,w*.26,h*.68,"#B65A35","none",24)
            self.rect(x+w*.43,y+h*.09,w*.14,h*.16,"#E3B49A","none",5)
        else:
            self.rect(x+w*.10,y+h*.12,w*.80,h*.76,"#AF6949","none",5)
            self.rect(x+w*.30,y+h*.19,w*.56,h*.62,"#E4AA79","none",3)
            self.rect(x+w*.50,y+h*.31,w*.35,h*.44,"#F3C4A2","none",2)
        self.rect(x+10,y+h-29,124,20,"#211A16","none",5);self.text(x+19,y+h-15,"VECTOR SPECIMEN",9,600,"#F5ECE0")
def explore(theme):
    b=Specimen("Filmstock / Explore",theme);b.shell("Explore")
    b.text(212,103,"01 / IMAGE STUDIO",11,600,"accent")
    b.editorial(212,155,"Make it yours.",48)
    b.text(212,184,"Eight tools. One creative workspace.",15,400,"secondary")
    b.photo(212,205,1032,251,"desert",14)
    # opaque editorial label instead of untested text overlay
    b.rect(230,221,244,80,"#211A16","none",10)
    b.text(246,246,"FIELD NOTES  /  01",10,600,"#FFB293")
    b.editorial(246,282,"Light and form",28,"#F5ECE0")
    b.rect(967,419,259,24,"#211A16","none",7);b.text(1096,435,"Reference photography · not output",11,500,"#F5ECE0","middle")
    b.text(212,496,"Start with a tool",22,600)
    b.text(1244,495,"IMAGE TOOLS  /  04",11,500,"muted","end")
    tools=[("Create Image","Start from an idea","desert"),("Edit Image","Change an existing image","terrain"),("Remove Background","Isolate your subject","cut"),("Enhance & Upscale","Refine the details","layers")]
    for i,(title,sub,kind) in enumerate(tools):
        x=212+i*262
        if kind in ("desert","terrain"):b.photo(x,514,244,144,kind,12)
        else:b.abstract(x,514,244,144,kind)
        b.text(x,685,title,16,600);b.text(x,707,sub,12,400,"secondary")
        b.text(x+234,685,"↗",16,500,"accent","end")
    b.line(212,730,1244,730)
    b.text(212,763,"Specialized tools",20,600)
    for i,t in enumerate(("Product Photography","Image Relighting","Ghost Mannequin","Faithful Upscale")):
        x=212+i*262
        b.rect(x,782,244,64,"surface","border",12);b.text(x+14,806,t,13,600);b.text(x+14,829,"Release review required",11,400,"muted")
    b.caption("D5 composition study · photography used only to test visual hierarchy · not a final D6 screen.")
    return b.save("ds09-explore-"+theme)
def studio(theme):
    b=Specimen("Filmstock / Studio",theme);b.shell("Studio")
    b.text(212,104,"EDIT IMAGE",11,600,"accent");b.text(212,136,"Shape the image",24,600);b.text(1244,134,"Draft · not submitted",12,500,"muted","end")
    b.rect(212,154,336,712,"surface","border",14)
    b.text(230,182,"Edit Image",17,600);b.text(530,182,"Switch  ›",12,500,"accent","end")
    b.line(230,200,530,200)
    b.text(230,226,"References",13,600);b.text(530,226,"1 / 4",12,500,"muted","end")
    b.photo(230,240,110,90,"desert",10)
    b.rect(350,240,82,90,"inset","controlBorder",10);b.text(391,278,"+",22,500,"secondary","middle");b.text(391,301,"Add",12,500,"secondary","middle")
    b.button(230,344,300,"Edit mask","secondary")
    b.text(230,417,"Instruction",13,600)
    b.rect(230,429,300,118,"inset","controlBorder",10)
    b.text(244,454,"Warm the light and deepen",14,400,"text")
    b.text(244,477,"the shadows.",14,400,"text")
    b.text(230,578,"Model variant",13,600);b.rect(230,591,300,44,"inset","none",10)
    b.rect(234,595,146,36,"selected","none",8);b.text(307,618,"Lite",14,600,"onSelected","middle");b.text(454,618,"Full",14,500,"secondary","middle")
    b.text(230,667,"Batch count",13,600);b.rect(230,679,300,40,"inset","controlBorder",10)
    b.text(247,705,"−",16,500);b.text(380,705,"1",14,600,"text","middle");b.text(513,705,"+",16,500,"text","end")
    b.text(230,751,"Advanced settings",13,500);b.text(530,751,"›",17,500,"secondary","end")
    b.button(230,793,300,"Generate","primary")
    # Neutral stage regardless of chrome theme
    b.rect(564,154,680,712,"media","border",14)
    b.text(584,184,"Source preview",14,600,"#F5ECE0")
    b.text(1224,184,"Fit  ·  100%",12,500,"#D2CBC4","end")
    b.photo(594,208,620,465,"desert",3)
    b.text(594,698,"Reference photography  /  no generation yet",12,500,"#D2CBC4")
    b.line(584,720,1224,720,"#45413E")
    b.rect(594,737,620,91,"#211C19","#473C34",12)
    b.text(611,764,"Ready to create",15,600,"#F5ECE0")
    b.text(611,787,"Status and verified outputs appear after intentional submission.",12,400,"#CDBFB0")
    b.text(611,807,"No job active.",12,500,"#CDBFB0")
    b.caption("D5 composition study · one shared inspector / neutral viewer · source only, not an inferred result.")
    return b.save("ds10-studio-"+theme)
if __name__=="__main__":
    names=[explore("dark"),explore("light"),studio("dark"),studio("light")]
    ns={"s":"http://www.w3.org/2000/svg"}
    for n in names:
        svg=ET.parse(ROOT/(n+".svg")).getroot()
        for e in svg.findall(".//s:rect",ns)+svg.findall(".//s:image",ns):
            x,y,w,h=[float(e.attrib[k]) for k in ("x","y","width","height")]
            assert min(x,y,w,h)>=0 and x+w<=1280.1 and y+h<=920.1,(n,e.attrib)
        for e in svg.findall(".//s:text",ns):
            sz=int(e.attrib["font-size"]);weight=int(e.attrib["font-weight"]);family=e.attrib.get("font-family","")
            f=ImageFont.truetype("georgia.ttf" if "Georgia" in family else "Inter-Bold-slnt=0.ttf" if weight>=600 else "Inter-Regular-slnt=0.ttf",sz)
            x,y=float(e.attrib["x"]),float(e.attrib["y"]);l=f.getlength(e.text or "")
            a=e.attrib["text-anchor"];left=x-l/2 if a=="middle" else x-l if a=="end" else x
            assert left>=0 and left+l<=1280 and y-sz>=0 and y+5<=920,(n,e.text)
    print("Generated and bounds-checked",len(names),"contextual design specimens")
