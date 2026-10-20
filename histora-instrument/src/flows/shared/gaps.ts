/**
 * 后端契约缺口的唯一登记表。UI 里所有「未计算 / 未接入」的说明都必须引用这里的编号，
 * 禁止在组件里临时编一句话解释缺口——那样同一个缺口会有七种说法。
 * 完整版见 hcis/UI_CONTRACT_GAP_REPORT.md。
 */

export type GapId =
  | 'G-M1'
  | 'G-C1'
  | 'G-S1'
  | 'G-H1'
  | 'G-CV1'
  | 'G-R1'
  | 'G-T1'
  | 'G-G1'
  | 'G-EV1'
  | 'G-J1';

export interface GapInfo {
  id: GapId;
  /** UI 上的一行短标签 */
  short: string;
  /** 折叠带里的完整解释：缺什么 + 为什么不能编 */
  detail: string;
  /** 该缺口对应的降级策略 */
  fallback: string;
  level: 'P0' | 'P1';
}

export const GAPS: Record<GapId, GapInfo> = {
  'G-M1': {
    id: 'G-M1',
    short: '地名几何未接入',
    detail:
      '没有任何 HTTP 出口提供地名几何：place_aliases.json 31 条且无经纬度/无几何来源/无 licence；唯一消费者 philology router 文件不存在；内部 gazetteer 实测 records=4 且 pool_origin=DEMO_SEED_ONLY。',
    fallback: '空间维一律显示「未定位」带，绝不画点、绝不补坐标。',
    level: 'P0',
  },
  'G-C1': {
    id: 'G-C1',
    short: '因果层未计算',
    detail: 'CausalRelation / FeedbackLoop / Shock 三张表无任何写入者与读取端点。',
    fallback: '因果边只能是推测线型 + 整层灰阶斜纹，不得画实线因果链。',
    level: 'P0',
  },
  'G-S1': {
    id: 'G-S1',
    short: '认知层未接入',
    detail: 'Belief / Decision / InformationSet / WorldState 无写入者与端点（第 4 世界在 UI 上不存在）。',
    fallback: '主观世界层置灰并写明原因，不生成"看起来像信念"的节点。',
    level: 'P0',
  },
  'G-H1': {
    id: 'G-H1',
    short: '假说仍无列表端点（证据已结构化）',
    detail:
      'GET /api/research/hypotheses 仍返回 405 ⇒ 假说只能从问题详情内嵌取。'
      + '但证据不再是裸字符串：GET /api/research/hypotheses/{id}/evidence 给出 '
      + 'supporting / contradicting / missing / independent_support_clusters / source_gap_ids，'
      + '解析不到的 ref 由前端按「未解析」显式呈现，不再静默变空。',
    fallback: '竞争假说只能作为某问题下的子面板；必须区分「无证据」与「ref 解析失败」。',
    level: 'P0',
  },
  'G-CV1': {
    id: 'G-CV1',
    short: '覆盖矩阵未落 12 维',
    detail:
      'CoverageCell 实际只有 5 个键，dimension 取值仅 claim|observation；且 GET /api/coverage 无匹配时回落返回全部 cell。',
    fallback: '矩阵标 MOCK；任何筛选结果为空必须显示 matched:0，禁止把回落全集当筛选结果。',
    level: 'P0',
  },
  'G-R1': {
    id: 'G-R1',
    short: '影印原件字节出口已开，逐页光栅化仍未做',
    detail:
      'GET /api/sources/versions/{id}/content 已按 SourceVersion 吐原始字节（ETag=sha256、单段 Range、privacy_class 约束、越界 403）；reader 的 page_image 不再回本机绝对路径。'
      + '仍然缺的是"某一页的位图"：逐页光栅化由解析/OCR 适配器负责，本工作区实测 0/425 个定位带 bbox。',
    fallback: '影印栏挂同源原件（PDF 用浏览器自带渲染）；取不到字节时明写「原始影印当前不可读取 + HTTP 状态」，不用假图填充。',
    level: 'P0',
  },
  'G-T1': {
    id: 'G-T1',
    short: '纪年取年失败',
    detail: 'timeline 取年正则只覆盖 10–12xx/16xx/17xx，13–15 世纪条目整体丢弃并计入 unresolved_dropped。',
    fallback: '时间轴常驻显示 unresolved_dropped=n，空档标「取年失败」而非「无事发生」。',
    level: 'P1',
  },
  'G-G1': {
    id: 'G-G1',
    short: '图已能按研究问题取子图，但没有 limit/分页',
    detail:
      '节点已带 kind 与 ref_id（可直接回指领域对象），scope/research_question_id 现在真过滤：'
      + '实测作用域子图 21 节点 / 33KB，而未过滤的 GET /api/graph 是 53,217,124 字节。'
      + '仍缺服务端 limit/分页 ⇒ 全库快照只能在前端按 (kind, ref_id) 确定序截断。',
    fallback: '球按作用域加载；截断时必须显示「视图截断 N/M」，不得让截断后的图冒充全图。',
    level: 'P1',
  },
  'G-EV1': {
    id: 'G-EV1',
    short: '独立性未聚类',
    detail: 'api/views.py 把 evidence 的 independence_cluster 硬编码为 "—"，仅 knowledge.py 几处在返回后覆写。',
    fallback: '该字段为 "—" 时显示「未聚类」，且不得用于排序或权重。',
    level: 'P1',
  },
  'G-J1': {
    id: 'G-J1',
    short: '作业未记录起止',
    detail: 'Job 表无 started_at/finished_at 列 ⇒ 恒 null，artifacts 恒 []。',
    fallback: '耗时与产物一律显示「未记录」，禁止用前端时间差冒充后端耗时。',
    level: 'P1',
  },
};

export const gapLabel = (id: GapId): string => GAPS[id].short;
