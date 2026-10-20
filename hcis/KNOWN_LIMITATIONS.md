# HCIS RC0 — Known Limitations（不粉饰清单）

分类：**A = 本机/外部条件阻断**（换环境即可，非代码缺陷）；**B = 能力缺口**（RC0 未实现或实现不足）；
**C = 质量/精度问题**（能跑但结论不够好）；**D = 规模与工程性**。每条都给了**证据位置**或复现方式。

## A. 外部条件阻断（BLOCKED_EXTERNAL / RESOURCES_MISSING）

| 能力 | 实测 | 影响 |
|---|---|---|
| 真实云端 OpenAI 兼容端点（Gate I） | 本机无云 Key；对 LoC/Smithsonian 实测 403/robots | 该端点仅由本地 stub 测试覆盖；报告不写成通过 |
| MinerU（锁定主 PDF 解析器） | `RESOURCES_MISSING`：依赖 torch + HF 权重，本机 HF 不可达；按声明降级 PyMuPDF | 表格/版面还原质量受降级链限制 |
| T-Res / DeezyMatch / MapReader | `RESOURCES_MISSING` / `CODE_READY`（缺模型或旧 TF 栈；缺资源时走内部 gazetteer / RapidFuzz / 关系型图） | 地名消解、模糊对齐、古地图 CV 用替代实现，非原始第三方 |
| Smithsonian OA | HTTP 403 `API_KEY_MISSING` | 需用户自备 key（`secret_ref` 走系统钥匙串） |
| LoC / 中研院 IHP 入口 | `ROBOTS_DISALLOWED`（各自 robots.txt） | 按策略拒爬；中研院改由可应答接口返回候选 |
| 上游源码按 pin 克隆到本机（`third_party/checkouts/*`） | 四个 git 组件在 lock 里全部 `checkout.ok=false`，detail 原文是 `fatal: unable to access 'https://github.com/...': Failed to connect to github.com:443`；`checkouts/` 目录实测为空 | 适配器实际跑在**已安装的 PyPI 包**上（paddleocr 3.7.0 / pymupdf 1.28 / networkx 3.7 / rapidfuzz 3.14 / pandas 3.0.5 / openpyxl 3.1.5，逐条实测见 `python scripts/third_party_healthcheck.py`）；"锁定到上游 commit"在本机只做到"记录了 commit 与 licence"，没做到"取到该 commit 的源码" |
| macOS/Windows 安装包在真实桌面环境的安装-卸载走查 | 本机无 macOS；Windows 安装器已从最终源码重建（2026-10-06 11:30，1,946,994 B，`7z l` 实测 8 项：`hcis.exe` 6,416,384 B + 卸载器 + NSIS 插件），但**未执行安装/卸载本身**——那会写入本机 Program Files 与注册表，属需用户授权的机器级动作 | 见 D.7 |

## B. 能力缺口（RC0 内未实现）

1. **流式（streaming）与批量（batch）传输未实现**：没有任何 provider 实现 `stream()`，因此能力标志只反映显式声明，
   未声明即 False 并在能力门拦下（`tests/acceptance_additive/test_model_control_gates.py::test_M4_streaming_and_batch_flags_are_recorded_not_invented`）。
   旧实现在此说谎（把 `text=true` 推断成 `streaming=true`），已改。
2. **引擎自身的 AUTO_DOWNLOAD 未对真实许可媒体跑通**：在线下载路径以官方响应形状的 mock 验证；
   真实入库材料由 `scripts/fetch_real_corpus.py`（同样先判 rights 再下载）完成。见 `SOURCE_ACQUISITION_REPORT.md` §3。
3. **`commons_media` 没有注册 search 端点** ⇒ 该 provider 的在线搜索报 `NO_ENDPOINT_REGISTERED`（不做猜端点的兜底）。
4. **没有"规则/模型升级后自动重算"作业**：`recompute` 只标 stale，需人点 `POST /api/recompute` 或
   `POST /api/derived/reset`（后者按 SourceVersion 删派生并由 vault 重建）。
5. **单位/换算规则版本升级不触发自动重跑**，仅使 `DerivedState.is_stale` 为真并留 `USES_RULE` 依赖边。
6. **地名"消解"到外部知识库这一环没有真数据**：`internal_place_resolver` 实测
   `records=4; pool_origin=DEMO_SEED_ONLY`（`scripts/third_party_healthcheck.py` 的 `adapter_status=RESOURCES_MISSING`）。
   即 WHG/CHGIS/T-Res 均缺席时，兜底 gazetteer 是 4 条**无出处的演示行**；
   地名抽取与时间限定别名可用，但"解析到某个有 licence 的历史政区"这条能力在本机没有数据支撑。
   新增的 `POST /api/external/candidates` 可以从可应答的库取回候选（候选表，永不并实体），
   但候选需人工裁定；Wikidata 坐标带 `MODERN_ONLY` 警告，不能当作史前位置。
7. **V2/V3 预留对象（WorldState/Decision/CausalRelation/Scenario/HistoricalMemory 等 10 张表）为 `enabled=False` 的空壳**：
   可被稳定 ID 引用，但没有生产者；博弈/行为经济/反事实解释层未实现（架构冻结允许，本报告如实标注）。

## C. 质量与精度问题

1. **谱系阈值过度合并**：`SEGMENT_REUSE_THRESHOLD=0.02` 使同书不同卷、甚至 Wikisource 文本与《明英宗實錄》扫描
   进入同一见证簇（本轮 10 版本 ⇒ `independent_cluster_count=2`，代表簇标题为 `File:Harvard drs 12666360…`）。
   方向上"低估独立性"（保守），但仍是错误判定，直接压低 certainty（`raw=407 / independent=1 → VERY_LOW`）。
   需要：同书不同卷锚点约束、共现稀有错字、序跋专用语等更强判别。
2. **异文对齐可能配对非平行段落**（相似度 ≥0.45）⇒ 伪异文；应按"同书同卷/同一 locus"约束。
   本轮 `textual_variants=140`，`ocr_error_candidates=0`。
3. **明史·食貨志 戶口数字未匹配**（`blockers: ming_household_table`）⇒ 缺一条时代相关的 ADMINISTRATIVE 结构化证据。
4. **实体词库仍窄**：`extract_entities` 靠姓氏表 + 《》 + 官职表；`extract_places` 靠行政/城防后缀。
   本轮已把"京師/牆子嶺/開封城"这类无后缀或前置动词的专名找回来（entities 3051），
   但人名（如"毛文龍"以外的异写）、部院简称、蒙古/满文人名仍不稳。
5. **`石`（大石/小石）不按时间/地点分规则**：`陝西·崇禎二年` 与 `京師·萬曆十年` 目前解析为同一 `CV_SHI_LITRE_OFFICIAL_BIG`。
   数据里有两张卡，但选规则时未利用 time/place ⇒ 由 `test_item37` 明确"锁定当前行为并在改动时必须升级为断言不同规则"。
   另外 `斗/斤/顷/钱` 缺少到现代锚点的换算链（`NO_TIME_PLACE_SCOPED_RULE`），显式传 context 才能解析。
6. **OCR 竖排未重排**：真实扫描页首/末页出现 `(4)`、`91` 等版心页码噪声行；竖排列序重排未做。
7. **假设证据召回不足**：`supporting/contradicting` 依赖 `topic_key` 精确匹配，`missing=[]` 不代表无缺口（同轮存在 395 个 gap）。
8. **`independence_cluster` 在多数 UI 证据卡上显示 `—`**：簇数据在库中，但列表/时间线视图未回填展示。

## D. 规模与工程性

1. `recompute.descendants()` 每次全表读 `dependency_edges` 建邻接（本轮 39,743 条），语料放大后是 O(E) 内存；应改分层 SQL 递归。
2. `delete_derived_for_version()` 用子查询定序删除（已去掉 IN-list 的参数上限风险），但仍是**按版本全量**派生清理，
   未做"只删受影响子图"。
3. 结构化摄取报告 `dataset_ingest_reports` 以秒级 id 幂等覆盖；同秒并发摄取会被合并（当前单用户本机场景可接受）。
4. 叙事作业常态 `DEGRADED`（唯一降级项 `PHILOLOGY`：单版本无对校依据；`OCR/TEXT_LAYER` 为 `SKIPPED`）——
   状态如实，但"前置未满足"与"部分失败"目前共用 DEGRADED，缺一个独立状态。
5. FTS5 索引无构建时间戳，审计页对 `fts` 层只能报"未量测"（`stale: null` + `stale_basis`），不假装 FRESH。
6. 首页那条 console 404 **已定论并修复**：console 行本身不带 URL，所以先给量具加 `page.on("response")`
   记录 `http_4xx_and_5xx`；实测整轮 0 条 4xx 响应 ⇒ 它不是应用可见的请求，而是 Chromium 自动请求
   `/favicon.ico` 而 `frontend/` 既无 `public/` 也无图标引用。补 `frontend/public/favicon.ico`
   （2,395 B，取自 Tauri 图标）+ `<link rel="icon">`，复跑 `reports/ui_sweep.json` **83 项 / 0 失败 / 0 条 4xx**。
7. 桌面壳：NSIS 安装器只打包前端壳（`resources: [] / externalBin: []`，`7z l` 实证包内没有 Python 运行时、
   没有 `hcis/` 源码、没有依赖），Python 后端必须按 `docs/INSTALL_AND_RUN.md` §1 单独运行；
   后端缺席时壳给出 `BACKEND_UNREACHABLE` 提示而不是空白页。
   后端 sidecar 打包（PyInstaller）尚未纳入构建链——这是**能力缺口**，不是环境限制。
