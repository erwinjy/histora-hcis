import { useEffect, useState, type ReactNode } from 'react';
import { NavLink } from 'react-router-dom';
import {
  Activity,
  Boxes,
  Cpu,
  Database,
  Download,
  GitCompareArrows,
  Target,
} from 'lucide-react';
import { StatusStrip } from '@/components/histora/primitives';
import { cn } from '@/lib/utils';

/* ==========================================================================
   AppShell —— 球为主场：侧栏默认收成 64px 图标条，悬停/⌘B 展开为 224px 覆盖层。
   展开时不挤压球体（token 规则：联动期间禁止 layout shift），所以侧栏是 absolute 覆盖。
   侧栏里只放"工具页"——它们不是知识对象，不该占据球。
   ========================================================================== */

export const TOOLS = [
  { id: 'acquisition', label: '史料采集', icon: Download, note: 'Acquisition Engine' },
  { id: 'models', label: '模型控制', icon: Cpu, note: 'FIXED / PREFERRED / AUTO' },
  { id: 'runs', label: 'ResearchRun', icon: GitCompareArrows, note: '运行与差异对比' },
  { id: 'golden', label: 'Golden 回归', icon: Target, note: '判别力验收' },
  { id: 'audit', label: '审计与裁决', icon: Activity, note: 'Adjudication 留痕' },
  { id: 'storage', label: '库与隐私', icon: Database, note: 'Vault 不可变 · LOCAL_ONLY' },
] as const;

export const VIEWS = [
  { id: 'rq', label: '研究问题', icon: Target, note: 'RQ 与竞争假说' },
  { id: 'timeline', label: '时间轴', icon: Activity, note: '记载层分带 · 含取年失败' },
  { id: 'coverage', label: '覆盖与缺口', icon: Boxes, note: '后端真有的维度 × bucket' },
  { id: 'conflicts', label: '冲突组', icon: GitCompareArrows, note: '并存不裁决' },
  { id: 'entities', label: '实体', icon: Database, note: '计数来自 /api/entities · 地名无几何' },
] as const;

export function AppShell({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(false);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'b') {
        e.preventDefault();
        setOpen((v) => !v);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  return (
    <div className="flex h-screen flex-col overflow-hidden bg-canvas">
      <div className="relative flex min-h-0 flex-1">
        <aside
          onMouseEnter={() => setOpen(true)}
          onMouseLeave={() => setOpen(false)}
          className={cn(
            'absolute inset-y-0 left-0 z-40 flex flex-col border-r border-line bg-base/95 backdrop-blur transition-[width] duration-[var(--dur-base)]',
            open ? 'w-[224px]' : 'w-[64px]',
          )}
        >
        <NavLink
          to="/"
          className="flex h-9 items-center gap-2 border-b border-line px-4 text-accentline hover:bg-overlay"
          title="回到球形知识体"
        >
          <Boxes size={15} className="shrink-0" />
          {open ? <span className="readout text-[11px] tracking-[0.18em]">SPHERE</span> : null}
        </NavLink>
        <nav className="flex flex-1 flex-col gap-0.5 overflow-y-auto p-2">
          {open ? <div className="readout px-2 pt-1 pb-1 text-[9.5px] tracking-[0.14em] text-t4">知识视图</div> : null}
          {VIEWS.map((t) => (
            <NavLink key={t.id} to={`/${t.id}`}
              className={({ isActive }) => cn(
                'flex items-center gap-2.5 rounded-sm px-2 py-1.5 text-[12px] text-t2 hover:bg-overlay hover:text-t1',
                isActive && 'bg-overlay text-accentline')}
              title={open ? undefined : t.label}>
              <t.icon size={15} className="shrink-0" />
              {open ? (
                <span className="flex min-w-0 flex-col leading-tight">
                  <span className="truncate">{t.label}</span>
                  <span className="readout truncate text-[9.5px] text-t4">{t.note}</span>
                </span>
              ) : null}
            </NavLink>
          ))}
          {open ? <div className="readout mt-2 px-2 pb-1 text-[9.5px] tracking-[0.14em] text-t4">工具</div> : null}
          {TOOLS.map((t) => (
            <NavLink
              key={t.id}
              to={`/tools/${t.id}`}
              className={({ isActive }) =>
                cn(
                  'flex items-center gap-2.5 rounded-sm px-2 py-1.5 text-[12px] text-t2 hover:bg-overlay hover:text-t1',
                  isActive && 'bg-overlay text-accentline',
                )
              }
              title={open ? undefined : t.label}
            >
              <t.icon size={15} className="shrink-0" />
              {open ? (
                <span className="flex min-w-0 flex-col leading-tight">
                  <span className="truncate">{t.label}</span>
                  <span className="readout truncate text-[9.5px] text-t4">{t.note}</span>
                </span>
              ) : null}
            </NavLink>
          ))}
        </nav>
        <div className="border-t border-line px-3 py-2 text-[10px] leading-relaxed text-t4">
          {open ? (
            <>
              <div className="readout">⌘/Ctrl + B 折叠</div>
              <div>知识对象不设页面：全在球上按维度簇与时间片展开</div>
            </>
          ) : (
            <div className="readout text-center">⌘B</div>
          )}
        </div>
      </aside>
        <main
          className="min-w-0 flex-1 overflow-auto transition-[padding] duration-[var(--dur-base)] ease-[var(--ease-out)]"
          style={{ paddingLeft: open ? 224 : 64 }}
        >
          {children}
        </main>
      </div>
      <StatusStrip />
    </div>
  );
}
