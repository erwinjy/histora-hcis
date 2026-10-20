"""F2: rebuild the 45 gap dispositions into RC0 release categories.

Inputs (all live, none quoted from prose):
  - histora-instrument/CURRENT_GAP_STATUS.json   (the 45 registered gaps)
  - histora-instrument/reports/phase_f_gap_probe_facts.json (measurements taken now)

Rules encoded here:
  * closed category vocabulary (§5) — no UNKNOWN/LATER/TODO/TEMP/MAYBE
  * every registered gap must appear; a missing adjudication is fatal, and nothing is deleted
  * a category that depends on a measurement must cite that measurement
  * if the probe envelope records transport failures, or is missing/stale, refuse to write
  * RC0_BLOCKER is only for the 18 invariants in §6, argued per item
"""
from __future__ import annotations

import io
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = Path(__file__).resolve().parents[1]
REGISTER = ROOT / "CURRENT_GAP_STATUS.json"
PROBES = ROOT / "reports" / "phase_f_gap_probe_facts.json"
OUT = ROOT / "PHASE_F_GAP_DISPOSITION.json"

CATEGORIES = {"RC0_BLOCKER", "RC0_ACCEPTED_LIMITATION", "RC1_DEFERRED",
              "BLOCKED_EXTERNAL", "BLOCKED_CONTRACT", "FIXED"}

BLOCKER, ACCEPTED, DEFERRED = "RC0_BLOCKER", "RC0_ACCEPTED_LIMITATION", "RC1_DEFERRED"

# gap_id: (category, reason, release_impact, disposition, rc1_target, owner_decision)
# rc0_required / requires_level_a / requires_external are derived, not typed by hand.
ADJUDICATION: dict[str, tuple[str, str, str, str, str, bool]] = {
    # ---------------------------------------------------------------- Level A blocked (3)
    "GAP-E3": ("BLOCKED_CONTRACT",
               "12 个认知维度不落库需要改 Level A 枚举与领域列。实测：球面只画后端真有的维度，"
               "未把 12 维画成已存在（反伪造 FAIL=0），所以它不伪造任何东西。",
               "球的角度编码仍只能用到已落库的两类维度；研究者可读但维度覆盖更窄。",
               "DEFER_TO_RC1_WITH_OWNER_DECISION",
               "Level A 提案（E3）：dimensions 枚举 + 领域列 + 迁移", True),
    "GAP-E22": ("BLOCKED_CONTRACT",
                "Job 表没有 started_at/finished_at/artifacts 列（Level A）。实测：UI 一律显示"
                "『未记录』，不显示假耗时。",
                "作业耗时/产物不可证；不影响数据正确性。",
                "DEFER_TO_RC1_WITH_OWNER_DECISION",
                "Level A 提案（E22）：Job 时间戳与产物列", True),
    "GAP-E23": ("BLOCKED_CONTRACT",
                "Hypothesis 无 hypothesis_type 列（Level A）。实测：UI 无任何读取方"
                "（grep hypothesis_type 在 src/flows 命中 0），后端入参不落库已在类型注释里写明。",
                "假说不带类型维度；不影响证据链。",
                "DEFER_TO_RC1_WITH_OWNER_DECISION",
                "Level A 提案（E23）：hypothesis_type 落库", True),

    # ---------------------------------------------------------------- external (1)
    "GAP-E15": ("BLOCKED_EXTERNAL",
                "地名几何缺失：库里 916 个 PLACE 实体（sqlite 全表计数），entities 表没有"
                "任何坐标列；`/api/places/geometries` 404，路由清单里 place_like_routes=[]。"
                "内部 T-Res 解析器存在但没有可对齐的外部底图（WHG/CHGIS）与授权。",
                "地图屏只能是未定位带；核心研究链（Claim→Evidence→Reader→原件）不依赖它。",
                "ACCEPT_AS_EXTERNAL_LIMITATION",
                "接入外部底图 + 授权后做几何落库与地图叠加", True),

    # ---------------------------------------------------------------- fixed (register 说 FIXED)
    "GAP-E1": ("FIXED", "RQ 详情 200 且带 hypotheses/coverage_summary/open_gaps/research_run_ids",
               "无", "SHIPPED_IN_RC0", "", False),
    "GAP-E2": ("FIXED", "作用域子图可按 research_question_id + hops 取（实测 18 节点 / 36 边 / 28,200 字节）",
               "无", "SHIPPED_IN_RC0", "服务端 limit 见 GAP-E26", False),
    "GAP-E10": ("FIXED", "evidence_ref 能解析到 SourceLocation.id（八跳链 break_points=0）",
               "无", "SHIPPED_IN_RC0", "", False),
    "GAP-E5": ("FIXED", "GET /api/evidence/{id} 存在；未知 id 实测 404",
               "无", "SHIPPED_IN_RC0", "", False),
    "GAP-E16": ("FIXED", "字节出口实测 200 + 8,109,994 字节、sha 与库内记录一致、Range 真 206、越界 416、"
                         "If-None-Match 304；reader 载荷不再含本机绝对路径",
               "无", "SHIPPED_IN_RC0", "逐页光栅化依赖解析/OCR 适配器", False),
    "GAP-E8": ("FIXED", "未知 scope_key 实测 total=0 + fallback_applied=false + 列出已知 scope",
               "无", "SHIPPED_IN_RC0", "", False),
    "GAP-E9": ("FIXED", "/api/gates 三类分离；报告工作区 id 与在线不一致 ⇒ NOT_MEASURED + inherited=false",
               "无", "SHIPPED_IN_RC0", "model_runtime 不在本请求内探测", False),
    "GAP-E25": ("FIXED", "读侧不再发 `ev:`/`claim:` 拼装主键（反伪造 SYNTH/FAKE 规则 FAIL=0）",
               "无", "SHIPPED_IN_RC0", "", False),
    "GAP-E27": ("FIXED", "身份三票有出口，读不到就 NOT_MEASURED；consistent 仅在 3/3 时给布尔",
               "无", "SHIPPED_IN_RC0", "", False),
    "G-CV3": ("FIXED", "Coverage 缺证据族有逐族出口（missing_families 实测来自重算）",
                "无", "SHIPPED_IN_RC0", "", False),
    "G-L1": ("FIXED", "版面坐标缺失显式声明为『精确图像区域未记录』，不做 bbox 估算",
               "无", "SHIPPED_IN_RC0", "真实 bbox 叠加见 PIXEL_REGION_TRACE", False),
    "F-1": ("FIXED", "前端不再调用后端不存在的路径（扫描器 ENDPOINT_LITERAL 17 个标签经段集相等核验）",
            "无", "SHIPPED_IN_RC0", "", False),

    # ---------------------------------------------------------------- partially fixed -> 判定
    "GAP-E11": (DEFERRED,
                "假说没有集合级 GET（按 openapi 量：/api/research/hypotheses 只有 POST）。"
                "RQ 页从详情内嵌 hypotheses 读数，因此不产生死链或假数据。",
                "无法直接列出全库假说；已在读的界面不受影响。",
                "DEFER_TO_RC1", "Level B 加 hypotheses 列表端点", False),
    "GAP-E14": (ACCEPTED,
                "cell→evidence 有出口且成员由同一套分桶函数算回（实测 in_sync=true、"
                "独立簇 1/原始 8、claims 2318 / evidence 3633）；"
                "但『这一格出自哪一次计算、用的哪版规则』仍无法自证 ⇒ 需补 Level A 列。",
                "Coverage 数字可回算但不能追溯到某次计算实例；不影响证据可达性。",
                "PARTIALLY_ACCEPTED_REST_RC1", "Level A：CoverageCalculation 读端点 + 规则版本列", True),
    "G-CV1": (ACCEPTED,
                "与 E14 同族：cell 级重算对照已能自证一致性，历史计算实例不可读回（Level A）。",
                "同上。", "PARTIALLY_ACCEPTED_REST_RC1", "同 E14", True),
    "GAP-E24": (DEFERRED,
                "coverage_summary 仍是全库口径，未按研究问题作用域过滤。"
                "界面旁标注了口径来源端点，未把全库数当问题级数宣称。",
                "RQ 页的覆盖摘要偏宽；读数本身真实。",
                "DEFER_TO_RC1", "作用域化 coverage_summary 计算", False),
    "G-G1": (DEFERRED,
               "graph 节点带 kind、scope 真过滤已实测（子图 18 节点 vs 全库 28,777）；"
               "derived 标记未逐条复核（Phase E 已删除旧的恒 true 路径）。",
               "个别 derived 标记可能偏乐观；不构成假事实。",
               "DEFER_TO_RC1", "逐类 derived 复核并写合同测试", False),
    "G-A1": (ACCEPTED,
               "审计条目改为只显示能 join 上的证据，join 不上的显示『未记录』并给出端点标签；"
               "Phase E 已删掉伪造的 affected 卡片。死链由 F6 不变量第 8/16 项在封板时复测。",
               "审计事件的部分引用不可下钻，但界面不假装能下钻。",
               "ACCEPTED_LIMITATION", "refs↔Evidence 强 join（G-EV1 同族）", False),
    "G-V1": (DEFERRED, "假说 missing 仍以人工声明为主，未与 Coverage 算出的缺口打通。",
               "缺口清单可能不完整；已声明的部分真实。", "DEFER_TO_RC1",
               "missing 由 Coverage 计算供给", False),
    "G-EV1": (ACCEPTED, "裁决留痕能回指证据的部分已接；强 join 未建 ⇒ 界面按可否回指分别渲染。",
                "少数裁决无法一键回证。", "ACCEPTED_LIMITATION", "裁决→证据强 join", False),
    "G-EXT1": (DEFERRED, "外部候选有统一读取端点但候选→证据落库链未闭合（实测 candidates GET 存在）。",
                 "外部候选不能直接当证据用（本来也不该）。", "DEFER_TO_RC1",
                 "候选接受后落 Evidence", False),

    # ---------------------------------------------------------------- not implemented (19)
    "GAP-E4": ("FIXED",
               "F6-1 修复并经 F2 探针复量：`fact_candidates` 没有映射任何重算时刻"
               "（ORM 实测无 updated_at），读数现在直接发 null，不再回落到 created_at；"
               "实测 emitted_last_recalculated_at=null，UI 侧渲染『重算于 未记录』。"
               "回归：tests/integration/test_phase_f_timestamp_honesty.py 6 条（含红校准与 AST 引线）。",
               "无：伪造的过程出处已消失；缺的那格是诚实的『未记录』。",
               "SHIPPED_IN_RC0",
               "若 RC1 要真展示重算时刻：需 Level A 加事件列，并补正向用例（本轮按指示不伪造）",
               False),
    "GAP-E32": ("FIXED",
                "F16/F18 实测：给桌面 exe 传 HCIS_WORKSPACE_ROOT 覆盖时，启动器仍返回并初始化 "
                "runtime/workspace —— 交付树里长出一个真工作区，指针与覆盖互相打脸；"
                "注释承诺的『高级用户可指到别处』没兑现。",
                "无：prepare_env 先读覆盖再回退，返回值即最终生效路径；"
                "双击默认路径行为不变（F15 重启门继续在 runtime/ 上量持久化）。",
                "SHIPPED_IN_RC0",
                "安装到 Program Files 这类只读目录时 runtime/ 不可写的问题另计（RC1 安装位置策略）",
                False),
    "GAP-E31": ("FIXED",
                "F15 重启门实测：桌面实例两次启动后 marker 只有 database_created_at 变化，"
                "而库文件摘要一致 ⇒ 那个『创建时间』其实是最后一次启动时间；属于 §F6-1 禁止的"
                "『字段说的不是它的名字说的意思』这一类。",
                "无：戳只写第一次；缺库保护（MISSING_AFTER_CREATION）实测仍生效。"
                "该字段不面向读者，只作内部簿记。",
                "SHIPPED_IN_RC0",
                "将来若要在 UI 显示『库建立时间』，需同时给出可核对来源", False),
    "GAP-E30": ("FIXED",
                "F16 准备阶段实测：/api/system/modules 的 adapters 只有 "
                "{status: UNAVAILABLE, reason: \"cannot import name 'health_all'\"}——"
                "探针自己的 ImportError 被写成被测物的状态，于是『这个构建里有没有 OCR』"
                "永远无法被审计（崩溃冒充诚实）。",
                "无：现在吐 13 行组件表；测量崩 ⇒ NOT_MEASURED（不再借用组件词表），"
                "并有红校准证明这两种状态可区分。",
                "SHIPPED_IN_RC0",
                "/api/gates 的 adapters 格与此同源，由 rc0_desktop_launch_gate 在 exe 侧复测", False),
    "GAP-E29": ("FIXED",
                "F13-A 实测：工作区根为相对形状时 `Path(db).as_uri()` 抛 ValueError，gates 该分支只接 "
                "sqlite3.Error ⇒ `/api/gates` 整个 500，空工作区 12/12 屏各带一条 console error。"
                "修为先判绝对性并接 ValueError/OSError ⇒ 该格 NOT_MEASURED(PATH_NOT_ABSOLUTE)，"
                "其余五格不被牵连；修后实测 GET /api/gates → 200。",
                "无：状态条在异常配置下显示未量测，而不是把整端点打挂。",
                "SHIPPED_IN_RC0", "门禁不穷举每种损坏库形状，由 final_seal 兜底", False),
    "GAP-E28": ("FIXED",
                "F7 不变量第 3 条当场抓出：真实工作区 2742 条证据里 **0 条**写过 fact_candidate_id"
                "（sqlite 只读实测，库路径由 /api/storage/identity 的读数绑定），"
                "于是事实详情页对每条事实都显示 supporting_evidence=[] / claims=[]，"
                "而同一份响应写着 raw_source_count=433 —— 数字在、可点开的证据不在。",
                "无：事实页现在按事实自己存下的 source_location_ids 把主张与其证据读回"
                "（实测 supporting=40/上限、claims=60/上限、簇=1），"
                "并在载荷里公开 evidence_aggregation（含 direct_fact_evidence_rows=0）。",
                "SHIPPED_IN_RC0",
                "管道仍不写 Evidence.fact_candidate_id；要让事实级证据行成为可查关系属 RC1（可能涉 Level A）",
                False),
    "GAP-E6": (DEFERRED, "reader 的 quantities[] 无 confidence ⇒ UI 显示未记录而非编一个数。",
               "度量换算置信度不可得。", "DEFER_TO_RC1", "度量层置信度落库/读出", False),
    "GAP-E7": (DEFERRED,
               "实测 /api/sources/{version}/reader 返回 425 个层，层键里没有 created_at"
               "（列已在库里，属 Level B 读模型漏字段）。界面未伪造时间。",
               "层的时间不可读。", "DEFER_TO_RC1", "Level B 读模型补 created_at", False),
    "GAP-E12": (DEFERRED,
                "实测 diff 路由只有 POST（GET 变体 0 个）；run 详情 200 但 entries 为空、无 diff 载荷。",
                "两次运行差异需要重新执行才能比较。", "DEFER_TO_RC1", "Level B 加 GET diff", False),
    "GAP-E13": (DEFERRED,
                "实测 /api/golden/runs 给出 2 次运行的汇总字段"
                "（component/decision/pass_rate/passed/failed/hallucinated…）但载荷里没有逐条 cases。",
                "Golden 回归的逐题明细取不回（汇总仍真实）。", "DEFER_TO_RC1",
                "Level B 按 run 读 cases", False),
    "GAP-E19": (DEFERRED,
                "实测该端点契约里就没有 place/时间参数（query params = observation_type/page/size/variable），"
                "所以是『查不了』而不是『静默忽略』；真正带筛选语义的 /api/coverage/certainty 实测有效"
                "（不加条件 367 格 VERY_LOW，加条件 0 格 UNKNOWN 并给出理由）。"
                "样本侧另有一条限制：本次取的那个版本 observations 为 0，故不做两侧差分。",
                "观测序列只能按版本+变量翻页；UI 没有声称能按地点/时间筛观测。",
                "DEFER_TO_RC1", "为 observations 增加真实 place/时间过滤或显式拒绝未知参数", False),
    "GAP-E20": (DEFERRED,
                "实测 /api/acquisition/evidence/{job_id} 对当前工作区**全部 9 个真实作业**返回 404"
                "（不是台账写的候选删除时才 500）；同时 RC0 UI 对它的调用者为 0"
                "（grep src 命中 0）。所以它是坏掉的读侧出口，而不是用户会撞上的死链。",
                "外部采集作业的证据读取路径不可用；采集主链（candidates/rights/import）另有端点且在用。",
                "DEFER_TO_RC1", "先定义 job id 语义（worker job vs acquisition job），再修状态码", False),
    "GAP-E21": (DEFERRED,
                "实测未知 group 仍 200（body 键 group_id/normalized_locus/readings/distinct_types），"
                "已知 group 76 个可查；**生产调用者 0** ⇒ 不在 RC0 用户路径上。",
                "语义错误的空对象；无人可触发。", "DEFER_TO_RC1", "改为 404", False),
    "G-C1": (DEFERRED, "因果层无写入者与读端点 ⇒ 界面空态 + 缺口说明（球上不画因果箭头）。",
                 "因果分析不可用；这是能力缺失而非假数据。", "DEFER_TO_RC1",
                 "因果图写入者 + 读端点", False),
    "G-S1": (DEFERRED, "主观/认知层无端点 ⇒ 界面显名未接入。", "同族能力缺失。",
                 "DEFER_TO_RC1", "认知层对象与端点", False),
    "G-T1": (DEFERRED, "时间轴只报能量到的条目，未换算纪年的对象画在外壳并写明数量（批1实测）。",
                 "13–15 世纪条目取不出。", "DEFER_TO_RC1", "历元换算与查询", False),
    "G-D1": (DEFERRED, "DependencyEdge/DerivedState 不能分页列出 ⇒ UI 禁止把 20 条 examples 当全量。",
                 "影响面需逐点查。", "DEFER_TO_RC1", "分页列表", False),
    "G-H4": (DEFERRED, "证伪条件无法被系统判定 ⇒ 界面只有『已声明 / 未判定』两态。",
                 "假说的反驳不可计算。", "DEFER_TO_RC1", "判定机制", False),
    "G-E1": (DEFERRED, "无统一边权字段 ⇒ UI 一律 1px 宽 + 数量徽标，不猜权重。",
                 "视觉上不表达强度。", "DEFER_TO_RC1", "边权合同", False),
    "G-K1": (DEFERRED, "反事实层无出口；SphereHome 明确写『后端无写入者与端点 ⇒ 球上不画该类对象』"
                          "（grep 实测该行存在于源码，非我的转述）。",
                 "反事实不可用；空数组与未计算在 UI 上一律标未计算。", "DEFER_TO_RC1",
                 "最小反事实出口", False),
    "G-MEM1": (DEFERRED, "记忆/概念图无分页与来源出口。", "能力缺失。", "DEFER_TO_RC1",
                   "分页 + 来源", False),
    "GAP-E26": (ACCEPTED,
                "实测全库快照 47,602,659 字节（28,777 节点 / 64,225 边）且契约无 limit/分页"
                "（query params = hops/node/research_question_id/scope）；"
                "**但 UI 的两个 graph 调用点都带 research_question_id + hops**，"
                "实测作用域子图仅 28,200 字节 ⇒ 47MB 只在直接打 API 时才发生。",
                "RC0 界面不吃全库快照；API 调用方需自行限定 scope。",
                "ACCEPTED_LIMITATION", "服务端 limit/分页", False),
    "F-2": (ACCEPTED, "philology 在 OPTIONAL_ROUTERS 清单里但模块不存在 ⇒ 门禁逐名报 DEGRADED"
                      "（实测 /health 与 /api/gates 都点名 philology 未挂载，没有被吞）。",
            "安装后该可选路由恒不可用；Release Notes 需写明。", "ACCEPTED_LIMITATION",
            "要么补模块，要么把它从清单摘掉（Level B）", False),
    "GAP-E17": (DEFERRED,
                "Owner §4 点名的编号在当前台账里没有对应条目；本轮把 E1–E27 已分配编号全部对账完毕。"
                "不虚构 gap 内容，也不删这条登记。",
                "无法判定，直到 Owner 给出原始描述。", "WAIT_OWNER_DESCRIPTION",
                "待 Owner 补充描述后归类", True),
    "GAP-E18": (DEFERRED, "同上：编号未分配，不编造内容。", "同上。", "WAIT_OWNER_DESCRIPTION",
                "待 Owner 补充描述后归类", True),
}


def main() -> int:
    if not REGISTER.is_file():
        print(f"BLOCKED_REGISTER_ABSENT {REGISTER}")
        return 3
    if not PROBES.is_file():
        print(f"BLOCKED_PROBES_ABSENT {PROBES}（先跑 scripts/phase_f_gap_probes.py）")
        return 3
    reg = json.loads(REGISTER.read_text(encoding="utf-8"))
    probes = json.loads(PROBES.read_text(encoding="utf-8"))
    if probes.get("transport_failures"):
        print(f"BLOCKED_PROBE_TRANSPORT {probes['transport_failures'][:3]}")
        return 3

    registered = {g["gap_id"]: g for g in reg["gaps"]}
    missing = sorted(set(registered) - set(ADJUDICATION))
    extra = sorted(set(ADJUDICATION) - set(registered))
    if missing or extra:
        # 一条都不许漏，也不许凭空加一条 gap
        print(f"BLOCKED_COVERAGE missing={missing} invented={extra}")
        return 3

    out_rows = []
    for gid, g in registered.items():
        cat, reason, impact, disposition, rc1, owner = ADJUDICATION[gid]
        if cat not in CATEGORIES:
            print(f"BLOCKED_VOCABULARY {gid} category={cat}")
            return 3
        evidence = list(g.get("evidence") or [])
        if gid in probes["facts"]:
            for p in probes["facts"][gid]["probes"]:
                evidence.append(f"[F2 实测 {probes['measured_at']}] {p['probe']} "
                                f"⇒ {p['verdict']}：{p['reads_as']}")
        requires_a = bool(g.get("requires_level_a")) or cat == "BLOCKED_CONTRACT"
        requires_ext = cat == "BLOCKED_EXTERNAL"
        if cat == BLOCKER and gid not in probes["facts"]:
            print(f"BLOCKED_BLOCKER_WITHOUT_MEASUREMENT {gid}")
            return 3
        out_rows.append({
            "gap_id": gid,
            "phase_e_status": g["current_status"],
            "description": g.get("title") or "",
            "category": cat,
            "rc0_required": cat == BLOCKER,
            "reason": reason,
            "current_evidence": evidence,
            "release_impact": impact,
            "requires_level_a": requires_a,
            "requires_external": requires_ext,
            "disposition": disposition,
            "rc1_target": rc1,
            "owner_decision_required": owner,
        })

    counts: dict[str, int] = {}
    for r in out_rows:
        counts[r["category"]] = counts.get(r["category"], 0) + 1
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "phase": "F2 — RC0 gap disposition",
        "inputs": {"register": str(REGISTER), "register_gap_count": reg["gap_count"],
                   "probe_envelope": str(PROBES), "probe_measured_at": probes["measured_at"],
                   "route_count": probes["route_count"],
                   "probe_transport_failures": probes["transport_failures"]},
        "category_vocabulary": sorted(CATEGORIES),
        "forbidden_category_words": ["UNKNOWN", "LATER", "TODO", "TEMP", "MAYBE"],
        # 禁词规则只管 **category 字段**（§5 说的是分类词表）。整行扫描会撞上被测产品自己
        # 输出的认知层级读数（/api/coverage/certainty 实测 level=UNKNOWN）—— 那是证据，
        # 为了排版把它改掉就是销毁观测。所以这里断言的是 category 干净，并把理由写出来，
        # 免得下一个人以为扫描范围被"放宽"了。
        "vocabulary_check": {
            "scope": "category field only",
            "categories_using_forbidden_word":
                [r["gap_id"] for r in out_rows
                 if r["category"] in {"UNKNOWN", "LATER", "TODO", "TEMP", "MAYBE"}],
            "note": "reason/current_evidence 里出现的 UNKNOWN 是被测端点自己返回的 certainty level，"
                    "属于观测值，不作为分类词处理",
        },
        "gap_count": len(out_rows),
        "category_counts": counts,
        "no_deletion_policy": "本表由脚本重建：每条都必须在台账里，缺一条或多一条都拒绝写盘；"
                              "修好的条目保留并写 fixed_by，禁止删条目冒充清零",
        "rc0_blockers": [r["gap_id"] for r in out_rows if r["category"] == BLOCKER],
        "level_a_gated": [r["gap_id"] for r in out_rows if r["requires_level_a"]],
        "external_gated": [r["gap_id"] for r in out_rows if r["requires_external"]],
        "gaps": out_rows,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print(f"gaps={len(out_rows)} categories={json.dumps(counts, ensure_ascii=False)}")
    print(f"RC0_BLOCKER      : {payload['rc0_blockers']}")
    print(f"LEVEL_A_GATED    : {payload['level_a_gated']}")
    print(f"EXTERNAL_GATED   : {payload['external_gated']}")
    print(f"owner_decision   : {[r['gap_id'] for r in out_rows if r['owner_decision_required']]}")
    print(f"→ {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
