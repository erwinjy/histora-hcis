# -*- mode: python ; coding: utf-8 -*-
"""HCIS 桌面 exe（PyInstaller onedir）。

为什么 onedir 不是 onefile：onefile 每次启动要把整个运行时解到临时目录，
崩了现场就没了；onedir 的 HCIS.exe 旁边就是 _internal，能直接查。
"双击就能跑"由 HCIS.exe / start.bat 满足，不把整个运行时塞进单个二进制。

必须显式声明的东西（漏了就是"打出来能跑、点开就崩"那一类）：
- collect_submodules('hcis')：主程序用 importlib 按字符串挂载可选子路由与适配器，
  静态分析看不见这些模块名。
- collect_submodules('uvicorn')：uvicorn 的 loop / protocol 实现也是运行期按名选。
- hcis 包内非 .py 数据（json / mako）作为 datas 带上。
- ui：前端 dist，启动器从 _MEIPASS/ui 读取。
"""
from pathlib import Path
import sys

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = Path(SPECPATH).resolve().parent          # D:\Project\历史知识库
BACKEND = ROOT / "hcis" / "backend"
FRONT_DIST = ROOT / "histora-instrument" / "dist"

# collect_submodules 是用"当前进程的 import 路径"去找包的；Analysis 的 pathex
# 对它没有影响。第一次打包时这里收到 0 个 hcis 子模块（因为 backend/ 不在
# sys.path 上），结果所有用 importlib 按字符串挂载的可选路由全部静默缺席，
# 构建却报成功。所以先把包路径放进来，再收，再断言确实收到了。
sys.path.insert(0, str(BACKEND))

hiddenimports = []
hcis_subs = collect_submodules("hcis")
REQUIRED_SUBS = [
    "hcis.api.routes.gates", "hcis.api.routes.model_control", "hcis.api.routes.acquisition",
    "hcis.api.routes.models", "hcis.api.routes.external", "hcis.api.routes.knowledge",
    "hcis.api.routes.search", "hcis.api.routes.research", "hcis.api.routes.storage",
    "hcis.api.routes.sources", "hcis.api.routes.jobs", "hcis.api.routes.datasets",
    "hcis.api.routes.audit", "hcis.workers", "hcis.services.graph_scope",
]
missing_required = sorted({m for m in REQUIRED_SUBS
                           if m not in hcis_subs and not any(s.startswith(m + ".") for s in hcis_subs)})
if missing_required:
    raise SystemExit(f"SPEC_ABORT hcis 子模块没收全，缺：{missing_required}"
                     f"（共收到 {len(hcis_subs)} 个；检查 {BACKEND} 是否存在）")
hiddenimports += hcis_subs
print(f"SPEC OK：收集 hcis 子模块 {len(hcis_subs)} 个，必需项全部在场")
hiddenimports += collect_submodules("uvicorn")
hiddenimports += [
    "anyio._backends._asyncio",
    "python_multipart",
    "pydantic_settings",
    "sqlalchemy.dialects.sqlite",
    "httpx._transports.default",
    "email.mime.text",
]

datas = [
    (str(FRONT_DIST), "ui"),
    (str(BACKEND / "hcis" / "migrations"), "hcis/migrations"),
]
datas += collect_data_files("hcis")

excludes = ["tkinter", "matplotlib", "PyQt5", "IPython"]
# 打包取舍（必须写明，不是遗漏）：paddle / paddleocr / cv2 合计 ~500MB 且带 GPU DLL，
# 收进来会让"可运行的 exe"变成数 GB 的半成品；排除后适配器在运行期按名导入失败，
# 后端本来就把它显示成 UNAVAILABLE / RESOURCES_MISSING（不是静默降级）。
# 代价：这个 exe 里的扫描-OCR 链只能报"未接入"，要跑 OCR 请用源码 + 本机 paddle。
for _heavy in ("paddle", "paddleocr", "cv2", "torch", "transformers", "scipy", "sklearn"):
    excludes.append(_heavy)

a = Analysis(
    [str(Path(SPECPATH) / "hcis_desktop.py")],
    pathex=[str(BACKEND)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="HCIS",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,          # 日志窗口留着：端口号和健康检查结果要在里面看得见
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="HCIS",
)
