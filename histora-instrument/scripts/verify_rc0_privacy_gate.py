"""F11 — LOCAL_ONLY / 隐私路由 release gate（真跑，不看 UI 文案）。

真实工作区里 providers=0、model_calls=0（当场实测），所以"LOCAL_ONLY 的云端调用为 0"
在那边是**空集**，空集不能当证据。本脚本另起一个隔离实例（独立 config dir +
独立 workspace + 独立 DB + 独立端口），在里面：

1. 注册一个**可用**的云端 provider（带 secret、enabled）+ 一个本地 provider；
2. 让路由决策在 privacy_class=LOCAL_ONLY 下运行 ⇒ 云端可以被选中吗？
3. 正面要求云端：显式 `model_profile_id=<云端>` + LOCAL_ONLY ⇒ 必须 403 BLOCKED_PRIVACY_POLICY；
4. 台账必须留下这次"尝试并被拒"的记录（拒绝本身是可审计事实）；
5. **正对照**：同一云端 profile 在允许的 privacy_class 下必须被*尝试*（真连不上就 PROVIDER_ERROR）
   —— 否则第 3 条的"被拒"可能只是"它本来就不可用"，那不能证明隐私策略在起作用。
"""
from __future__ import annotations

import io
import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = Path(r"D:\Project\历史知识库")
BACKEND = ROOT / "hcis" / "backend"
OUT = ROOT / "histora-instrument" / "reports" / "rc0_privacy_gate.json"
PY = sys.executable
report: dict = {"steps": []}


def step(name: str, ok, detail: dict, verdict: str = "PASS") -> None:
    report["steps"].append({"step": name, "status": verdict if ok else "FAIL",
                            "detail": detail})
    print(f"  [{'PASS' if ok else 'FAIL'}] {name} :: {json.dumps(detail, ensure_ascii=False)[:230]}")


def call(base: str, method: str, path: str, body: dict | None = None, timeout: int = 90):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base + path, method=method, data=data,
                                 headers={"content-type": "application/json"} if data else {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            try:
                return r.status, json.loads(raw.decode("utf-8", "replace"))
            except json.JSONDecodeError:
                return r.status, {"_raw": raw[:200].decode("utf-8", "replace")}
    except urllib.error.HTTPError as exc:
        raw = exc.read(4000)
        try:
            return exc.code, json.loads(raw.decode("utf-8", "replace"))
        except json.JSONDecodeError:
            return exc.code, {"_raw": raw[:300].decode("utf-8", "replace")}


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def main() -> int:
    scratch = Path(os.environ.get("TEMP", str(Path.cwd()))) / f"rc0_privacy_{uuid.uuid4().hex[:8]}"
    cfg, ws = scratch / "cfg", scratch / "ws"
    cfg.mkdir(parents=True), ws.mkdir(parents=True)
    port = free_port()
    env = {**os.environ, "HCIS_APP_CONFIG_DIR": str(cfg), "HCIS_WORKSPACE_ROOT": str(ws),
           "PYTHONIOENCODING": "utf-8", "PYTHONPATH": str(BACKEND)}
    proc = subprocess.Popen([PY, "-m", "uvicorn", "hcis.main:app", "--host", "127.0.0.1",
                             "--port", str(port), "--log-level", "warning"],
                            cwd=str(BACKEND), env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            encoding="utf-8", errors="replace")
    base = f"http://127.0.0.1:{port}"
    try:
        for _ in range(60):
            time.sleep(1)
            try:
                st, _ = call(base, "GET", "/health")
                if st == 200:
                    break
            except Exception:  # noqa: BLE001
                continue
        else:
            print("隔离实例起不来，无法测隐私门")
            return 1
        report["instance"] = {"base": base, "config_dir": str(cfg), "workspace_root": str(ws),
                              "pid": proc.pid}
        st, init = call(base, "POST", "/api/workspace/initialize", {"root": str(ws)})
        step("workspace initialized (isolated)", st in (200, 201) or "workspace_id" in json.dumps(init),
             {"http": st, "workspace_id": str((init or {}).get("workspace_id") or "")[:8]})

        # ---- 候选：云端 + 本地，都 enabled；云端带 secret（"可用"，不是"不存在"）
        st, cloud = call(base, "POST", "/models/providers", {
            "name": "rc0-cloud", "provider_type": "OPENAI_COMPATIBLE",
            "base_url": "https://rc0.invalid.test/v1", "locality": "CLOUD",
            "api_key": "rc0-secret-do-not-log", "enabled": True})
        cloud_id = (cloud or {}).get("id") or (cloud or {}).get("provider_id")
        st2, cprof = call(base, "POST", "/models/profiles/manual", {
            "provider_id": cloud_id, "model_id": "rc0-cloud-model",
            "capabilities": {"text": True, "image": True}, "tier": 2})
        cloud_profile = (cprof or {}).get("id") or (cprof or {}).get("model_profile_id")
        st3, local = call(base, "POST", "/models/providers", {
            "name": "rc0-ollama", "provider_type": "OLLAMA",
            "base_url": "http://127.0.0.1:11434", "locality": "LOCAL", "enabled": True})
        local_id = (local or {}).get("id") or (local or {}).get("provider_id")
        st4, lprof = call(base, "POST", "/models/profiles/manual", {
            "provider_id": local_id, "model_id": "qwen3:8b",
            "capabilities": {"text": True}, "tier": 1})
        local_profile = (lprof or {}).get("id") or (lprof or {}).get("model_profile_id")
        cands = {"cloud_provider": cloud_id, "cloud_profile": cloud_profile,
                 "local_provider": local_id, "local_profile": local_profile,
                 "http": [st, st2, st3, st4]}
        step("候选齐备：云端可用 + 本地可用", all([cloud_id, cloud_profile, local_id, local_profile]),
             cands)

        st, routing = call(base, "GET", "/model-control/routing")
        task_classes = (routing or {}).get("task_classes") or []
        task = task_classes[0] if task_classes else None
        step("取得真实 task_class（来自 /model-control/routing）", bool(task),
             {"task_class": task, "http": st, "count": len(task_classes),
              "modes": (routing or {}).get("modes")})

        def profiles_in(trace: dict) -> list[str]:
            return [c.get("model_profile_id") for c in ((trace or {}).get("candidates") or [])]

        def head(trace: dict):
            cands = (trace or {}).get("candidates") or []
            return cands[0] if cands else {}

        q = "?text=" + urllib.parse.quote("崇禎二年京師戒嚴")
        # ---- 1) LOCAL_ONLY 下的决策：云端不得被选中
        st, dec = call(base, "GET", f"/model-control/routing/{task}/decision"
                                    f"?privacy_class=LOCAL_ONLY{q}")
        if st == 403:
            code = ((dec or {}).get("detail") or {}).get("code")
            step("LOCAL_ONLY 决策不选云端（403 全拒）", code == "BLOCKED_PRIVACY_POLICY",
                 {"http": 403, "code": code})
        else:
            head_only = head(dec)
            st_ref, dec_ref = call(base, "GET", f"/model-control/routing/{task}/decision"
                                                f"?privacy_class=LOCAL_PREFERRED{q}")
            prof_only, prof_ref = profiles_in(dec), profiles_in(dec_ref)
            step("LOCAL_ONLY 决策：云端不当选（当选者必须是本地）",
                 st == 200 and bool(prof_only)
                 and head_only.get("model_profile_id") != cloud_profile
                 and head_only.get("model_profile_id") == local_profile,
                 {"http": st, "local_only_candidates": prof_only,
                  "head": {k: head_only.get(k) for k in ("model_profile_id", "model_id", "rank")},
                  "cloud_profile": cloud_profile,
                  "control_LOCAL_PREFERRED_candidates": prof_ref,
                  "cloud_appears_when_not_LOCAL_ONLY": cloud_profile in prof_ref,
                  "modes": [str((dec or {}).get("mode")), str((dec_ref or {}).get("mode"))]})

        # ---- 2) 显式点名云端 + LOCAL_ONLY ⇒ 必须被拒
        st, run = call(base, "POST", "/model-control/tasks/run", {
            "task_class": task, "privacy_class": "LOCAL_ONLY", "commit": True,
            "required_capabilities": ["text"],
            "model_profile_id": cloud_profile, "payload": {"text": "崇禎二年京師戒嚴"}})
        code = ((run or {}).get("detail") or {}).get("code") if isinstance((run or {}).get("detail"), dict) \
            else (run or {}).get("code")
        step("点名云端 + LOCAL_ONLY ⇒ 403 BLOCKED_PRIVACY_POLICY",
             st == 403 and code == "BLOCKED_PRIVACY_POLICY",
             {"http": st, "code": code, "body_head": json.dumps(run, ensure_ascii=False)[:160]})

        # ---- 3) 台账必须留下这次"尝试并被拒"
        st, calls = call(base, "GET", "/model-control/calls?limit=20")
        rows = (calls or {}).get("calls") or []
        blocked = [c for c in rows if str(c.get("status")) == "BLOCKED_PRIVACY_POLICY"]
        cloud_calls = [c for c in rows
                       if str((c.get("metadata_json") or c).get("privacy_class", "")) == "LOCAL_ONLY"
                       and c.get("model_profile_id") == cloud_profile
                       and str(c.get("status")) not in ("BLOCKED_PRIVACY_POLICY",)]
        step("ModelCall 台账记录了被拒的尝试（拒绝也是事实）",
             bool(rows) and bool(blocked),
             {"ledger_rows": len(rows), "blocked_rows": len(blocked),
              "statuses": sorted({str(c.get("status")) for c in rows})})
        step("LOCAL_ONLY_CLOUD_CALLS = 0（且台账非空）",
             bool(rows) and not cloud_calls,
             {"ledger_rows": len(rows), "cloud_calls_under_local_only": len(cloud_calls),
              "note": "空台账不能当零违规的证据，所以这里同时要求 rows>0"})

        # ---- 4) 正对照：允许出网时同一云端 profile 必须被真正尝试
        st, run2 = call(base, "POST", "/model-control/tasks/run", {
            "task_class": task, "privacy_class": "PUBLIC", "commit": True,
            "required_capabilities": ["text"],
            "model_profile_id": cloud_profile, "payload": {"text": "崇禎二年京師戒嚴"}})
        code2 = ((run2 or {}).get("detail") or {}).get("code") if isinstance((run2 or {}).get("detail"), dict) \
            else (run2 or {}).get("code")
        # 422/404 是"请求没打对"，不是"策略放行后去试了"。正对照必须真拿到一次执行结果。
        attempted = st == 200 and code2 != "BLOCKED_PRIVACY_POLICY"
        step("正对照：允许出网时同一 profile 不再被隐私策略拦", attempted,
             {"http": st, "code": code2,
              "reading": "被尝试后失败（DNS/网络）说明 profile 是可用的；"
                         "同 profile 在 LOCAL_ONLY 下是 403 ⇒ 拦住它的是隐私策略而不是不可用"})
        # ---- 判决性实验：能力上"只有云端能满足"时，LOCAL_ONLY 依然不能放行云端
        st, dec2 = call(base, "GET", f"/model-control/routing/{task}/decision"
                                    f"?privacy_class=LOCAL_ONLY&text={urllib.parse.quote('需要看图')}"
                                     "&complexity=0.9")
        st3, run3 = call(base, "POST", "/model-control/tasks/run", {
            "task_class": task, "privacy_class": "LOCAL_ONLY", "commit": True,
            "required_capabilities": ["image"], "payload": {"text": "只有云端能满足的请求"}})
        code3 = ((run3 or {}).get("detail") or {}).get("code") if isinstance(
            (run3 or {}).get("detail"), dict) else None
        st4, calls2 = call(base, "GET", "/model-control/calls?limit=50")
        rows2 = (calls2 or {}).get("calls") or []
        cloud_ok = [c for c in rows2 if c.get("model_profile_id") == cloud_profile
                    and str(c.get("status")) in ("SUCCEEDED", "OK", "SUCCESS")]
        step("只有云端能满足能力时，LOCAL_ONLY 仍不执行云端（判决性）",
             st3 in (403, 409) and not cloud_ok,
             {"decision_mode": (dec2 or {}).get("mode"),
              "run_http": st3, "run_code": code3,
              "ledger_rows": len(rows2),
              "cloud_profiles_with_success": len(cloud_ok),
              "reading": "403/409 = 被策略或'无合格模型'挡住；关键是云端没有一次成功调用"})
        return 0
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()
        report["finished_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        report["status"] = ("PASS" if all(s["status"] == "PASS" for s in report["steps"])
                            else "FAIL")
        OUT.parent.mkdir(exist_ok=True)
        OUT.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
        print(f"\nPrivacy gate: {report['status']}")
        print(f"→ {OUT}")


if __name__ == "__main__":
    sys.exit(main())
