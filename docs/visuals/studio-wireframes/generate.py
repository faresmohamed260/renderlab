"""Editable static D4 SVG sources. No frontend code or runtime dependencies."""
from pathlib import Path
from html import escape
import xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parent
INK="#333333"; MID="#777777"; LINE="#b3b3b3"; LIGHT="#f4f4f4"; WHITE="#ffffff"
class Board:
    def __init__(self,name,w=1280,h=800):
        self.name=name;self.w=w;self.h=h;self.parts=[]
        self.rect(0,0,w,h,WHITE,"none")
        self.text(24,31,name,20,bold=True)
        self.text(w-24,29,"D4 / LOW FIDELITY / PROPOSAL",12,align="end")
    def rect(self,x,y,w,h,fill=WHITE,stroke=LINE,dash=False):
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="3" fill="{fill}" stroke="{stroke}"'+(' stroke-dasharray="5 4"' if dash else '')+'/>')
    def text(self,x,y,s,size=14,bold=False,align="start",color=INK):
        self.parts.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{600 if bold else 400}" text-anchor="{align}" fill="{color}">{escape(s)}</text>')
    def line(self,x,y,x2,y2):
        self.parts.append(f'<path d="M{x} {y}L{x2} {y2}" stroke="{LINE}" fill="none"/>')
    def box(self,x,y,w,h,title,detail=None,fill=WHITE):
        self.rect(x,y,w,h,fill);self.text(x+12,y+23,title,14,True)
        if detail:self.text(x+12,y+43,detail,12,color=MID)
    def button(self,x,y,w,label,primary=False,disabled=False):
        self.rect(x,y,w,34,("#dddddd" if primary else WHITE),LINE)
        self.text(x+w/2,y+22,label,13,True,"middle",MID if disabled else INK)
    def field(self,x,y,w,label,value,h=42):
        self.text(x,y,label,12,True)
        self.rect(x,y+8,w,h);self.text(x+10,y+30,value,13,color=MID)
    def media(self,x,y,w,h,label):
        self.rect(x,y,w,h,LIGHT,LINE,True)
        self.line(x,y,x+w,y+h);self.line(x+w,y,x,y+h)
        self.rect(x+8,y+h/2-14,w-16,28,WHITE,"none")
        self.text(x+w/2,y+h/2+5,label,13,align="middle")
    def shell(self,active,heading,sub=""):
        self.rect(16,48,1248,714)
        self.rect(16,48,164,714,LIGHT)
        self.text(32,82,"RenderLab",19,True)
        for i,n in enumerate(("Explore","Studio","Library")):
            self.rect(28,110+i*43,140,36,"#dddddd" if n==active else WHITE,"none")
            self.text(42,133+i*43,n,15,n==active)
        self.line(180,103,1264,103)
        self.text(202,80,heading,19,True)
        if sub:self.text(202,125,sub,13,color=MID)
        self.button(1022,59,112,"Activity");self.button(1144,59,104,"Account")
        self.text(32,728,"Settings",14);self.text(32,748,"Sign out",12,color=MID)
    def note(self,text):
        self.text(24,self.h-15,text,12,color=MID)
    def save(self,id):
        out=f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}" role="img"><title>{escape(self.name)}</title><g font-family="Arial, sans-serif">{"".join(self.parts)}</g></svg>'
        ET.fromstring(out)
        (ROOT/(id+".svg")).write_text(out,encoding="utf-8")
        return id

def explore():
    b=Board("W01 — Explore");b.shell("Explore","Explore","Discover tools by what you want to accomplish.")
    cards=[("Create","Create Image","Text or inspiration"),("Edit","Edit Image","References and instruction"),("Edit","Remove Background","One source image"),("Enhance","Enhance & Upscale","One source image")]
    for i,(group,title,desc) in enumerate(cards):
        x=202+i*258;b.text(x,155,group,13,True);b.media(x,165,242,114,"Approved example / placeholder");b.box(x,279,242,76,title,desc);b.text(x+12,345,"Open app",12,True)
    b.text(202,393,"Specialized tools",17,True)
    for i,(title,desc) in enumerate([("Product Photography","Studio style"),("Image Relighting","Lighting preset"),("Ghost Mannequin","Garment source"),("Faithful Upscale","Scale")]):
        x=202+i*258;b.media(x,408,242,104,"Approved example / placeholder");b.box(x,512,242,83,title,desc);b.text(x+12,582,"Review eligibility / open if ready",11)
    b.box(202,618,1016,96,"Recent work (P1)","Optional verified thumbnails; open Library. No duplicate management.")
    b.note("N2 • F02 • Core first; template visibility depends on release review. No invented sample outputs.")
    return b.save("w01-explore")

def studio():
    b=Board("W02 — Shared Studio / Edit Image");b.shell("Studio","Studio / Edit Image","App-specific form + shared media workspace")
    b.rect(202,142,338,598);b.rect(554,142,690,598)
    b.button(214,154,314,"Edit Image    /    Switch app")
    b.text(214,211,"References (1 of 4)",13,True)
    b.media(214,222,80,65,"Source");b.button(302,237,108,"Add image");b.button(418,237,110,"Edit mask")
    b.field(214,312,314,"Instruction","Describe the intended edit",70)
    b.field(214,413,148,"Variant","Lite / Full",32);b.field(374,413,154,"Batch count","1 / 2 / 3 / 4",32)
    b.box(214,468,314,42,"Advanced settings")
    b.text(214,535,"Validation feedback / required fields",12,color=MID)
    b.line(214,675,528,675);b.button(214,689,314,"Generate",True)
    b.text(566,168,"Media viewer",15,True);b.button(1034,154,94,"Fit / zoom");b.button(1136,154,96,"Download",disabled=True)
    b.media(566,199,666,350,"Source preview / verified result / provisional preview")
    b.box(566,565,666,66,"Activity / current action","No active job. Status and eligible actions appear here.")
    b.text(566,653,"Result strip (batch only when applicable)",12,True)
    for i in range(4):b.media(566+i*112,664,100,62,"Result "+str(i+1))
    b.note("N3/N4 • F03–F09 • Same shell for eight apps; inputs vary by catalog. Generate stays reachable.")
    return b.save("w02-studio")

def library():
    b=Board("W03 — Library");b.shell("Library","Library","Verified archived work; newest first, grouped batches.")
    b.box(202,140,1042,50,"Search / app / date filters (P1)")
    for i,(t,d) in enumerate([("Create Image","Verified • single"),("Edit Image","Batch • 3/4 verified"),("Remove Background","Verified • RGBA"),("Enhance & Upscale","Verified • single"),("Legacy workflow","Model-first record"),("Product Photography","Verified • if eligible")]):
        x=202+(i%3)*350;y=205+(i//3)*248;b.media(x,y,332,158,"Verified media placeholder");b.box(x,y+158,332,70,t,d);b.text(x+12,y+219,"Open detail",12,True)
    b.note("N6 • F14/F20 • Illustrative records only. No private media or unverified output shown as finished.")
    return b.save("w03-library")

def detail(batch=False):
    b=Board("W05 — Batch detail" if batch else "W04 — Run detail");b.shell("Library","Library / Batch detail" if batch else "Library / Run detail","Back to Library  /  Illustrative verified record")
    b.rect(202,142,718,592);b.rect(934,142,310,592)
    b.text(214,167,"Selected verified output",16,True);b.button(808,153,100,"Fit / zoom")
    b.media(214,194,694,380 if batch else 448,"Output preview / transparency where relevant")
    if batch:
        for i,s in enumerate(("Verified","Verified","Verified","Skipped")):
            x=214+i*176;b.media(x,592,162,80,s) if s=="Verified" else b.box(x,592,162,80,s,"No output")
        b.text(214,700,"Parent: partial • 3 of 4 verified",13,True)
    else:b.text(214,668,"Original / result comparison (P1)",13);b.button(214,680,148,"Compare (P1)")
    b.text(946,169,"Batch metadata" if batch else "Run metadata",16,True)
    for i,t in enumerate(("App / implementation","Variant / created date","Verified archive status","Shared originals" if batch else "Original inputs","Available settings")):
        b.box(946,186+i*65,286,55,t,"Server-provided metadata")
    b.button(946,522,286,"Download selected",True);b.button(946,565,136,"Recreate (P1)");b.button(1092,565,140,"Use In (P1)")
    b.button(946,682,286,"Delete batch (guarded)" if batch else "Delete generation (guarded)")
    b.note("N8 • F15/F16 • Parent deletion only; no child delete or fake missing media." if batch else "N7 • F15–F19 • Verified downloads only; P1 reuse creates a draft, never a new job.")
    return b.save("w05-batch-detail" if batch else "w04-run-detail")

def activity():
    b=Board("W06 — Global Activity and action detail");b.shell("Studio","Activity / Original action","Activity is a utility, not a fourth primary destination.")
    b.rect(202,142,688,588);b.text(214,171,"Original action",16,True)
    b.box(214,188,664,76,"Archive pending","Run/job identity preserved; verified output is not yet available.")
    b.box(214,279,664,85,"Status evidence","Last known phase and connection state; no fabricated percentage.")
    b.button(214,380,140,"Check status");b.button(366,380,174,"Recover original",True)
    b.box(214,440,664,100,"When verified","Open run or batch detail in Library. No durable download before verification.")
    b.box(214,554,664,100,"When unresolved","Retain evidence. No replay, forced deletion or hidden replacement.")
    b.rect(904,142,340,588,LIGHT);b.text(916,170,"Activity panel / Close",16,True)
    b.box(916,190,316,76,"Edit Image • running","Open action detail; eligible Cancel")
    b.box(916,278,316,76,"Upscale • archive pending","Check / recover original")
    b.box(916,366,316,76,"Batch • partial","Open verified results")
    b.note("N9/N10 • F10–F13 • Panel overlay shown beside detail for placement; actual discovery/relay adapter pending.")
    return b.save("w06-activity")

def mask():
    b=Board("W07 — Mask editor");b.shell("Studio","Studio / Edit Image / Mask","Eligible one-reference draft only")
    b.rect(202,142,1042,592,LIGHT);b.text(218,174,"Mask editor",18,True)
    b.media(218,193,760,456,"Original image + editable mask overlay")
    b.rect(992,193,236,456);b.text(1004,219,"Tools",15,True)
    for i,t in enumerate(("Paint","Erase","Undo","Reset mask")):b.button(1004,234+i*44,212,t)
    b.field(1004,434,212,"Brush size","Size control",34)
    b.text(1004,521,"Mask only; source intact",12)
    b.button(992,675,110,"Cancel");b.button(1112,675,116,"Apply",True)
    b.text(218,697,"Cancel preserves the previous mask; Apply returns to draft.",13)
    b.note("N5 • F06 • Focused subview; no inference on Apply or Cancel.")
    return b.save("w07-mask-editor")

def account():
    b=Board("W08 — Entry, sign in and account settings")
    # Entry and sign-in represented as actual small screen frames.
    b.rect(24,55,584,680,LIGHT);b.text(44,86,"N0 / N1 — Entry and sign in",17,True)
    b.box(44,110,544,65,"Session check","Authorized → Explore or safe intended route")
    b.rect(132,223,368,350);b.text(156,259,"RenderLab",23,True);b.text(156,292,"Sign in to your private studio",15)
    b.field(156,338,320,"Authentication","Identity provider / mechanism TBD",44)
    b.button(156,410,320,"Sign in",True);b.box(156,468,320,74,"Session / sign-in feedback","Neutral error; no private information.")
    b.rect(632,55,624,680);b.text(652,86,"N11 — Settings / account",17,True)
    b.box(652,112,584,90,"Session","Authorized account information only.")
    b.box(652,224,584,124,"Display access (P1)","Dark only. Reduced motion/transparency preferences.")
    for i,t in enumerate(("Reduce motion","Reduce glass","Contrast")):b.button(668+i*180,299,160,t)
    b.box(652,370,584,96,"Sign out","Clear private client state; running actions continue.")
    b.button(668,490,180,"Sign out");b.button(862,490,180,"Back to Studio")
    b.note("N0/N1/N11 • F01/F21 • Auth mechanism TBD; no public registration, billing or account mutation.")
    return b.save("w08-entry-settings")

def errors():
    b=Board("W09 — Contextual unavailable and session surfaces")
    for i,(title,msg,act) in enumerate([
        ("Catalog unavailable","Cannot load available tools.","Retry catalog read"),
        ("App unavailable","This tool is not available for use.","Return to Explore"),
        ("Not found / access denied","This item is unavailable.","Return to Library"),
        ("Session expired","Sign in to continue. Private data cleared.","Sign in")]):
        x=24+i%2*628;y=64+i//2*344
        b.rect(x,y,604,314,LIGHT);b.rect(x+100,y+62,404,176)
        b.text(x+302,y+100,title,18,True,"middle");b.text(x+302,y+131,msg,13,align="middle")
        b.button(x+192,y+165,220,act,True)
        b.text(x+302,y+282,"No inference, replay or private metadata disclosure.",12,align="middle",color=MID)
    b.note("N12 • F01/F02/F11/F14 • Neutral errors; safe return paths. Retrying a read is not generating.")
    return b.save("w09-contextual-errors")

APPS=[
 ("Create Image",["Instruction","Inspiration (optional)"],["Dimensions","Lite / Full","Count 1–4"],"Seed · steps · negative prompt","Image result"),
 ("Edit Image",["References (1–4)","Instruction","Mask (one ref only)"],["Lite / Full","Count 1–4"],"Seed · steps · negative prompt","Edited image"),
 ("Remove Background",["Source image"],["Full only · single"],"None","RGBA / checkerboard"),
 ("Enhance & Upscale",["Source image"],["Scale x1 / x2 / x4","Creativity","Full only · single"],"None","Upscaled image"),
 ("Product Photography",["Source image","Studio style"],["Lite / Full","Count if qualified"],"Seed","Image result"),
 ("Image Relighting",["Source image","Lighting preset"],["Lite / Full","Count if qualified"],"Seed","Image result"),
 ("Ghost Mannequin",["Garment source"],["Lite / Full","Count if qualified"],"Seed","Image result"),
 ("Faithful Upscale",["Source image","Scale x2 / x4"],["Full only · single"],"Creativity fixed at 0","Upscaled image"),
]
def app_variants(start):
    b=Board("W10 — Base app forms" if not start else "W11 — Specialized app forms",1280,930)
    for i,(name,inputs,settings,advanced,result) in enumerate(APPS[start:start+4]):
        x=24+(i%2)*628;y=56+i//2*428
        b.rect(x,y,604,404);b.text(x+12,y+26,name,17,True)
        b.rect(x+12,y+41,232,349);b.rect(x+256,y+41,336,349)
        for j,t in enumerate(inputs+settings):
            b.box(x+22,y+52+j*42,212,36,t)
        b.text(x+22,y+328,"Advanced: "+advanced if len(advanced)<20 else "Advanced:",11,color=MID)
        if len(advanced)>=20:b.text(x+22,y+342,advanced,11,color=MID)
        b.button(x+22,y+348,212,"Generate",True)
        b.media(x+268,y+54,312,242,result)
        b.box(x+268,y+307,312,66,"Activity / results","Shared viewer and status region")
    b.note("N4 • F04/F05/F07 • Field hierarchy only; actual controls/defaults from catalog. Templates need quality and batch review.")
    return b.save("w10-base-app-forms" if not start else "w11-template-app-forms")

STATES=[
 ("Empty draft","Add required inputs","No Generate until valid"),
 ("Ready draft","Source / instruction preview","Generate"),
 ("Invalid / stale catalog","Correct fields / refresh catalog","Review; no auto-submit"),
 ("Submitting / reserved","Original action identity","Check status"),
 ("Preparing / queued / running","Actual phase / provisional preview","Cancel if eligible"),
 ("Cancel requested","Await confirmation","Check status"),
 ("Archive pending","Not a verified result","Recover if eligible"),
 ("Verified success","Verified result / archive","Download / Library"),
 ("Partial batch","Verified subset / child statuses","Inspect parent"),
 ("Failed / canceled / skipped","Reason / no invented output","Return to draft"),
 ("Unknown / lost / recoverable","Retain original evidence","Check / eligible recover"),
 ("Deleting / deleted","Pending vs confirmed removal","Reconcile / Library"),
 ("Session expired / access denied","Private data cleared","Sign in / safe return"),
]
def states(start,end,id):
    b=Board("W12 — Interaction states" if start==0 else "W13 — Interaction states continued",1280,930)
    for i,(title,detail,action) in enumerate(STATES[start:end]):
        x=24+i%3*418;y=60+i//3*277
        b.rect(x,y,396,252,LIGHT);b.text(x+12,y+27,title,15,True)
        b.rect(x+12,y+43,372,195)
        b.media(x+24,y+55,348,94,"Result region" if title=="Verified success" else "Status / draft region")
        b.text(x+24,y+174,detail,12,True)
        b.button(x+24,y+190,348,action,True,disabled=title=="Empty draft")
    b.note("D3 state matrix • Actual state evidence only. Text labels independent of color; no synthetic progress.")
    return b.save(id)

def dialogs():
    b=Board("W14 — Contextual actions and confirmation overlays")
    ds=[("Cancel generation","Request stop; completion may win.","Keep running","Request cancel"),
        ("Delete verified archive","Irreversible media removal; guarded scope.","Keep result","Confirm delete"),
        ("Switch app with draft","Unsaved inputs may be incompatible.","Keep editing","Discard / switch"),
        ("Use In (P1)","Choose compatible app; open editable draft.","Back","Open draft"),
        ("Recreate (P1)","Restore exact available originals/settings.","Back","Open draft"),
        ("Compare (P1)","Select original and verified result.","Close","Select pair")]
    for i,(title,desc,a,c) in enumerate(ds):
        x=24+(i%2)*628;y=60+(i//2)*223
        b.rect(x,y,604,203,LIGHT);b.rect(x+62,y+25,480,151)
        b.text(x+82,y+55,title,17,True);b.text(x+82,y+84,desc,13)
        b.button(x+82,y+115,180,a);b.button(x+278,y+115,244,c,True)
    b.note("F03/F10/F16–F19 • Confirmation scope and focus return; no destructive shortcut or automatic Generate.")
    return b.save("w14-contextual-dialogs")

def small():
    b=Board("W15 — Smaller-screen layout: 3 primary destinations + Activity",1280,920)
    for i,title in enumerate(("Explore","Studio","Library","Activity")):
        x=24+i*314;y=60
        b.rect(x,y,292,812);b.text(x+12,y+26,"Menu",13,True);b.text(x+146,y+26,title,15,True,"middle");b.text(x+280,y+26,"Acct",12,align="end")
        b.line(x,y+42,x+292,y+42)
        if title=="Explore":
            b.text(x+12,y+67,"Core tools",15,True)
            for j,t in enumerate(("Create Image","Edit Image","Remove Background","Enhance & Upscale","Specialized tools")):b.box(x+12,y+80+j*106,268,90,t,"Open eligible app")
        elif title=="Studio":
            b.button(x+12,y+57,268,"Switch app / Edit Image")
            b.media(x+12,y+106,268,102,"References / edit mask")
            b.field(x+12,y+230,268,"Instruction","Describe edit",55)
            b.field(x+12,y+315,268,"Variant / count","Supported controls",34)
            b.box(x+12,y+374,268,36,"Advanced")
            b.button(x+12,y+424,268,"Generate",True)
            b.box(x+12,y+473,268,57,"Activity","Actual status / eligible actions")
            b.media(x+12,y+543,268,200,"Output / preview")
        elif title=="Library":
            b.box(x+12,y+57,268,36,"Search / filters (P1)")
            for j,t in enumerate(("Verified run","Batch group","Legacy record")):
                b.media(x+12,y+107+j*202,268,138,"Media placeholder");b.box(x+12,y+245+j*202,268,50,t)
        else:
            for j,(t,d) in enumerate([("Running","Cancel if eligible"),("Archive pending","Recover original"),("Partial batch","View verified results"),("Unresolved","Check same action")]):b.box(x+12,y+60+j*116,268,100,t,d)
            b.button(x+12,y+550,268,"Back to originating screen")
        b.text(x+12,y+759,"Activity / Account via menu",11,color=MID);b.rect(x+1,y+765,290,46,LIGHT)
        for j,t in enumerate(("Explore","Studio","Library")):b.text(x+48+j*98,y+793,t,13,t==title,"middle")
    b.note("Illustrative 320-class viewport proportions; collapsed menu and persistent reachable utilities. Breakpoints TBD D5.")
    return b.save("w15-small-primary")

def small_details():
    b=Board("W16 — Smaller-screen detail and focused overlays",1280,920)
    for i,title in enumerate(("Run detail","Batch detail","Mask editor","Settings / sign in")):
        x=24+i*314;y=60
        b.rect(x,y,292,812);b.text(x+12,y+26,"Back",13,True);b.text(x+166,y+26,title,14,True,"middle");b.line(x,y+42,x+292,y+42)
        if title in ("Run detail","Batch detail"):
            b.media(x+12,y+58,268,262,"Selected verified output")
            if title=="Batch detail":
                for j,t in enumerate(("OK","OK","Skip")):b.box(x+12+j*91,y+333,86,50,t)
                base=400
            else:base=335
            b.button(x+12,y+base,268,"Download",True);b.box(x+12,y+base+48,268,66,"Originals / metadata")
            b.button(x+12,y+base+129,268,"Recreate / Use In (P1)")
            b.button(x+12,y+base+179,268,"Guarded delete")
        elif title=="Mask editor":
            b.media(x+12,y+60,268,400,"Source and mask")
            for j,t in enumerate(("Paint","Erase","Undo","Reset")):b.button(x+12+(j%2)*137,y+475+(j//2)*44,130,t)
            b.field(x+12,y+580,268,"Brush size","Control",34)
            b.button(x+12,y+700,130,"Cancel");b.button(x+150,y+700,130,"Apply",True)
        else:
            b.box(x+12,y+60,268,76,"Session / sign in","Authentication TBD")
            b.button(x+12,y+150,268,"Sign in")
            b.box(x+12,y+210,268,76,"Display access (P1)","Dark only / reduce motion")
            b.button(x+12,y+300,268,"Sign out")
            b.box(x+12,y+360,268,76,"Unavailable state","Safe return; no private data.")
    b.note("Viewer precedes metadata; batch child selector remains reachable. Mask is focused; no horizontal scroll.")
    return b.save("w16-small-details")

def compare():
    b=Board("W17 — Before/after viewer (P1)");b.shell("Library","Compare / selected result","Contextual viewer; no new inference")
    b.text(202,162,"Select original",14,True);b.button(349,140,160,"Reference 1")
    b.media(202,180,508,474,"Original")
    b.media(724,180,520,474,"Verified result")
    b.button(202,674,132,"Fit / zoom");b.button(1112,674,132,"Close")
    b.note("F19 • P1 • Requires eligible original and verified output. No numerical fidelity claim.")
    return b.save("w17-compare")

if __name__=="__main__":
    ids=[explore(),studio(),library(),detail(),detail(True),activity(),mask(),account(),errors(),app_variants(0),app_variants(4),states(0,7,"w12-states-a"),states(7,13,"w13-states-b"),dialogs(),small(),small_details(),compare()]
    # Bounds check for each actual SVG element and visible text using font metrics.
    from PIL import ImageFont
    ns={"s":"http://www.w3.org/2000/svg"}
    fonts={}
    failures=[]
    for id in ids:
        svg=ET.parse(ROOT/(id+".svg")).getroot()
        w,h=int(svg.attrib["width"]),int(svg.attrib["height"])
        for e in svg.findall(".//s:rect",ns):
            x,y,ew,eh=map(float,(e.attrib[k] for k in ("x","y","width","height")))
            if min(x,y,ew,eh)<0 or x+ew>w+.1 or y+eh>h+.1:failures.append((id,"rect",e.attrib))
        for e in svg.findall(".//s:text",ns):
            size=int(e.attrib["font-size"]);bold=e.attrib["font-weight"]=="600"
            k=(size,bold)
            if k not in fonts:fonts[k]=ImageFont.truetype("arialbd.ttf" if bold else "arial.ttf",size)
            x,y=float(e.attrib["x"]),float(e.attrib["y"]);length=fonts[k].getlength(e.text or "")
            a=e.attrib["text-anchor"];left=x-length/2 if a=="middle" else x-length if a=="end" else x
            if left<0 or left+length>w or y-size<0 or y+4>h:failures.append((id,"text",e.text))
    if failures:raise ValueError(failures)
    print(f"Generated and bounds-checked {len(ids)} editable wireframe boards")
    for id in ids: print(id)
