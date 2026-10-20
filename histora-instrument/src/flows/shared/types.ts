import type { GapId } from './gaps';

/* ==========================================================================
   词表是封闭的：以下联合类型逐条对应后端 models.py 的枚举，
   新增取值必须先在后端落地，UI 不得自造状态词。
   ========================================================================== */

/** Claim.epistemic_status —— 史料"说了什么"，不等于系统认为真 */
export type ClaimStatus = 'ASSERTED' | 'REPORTED' | 'RUMORED' | 'INFERRED' | 'DENIED' | 'UNCERTAIN';

/** FactCandidate.status —— 系统对真伪的判定档位，永不等同"已证实的事实" */
export type FactStatus = 'VERIFIED' | 'PROBABLE' | 'DISPUTED' | 'POSSIBLE' | 'UNSUPPORTED' | 'UNKNOWN';

/** Evidence.relation */
export type EvidenceRelation = 'SUPPORTS' | 'CONTRADICTS' | 'MISSING';

/** 7 个世界 = 7 个认识论层。彼此物理隔离，不得合并成一张通用知识图 */
export type WorldId =
  | 'source'
  | 'observation'
  | 'objective'
  | 'subjective'
  | 'social'
  | 'causal'
  | 'counterfactual';

/** 古籍的五层文本，层身份永不合并 */
export type TextLayerType =
  | 'ORIGINAL_IMAGE'
  | 'OCR'
  | 'TRANSCRIPTION'
  | 'NORMALIZED_TEXT'
  | 'MODERN';

/** 节点类别 —— 形状语法用它，不用颜色 */
export type NodeKind = 'person' | 'organization' | 'place' | 'event' | 'claim' | 'fact' | 'observation';

/** 空态三成因，UI 必须区分（通用 "No data" 不可接受） */
export type EmptyKind = 'EMPTY_IN_DB' | 'NOT_QUERIED' | 'NOT_IMPLEMENTED';

/** 每个读数的出处声明：没有出处的数字在本方向视为缺陷。
 *  词表里没有 'mock'：生产屏一旦需要占位，就该显示未记录而不是假数据。 */
export type Provenance =
  | { kind: 'endpoint'; ref: string }
  | { kind: 'derived'; ref: string }
  | { kind: 'not_computed'; gap?: GapId };

/* ========================================================================== */

/** 焦点向量：全局联动状态，序列化进 URL，是 Linked Views 的唯一驱动源 */
export interface FocusVector {
  rqId: string;
  /** 公元纪年，可负；历史区间而非"最近 30 天" */
  timeFrom: number;
  timeTo: number;
  /** 原始纪年表述，如「崇祯二年十一月己巳」——保留史料说法，不覆盖 */
  timeLabel: string;
  dims: string[];
  worlds: WorldId[];
  /** 当前拾取对象；为空即聚合态 */
  focusNode: string | null;
  place: string | null;
  /** 该地点是否有几何（无则只能进「未定位」带） */
  placeHasGeometry: boolean;
}

export interface Hypothesis {
  id: string;
  title: string;
  /** 后端 hypothesis_type 入参不落库（G-H2），故此处只作展示 */
  supports: number;
  contradicts: number;
  /** 缺失证据条数 —— 与 supports/contradicts 同级展示，不可折叠 */
  missing: number;
  independentSources: number;
  coverage: 'LOW' | 'MEDIUM' | 'HIGH' | 'NOT_COMPUTED';
  /** 证伪条件：本假说在什么观测下不成立 */
  falsification: string;
  evidenceProvenance: Provenance;
}

export interface EvidenceChainStep {
  id: string;
  tier: 'fact_candidate' | 'claim' | 'observation' | 'evidence' | 'source_location' | 'variant';
  label: string;
  value: string;
  status?: ClaimStatus | FactStatus;
  provenance: Provenance;
  /** 该步是否可继续下钻 */
  drillable: boolean;
}

export interface SphereNode {
  id: string;
  label: string;
  kind: NodeKind;
  world: WorldId;
  /** 尺寸 ← 证据密度（条数，log 映射） */
  mentionCount: number;
  /** 亮度 ← 认识论状态 */
  status: ClaimStatus | FactStatus;
  /** 边权 ← 独立来源数（不是"关系强度"的玄学值） */
  independentClusters: number;
  year?: number;
  provenance: Provenance;
}

export interface SphereEdge {
  from: string;
  to: string;
  /** 四类认识论边级：线型语法，颜色不参与 */
  tier: 'observed' | 'supported' | 'hypothesized' | 'speculative';
  weight: number;
  /** 视图自推的边必须显式声明，不得伪装成记录在案的关系 */
  inferredByView: boolean;
}

/** 证据账本的一条 —— 支持/反证/缺失三列之一 */
export interface LedgerEntry {
  id: string;
  column: 'support' | 'oppose' | 'missing';
  text: string;
  layer: TextLayerType;
  locator: string;
  confidence?: number;
  /** 缺失列没有原文，只有"缺什么" */
  gapNote?: string;
  provenance: Provenance;
}

/** 阅读器的一行（带版面坐标才允许画行框；无坐标显示「无版面坐标」） */
export interface ReaderLine {
  n: number;
  /** 原页字形（影印不可变层的代表文字） */
  orig: string;
  ocr: string;
  transcription: string;
  normalized?: string;
  modern?: string;
  ocrConfidence: number;
  /** null = 该页无版面坐标 */
  bbox: [number, number, number, number] | null;
  hits: string[];
}

export interface TextVariant {
  id: string;
  group: string;
  text: string;
  type: 'ORTHOGRAPHIC' | 'PHONETIC' | 'GRAPHIC' | 'CORRUPTION' | 'INTERPOLATION';
  /** 分类依据由层的 provenance 决定，不写死规则 */
  decidedBy: string;
  confidence: number;
}

export interface CoverageCell {
  dim: string;
  bucket: string;
  count: number;
  level: 'NONE' | 'LOW' | 'MEDIUM' | 'HIGH';
  /** 当前后端只有 claim|observation 两类维度 ⇒ 12 维矩阵整体是 MOCK */
  provenance: Provenance;
}

export interface SourceCriticism {
  authenticity: 'AUTHENTIC' | 'PARTIAL' | 'FORGED' | 'UNKNOWN' | 'NOT_ASSESSED';
  independence: 'DIRECT' | 'POSSIBLY_DEPENDS_ON' | 'DEPENDS_ON' | 'UNKNOWN';
  knownBiases: string[];
  survivalNote: string;
}

/* ===================== V3 · FIELD（选定方向） ===================== */

/** 星云里的形状语法承载体 */
export type FieldKind = 'source' | 'observation' | 'fact' | 'social' | 'org';

/**
 * 星云节点。**位置 = 12 维度引力簇，是视图布局，不是记录在案的关系**；
 * 出现时刻 = 纪年；尺寸 = log 证据条数；颜色 = 认识论状态。
 */
export interface FieldNode {
  id: string;
  label: string;
  dim: number;
  kind: FieldKind;
  status: ClaimStatus | FactStatus;
  mentions: number;
  clusters: number;
  year: number;
  /** 后端取年失败（G-T1）⇒ 拒绝放进时间场，挂在球外 */
  drop?: boolean;
}

export interface FieldLink {
  a: string;
  b: string;
  /** 同维度 ⇒ 实线；跨相邻维度 ⇒ 虚线 */
  sameDim: boolean;
}
