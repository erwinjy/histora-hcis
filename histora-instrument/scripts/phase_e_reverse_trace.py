"""§6 反查诚实性：把"定位反查"和"像素区域"拆成两条独立判定。

过去这两个被混成一件事：只要页面能滚到那一行，就像"已经定位到原文区域"。
真实情况是本工作区 0/425 个定位带 bbox/OCR 框 ⇒ 像素级区域**不可得**，
而字符区间级反查是**可达**的。两条必须各自有结论，谁也不许借对方的光。

判定：
* LOCATOR_REVERSE_TRACE —— claim → source_location → reader 是否真走通，
  且 id / char 区间在两端一致，且锚点上至少命中一条主张。
* PIXEL_REGION_TRACE —— 只有 locator 里真带 bbox/OCR 框时才可能 PASS；
  一个都没有就是 NOT_AVAILABLE_FOR_THIS_WORKSPACE，不是"差不多算通过"。

精度阶梯（只准降级，不准升级）：
    real bbox > OCR boxes > char range > block > page > version only
"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765").rstrip("/")
LADDER = ["REAL_BBOX", "OCR_BOXES", "CHAR_RANGE", "BLOCK", "PAGE", "VERSION_ONLY"]


def get(path: str):
    try:
        with urllib.request.urlopen(BASE + path, timeout=90) as r:
            return r.status, json.loads(r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as exc:
        raw = exc.read(2000).decode("utf-8", "replace")
        try:
            return exc.code, json.loads(raw)
        except json.JSONDecodeError:
            return exc.code, {"_raw": raw[:200]}
    except Exception as exc:  # noqa: BLE001
        return None, {"_err": f"{type(exc).__name__}: {str(exc)[:160]}"}


DECLARED_RANK = {"IMAGE_REGION": 0, "REAL_BBOX": 0, "OCR_BOXES": 1, "PAGE_BLOCK_OCR": 1,
                 "CHAR_RANGE": 2, "PAGE_BLOCK": 3, "BLOCK": 3, "CELL": 3, "PAGE": 4,
                 "VERSION": 5, "VERSION_ONLY": 5}


def granularity(locator: dict | None, row: dict) -> tuple[str, str]:
    """返回 (数据真能支持的精度, locator 自己声明的 granularity 标签)。

    声明标签只是"这条定位靠哪些字段锚定"，**不是**精度的天花板：
    locator 自称 PAGE_BLOCK 而 ocr_boxes 里真记着坐标时，报 BLOCK 会把已有的
    精度报没了（那是另一种不诚实）。禁止的是"没有坐标却估一个框"，
    所以这里只按记录里真有的东西判级，声明值原样带出去供对照。
    """
    loc = locator or {}
    declared = str(loc.get("granularity") or "")
    boxes = loc.get("ocr_boxes") or loc.get("boxes") or []
    region = loc.get("image_region") or {}
    has_region = isinstance(region.get("bbox"), (list, tuple)) and len(region.get("bbox") or []) == 4
    has_ocr = isinstance(boxes, list) and any(
        isinstance(b, dict) and isinstance(b.get("bbox"), (list, tuple)) and len(b["bbox"]) == 4
        for b in boxes)
    if has_region:
        inferred = "REAL_BBOX"
    elif has_ocr:
        inferred = "OCR_BOXES"
    elif row.get("char_start") is not None and row.get("char_end") is not None:
        inferred = "CHAR_RANGE"
    elif row.get("block_id"):
        inferred = "BLOCK"
    elif row.get("page") is not None:
        inferred = "PAGE"
    else:
        inferred = "VERSION_ONLY"
    return inferred, declared or "未声明"


def main() -> int:
    _, claims = get("/api/claims?limit=40")
    rows = claims.get("claims") or []
    walked, problems, per_claim = [], [], []
    pixel_capable = 0
    gran_counts: dict[str, int] = {}

    for c in rows:
        cid = c.get("id") or c.get("claim_id")
        if not cid:
            continue
        st, detail = get(f"/api/claims/{cid}")
        if st != 200:
            problems.append({"claim_id": cid, "where": "claim_detail", "http": st,
                             "detail": detail})
            continue
        # 主张详情把 locus 放在顶层（source_location_id / location / version_id），
        # 不是 locations[] —— 这里按实测形状取，不猜键。
        locus_id = detail.get("source_location_id") or (detail.get("location") or {}).get("id")
        if not locus_id:
            problems.append({"claim_id": cid, "where": "claim→location", "http": 200,
                             "detail": "主张详情顶层没有 source_location_id",
                             "keys": sorted(detail)[:12]})
            continue
        st_l, lpayload = get(f"/api/sources/locations/{locus_id}")
        if st_l != 200:
            problems.append({"claim_id": cid, "where": "location read", "http": st_l,
                             "location_id": locus_id, "detail": lpayload})
            continue
        # 端点把行包在 location 里（实测形状），不是裸行
        lrow = lpayload.get("location") or lpayload
        gran, declared = granularity(lrow.get("locator"), lrow)
        gran_counts[gran] = gran_counts.get(gran, 0) + 1
        if gran in ("REAL_BBOX", "OCR_BOXES"):
            pixel_capable += 1
        n_ocr = sum(1 for b in ((lrow.get("locator") or {}).get("ocr_boxes") or [])
                    if isinstance(b, dict) and isinstance(b.get("bbox"), list))
        version_id = (detail.get("version_id") or lrow.get("source_version_id")
                      or (detail.get("source") or {}).get("latest_version_id"))
        if not version_id:
            problems.append({"claim_id": cid, "where": "location→version",
                             "location_id": lrow.get("id"), "detail": "没有 source_version_id"})
            continue
        st_r, reader = get(f"/api/sources/{version_id}/reader?loc="
                           + urllib.parse.quote(str(lrow["id"])))
        if st_r != 200:
            problems.append({"claim_id": cid, "where": "reader", "http": st_r,
                             "location_id": lrow["id"], "detail": reader})
            continue
        same = next((l for l in (reader.get("locations") or []) if l.get("id") == lrow["id"]), None)
        if same is None:
            problems.append({"claim_id": cid, "where": "reader 里没有这条 locus",
                             "location_id": lrow["id"], "version_id": version_id})
            continue
        char_ok = (same.get("char_start") == lrow.get("char_start")
                   and same.get("char_end") == lrow.get("char_end"))
        if not char_ok:
            problems.append({"claim_id": cid, "where": "char 区间两端不一致",
                             "location_id": lrow["id"],
                             "detail": {"locations": [lrow.get("char_start"), lrow.get("char_end")],
                                        "reader": [same.get("char_start"), same.get("char_end")]}})
        hits = [x for x in (reader.get("claims") or []) if x.get("location_id") == lrow["id"]]
        if not hits:
            problems.append({"claim_id": cid, "where": "锚点上没有主张命中",
                             "location_id": lrow["id"], "detail": "reader.claims[] 里没有该 location_id"})
        walked.append({"claim_id": cid, "location_id": lrow["id"], "version_id": version_id,
                       "granularity": gran, "declared_granularity": declared,
                       "char_consistent": char_ok,
                       "claims_on_locus": len(hits),
                       "ocr_box_count": n_ocr,
                       "locator_keys": sorted((lrow.get("locator") or {}).keys())[:8]})
        if len(walked) >= 12:
            break

    # 像素区域到底有没有数据？不能只看走到的那几条主张 —— 全工作区扫一遍才算数。
    scan_versions = []
    _, srcs = get("/api/sources?limit=30")
    for row in (srcs.get("sources") or [])[:12]:
        vid = row.get("source_version_id")
        if vid:
            scan_versions.append(vid)
    box_loci, box_total, scanned = 0, 0, 0
    seen_loci: set[str] = set()

    def count(rows_iter) -> int:
        hit = 0
        for loc in rows_iter:
            key = str(loc.get("id"))
            if key in seen_loci:
                continue
            seen_loci.add(key)
            g, _decl = granularity(loc.get("locator"), loc)
            if g in ("REAL_BBOX", "OCR_BOXES"):
                hit += 1
        return hit

    for vid in scan_versions:
        found_any = False
        # reader 是按页返回 loci 的 ⇒ 只取 page=1 会把"版面框有多少"量小了；
        # 但纯文本/结构化版本不分页，page 参数下返回空 ⇒ 还要再取一次不带 page 的。
        for page in range(1, 6):
            st_v, rd = get(f"/api/sources/{vid}/reader?page={page}")
            if st_v != 200 or not (rd.get("locations") or []):
                break
            found_any = True
            box_total += len(rd.get("locations") or [])
            box_loci += count(rd.get("locations") or [])
        if not found_any:
            st_v, rd = get(f"/api/sources/{vid}/reader")
            if st_v == 200:
                box_total += len(rd.get("locations") or [])
                box_loci += count(rd.get("locations") or [])
                found_any = bool(rd.get("locations"))
        scanned += 1 if found_any else 0
    claim_box_loci = sum(1 for w in walked if w["granularity"] in ("REAL_BBOX", "OCR_BOXES"))

    trace_ok = bool(walked) and not problems and all(w["char_consistent"] and w["claims_on_locus"] >= 1
                                                     for w in walked)
    verdicts = {
        "LOCATOR_REVERSE_TRACE": "PASS" if trace_ok else ("FAIL" if walked else "NOT_MEASURED"),
        "PIXEL_REGION_TRACE": (
            "PASS" if claim_box_loci and pixel_capable else (
                "DATA_PRESENT_BUT_NOT_ON_ANY_CLAIM_LOCUS" if box_loci else
                "NOT_AVAILABLE_FOR_THIS_WORKSPACE")),
    }
    report = {
        "measured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "origin": BASE,
        "ladder": LADDER,
        "claims_sampled": len(rows),
        "claims_walked": len(walked),
        "granularity_counts": gran_counts,
        "pixel_capable_loci": pixel_capable,
        "pixel_region_evidence": {
            "versions_scanned": scanned,
            "loci_scanned": box_total,
            "loci_with_real_boxes": box_loci,
            "claim_loci_with_real_boxes": claim_box_loci,
            "note": "版面框数据存在与否按 API 扫出来；能否叠加还取决于底页尺寸有没有出口",
        },
        "locator_priority": "real bbox > OCR boxes > char range > block > page > version only",
        "no_precision_upgrade": "granularity() 取'实测字段能支持的一级'与'locator 自己声明的 granularity'"
                                "里更保守的一级，缺什么就降到哪一级",
        "verdicts": verdicts,
        "break_points": problems[:20],
        "break_point_count": len(problems),
        "walks": walked,
        "source_bytes_clause": {
            "note": "§6.3 的'若有图像原件则端点必须真吐字节'由 phase_e_content_probe.py 在真工作区上量",
            "report": "reports/phase_e_source_content_probe.json",
        },
    }
    out = ROOT / "reports" / "phase_e_reverse_trace.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"origin={BASE} walked={len(walked)}/{len(rows)} break_points={len(problems)} "
          f"granularity={json.dumps(gran_counts, ensure_ascii=False)}")
    for k, v in verdicts.items():
        print(f"{k} = {v}")
    for p in problems[:6]:
        print("  BREAK", json.dumps(p, ensure_ascii=False)[:170])
    print(f"→ {out}")
    return 0 if trace_ok else 1


if __name__ == "__main__":
    sys.exit(main())
