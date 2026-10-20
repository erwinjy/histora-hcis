import { useEffect, useRef } from 'react';
import type { FieldLink, FieldNode } from '@/flows/shared/types';

/* ==========================================================================
   SphereCanvas —— V3 · FIELD 星云（Owner 选定方向）
   位置 = 类别布局槽位 + 确定性抖动（视图布局，非记录关系，也不是"12 维度归属"）
   出现时刻 = 后端换算出的纪年；颜色 = 行上的认识论状态
   后端未给逐节点记载数 ⇒ 大小不编码任何历史量；无换算纪年的条目移出时间场
   颜色一律从 CSS 变量读回，保持与 token 单一来源。
   ========================================================================== */

interface Props {
  nodes: FieldNode[];
  links: FieldLink[];
  year: number;
  focusId: string | null;
  onSelect: (id: string | null) => void;
  className?: string;
}

const DIMS = 12;

/** canvas 只能吃字面色，这里从 token 的 hex 派生，避免在代码里写死颜色 */
function rgbaOf(hex: string, a: number): string {
  const h = (hex || '').trim().replace('#', '');
  const n = h.length === 3 ? h.split('').map((c) => c + c).join('') : h;
  const r = parseInt(n.slice(0, 2), 16) || 0;
  const g = parseInt(n.slice(2, 4), 16) || 0;
  const b = parseInt(n.slice(4, 6), 16) || 0;
  return `rgba(${r},${g},${b},${a})`;
}
const TAU = Math.PI * 2;

/** 布局抖动：同一个 id 永远落在同一位置，否则每次刷新球都在乱动。
 *  只喂给坐标，不参与任何历史字段的生成。 */
function hash(s: string): number {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619);
  h ^= h >>> 15; h = Math.imul(h, 2246822507);
  h ^= h >>> 13; h = Math.imul(h, 3266489909);
  h ^= h >>> 16;
  return (h >>> 0) / 4294967296;
}

/** Fibonacci 球面均匀分布：12 个引力簇中心不扎堆也不留大空腔 */
function fib(i: number, n: number, seed: number): [number, number, number] {
  const k = i + seed * 0.37;
  const phi = Math.acos(Math.max(-1, Math.min(1, 1 - (2 * (k + 0.5)) / n)));
  const theta = Math.PI * (1 + Math.sqrt(5)) * (k + seed);
  return [Math.sin(phi) * Math.cos(theta), Math.cos(phi), Math.sin(phi) * Math.sin(theta)];
}

const ATTRACTORS = Array.from({ length: DIMS }, (_, i) => fib(i, DIMS, 0.5));

const VARS = [
  '--text-1', '--text-3', '--text-4', '--line', '--line-strong', '--edge-mid', '--edge-weak',
  '--ui-accent', '--sem-support', '--sem-oppose', '--sem-disputed', '--sem-observe',
  '--sem-inferred', '--sem-unknown', '--sem-gap', '--surface-base', '--surface-void',
];

export function SphereCanvas({ nodes, links, year, focusId, onSelect, className }: Props) {
  const wrap = useRef<HTMLDivElement | null>(null);
  const cv = useRef<HTMLCanvasElement | null>(null);
  const hover = useRef<string | null>(null);
  const V = useRef({ yaw: 0.6, pitch: 0.42, vy: 0, vp: 0 });
  const geom = useRef({ W: 0, H: 0, RAD: 0 });
  const pos = useRef(new Map<string, [number, number, number]>());
  const T = useRef<Record<string, string>>({});
  const live = useRef({ nodes, links, year, focusId, onSelect });
  live.current = { nodes, links, year, focusId, onSelect };

  useEffect(() => {
    const cs = getComputedStyle(document.documentElement);
    for (const k of VARS) T.current[k] = cs.getPropertyValue(k).trim();
  }, []);

  useEffect(() => {
    const canvas = cv.current;
    const host = wrap.current;
    if (!canvas || !host) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    let raf = 0;
    let dpr = Math.min(window.devicePixelRatio || 1, 2);

    const computePositions = () => {
      const { RAD } = geom.current;
      const m = new Map<string, [number, number, number]>();
      for (const n of live.current.nodes) {
        const a = ATTRACTORS[n.dim % DIMS];
        const j = fib(Math.floor(hash(n.id) * 6.99), 7, hash(n.id));
        if (n.drop) {
          // 后端没有换算纪年 ≠ 对象不存在：把它们放在球外固定壳层上，
          // 角度只由 id 决定（布局），不假装任何纪年或维度含义
          const theta = hash(n.id + 'g') * TAU;
          const R = RAD * 1.26;
          m.set(n.id, [Math.cos(theta) * R, Math.sin(theta) * R * 0.42, Math.sin(theta) * R * 0.5]);
          continue;
        }
        const R = RAD * (0.62 + 0.34 * hash(n.id + 'r'));
        m.set(n.id, [a[0] * R + j[0] * R * 0.3, a[1] * R + j[1] * R * 0.34, a[2] * R + j[2] * R * 0.3]);
      }
      pos.current = m;
    };

    const resize = () => {
      const r = host.getBoundingClientRect();
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      geom.current = { W: r.width, H: r.height, RAD: Math.max(60, Math.min(r.width, r.height) * 0.42) };
      canvas.width = Math.max(1, Math.floor(r.width * dpr));
      canvas.height = Math.max(1, Math.floor(r.height * dpr));
      canvas.style.width = `${r.width}px`;
      canvas.style.height = `${r.height}px`;
      computePositions();
    };
    resize();
    const ro = new ResizeObserver(resize);
    ro.observe(host);
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    const proj = (p: [number, number, number]) => {
      const { W, H, RAD } = geom.current;
      const cy = Math.cos(V.current.yaw), sy = Math.sin(V.current.yaw);
      const cp = Math.cos(V.current.pitch), sp = Math.sin(V.current.pitch);
      const x = p[0] * cy + p[2] * sy;
      const z0 = -p[0] * sy + p[2] * cy;
      const y = p[1] * cp - z0 * sp;
      const z = p[1] * sp + z0 * cp;
      const s = 1 + (z / RAD) * 0.22;
      return { x: W / 2 + x * s, y: H / 2 + y * s, z, s };
    };
    const ageOf = (n: FieldNode, yearNow: number) =>
      Math.max(0, Math.min(1, (yearNow - n.year) / 2 + 0.5));
    /** 未纪年对象不参与"时间生长"，但必须看得见 —— 固定半显，不套纪年动画 */
    const visOf = (n: FieldNode, yearNow: number) => (n.drop ? 0.55 : ageOf(n, yearNow));
    const colOf = (n: FieldNode) => {
      const t = T.current;
      if (n.drop) return t['--sem-gap'];
      if (n.status === 'ASSERTED' || n.status === 'REPORTED') return t['--sem-observe'];
      if (n.status === 'PROBABLE') return t['--sem-support'];
      if (n.status === 'DISPUTED' || n.status === 'RUMORED' || n.status === 'POSSIBLE' || n.status === 'UNCERTAIN')
        return t['--sem-disputed'];
      if (n.status === 'UNSUPPORTED' || n.status === 'DENIED') return t['--sem-oppose'];
      if (n.status === 'INFERRED') return t['--sem-inferred'];
      return t['--sem-unknown'];
    };

    const draw = () => {
      const { W, H, RAD } = geom.current;
      const t = T.current;
      const st = live.current;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      const bg = ctx.createRadialGradient(W / 2, H / 2, 20, W / 2, H / 2, Math.max(W, H) * 0.66);
      bg.addColorStop(0, t['--surface-base']);
      bg.addColorStop(1, t['--surface-void']);
      ctx.fillStyle = bg;
      ctx.fillRect(0, 0, W, H);

      /* 球体骨架 */
      ctx.strokeStyle = t['--edge-weak'];
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.arc(W / 2, H / 2, RAD, 0, TAU);
      ctx.stroke();
      for (let i = 1; i < 6; i++) {
        const a = (i / 6) * Math.PI;
        ctx.globalAlpha = 0.5;
        ctx.beginPath();
        ctx.ellipse(W / 2, H / 2, Math.abs(RAD * Math.cos(a)), RAD, 0, 0, TAU);
        ctx.stroke();
        ctx.beginPath();
        ctx.ellipse(W / 2, H / 2, RAD, Math.abs(RAD * Math.sin(a)), 0, 0, TAU);
        ctx.stroke();
      }
      ctx.globalAlpha = 1;

      const live_nodes = st.nodes.filter((n) => !n.drop && ageOf(n, st.year) > 0.02);

      /* 密度热壳：数据驱动的低频密度，不是装饰性辉光 */
      for (const n of live_nodes) {
        const p = pos.current.get(n.id);
        if (!p) continue;
        const q = proj(p);
        if (q.z < 0) continue;
        const a = 0.055 * ageOf(n, st.year) * (1 + Math.log10(1 + n.mentions) / 3);
        const rg = ctx.createRadialGradient(q.x, q.y, 0, q.x, q.y, 19 * q.s);
        rg.addColorStop(0, rgbaOf(t['--scale-5'], a));
        rg.addColorStop(1, rgbaOf(t['--scale-5'], 0));
        ctx.fillStyle = rg;
        ctx.beginPath();
        ctx.arc(q.x, q.y, 19 * q.s, 0, TAU);
        ctx.fill();
      }

      /* 关系：同维度实线，跨相邻维度虚线 */
      const idx = new Map(st.nodes.map((n) => [n.id, n]));
      for (const l of st.links) {
        const A = idx.get(l.a), B = idx.get(l.b);
        if (!A || !B) continue;
        const aa = visOf(A, st.year), bb = visOf(B, st.year);
        if (aa < 0.05 || bb < 0.05) continue;
        const pa = pos.current.get(l.a), pb = pos.current.get(l.b);
        if (!pa || !pb) continue;
        const qa = proj(pa), qb = proj(pb);
        const act = !st.focusId || st.focusId === l.a || st.focusId === l.b;
        ctx.strokeStyle = l.sameDim ? rgbaOf(t['--scale-5'], 0.42) : rgbaOf(t['--edge-mid'], 0.3);
        ctx.setLineDash(l.sameDim ? [] : [3, 3]);
        ctx.globalAlpha = act ? (st.focusId ? 1 : 0.5) * Math.min(aa, bb) : 0.05;
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(qa.x, qa.y);
        ctx.lineTo(qb.x, qb.y);
        ctx.stroke();
      }
      ctx.setLineDash([]);
      ctx.globalAlpha = 1;

      /* 节点：深度排序，远侧更暗更小 */
      const painted = st.nodes
        .map((n) => {
          const p = pos.current.get(n.id);
          return { n, q: proj(p ?? [0, 0, 0]), a: visOf(n, st.year) };
        })
        .sort((x, y) => x.q.z - y.q.z);

      for (const it of painted) {
        const { n, q, a } = it;
        if (a <= 0.02) continue;
        const near = st.focusId === n.id || hover.current === n.id;
        const linked =
          !st.focusId ||
          st.focusId === n.id ||
          st.links.some((l) => (l.a === st.focusId && l.b === n.id) || (l.b === st.focusId && l.a === n.id));
        ctx.globalAlpha = a * (st.focusId ? (linked ? 1 : 0.06) : 1) * (0.42 + 0.58 * ((q.z / RAD + 1) / 2));
        const r = Math.max(2.4, (2.6 + Math.log10(1 + n.mentions) * 4.2) * q.s) * a;
        const c = colOf(n);
        ctx.strokeStyle = c;
        ctx.fillStyle = c;
        ctx.lineWidth = 1.3;
        if (n.kind === 'observation') {
          ctx.fillRect(q.x - r * 0.85, q.y - r * 0.85, r * 1.7, r * 1.7);
        } else if (n.kind === 'source') {
          ctx.beginPath();
          ctx.moveTo(q.x, q.y - r * 1.3);
          ctx.lineTo(q.x + r, q.y);
          ctx.lineTo(q.x, q.y + r * 1.3);
          ctx.lineTo(q.x - r, q.y);
          ctx.closePath();
          ctx.stroke();
        } else if (n.kind === 'org') {
          ctx.beginPath();
          for (let i = 0; i < 6; i++) {
            const an = (i * Math.PI) / 3;
            const px = q.x + Math.cos(an) * r, py = q.y + Math.sin(an) * r;
            if (i) ctx.lineTo(px, py);
            else ctx.moveTo(px, py);
          }
          ctx.closePath();
          ctx.stroke();
        } else if (n.kind === 'fact') {
          ctx.beginPath();
          ctx.arc(q.x, q.y, r, 0, TAU);
          ctx.stroke();
          ctx.globalAlpha *= 0.4;
          ctx.beginPath();
          ctx.arc(q.x, q.y, r, 0, TAU);
          ctx.fill();
        } else {
          ctx.beginPath();
          ctx.arc(q.x, q.y, r, 0, TAU);
          ctx.stroke();
        }
        ctx.lineWidth = 1;
        if (near) {
          ctx.globalAlpha = 1;
          ctx.strokeStyle = t['--ui-accent'];
          ctx.beginPath();
          ctx.arc(q.x, q.y, r + 7, 0, TAU);
          ctx.stroke();
          ctx.fillStyle = t['--text-1'];
          ctx.font = '12px Inter,"Noto Sans SC",system-ui,sans-serif';
          ctx.fillText(n.label.slice(0, 20), q.x + r + 11, q.y + 4);
        } else if (!st.focusId && q.z > RAD * 0.78) {
          ctx.globalAlpha = 0.5;
          ctx.fillStyle = t['--text-3'];
          ctx.font = '10.5px Inter,"Noto Sans SC",system-ui,sans-serif';
          ctx.fillText(n.label.slice(0, 12), q.x + r + 6, q.y + 3);
        }
        ctx.globalAlpha = 1;
      }

      /* 三簇空位：后端无写入者，不生成假节点 */
      const ghosts = [
        { label: '认知层', dim: 9 },
        { label: '机制层', dim: 11 },
        { label: '反事实层', dim: 2 },
      ];
      for (const g of ghosts) {
        const A = ATTRACTORS[g.dim];
        const q = proj([A[0] * RAD * 0.9, A[1] * RAD * 0.9, A[2] * RAD * 0.9]);
        ctx.globalAlpha = q.z > 0 ? 0.85 : 0.25;
        ctx.setLineDash([2, 3]);
        ctx.strokeStyle = t['--sem-gap'];
        ctx.beginPath();
        ctx.arc(q.x, q.y, 9, 0, TAU);
        ctx.stroke();
        ctx.setLineDash([]);
        ctx.fillStyle = t['--sem-gap'];
        ctx.font = '10px ui-monospace,Consolas,monospace';
        ctx.fillText(`${g.label} 未计算`, q.x + 13, q.y + 3);
        ctx.globalAlpha = 1;
      }

      /* 无换算纪年条目：不进时间场，画在球外壳 */
      const dropped = st.nodes.filter((n) => n.drop).length;
      if (dropped) {
        ctx.setLineDash([2, 3]);
        ctx.strokeStyle = t['--sem-gap'];
        ctx.globalAlpha = 0.85;
        ctx.beginPath();
        ctx.arc(W / 2, H / 2 + RAD + 18, 7, 0, TAU);
        ctx.stroke();
        ctx.setLineDash([]);
        ctx.fillStyle = t['--sem-gap'];
        ctx.font = '10px ui-monospace,Consolas,monospace';
        ctx.fillText(`无换算纪年 ${dropped} 条 · 画在球外壳，不套纪年动画`, W / 2 + 18, H / 2 + RAD + 22);
        ctx.globalAlpha = 1;
      }
    };

    const step = () => {
      if (!reduced) {
        V.current.yaw += V.current.vy;
        V.current.pitch += V.current.vp;
        V.current.vy *= 0.92;
        V.current.vp *= 0.92;
        V.current.pitch = Math.max(-1.3, Math.min(1.3, V.current.pitch));
      }
      draw();
      raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);

    const pick = (mx: number, my: number): string | null => {
      const st = live.current;
      let best: { id: string; d: number } | null = null;
      for (const n of st.nodes) {
        if (visOf(n, st.year) < 0.05) continue;
        const p = pos.current.get(n.id);
        if (!p) continue;
        const q = proj(p);
        const d = Math.hypot(q.x - mx, q.y - my);
        const r = Math.max(12, (2.6 + Math.log10(1 + n.mentions) * 4.2) * q.s + 6);
        if (d < r && (!best || d < best.d)) best = { id: n.id, d };
      }
      return best?.id ?? null;
    };

    let drag: { x: number; y: number; m: number } | null = null;
    const onDown = (e: PointerEvent) => {
      drag = { x: e.clientX, y: e.clientY, m: 0 };
      host.setPointerCapture(e.pointerId);
    };
    const onMove = (e: PointerEvent) => {
      if (drag) {
        const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
        drag.x = e.clientX;
        drag.y = e.clientY;
        drag.m += Math.abs(dx) + Math.abs(dy);
        V.current.vy = dx * 0.005;
        V.current.vp = dy * 0.004;
        return;
      }
      const r = host.getBoundingClientRect();
      hover.current = pick(e.clientX - r.left, e.clientY - r.top);
      host.style.cursor = hover.current ? 'pointer' : 'grab';
    };
    const onUp = (e: PointerEvent) => {
      const m = drag?.m ?? 0;
      drag = null;
      if (m > 5) return;
      const r = host.getBoundingClientRect();
      live.current.onSelect(pick(e.clientX - r.left, e.clientY - r.top));
    };
    host.addEventListener('pointerdown', onDown);
    host.addEventListener('pointermove', onMove);
    host.addEventListener('pointerup', onUp);

    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
      host.removeEventListener('pointerdown', onDown);
      host.removeEventListener('pointermove', onMove);
      host.removeEventListener('pointerup', onUp);
    };
  }, []);

  return (
    <div ref={wrap} className={className} style={{ touchAction: 'none', cursor: 'grab' }}>
      <canvas
        ref={cv}
        role="img"
        aria-label="球形知识体星云：位置=12 维度引力簇（视图布局），出现时刻=纪年，大小=证据条数，颜色=认识论状态"
      />
    </div>
  );
}
