"""Seed a scratch workspace through the real HTTP API (no direct DB writes).

Used by the browser check: what the UI then shows must be what the server produced.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import httpx

BASE = "http://127.0.0.1:8765"
REPO = Path(__file__).resolve().parents[1]
CORPUS = REPO / "corpus" / "downloaded"

ITEMS = [
    ("narrative", CORPUS / "wikisource" / "崇禎長編_卷001.txt", "崇禎長編 卷001"),
    ("narrative", CORPUS / "wikisource" / "明季北略_卷01.txt", "明季北略 卷01"),
    ("structured", CORPUS / "structured" / "worldbank_chn_population_1820_1900.csv",
     "China population 1820-1900 (WDI)"),
    ("structured", None, "明代倉糧與田土表"),
]

MING_CSV = (
    "府名,年代,項目,數值,單位,備註\n"
    "順天府,萬曆十五年,倉糧,1200,石,官石口徑\n"
    "蘇州,崇禎二年,田土,850,畝,官田\n"
    "西安府,萬曆十年,銀價,300,兩,庫平\n"
    "開封府,崇禎三年,糴价,90,古怪單位,無對應換算規則\n"
)


def ming_table_path() -> Path:
    target = REPO / ".scratch" / "ui-verify" / "明代倉糧田土表.csv"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(MING_CSV, encoding="utf-8", newline="\n")
    return target


def wait_health(client: httpx.Client, seconds: int = 90) -> dict:
    deadline = time.time() + seconds
    last = None
    while time.time() < deadline:
        try:
            answer = client.get("/health", timeout=10)
            if answer.status_code == 200:
                return answer.json()
            last = f"{answer.status_code} {answer.text[:200]}"
        except Exception as exc:
            last = f"{type(exc).__name__}: {exc}"
        time.sleep(1.5)
    raise SystemExit(f"backend never became healthy: {last}")


def main() -> int:
    workspace_root = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    with httpx.Client(base_url=BASE, timeout=600) as client:
        health = wait_health(client)
        print("health:", health)
        status = client.get("/api/storage/status").json()
        print("storage:", status.get("state"), status.get("problems") or status.get("reason"))
        if status.get("state") != "READY":
            if workspace_root is None:
                raise SystemExit("workspace is not READY and no root was given as argv[1]")
            initialized = client.post("/api/workspace/initialize",
                                      json={"root": str(workspace_root)})
            if initialized.status_code != 200:
                raise SystemExit(f"initialize failed: {initialized.status_code} {initialized.text[:300]}")
            print("initialized:", initialized.json().get("state"),
                  initialized.json().get("workspace_id"))
        health = client.get("/health", timeout=20).json()
        print("storage after init:", client.get("/api/storage/status").json().get("state"))
        seeded = []
        for kind, path, title in ITEMS:
            if path is None and title == "明代倉糧與田土表":
                path = ming_table_path()
            if path is None or not path.exists():
                print("MISSING", path)
                continue
            answer = client.post("/api/sources/import", json={
                "path": str(path), "title": title, "local_only": True,
                "provenance": {"method": "UI_SEED_SCRIPT", "file": path.name}})
            if answer.status_code != 200:
                print("IMPORT FAILED", title, answer.status_code, answer.text[:300])
                continue
            imported = answer.json()
            endpoint = "/api/pipeline/narrative" if kind == "narrative" \
                else "/api/pipeline/structured"
            # full chain on purpose: with only five stages the workspace has no events,
            # fact candidates or conflict groups, so those detail pages were never opened
            body = {"source_version_id": imported["source_version_id"]}
            run = client.post(endpoint, json=body)
            outcome = run.json() if run.status_code == 200 else {"error": run.text[:300]}
            seeded.append({"kind": kind, "title": title, "imported": imported, "pipeline": outcome})
            print(f"{title}: {imported['source_version_id']} -> job={outcome.get('job_id')} "
                  f"status={outcome.get('status')}")
        reader = client.get("/api/sources", params={"limit": 20}).json()
        summary = {"seeded": seeded, "sources": reader,
                   "derived": client.get("/api/derived/status").json()}
        out = REPO / ".scratch" / "ui-verify" / "seeded.json"
        out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        print("wrote", out)
        print("derived layers:", [(row["kind"], row["record_count"], row["stale"])
                                  for row in summary["derived"]["layers"]])
    return 0


if __name__ == "__main__":
    sys.exit(main())
