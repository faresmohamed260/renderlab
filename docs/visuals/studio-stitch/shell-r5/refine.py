"""R5: exact targeted shell edits, no regeneration of approved content."""
from pathlib import Path
import re
ROOT=Path(__file__).resolve().parent
D=ROOT.parent
NAMES=("explore","studio","library","create-image","remove-background","enhance-upscale")
def source(n):
 return D/f"{n}-r4.html" if n in NAMES[:3] else D/"remaining-core"/f"{n}-refined.html"
CSS="""
.rl-shell-header{display:flex;align-items:center;justify-content:space-between;flex-shrink:0;box-sizing:border-box;width:100%;height:44px;padding:0 4px;margin:0;gap:16px}
.rl-shell-header.rl-header-spacing{margin-bottom:16px}
.rl-shell-title{margin:0;font-family:-apple-system,BlinkMacSystemFont,Inter,"Segoe UI",sans-serif;font-size:30px;line-height:36px;font-weight:600;letter-spacing:-.025em;color:#F5F5F7}
.rl-shell-utilities{display:flex;align-items:center;gap:8px}
.rl-shell-utility{display:inline-flex;align-items:center;justify-content:center;gap:7px;box-sizing:border-box;height:36px;padding:0 12px;border-radius:12px;border:1px solid #292C36;background:#080B10;color:#C4C5CD;font-family:-apple-system,BlinkMacSystemFont,Inter,"Segoe UI",sans-serif;font-size:13px;line-height:20px;font-weight:500;white-space:nowrap}
.rl-shell-utility .material-symbols-outlined{font-size:18px;line-height:1}
.rl-shell-utility:hover{background:#22252D;color:#F5F5F7}
.rl-shell-utility:focus-visible{outline:2px solid #67E8F9;outline-offset:2px}
aside{width:184px!important}
"""
def patch(n):
 s=source(n).read_text(encoding="utf-8")
 # Each sidebar footer is the only trailing block following the completed navigation group.
 s,k=re.subn(r'(</nav>\s*</div>)\s*<!--[^>]*-->\s*<div\b[^>]*>(?:(?!</aside>).)*?Private Studio(?:(?!</aside>).)*?(</aside>)',r'\1\n\2',s,count=1,flags=re.S)
 assert k==1,(n,"footer")
 # Move library title into the common header and remove its old title/badge row.
 if n=="library":
  s,k=re.subn(r'<div class="flex items-baseline justify-between gap-4">\s*<h1\b[^>]*>Library</h1>\s*<div\b[^>]*>.*?Private media only</span>\s*</div>\s*</div>', '',s,count=1,flags=re.S)
  assert k==1,(n,"library badge")
 title={"explore":"Explore","library":"Library"}.get(n,"Studio")
 spacing=" rl-header-spacing" if n in ("explore","library","remove-background") else ""
 utilities="".join(f'<button type="button" class="rl-shell-utility" aria-label="{label}"><span class="material-symbols-outlined" aria-hidden="true">{glyph}</span><span>{label}</span></button>' for label,glyph in (("Activity","notifications"),("Account","account_circle")))
 header=f'<header class="rl-shell-header{spacing}"><h1 class="rl-shell-title">{title}</h1><div class="rl-shell-utilities">{utilities}</div></header>'
 if n=="studio":
  pattern=r'<div class="flex items-center justify-between shrink-0 px-1">\s*<h1\b.*?</h1>\s*<div\b[^>]*>.*?</div>\s*</div>'
 else:
  pattern=r'<header\b[^>]*>.*?</header>'
 s,k=re.subn(pattern,lambda _:header,s,count=1,flags=re.S)
 assert k==1,(n,"header")
 if n in ("studio","remove-background","enhance-upscale"):
  s,k=re.subn(r'<div\b[^>]*>\s*No active job\s*</div>','',s,count=1)
  assert k==1,(n,"status")
 if n=="create-image":
  s,k=re.subn(r'<footer\b[^>]*>\s*<span\b[^>]*>No active job</span>\s*</footer>','',s,count=1)
  assert k==1,(n,"status")
 if n=="remove-background":
  s=s.replace('h-screen w-screen flex p-3 gap-4','h-screen w-screen flex p-4 gap-4',1)
 assert not re.search(r'>\s*(Private Studio|Private media only|No active job)\s*<',s,re.I),n
 return s.replace("</head>",'<style id="rl-shell-r5">'+CSS+'</style></head>',1)
if __name__=="__main__":
 for n in NAMES:
  (ROOT/f"{n}.html").write_text(patch(n),encoding="utf-8")
  print(n,"patched")
