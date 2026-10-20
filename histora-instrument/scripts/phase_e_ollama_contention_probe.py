"""Measure how a live Ollama request's own load time depends on what is already resident.

The live gateway test asks the server for a checkpoint and the gateway has one timeout
for every candidate. If the reported load time is a function of other resident models,
the test's outcome is a function of what ran before it, which is what "fails in the
full suite, passes alone" has to be explained by.

Nothing here weakens or asserts anything: it only records what the server reports.
"""
from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = "http://127.0.0.1:11434"
BIG = "orcarouter/Qwen3.8-27B-Uncensored:q4_K_M"
MID = "qwen3:8b"
SMALL = "moondream:latest"


def post(path: str, payload: dict, timeout: int = 900) -> dict:
    request = urllib.request.Request(
        BASE + path, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = json.loads(response.read().decode())
            body["_wall_seconds"] = round(time.perf_counter() - started, 2)
            body["_http_status"] = response.status
            return body
    except urllib.error.HTTPError as exc:
        return {"_error": "HTTP_ERROR", "_status": exc.code,
                "_detail": exc.read().decode(errors="replace")[:400],
                "_wall_seconds": round(time.perf_counter() - started, 2)}
    except Exception as exc:  # transport level: timeout, reset, ...
        return {"_error": type(exc).__name__, "_detail": str(exc)[:400],
                "_wall_seconds": round(time.perf_counter() - started, 2)}


def resident() -> list[str]:
    with urllib.request.urlopen(BASE + "/api/ps", timeout=20) as response:
        return [m["name"] for m in json.loads(response.read().decode()).get("models") or []]


def chat(model: str, keep_alive: str) -> dict:
    return post("/api/chat", {"model": model, "messages": [{"role": "user", "content": "只回一個字：可"}],
                             "stream": False, "think": False,
                             "options": {"num_predict": 1}, "keep_alive": keep_alive})


def summarize(label: str, before: list[str], result: dict) -> dict:
    return {"case": label, "resident_before": before, "result_model": result.get("model"),
            "load_duration_s": round((result.get("load_duration") or 0) / 1e9, 2),
            "eval_count": (result.get("eval_count")),
            "content_chars": len(result.get("message", {}).get("content") or "")
                            if isinstance(result.get("message"), dict) else None,
            "error": result.get("_error"), "status": result.get("_status"),
            "detail": result.get("_detail"), "wall_seconds": result.get("_wall_seconds"),
            "resident_after": resident()}


def main() -> None:
    cases = []
    # C — server empty: the model can be loaded with nothing to evict
    post("/api/generate", {"model": BIG, "keep_alive": 0})
    post("/api/generate", {"model": MID, "keep_alive": 0})
    cases.append(summarize("cold_nothing_resident", resident(), chat(BIG, "10m")))

    # A — the two mid/small checkpoints the preceding live tests leave resident are held
    # while the same request is made: the server must evict before it can serve
    post("/api/generate", {"model": BIG, "keep_alive": 0})
    chat(SMALL, "10m")
    chat(MID, "10m")
    cases.append(summarize("after_predecessors_resident", resident(), chat(BIG, "10m")))

    # B — the same request the deterministic fix would make: the smallest reasoning
    # checkpoint, under the same residency conditions
    cases.append(summarize("smallest_reasoning_under_same_pressure", resident(), chat(MID, "10m")))

    post("/api/generate", {"model": BIG, "keep_alive": 0})
    post("/api/generate", {"model": MID, "keep_alive": 0})
    post("/api/generate", {"model": SMALL, "keep_alive": 0})
    print(json.dumps(cases, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
