"""Validate proposed token contrast; no claim of implementation accessibility."""
import json
from pathlib import Path
from itertools import product
root=Path(__file__).resolve().parent
def luminance(hex):
    a=[int(hex[i:i+2],16)/255 for i in (1,3,5)]
    return sum(v*w for v,w in zip([v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in a],(.2126,.7152,.0722)))
def contrast(a,b):
    x,y=sorted((luminance(a),luminance(b)))
    return (y+.05)/(x+.05)
def verify(t):
    rows=[]
    for theme,c in t["colors"].items():
        pairs=[(a,b,4.5) for a,b in product(("text","secondary","muted"),("canvas","surface","inset","hover"))]
        pairs += [("onAccent",s,4.5) for s in ("accent","accentHover","accentPressed")]
        pairs += [("onSelected","selected",4.5),("accent","surface",4.5),("accent","canvas",4.5)]
        for s in ("success","warning","danger","info"):
            pairs += [(s,s+"Tint",4.5),(s,"surface",4.5),(s,"canvas",4.5)]
        pairs += [(s,b,3) for s,b in product(("focus","controlBorder"),("canvas","surface","inset","hover"))]
        pairs += [(a,b,4.5) for a,b in product(("stageText","stageSecondary"),("media","stagePanel"))]
        for fg,bg,minimum in pairs:
            ratio=contrast(c[fg],c[bg])
            rows.append({"theme":theme,"foreground":fg,"background":bg,"ratio":round(ratio,3),"minimum":minimum,"pass":ratio>=minimum})
    if not all(r["pass"] for r in rows):
        raise ValueError([r for r in rows if not r["pass"]])
    return rows
if __name__=="__main__":
    tokens=json.loads((root/"tokens.json").read_text(encoding="utf-8-sig"))
    rows=verify(tokens)
    result={"scope":"Opaque semantic color pairs only; not an accessibility audit","checks":len(rows),"passing":sum(r["pass"] for r in rows),"minimumTextContrast":min(r["ratio"] for r in rows if r["minimum"]==4.5),"minimumNonTextContrast":min(r["ratio"] for r in rows if r["minimum"]==3),"pairs":rows}
    (root/"contrast-results.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if k!="pairs"},indent=2))
