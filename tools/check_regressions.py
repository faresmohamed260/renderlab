"""Run all offline Python suites in separate processes; no cloud calls or GPU."""
import subprocess
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
def main():
    suites=[ROOT/"model-infra",ROOT/"model-infra/qualification",ROOT/"apps/creative/tests",ROOT/"workflow-registry/lab",ROOT/"tools"]
    suites.extend(sorted(p for p in (ROOT/"workflow-registry/models").glob("*/tests") if any(p.glob("test_*.py"))))
    for suite in suites:
        print(f"=== {suite.relative_to(ROOT)} ===",flush=True)
        subprocess.run([sys.executable,"-m","unittest","discover","-s",str(suite),"-p","test_*.py"],cwd=ROOT,check=True)
    subprocess.run([sys.executable,str(ROOT/"model-infra/creative_apps.py"),"validate"],cwd=ROOT,check=True)
    subprocess.run([sys.executable,str(ROOT/"tools/check_docs.py")],cwd=ROOT,check=True)
if __name__=="__main__":main()