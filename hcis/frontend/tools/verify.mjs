/**
 * Visual verification harness for the HCIS frontend.
 *
 * Why not the built-in browser MCP: on this machine it reports a 0x0 viewport and
 * cannot capture pixels. This harness drives playwright-core against the Chromium
 * already cached at C:/Users/.../ms-playwright/chromium-1243.
 *
 * Every step is guarded by its own deadline, so one hung locator degrades to a
 * FAILED step instead of stalling the whole run.
 *
 * usage:
 *   node tools/verify.mjs [ok|notinit|unavail]
 *   env: HCIS_URL (default http://127.0.0.1:5173), OUT_DIR
 */
import { chromium } from "playwright-core";
import { mkdirSync, appendFileSync, writeFileSync, existsSync, readFileSync } from "node:fs";
import { resolve } from "node:path";

const URL_BASE = process.env.HCIS_URL ?? "http://127.0.0.1:5173";
const CHROME = process.env.CHROME_PATH
  ?? "C:/Users/手艺人/AppData/Local/ms-playwright/chromium-1243/chrome-win64/chrome.exe";
const SCENARIO = process.argv[2] ?? "ok";
const OUT = resolve(process.env.OUT_DIR ?? "D:/Project/历史知识库/hcis/.scratch/frontend");
mkdirSync(OUT, { recursive: true });
const LOG = `${OUT}/${SCENARIO}-verify.log`;
writeFileSync(LOG, `HCIS verify — scenario=${SCENARIO} base=${URL_BASE}\n`);

const shots = [];
const checks = [];
const seenUrls = new Set();
const t0 = Date.now();

const say = (m) => { const line = `[${((Date.now() - t0) / 1000).toFixed(1)}s] ${m}`; console.log(line); appendFileSync(LOG, line + "\n"); };

async function snap(page, name) {
  const file = `${OUT}/${SCENARIO}-${name}.png`;
  try {
    await page.screenshot({ path: file, fullPage: true, timeout: 30000 });
    shots.push(file);
    say(`  shot ${SCENARIO}-${name}.png`);
  } catch (e) { say(`  shot FAILED ${name}: ${String(e).slice(0, 90)}`); }
}

/** goto that does not depend on networkidle (mock latency + HMR ws make it flaky) */
async function open(page, path) {
  const url = URL_BASE + path;
  seenUrls.add(url);
  await page.goto(url, { waitUntil: "domcontentloaded", timeout: 20000 });
  await page.waitForSelector(".scroll, .gate", { timeout: 15000 });
  await page.waitForTimeout(450);
}

async function text(page, t) {
  return (await page.getByText(t, { exact: false }).count()) > 0;
}

async function shotAndCheck(page, name, labels) {
  await snap(page, name);
  for (const l of labels) {
    const ok = await text(page, l);
    checks.push({ label: `${name}: ${l}`, ok });
    say(`  ${ok ? "PASS" : "FAIL"}  ${name}: ${l}`);
  }
}

const DEADLINE = 45000;
async function step(label, fn) {
  say(`\n--- ${label}`);
  const timer = new Promise((_, rej) => setTimeout(() => rej(new Error(`step deadline ${DEADLINE}ms exceeded`)), DEADLINE));
  try {
    await Promise.race([fn(), timer]);
  } catch (e) {
    checks.push({ label: `${label} (step)`, ok: false, err: String(e).slice(0, 140) });
    say(`  STEP-ERROR ${label}: ${String(e).slice(0, 160)}`);
  }
}

const SECTIONS = [
  ["home", "/", "首页"],
  ["sources", "/sources", "史料库"],
  ["datasets", "/datasets", "数据集"],
  ["jobs", "/jobs", "处理任务"],
  ["entities", "/entities", "人物与实体"],
  ["events", "/events", "事件"],
  ["claims", "/claims", "Claims"],
  ["conflicts", "/conflicts", "冲突与异文"],
  ["timeline", "/timeline", "时间线"],
  ["graph", "/graph", "图谱"],
  ["research", "/research", "搜索 / 研究"],
  ["audit", "/audit", "审计"],
  ["settings", "/settings", "设置"],
  ["acquisition", "/acquisition", "史料采集"],
];

const browser = await chromium.launch({
  executablePath: CHROME,
  args: ["--no-sandbox", "--disable-dev-shm-usage"],
});
const page = await browser.newPage({ viewport: { width: 1500, height: 1000 } });
page.setDefaultTimeout(7000);

say(`launched ${existsSync(CHROME) ? "cached chromium" : "MISSING chromium"} @ ${CHROME}`);

/* ================================ scenarios =============================== */

if (SCENARIO === "notinit") {
  await step("first-run", async () => {
    await open(page, "/");
    await snap(page, "00-first-run");
    for (const l of ["初始化本地工作区", "Workspace Root", "简单模式", "定位已有工作区"]) {
      checks.push({ label: `first-run: ${l}`, ok: await text(page, l) }); say(`  ${await text(page, l) ? "PASS" : "FAIL"} first-run: ${l}`);
    }
    await page.getByText("高级模式").first().click();
    await page.waitForTimeout(300);
    await snap(page, "01-first-run-advanced");
    for (const l of ["Source Vault", "Derived", "Cache", "Logs", "Backup", "EXPERIMENTAL"]) {
      checks.push({ label: `advanced: ${l}`, ok: await text(page, l) }); say(`  ${await text(page, l) ? "PASS" : "FAIL"} advanced: ${l}`);
    }
    await page.locator("input").first().fill("D:/历史知识库 空格/Hgis 工作区 (USB)");
    await page.getByText("校验").first().click().catch(() => {});
    await page.waitForTimeout(300);
    await snap(page, "02-first-run-cn-space-path");
  });
  finish();
} else if (SCENARIO === "unavail") {
  await step("recovery", async () => {
    await open(page, "/");
    await snap(page, "00-storage-unavailable");
    const labels = ["STORAGE_UNAVAILABLE", "Retry 重试当前路径", "Locate Existing Workspace",
      "Choose New Location", "Restore Backup", "6f1c9a20", "不会新建空 hcis.db", "仅允许的四个动作"];
    for (const l of labels) {
      const ok = await text(page, l);
      checks.push({ label: `recovery: ${l}`, ok }); say(`  ${ok ? "PASS" : "FAIL"} recovery: ${l}`);
    }
    checks.push({ label: "recovery: 主导航未渲染（不是静默空库）", ok: (await page.locator(".app").count()) === 0 });
    say(`  ${checks.at(-1).ok ? "PASS" : "FAIL"} recovery: no main nav`);
    const actions = await page.locator(".gate .btn.primary, .gate .btn").count();
    say(`  recovery: 可见动作按钮数 ${actions}`);
  });
  finish();
} else {
  /* ---------- ok scenario: 13 sections + acquisition + evidence paths ---------- */

  await step("section sweep", async () => {
    for (const [name, path, marker] of SECTIONS) {
      await open(page, path);
      const ok = await text(page, marker);
      checks.push({ label: `section ${name}: "${marker}"`, ok });
      say(`  ${ok ? "PASS" : "FAIL"}  ${name} (${path})`);
      await snap(page, `10-${name}`);
    }
    checks.push({ label: "fixture banner", ok: await text(page, "MOCK FIXTURE") });
  });

  await step("entity → claim → reader", async () => {
    await open(page, "/entities/ENT-001");
    await snapAndCheckLocal(page, "20-entity-detail", [
      "原始来源数 raw", "独立来源簇 independent", "合并/拆分审计", "未解析候选", "别名 aliases", "提及 mentions",
      "5", "2",
    ]);
    await page.getByText("京营兵三万列阵于外城之外").first().click({ timeout: 6000 }).catch(async () => {
      await page.goto(`${URL_BASE}/claims/CLM-001`, { waitUntil: "domcontentloaded" });
    });
    await page.waitForTimeout(600);
    await snapAndCheckLocal(page, "21-claim-detail", [
      "不是自动认定的历史事实", "ASSERTED", "确切来源", "确切位置", "引文 quote",
      "反对证据 contradicting", "FactCandidate", "p.312",
    ]);
    await page.getByText("打开原文位置").first().click({ timeout: 6000 });
    await page.waitForTimeout(900);
    const url = page.url();
    checks.push({ label: "claim→reader URL 含 page=312 + char 区间", ok: url.includes("page=312") && url.includes("start=") });
    say(`  url=${url}`);
    await page.waitForSelector(".facsimile", { timeout: 8000 }).catch(() => {});
    await snapAndCheckLocal(page, "22-reader-from-claim", [
      "原始影像", "SourceCriticism", "本页 locus 的 Claims", "崇祯二年十一月己巳", "虏骑薄都城",
    ]);
    const marks = await page.locator("mark").count();
    checks.push({ label: `reader 高亮命中原句 (mark×${marks})`, ok: marks > 0 });
    say(`  mark count = ${marks}`);
  });

  await step("observation → cell", async () => {
    await open(page, `/datasets/SV-005?sheet=${encodeURIComponent("崇祯十年粮价")}&cell=C12&obs=OBS-001`);
    await snapAndCheckLocal(page, "30-dataset-observation-cell", [
      "Sheet：", "未解析时间", "未解析地点", "未解析单位", "原始表格 raw table",
      "推断 schema", "七钱五分", "换算规则", "崇祯十年",
    ]);
    checks.push({ label: "cell 高亮存在", ok: (await page.locator(".cell-hit").count()) > 0 });
    say(`  cell-hit count = ${await page.locator(".cell-hit").count()}`);
    await page.getByText("OBS-002").first().click({ timeout: 6000 });
    await page.waitForTimeout(600);
    await snap(page, "31-dataset-click-observation");
    checks.push({ label: "点击 OBS-002 后 C21 高亮", ok: (await page.locator(".cell-hit").count()) > 0 });
    checks.push({ label: "观测原文 一两二钱 显示", ok: await text(page, "一两二钱") });
    await open(page, "/datasets/SV-001");
    await snapAndCheckLocal(page, "32-dataset-not-tabular", ["不是表格型材料", "数据集视图"]);
  });

  await step("graph edge → evidence", async () => {
    await open(page, "/graph");
    await snapAndCheckLocal(page, "40-graph", ["派生视图", "点击一条边", "PARTICIPATED_IN", "京营"]);
    const edgeCount = await page.locator("g.gedge").count();
    checks.push({ label: `graph 渲染 ${edgeCount} 条可点击边`, ok: edgeCount > 0 });
    await page.locator("g.gedge").first().click({ timeout: 6000 });
    await page.waitForTimeout(500);
    await snapAndCheckLocal(page, "41-graph-edge-evidence", ["边的证据", "DERIVED", "打开原文位置"]);
  });

  await step("conflict & variant", async () => {
    await open(page, "/conflicts/CFL-001");
    await snapAndCheckLocal(page, "50-conflict-side-by-side", [
      "支持侧 SUPPORTS", "反对侧 CONTRADICTS", "少数读法 minority", "实不满二万", "登记裁决",
    ]);
    checks.push({ label: "少数意见默认展示（未折叠）", ok: (await page.getByText("实不满二万").count()) >= 1 });
    await open(page, "/conflicts");
    await snapAndCheckLocal(page, "51-variants-side-by-side", [
      "异文组 Variant groups", "OCR_ERROR_CANDIDATE", "京营兵五万", "兵号十万", "少数读法已并列", "来源血缘",
    ]);
  });

  await step("factcandidate / event / jobs", async () => {
    await open(page, "/facts/FC-001");
    await snapAndCheckLocal(page, "60-factcandidate", [
      "DISPUTED", "重算 recompute", "falsification", "aggregator@v2.1", "last recalculated",
      "反证与 falsification", "独立来源簇 independent",
    ]);
    await open(page, "/events/EVT-001");
    await snapAndCheckLocal(page, "61-event-detail", [
      "崇祯二年十一月己巳", "推定", "calendar-lunar@v3.2", "地点 places",
      "未决问题 unresolved", "PARTIALLY_OBSERVED", "支持证据 supporting",
    ]);
    await open(page, "/jobs");
    await snapAndCheckLocal(page, "70-jobs", ["BLOCKED_PRIVACY_POLICY", "DEGRADED", "RUNNING", "处理任务"]);
    await open(page, "/jobs/JOB-1003");
    await snapAndCheckLocal(page, "71-job-blocked", ["BLOCKED_PRIVACY_POLICY", "未静默", "事件流"]);
    await open(page, "/jobs/JOB-1001");
    await snapAndCheckLocal(page, "72-job-events", ["escalation", "narrative", "产物"]);
  });

  await step("timeline & layers", async () => {
    await open(page, "/timeline");
    await snapAndCheckLocal(page, "80-timeline", ["崇祯二年十一月己巳", "推定", "UNKNOWN", "calendar-lunar@v3.2", "时间线"]);
    await open(page, "/reader/SV-006?page=41");
    await snapAndCheckLocal(page, "81-reader-translation", ["Mense undecimo", "派生", "译文", "原始影像"]);
    await open(page, "/reader/SV-001?page=312");
    await page.getByRole("button", { name: "OCR · OCR" }).click({ timeout: 6000 }).catch(async () => {
      await page.getByRole("button", { name: /OCR/ }).first().click({ timeout: 4000 }).catch(() => {});
    });
    await page.waitForTimeout(400);
    await snapAndCheckLocal(page, "82-reader-ocr-layer", ["当前层为派生层", "京营兵三万", "五万"]);
    const traceBtn = page.getByRole("button", { name: "推导链" });
    if (await traceBtn.count()) { await traceBtn.first().click().catch(() => {}); await page.waitForTimeout(500); await snap(page, "83-reader-derivation-chain"); }
  });

  await step("acquisition", async () => {
    await open(page, "/acquisition");
    await snapAndCheckLocal(page, "90-acquisition-candidates", [
      "史料采集", "RIGHTS_UNKNOWN", "BLOCKED_RIGHTS", "为什么推荐", "机构 / 馆藏", "下载选中",
    ]);
    await page.getByRole("button", { name: "Discovery-only" }).click({ timeout: 6000 });
    await page.waitForTimeout(500);
    await snapAndCheckLocal(page, "91-acquisition-discovery-only", ["NOT IN LOCAL VAULT", "DISCOVERY_ONLY", "仅列出"]);
    await page.getByRole("button", { name: "官方资料搜索" }).click({ timeout: 6000 });
    await page.waitForTimeout(400);
    await page.getByRole("button", { name: "搜索官方来源" }).click({ timeout: 6000 });
    await page.waitForTimeout(900);
    await snapAndCheckLocal(page, "92-acquisition-search", ["结果", "为什么推荐"]);
    await page.getByRole("button", { name: "下载队列" }).click({ timeout: 6000 });
    await page.waitForTimeout(500);
    await snapAndCheckLocal(page, "93-acquisition-queue", ["DOWNLOADING", "速率"]);
    await page.getByRole("button", { name: /许可证/ }).click({ timeout: 6000 });
    await page.waitForTimeout(500);
    await snapAndCheckLocal(page, "94-acquisition-rights", ["RIGHTS_UNKNOWN", "CLEARED", "批量下载权"]);
    await page.getByRole("button", { name: "来源机构" }).click({ timeout: 6000 });
    await page.waitForTimeout(500);
    await snapAndCheckLocal(page, "95-acquisition-institutions", ["中国国家图书馆", "DISCOVERY_ONLY", "健康检查"]);
    await page.getByRole("button", { name: "采集历史" }).click({ timeout: 6000 });
    await page.waitForTimeout(500);
    await snapAndCheckLocal(page, "96-acquisition-history", ["采集历史", "connector", "hash"]);
  });

  await step("model control center", async () => {
    await open(page, "/settings/models");
    await snapAndCheckLocal(page, "a0-mcc-providers", [
      "Providers", "Add Provider", "Test", "密钥值永不在此显示", "已配置", "Ollama",
    ]);
    await page.getByRole("button", { name: "Local Models" }).click({ timeout: 6000 });
    await page.waitForTimeout(400);
    await snapAndCheckLocal(page, "a1-mcc-local", ["本地模型（Ollama 自动发现）", "qwen2.5:7b-instruct", "能力门"]);
    await page.getByRole("button", { name: "API Models" }).click({ timeout: 6000 });
    await page.waitForTimeout(400);
    await snapAndCheckLocal(page, "a2-mcc-api", ["手工登记 model id", "gpt-4o-mini", "自动发现"]);
    await page.getByRole("button", { name: "Routing" }).click({ timeout: 6000 });
    await page.waitForTimeout(500);
    await snapAndCheckLocal(page, "a3-mcc-routing", ["Task Class", "Mode", "Primary", "Fallback", "Privacy", "Notes", "CLAIM_EXTRACTION", "FIXED", "AUTO"]);
    await page.getByRole("button", { name: "预览决策" }).click({ timeout: 6000 });
    await page.waitForTimeout(600);
    await snapAndCheckLocal(page, "a4-mcc-routing-preview", ["选定", "escalation path"]);
    await page.getByRole("button", { name: "Usage" }).click({ timeout: 6000 });
    await page.waitForTimeout(500);
    await snapAndCheckLocal(page, "a5-mcc-usage", ["today tokens", "today cost", "failure rate", "fallback rate"]);
    await page.getByRole("button", { name: /Budget/ }).click({ timeout: 6000 });
    await page.waitForTimeout(500);
    await snapAndCheckLocal(page, "a6-mcc-budget", ["Budget", "BLOCKED_BUDGET_POLICY", "LOCAL_ONLY", "硬限制"]);
    await page.getByRole("button", { name: "Benchmark" }).click({ timeout: 6000 });
    await page.waitForTimeout(400);
    await snapAndCheckLocal(page, "a7-mcc-benchmark", ["benchmark", "Model Benchmark"]);
  });

  await step("settings storage", async () => {
    await open(page, "/settings");
    await snapAndCheckLocal(page, "b0-settings-storage", [
      "workspace_id", "hcis.db", "free space", "Verify 校验工作区", "Backup 立即备份", "迁移", "备份列表",
      "6f1c9a20",
    ]);
    await page.getByRole("button", { name: "模型 Models" }).click({ timeout: 6000 });
    await page.waitForTimeout(500);
    await snap(page, "b1-settings-models-tab");
    await page.getByRole("button", { name: "通用 General" }).click({ timeout: 6000 });
    await page.waitForTimeout(500);
    await snapAndCheckLocal(page, "b2-settings-general", ["默认隐私策略", "后端连接", "MOCK FIXTURES"]);
    await page.getByRole("button", { name: "关于 About" }).click({ timeout: 6000 });
    await page.waitForTimeout(400);
    await snapAndCheckLocal(page, "b3-settings-about", ["Evidence First", "Late Ming"]);
  });

  await step("home + search", async () => {
    await open(page, "/");
    await snapAndCheckLocal(page, "c0-home", ["把历史材料拖进来", "当前处理", "搜索", "系统状态", "这里只放少量状态"]);
    await page.locator('input[type="search"]').first().fill("三万");
    await page.getByRole("button", { name: "搜索" }).click({ timeout: 6000 });
    await page.waitForTimeout(900);
    await snapAndCheckLocal(page, "c1-search", ["京营兵三万列阵于外城之外", "原文位置 →"]);
  });

  await step("research tabs", async () => {
    for (const [tab, labels] of [
      ["研究问题", ["新建研究问题"]],
      ["假设", ["可证伪", "falsification"]],
      ["证据覆盖", ["SINGLE_SOURCE", "UNKNOWN", "重算覆盖"]],
      ["来源缺口", ["contradicting", "confirming", "independent"]],
      ["研究运行", ["evidence_set_hash", "routing"]],
      ["运行比较", ["新增", "移除", "变化"]],
      ["Golden / 回归", ["Golden cases", "回归"]],
      ["记忆", ["WORKING", "pinned"]],
    ]) {
      await open(page, `/research?tab=${encodeURIComponent(tab)}`);
      await page.waitForTimeout(400);
      const safe = tab.replace(/[^a-zA-Z一-龥]/g, "");
      await snapAndCheckLocal(page, `d-${safe}`, labels);
    }
  });

  await step("audit", async () => {
    await open(page, "/audit");
    await snapAndCheckLocal(page, "e0-audit", ["变更轨迹", "派生层状态", "STALE", "FRESH", "重建"]);
    await open(page, "/audit?object_ref=claim%3ACLM-001");
    await snap(page, "e1-audit-filtered");
  });

  await step("failure states", async () => {
    await open(page, "/claims/CLM-NOPE");
    await snapAndCheckLocal(page, "f0-not-found", ["NOT_FOUND"]);
    await open(page, "/entities");
    await page.getByText("周延儒").first().click({ timeout: 6000 });
    await page.waitForTimeout(600);
    await snap(page, "f1-entity-from-list");
    checks.push({ label: "列表 → 实体页 一次点击", ok: page.url().includes("/entities/ENT-") });
  });

  finish();
}

async function snapAndCheckLocal(p, name, labels) {
  await snap(p, name);
  for (const l of labels) {
    if (!l) continue;
    const ok = await text(p, l);
    checks.push({ label: `${name}: ${l}`, ok });
    say(`  ${ok ? "PASS" : "FAIL"}  ${name}: ${l}`);
  }
}

function finish() {
  const failed = checks.filter((c) => !c.ok);
  say(`\n=== SUMMARY ${SCENARIO} ===`);
  say(`urls visited: ${seenUrls.size}`);
  say(`screenshots: ${shots.length}`);
  say(`checks: ${checks.length - failed.length}/${checks.length} passed`);
  if (failed.length) { say("FAILED:"); failed.forEach((f) => say(`  - ${f.label}${f.err ? " | " + f.err : ""}`)); }
  writeFileSync(`${OUT}/${SCENARIO}-summary.txt`,
    [`scenario=${SCENARIO}`, `screenshots=${shots.length}`,
      `passed=${checks.length - failed.length}/${checks.length}`,
      ...checks.map((c) => `${c.ok ? "PASS" : "FAIL"} ${c.label}`),
      "", ...shots].join("\n"));
  process.exitCode = failed.length ? 2 : 0;
  return browser.close();
}
