/**
 * 本地史料文件导入（P4 PHASE 2C）。
 *
 * 为什么是"路径 + 后端校验"而不是浏览器文件框：会话里的页面是从本机后端（http://127.0.0.1）
 * 载入的，不是 Tauri 本地页；`window.__TAURI__` 的 IPC 在远端源上没有授权（capabilities 只给
 * 本地源），所以**页面拿不到原生文件框**。这里不假装有：让用户给出文件路径，由后端
 * `path_policy.evaluate_import_path` 判定能不能读（只有已注册 PRIMARY/SOURCE 库、受控 staging
 * 或显式受信目录里的文件才允许），拒绝时把具名码原样显示。
 *
 * 这是一条真实写：成功当场返回 source_id / source_version_id / sha256 / vault_path，
 * 不是"排了个作业看起来成功"。
 */
import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Checkbox } from '@/components/ui/checkbox';
import { Input } from '@/components/ui/input';
import { Panel } from '@/components/histora/primitives';
import { sourceOps } from '@/api/writeOps';
import { WriteButton, WriteOutcome, useWrite } from '@/flows/shared/writeAction';

type Imported = { source_id: string; source_version_id: string; sha256: string;
                  deduplicated: boolean; vault_path: string; privacy_class: string;
                  import_root_kind: string; import_library_id: string | null };

export function SourceImportPanel() {
  const [path, setPath] = useState('');
  const [title, setTitle] = useState('');
  const [language, setLanguage] = useState('');
  const [localOnly, setLocalOnly] = useState(true);
  const write = useWrite<Imported>();
  const done = write.state.phase === 'ok' ? write.state.data : null;

  return (
    <Panel title="导入本地史料文件" meta={
      <span className="readout text-[10px] text-t4">POST /api/sources/import</span>
    }>
      <div className="flex flex-col gap-2">
        <label className="flex flex-col gap-1 text-[11.5px] text-t2">
          <span className="text-t3">文件的绝对路径（不预填任何路径；必须是已注册库 / 受控 staging 里的文件）</span>
          <Input value={path} onChange={(e) => setPath(e.target.value)} spellCheck={false}
                 className="readout text-[11.5px]"
                 placeholder="例如 E:\\史料库\\primary\\某档案.txt" />
        </label>
        <div className="grid grid-cols-2 gap-2">
          <label className="flex flex-col gap-1 text-[11.5px] text-t2">
            <span className="text-t3">标题（可空，空则由后端按文件名记）</span>
            <Input value={title} onChange={(e) => setTitle(e.target.value)}
                   className="text-[11.5px]" placeholder="例如 某县光绪年间粮价册" />
          </label>
          <label className="flex flex-col gap-1 text-[11.5px] text-t2">
            <span className="text-t3">语言（可空）</span>
            <Input value={language} onChange={(e) => setLanguage(e.target.value)}
                   className="readout text-[11.5px]" placeholder="例如 zh-Hant" />
          </label>
        </div>
        <label className="flex items-center gap-2 text-[11.5px] text-t2">
          <Checkbox checked={localOnly} onCheckedChange={(v) => setLocalOnly(v === true)} />
          只走本地（LOCAL_ONLY：不把原文发到任何外部服务）
        </label>
        <WriteButton label="导入这个文件" state={write.state}
                     blockedReason={path.trim() ? null : '文件路径还没填'}
                     onSubmit={async () => {
                       await write.run(() => sourceOps.importFile({
                         path: path.trim(),
                         local_only: localOnly,
                         ...(title.trim() ? { title: title.trim() } : {}),
                         ...(language.trim() ? { language: language.trim() } : {}),
                       }), 'POST /api/sources/import', 'sourceOps.importFile');
                     }} />
        <WriteOutcome state={write.state}
                      describe={(d: Imported) => `${d.source_version_id} · sha256 ${d.sha256.slice(0, 12)}…`} />
        {done ? (
          <div className="flex flex-col gap-1 border border-line bg-sunken p-2 text-[11px] leading-relaxed text-t2">
            <div>source_id <span className="readout text-t1">{done.source_id}</span></div>
            <div>source_version_id <span className="readout text-t1">{done.source_version_id}</span></div>
            <div>sha256 <span className="readout break-all text-t1">{done.sha256}</span></div>
            <div>vault_path <span className="readout break-all text-t1">{done.vault_path}</span></div>
            <div>导入根 <span className="readout text-t1">{done.import_root_kind}</span>
              {' · '}库 <span className="readout text-t1">{done.import_library_id ?? '未记录'}</span>
              {' · '}去重 <span className="readout text-t1">{done.deduplicated ? '是（同字节已存在）' : '否'}</span>
            </div>
            <div className="flex flex-wrap gap-2 pt-1">
              <Link to={`/reader/${encodeURIComponent(done.source_version_id)}`}
                    className="readout border border-accentline bg-selection/35 px-2 py-0.5 text-[10.5px] text-accentline">
                在 Reader 里打开这一版 →
              </Link>
              <Link to={`/object/${encodeURIComponent(done.source_id)}?kind=SOURCE`}
                    className="readout border border-line-strong px-2 py-0.5 text-[10.5px] text-t2 hover:border-accentline hover:text-t1">
                看这条 Source →
              </Link>
            </div>
          </div>
        ) : null}
        <p className="text-[10.5px] leading-relaxed text-t4">
          文件必须在已注册的 PRIMARY/SOURCE 库、受控 staging 或显式受信目录里；
          否则后端回 <span className="readout">SOURCE_IMPORT_PATH_NOT_ALLOWED</span>（403，拒绝里不带解析后的路径）。
          本机桌面窗口不提供原生文件框给这一页（页面来自本机后端而非 Tauri 本地源，IPC 未授权），
          这里不拿一个假按钮冒充它。
        </p>
      </div>
    </Panel>
  );
}
