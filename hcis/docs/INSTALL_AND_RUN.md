# HCIS RC0 — 安装 / 启动 / 退出 / 重启 / 卸载 (Windows)

适用版本：应用 0.2.0，数据库 schema 0002（锁定 0001 + 增量 0002），Framework v1.0 + 长时段记忆附录 v1.1，执行基线 v1.7 架构冻结 + Code-Locked Bootstrap v2.0。

本文件里的每条命令都在这台机器上实际执行过；未执行过的路径会被明确标注。

## 0. 依赖前提

| 组件 | 要求 | 本机实测 |
|---|---|---|
| Python | 3.12+（本项目用 3.13.14） | 见 `BUILD_MANIFEST.json` |
| Node | 18+（前端构建） | v24.18.1 |
| Rust | Tauri 2 打包 | cargo 1.98.1 |
| Ollama | 本地模型（可选，但 M1 门禁需要） | 运行于 `127.0.0.1:11434` |
| MinerU | 主 PDF 解析器（可缺省，走声明的降级链） | 见 `third_party/third_party.lock.resolved.json` |
| PaddleOCR | 主 OCR | paddleocr 3.7.0 + paddlepaddle 3.1.1 |

第三方能力不是硬前提：适配器在缺失时返回 `RESOURCES_MISSING`/`UNAVAILABLE`，链路按
`docs/04_INTEGRATION_MATRIX.md` 声明的降级路径继续，任务标 DEGRADED，不会伪装成功。

## 1. 后端

```bash
cd backend
python -m pip install --index-url https://pypi.org/simple -e .        # 或 pip install -e ".[dev]"
python -m hcis.main        # FastAPI 监听 127.0.0.1:8765
```

首次启动若尚未选择 Workspace，所有数据接口返回 503 + `STORAGE_UNAVAILABLE`（含
`allowed_actions`），而不是打开一个空库。

## 2. 前端（开发模式）

```bash
cd frontend
npm install
npm run dev                # Vite，默认 http://localhost:5173
npm run build              # 产出 dist/（本机已验证）
```

Mock 模式（无后端时演示 UI）：把 `.env.mock` 复制成 `.env.local` 后 `npm run dev`。
`.env.mock-notinit` / `.env.mock-unavail` 分别模拟首次启动与存储失联两种状态。
Mock 数据在 `src/api/fixtures*.ts` 中明确标注为 fixture，不作为任何真实数据结论的依据。

注意：Vite 默认只绑 IPv6 `::1`，探测端口要用 `http://localhost:5173` 而不是 `127.0.0.1`。

## 3. Windows 安装包（Tauri）

```bash
cd frontend
npm run tauri build
```

产物（本机 2026-10-06 11:18 实测生成，`7z l` 可核对）：

```text
frontend/src-tauri/target/release/bundle/nsis/HCIS_0.2.0_x64-setup.exe   1,945,596 B
  ├─ hcis.exe          6,416,384 B   ← Tauri 桌面壳 + 内嵌前端 dist/
  ├─ uninstall.exe
  └─ $PLUGINSDIR\*     NSIS 插件（8 项，无第 9 项）
```

**这个安装包里没有任何后端**：`tauri.conf.json` 的 `bundle.resources` 与 `bundle.externalBin`
都是空数组，列表里除壳与卸载器之外没有 Python 运行时、没有 `hcis/` 源码、没有依赖。
因此安装包只启动桌面壳，壳内前端按 `src/api/client.ts` 的 `IS_TAURI` 分支去连
`http://127.0.0.1:8765`；后端必须按第 1 节单独运行。后端没起来时前端不会白屏，而是
给出 `BACKEND_UNREACHABLE`（「后端是否已在 127.0.0.1:8765 启动？」）。

未做：安装后的交互式安装/卸载回归，也不打包内置 Python 后端。见 `KNOWN_LIMITATIONS.md`「桌面壳」条目。

## 4. Workspace 与数据库位置

首次启动选择 Workspace（简单模式：一个根目录；高级模式：分别指定 Database /
Source Vault / Derived / Cache / Logs / Backups）。支持非系统盘、中文、空格、Unicode
路径与可移动盘。

- 指针文件（Windows）：`%APPDATA%\HCIS\app.json`（可用 `HCIS_APP_CONFIG_DIR` 覆盖）
- Workspace 身份：`<root>/workspace.json` 内 `workspace_id` + 卷指纹 + 盘符
- 数据库内镜像身份：`hcis_meta.workspace_id`

三处必须一致；不一致判 `IDENTITY_MISMATCH` 而不是继续写。

命令行方式（无需 GUI 也可指定）：

```bash
export HCIS_WORKSPACE_ROOT="D:/历史档案/hcis-workspace"
```

## 5. 迁移 / 备份 / 搬迁

```bash
cd backend
alembic upgrade head                                   # 迁移（URL 由 Workspace 解析）
```

数据库搬迁走 `POST /api/workspace/component {component:"database", path:...}`，
按 暂停任务 → 停写 → WAL checkpoint → SQLite backup API → fsync → integrity_check →
schema/workspace_id 校验 → 原子切换 → 恢复 顺序执行；任一步失败则旧库保持有效且
配置仍指向旧库，并在搬迁前生成 safety copy。备份：`POST /api/workspace/backup`，
恢复：`POST /api/workspace/restore`。

## 6. 退出 / 重启 / 卸载

- 退出：关闭窗口只停止前端外壳；后端是独立进程，需 `Ctrl+C`（或结束该 python 进程）。SQLite 用
  WAL，正常退出时 checkpoint，不需要额外清库动作。
- 重启：直接再次启动；未完成的 Job 以 `QUEUED`/`RUNNING` 状态与 stage 记录留在库里，
  重启后按 stage 续跑（`GET /api/jobs`，`POST /api/jobs/{id}/retry`）。
- 卸载：Windows「设置 → 应用」卸载 `HCIS`，只移除桌面壳与卸载器；安装器不管理后端进程，
  卸载前请自行停止 python 后端。卸载**不会**删除任何数据——Workspace 目录
  （含 Source Vault 原始字节与数据库）需用户自行决定是否删除。删除 `%APPDATA%\HCIS`
  只移除指针配置，不影响 Workspace 内容。

## 7. 自检

```bash
python scripts/verify_code_lock.py           # 必须 PASS
python scripts/verify_bootstrap.py           # 必须 PASS
cd backend && python -m pytest tests -q -rs  # 637 通过 / 0 跳过 / 0 失败（本机实测）
python scripts/third_party_healthcheck.py    # 第三方就绪状态（退出码只判"必需角色有没有可用实现"）
python scripts/final_seal.py                 # 只读封板一致性检查：报告里的数字 vs 证据文件里的数字
python scripts/real_corpus_run.py            # docs/12 HARD GATE，真实史料
cd backend && HCIS_APP_CONFIG_DIR=... python -m hcis.main   # 再跑 UI 走查（见 frontend/tools/browser_real_sweep.mjs）
python scripts/seed_ui_workspace.py <workspace_root>        # 通过真实 HTTP API 播种一个隔离工作区
cd frontend && OUT_DIR=<workspace 同级的 .scratch/ui-verify> node tools/browser_real_sweep.mjs
```

`third_party_healthcheck.py` 与 `final_seal.py` 是本会话补上的：前者此前只在文档里被引用而**并不存在**，
后者用于防止"报告说了一套、证据文件里是另一套"。两条命令都在本机实际跑过并写入交付清单。

`GET /api/system/modules` 会报告适配器健康、可选路由挂载状态与流水线阶段清单，
是判断"哪一部分真的可用"的第一入口。
