from __future__ import annotations
import json, os, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "third_party" / "src"
LOCK = ROOT / "third_party" / "third_party.lock.resolved.json"

result = {"status":"PASS","components":{}}

def git_sha(path):
    try:
        return subprocess.check_output(["git","-C",str(path),"rev-parse","HEAD"], text=True).strip()
    except Exception as e:
        return None

expected = {}
if LOCK.exists():
    expected = json.loads(LOCK.read_text(encoding="utf-8"))

for name,key in [("MinerU","mineru"),("PaddleOCR","paddleocr"),("MapReader","mapreader"),("T-Res","t_res")]:
    p=SRC/name
    sha=git_sha(p) if p.exists() else None
    exp=expected.get(key)
    status="READY_CODE" if sha and (not exp or sha==exp) else "MISSING_OR_MISMATCH"
    if status!="READY_CODE":
        result["status"]="FAIL"
    result["components"][key]={"status":status,"sha":sha,"expected":exp}

# T-Res resource check: code can exist but resources may not.
tres=SRC/"T-Res"
if tres.exists():
    required=[
        tres/"resources"/"wikidata",
    ]
    present=all(p.exists() for p in required)
    result["components"]["t_res"]["resource_status"]="PARTIAL_OR_READY" if present else "RESOURCES_MISSING"

print(json.dumps(result, ensure_ascii=False, indent=2))
sys.exit(0 if result["status"]=="PASS" else 1)
