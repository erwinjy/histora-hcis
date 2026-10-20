#!/usr/bin/env bash
set -euo pipefail

ROOT="${HCIS_THIRD_PARTY_ROOT:-$(cd "$(dirname "$0")" && pwd)/../third_party/src}"
LOCK="$(cd "$(dirname "$0")" && pwd)/../third_party/third_party.lock.resolved.json"
UPDATE="${HCIS_UPDATE_THIRD_PARTY:-0}"

mkdir -p "$ROOT"

clone_commit () {
  local name="$1" repo="$2" commit="$3"
  local dest="$ROOT/$name"
  [[ -d "$dest/.git" ]] || git clone "$repo" "$dest"
  git -C "$dest" fetch --all --tags
  git -C "$dest" checkout --detach "$commit"
  git -C "$dest" rev-parse HEAD
}

clone_commit MinerU https://github.com/opendatalab/MinerU.git 22f5abb >/dev/null
clone_commit PaddleOCR https://github.com/PaddlePaddle/PaddleOCR.git b03f464 >/dev/null
clone_commit MapReader https://github.com/maps-as-data/MapReader.git 2a7993a >/dev/null

TRES="$ROOT/T-Res"
[[ -d "$TRES/.git" ]] || git clone https://github.com/Living-with-machines/T-Res.git "$TRES"

EXISTING_TRES=""
if [[ -f "$LOCK" && "$UPDATE" != "1" ]]; then
  EXISTING_TRES="$(python - "$LOCK" <<'PY'
import json,sys,os
try:
    d=json.load(open(sys.argv[1],encoding="utf-8"))
    print(d.get("t_res",""))
except Exception:
    print("")
PY
)"
fi

if [[ -n "$EXISTING_TRES" ]]; then
  git -C "$TRES" fetch --all
  git -C "$TRES" checkout --detach "$EXISTING_TRES"
  TRES_SHA="$EXISTING_TRES"
else
  git -C "$TRES" fetch origin dev
  TRES_SHA="$(git -C "$TRES" rev-parse origin/dev)"
  git -C "$TRES" checkout --detach "$TRES_SHA"
fi

python - "$LOCK" "$TRES_SHA" <<'PY'
import json,sys
path,tres=sys.argv[1],sys.argv[2]
d={
 "mineru":"22f5abb",
 "paddleocr":"b03f464",
 "mapreader":"2a7993a",
 "t_res":tres,
 "deezymatch":"PyPI DeezyMatch==1.3.4",
 "networkx":"PyPI networkx==3.6.1"
}
json.dump(d,open(path,"w",encoding="utf-8"),ensure_ascii=False,indent=2)
print(path)
PY

echo "Pinned third-party sources ready. Run health checks; code checkout != resource readiness."
