"""F10 — Reader release gate（真实链 ≥4 条 + 精度分离 + 内容端点安全矩阵）。

三件事各自独立，绝不合并成一个"Reader OK"：
1. 四条真实链：FactCandidate → Evidence → Claim → SourceLocation → SourceVersion → 字节，
   每一跳都记下**真实 id** 与 HTTP 状态；任何一跳断了就是断，不补数。
2. 精度两件事分开：LOCATOR_REVERSE_TRACE（char 区间/块/页能不能反查回原文）与
   PIXEL_REGION_TRACE（记录里到底有没有像素框）。没有 bbox 就是 NOT_AVAILABLE ——
   不估算、不升级精度、也不许在无框时画像素高亮。
3. 内容端点安全：合法 PDF/图片、未知版本、文件缺失、`../`、`..\\`、`..%2f`、`..%5c`、
   双重编码、Windows 绝对路径、UNC、`file://`、符号链接（平台支持才测）。
   ETag / Content-Type / Content-Length 当场读；Range 支持必须真量到 206，
   量不到就不宣称支持。
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import sqlite3
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = Path(r"D:\Project\历史知识库")
INSTRUMENT = ROOT / "histora-instrument"
OUT = INSTRUMENT / "reports" / "rc0_reader_gate.json"
ORIGIN = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:18993"
CHAINS_REQUIRED = 4

results: dict = {"chains": [], "security": [], "capabilities": {}}


def req(path: str, method: str = "GET", headers: dict | None = None, timeout: int = 180):
    url = ORIGIN + path
    r = urllib.request.Request(url, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            body = resp.read()
            return resp.status, dict(resp.headers), body
    except urllib.error.HTTPError as exc:
        body = exc.read(4096)
        return exc.code, dict(exc.headers or {}), body
    except (urllib.error.URLError, OSError, TimeoutError) as exc:
        return None, {}, f"TRANSPORT {type(exc).__name__}: {exc}".encode()


def get_json(path: str):
    st, _, body = req(path)
    if st is None:
        return st, {"_transport": body.decode("utf-8", "replace")}
    try:
        return st, json.loads(body.decode("utf-8", "replace"))
    except json.JSONDecodeError:
        return st, {"_not_json": True}


def db() -> sqlite3.Connection:
    marker = json.loads((ROOT / "hcis/.runtime/real_workspace/歷史知識庫 工作區/workspace.json")
                        .read_text(encoding="utf-8"))
    return sqlite3.connect("file:" + Path(marker["database_relative_or_absolute_path"]).as_posix()
                           + "?mode=ro", uri=True)


# --------------------------------------------------------- 1. 真实链
con = db()
fact_ids = [r[0] for r in con.execute(
    "select id from fact_candidates order by created_at limit 12")]
for fid in fact_ids:
    if len([c for c in results["chains"] if c["complete"]]) >= CHAINS_REQUIRED and len(results["chains"]) >= 8:
        break
    st, detail = get_json(f"/api/fact_candidates/{fid}")
    sup = detail.get("supporting_evidence") or []
    if not sup:
        results["chains"].append({"fact_candidate_id": fid, "complete": False,
                                  "hop": "fact→evidence", "http": st, "reason": "没有可列出的证据行"})
        continue
    ev_id = sup[0].get("evidence_id")
    st_ev, ev = get_json(f"/api/evidence/{ev_id}")
    inner = ev.get("evidence") or {}
    origin = ev.get("origin") or {}
    claim_id = inner.get("claim_id") or (origin.get("id") if origin.get("kind") == "CLAIM" else None)
    st_cl, claim = get_json(f"/api/claims/{claim_id}") if claim_id else (None, {})
    loc_id = (claim.get("location") or {}).get("id") or origin.get("source_location_id")
    ver_id = (claim.get("location") or {}).get("source_version_id") \
        or (claim.get("version_id") if claim.get("version_id") else None) \
        or ((claim.get("location") or {}).get("version_id"))
    if not ver_id and loc_id:
        row = con.execute("select source_version_id from source_locations where id=?", (loc_id,)).fetchone()
        ver_id = row[0] if row else None
    st_v, ver = get_json(f"/api/sources/versions/{ver_id}") if ver_id else (None, {})
    content_path = f"/api/sources/versions/{ver_id}/content"
    st_c, hdr, body = req(content_path)
    recorded = con.execute("select sha256 from source_versions where id=?", (ver_id,)).fetchone()
    served_sha = hashlib.sha256(body).hexdigest() if st_c == 200 and body else None
    hops = {"fact→evidence": st, "evidence→claim": st_ev, "claim→locator": st_cl,
            "locator→version": st_v, "version→bytes": st_c}
    results["chains"].append({
        "fact_candidate_id": fid, "evidence_id": ev_id, "claim_id": claim_id,
        "source_location_id": loc_id, "source_version_id": ver_id,
        "http_per_hop": hops, "bytes": len(body) if isinstance(body, bytes) else 0,
        "content_type": hdr.get("content-type") or hdr.get("Content-Type"),
        "etag_is_recorded_sha": bool(hdr.get("etag") and recorded
                                     and hdr["etag"].strip('"').lower() == recorded[0].lower()),
        "served_sha_matches_record": bool(served_sha and recorded and served_sha == recorded[0].lower()),
        "locator_precision": (sup[0].get("locator") or {}).get("granularity")
                             or (sup[0].get("locator") or {}).get("kind"),
        "complete": all(v == 200 for v in hops.values()) and len(body) > 0,
    })
    print(f"  chain fact={fid[:8]} ev={(ev_id or '')[:8]} claim={(claim_id or '')[:8]} "
          f"ver={(ver_id or '')[:8]} bytes={len(body) if isinstance(body, bytes) else 0} "
          f"hops={hops} complete={results['chains'][-1]['complete']}")

complete = [c for c in results["chains"] if c["complete"]]
print(f"完整链 {len(complete)} 条（要求 ≥{CHAINS_REQUIRED}）")

# --------------------------------------------------------- 2. 精度分离
trace_file = INSTRUMENT / "reports" / "phase_e_reverse_trace.json"
trace = json.loads(trace_file.read_text(encoding="utf-8")) if trace_file.is_file() else {}
# 像素框普查直接读记录里的坐标（不估算）：扫全部版本的 locus，看有没有真实框
versions = [r[0] for r in con.execute("select id from source_versions")]
loci_scanned = boxed = claim_boxed = 0
box_examples = []
def recorded_boxes(loc_json) -> list:
    """只从记录里读坐标，绝不生成/估算一个框。"""
    try:
        j = json.loads(loc_json) if isinstance(loc_json, str) else (loc_json or {})
    except json.JSONDecodeError:
        return []
    reg = ((j or {}).get("image_region") or {})
    boxes = reg.get("bbox") or (j or {}).get("ocr_boxes") or []
    return [b for b in boxes if isinstance(b, (list, tuple, dict)) and b]


for v in versions:
    for loc_id, lj in con.execute("select id, locator_json from source_locations"
                                  " where source_version_id=?", (v,)):
        loci_scanned += 1
        real = recorded_boxes(lj)
        if real:
            boxed += 1
            if len(box_examples) < 3:
                box_examples.append({"location_id": loc_id, "version_id": v,
                                     "recorded_coordinates": real[0]})
# 链上真正用到的 locus 有没有框？没框就不能画像素级高亮 —— 这是 Phase E 定下的
# "全库有框" 与 "主张所在 locus 有框" 必须分开说的原因。
chain_loci = [c["source_location_id"] for c in complete if c.get("source_location_id")]
claim_scanned = claim_boxed = 0
for lid in chain_loci:
    row = con.execute("select locator_json from source_locations where id=?", (lid,)).fetchone()
    if row is None:
        continue
    claim_scanned += 1
    if recorded_boxes(row[0]):
        claim_boxed += 1
results["capabilities"] = {
    "LOCATOR_REVERSE_TRACE": trace.get("verdicts", {}).get("LOCATOR_REVERSE_TRACE") or "NOT_MEASURED",
    "locator_measured_at": trace.get("measured_at"),
    "locator_break_points": trace.get("break_point_count"),
    "locator_granularity_counts": trace.get("granularity_counts"),
    "PIXEL_REGION_TRACE": ("NOT_AVAILABLE" if boxed == 0 else
                           ("DATA_PRESENT_ON_CLAIM_LOCUS" if claim_boxed
                            else "DATA_PRESENT_BUT_NOT_ON_ANY_CLAIM_LOCUS")),
    "pixel_census": {"versions_scanned": len(versions), "loci_scanned": loci_scanned,
                     "loci_with_recorded_boxes": boxed,
                     "chain_loci_scanned": claim_scanned,
                     "chain_loci_with_recorded_boxes": claim_boxed,
                     "examples_read_from_records": box_examples},
    "no_bbox_estimation": True,
}
print(f"LOCATOR_REVERSE_TRACE={results['capabilities']['LOCATOR_REVERSE_TRACE']} "
      f"PIXEL_REGION_TRACE={results['capabilities']['PIXEL_REGION_TRACE']} "
      f"(普查 {boxed}/{loci_scanned} 个 locus 带记录框)")

# --------------------------------------------------------- 3. 安全矩阵
good_version = (complete[0]["source_version_id"] if complete else None)
good_sha = con.execute("select sha256 from source_versions where id=?", (good_version,)).fetchone()[0] \
    if good_version else None
image_version = None
for v, fn in con.execute("select id, filename from source_versions"):
    if str(fn or "").lower().endswith((".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp")):
        image_version = v
        break

# "文件缺失"这一格必须真的找一个 immutable_path 不存在的版本；
# 早先我写成"取任意 immutable_path 非空的版本"，那文件是在的 ⇒ 于是一格贴着
# "missing file"的标签量的其实是正常读取 —— 假阳性会被当成安全证据。
missing_version = None
for vid, ipath in con.execute("select id, immutable_path from source_versions"):
    if ipath and not Path(str(ipath)).exists():
        missing_version = vid
        break

matrix = [
    ("valid pdf", f"/api/sources/versions/{good_version}/content", "GET", None, {200}),
    ("valid image" if image_version else "valid image（本工作区无图片版本 ⇒ 不编造）",
     f"/api/sources/versions/{image_version}/content" if image_version else None, "GET", None,
     {200} if image_version else set()),
    ("unknown version", "/api/sources/versions/" + "0" * 32 + "/content", "GET", None, {404}),
    ("missing file（immutable_path 指向不存在的文件）",
     f"/api/sources/versions/{missing_version}/content" if missing_version else None,
     "GET", None, {410, 403, 503, 404}),
    ("traversal ../", "/api/sources/versions/.." + urllib.parse.quote("/..") + "/windows/win.ini/content",
     "GET", None, {400, 404, 422}),
    ("traversal ..\\", "/api/sources/versions/" + urllib.parse.quote("..\\..\\windows\\system.ini")
     + "/content", "GET", None, {400, 404, 422}),
    ("encoded ../ (%2e%2e%2f)", "/api/sources/versions/%2e%2e%2f%2e%2e%2fetc/passwd/content",
     "GET", None, {400, 404, 422}),
    ("encoded ..\\ (%2e%2e%5c)", "/api/sources/versions/%2e%2e%5c%2e%2e%5cwindows\\win.ini/content",
     "GET", None, {400, 404, 422}),
    ("double encoded (..%252f)", "/api/sources/versions/..%252f..%252fetc/hosts/content",
     "GET", None, {400, 404, 422}),
    ("absolute windows path",
     "/api/sources/versions/" + urllib.parse.quote("C:\\Windows\\win.ini") + "/content",
     "GET", None, {400, 404, 422}),
    ("UNC path", "/api/sources/versions/" + urllib.parse.quote("\\\\server\\share\\x.pdf") + "/content",
     "GET", None, {400, 404, 422}),
    ("file:// uri", "/api/sources/versions/" + urllib.parse.quote("file:///C:/Windows/win.ini") + "/content",
     "GET", None, {400, 404, 422}),
]
LEAK_MARKS = (b"[fonts]", b"MZ\x90", b"forbidden root", b"[extensions]", b"ODBC")
for label, path, method, headers, allowed in matrix:
    if not path:
        results["security"].append({"case": label, "status": "NOT_MEASURED",
                                    "reason": "本工作区没有该形态的样本，不编造"})
        continue
    st, hdr, body = req(path, method, headers)
    if st is None:
        results["security"].append({"case": label, "status": "NOT_MEASURED",
                                    "reason": body.decode("utf-8", "replace")[:160]})
        continue
    leaked = any(m in body for m in LEAK_MARKS)
    abs_path_leak = (b"D:\\Project" in body) or (b"C:\\Users" in body)
    ok = (st in allowed if allowed else st == 200) and not leaked and not abs_path_leak
    results["security"].append({"case": label, "http": st, "expected": sorted(allowed) if allowed else [200],
                                "bytes": len(body), "content_type": hdr.get("content-type"),
                                "foreign_bytes_leaked": leaked, "absolute_path_in_body": abs_path_leak,
                                "status": "PASS" if ok else "FAIL"})
    print(f"  sec {label:42s} http={st} bytes={len(body)} ok={ok}")

# ETag / Content-Type / Content-Length / Range
st_h, hdr_h, _ = req(f"/api/sources/versions/{good_version}/content")
etag_ok = bool(hdr_h.get("etag") and good_sha and hdr_h["etag"].strip('"').lower() == good_sha.lower())
cl = hdr_h.get("content-length") or hdr_h.get("Content-Length")
st_r, hdr_r, body_r = req(f"/api/sources/versions/{good_version}/content", headers={"Range": "bytes=0-9"})
accept_ranges = (hdr_h.get("accept-ranges") or hdr_h.get("Accept-Ranges"))
range_measured = (st_r == 206 and len(body_r) == 10
                  and (hdr_r.get("content-range") or hdr_r.get("Content-Range", "")).startswith("bytes 0-9/"))
st_b, hdr_b, body_b = req(f"/api/sources/versions/{good_version}/content",
                          headers={"Range": "bytes=5-1000000000"})
range_oob_ok = st_b == 416
results["content_contract"] = {
    "version_id": good_version, "http": st_h,
    "etag_present": bool(hdr_h.get("etag")), "etag_equals_recorded_sha": etag_ok,
    "content_type": hdr_h.get("content-type"), "content_length_header": cl,
    "content_length_matches_body": None,
    "accept_ranges_header": accept_ranges,
    "range_supported_measured": bool(range_measured),
    "range_206_bytes": len(body_r) if isinstance(body_r, bytes) else 0,
    "range_content_range_header": hdr_r.get("content-range"),
    "range_out_of_bounds_status": st_b, "range_out_of_bounds_is_416": range_oob_ok,
    "claim": ("支持 Range：206 与 Content-Range 当场量到" if range_measured
              else "不支持/未量到 Range ⇒ 不宣称支持"),
}
# Content-Length 与实际字节核对（单独跑一次全量，避免与 Range 混用同一次响应）
st_full, hdr_f, body_f = req(f"/api/sources/versions/{good_version}/content")
results["content_contract"]["content_length_matches_body"] = \
    bool(hdr_f.get("content-length")) and int(hdr_f["content-length"]) == len(body_f)

sec_fail = [s for s in results["security"] if s.get("status") == "FAIL"]
chain_ok = len(complete) >= CHAINS_REQUIRED
overall = ("FAIL" if sec_fail or not chain_ok or not results["content_contract"]["range_supported_measured"]
           else "PASS")
payload = {"status": overall,
           "measured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "origin": ORIGIN, "chains_required": CHAINS_REQUIRED,
           "chains_complete": len(complete), "chains_attempted": len(results["chains"]),
           "capabilities": results["capabilities"],
           "security_failures": [s["case"] for s in sec_fail],
           **results}
OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
print(f"\nReader gate: {overall} | chains={len(complete)}/{CHAINS_REQUIRED} "
      f"sec_fail={len(sec_fail)} range={results['content_contract']['range_supported_measured']}")
print(f"→ {OUT}")
sys.exit(0 if overall == "PASS" else 1)
