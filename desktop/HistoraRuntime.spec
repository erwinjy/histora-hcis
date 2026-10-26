# -*- mode: python ; coding: utf-8 -*-
"""Histora D1 无头后端运行时（PyInstaller onedir）。

和 RC0 的 HCIS.spec 是两个产物，不覆写它：那个 exe 是 RC0 交付证据的一部分，
它里面装的还是 RC0 后端（128 个文件、摘要 bd852a0d…），而这里必须装 L3.3 已验收的那一棵。

三条不能省的自检：

1. 必需子模块**由产品自己的 main.py 派生**，不是手抄清单。RC0 的第一次打包收到了 0 个
   hcis 子模块（backend 不在 sys.path 上），构建照样报成功，所有 importlib 按名挂载的
   可选路由静默缺席。手抄清单下一次漂移时同样无人报警，所以这里直接用 AST 读
   `OPTIONAL_ROUTERS` 的模块字面量与 `from … import router` 的模块，缺一个就中止。
2. 前端必须是刚构建出来的 dist，不收上一轮的 bundle。
3. console=False：桌面外壳要求"没有可见的 Python/控制台窗口"，日志改由
   `--log-file` 落盘（hcis_desktop.py 的 _Tee），所以这里不再靠控制台窗口给人看端口。
"""
import ast
from pathlib import Path
import sys

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = Path(SPECPATH).resolve().parent          # 仓库根，例如 D:\Project\历史知识库
BACKEND = ROOT / "hcis" / "backend"
PKG = BACKEND / "hcis"
FRONT_DIST = ROOT / "histora-instrument" / "dist"
MAIN_PY = PKG / "main.py"

if not BACKEND.is_dir():
    raise SystemExit(f"SPEC_ABORT 后端树不存在：{BACKEND}")
if not MAIN_PY.is_file():
    raise SystemExit(f"SPEC_ABORT 产品入口不存在：{MAIN_PY}")
index = FRONT_DIST / "index.html"
if not index.is_file():
    raise SystemExit(f"SPEC_ABORT 前端未构建：{index}（先 npm run build）")

# collect_submodules 用"当前进程的 import 路径"找包，Analysis 的 pathex 对它无效。
sys.path.insert(0, str(BACKEND))


MIGRATIONS = PKG / "migrations"


def real_module(dotted: str) -> bool:
    """这个名字在磁盘上真的是个模块吗（.py 或包目录）。

    不做这层校验，派生清单会因为 `"hcis.domain.models." + name` 这种半截字符串而要求一个
    根本不存在的模块，检查于是**永远红** —— 那是量具坏了，不是产品坏了。
    """
    if not dotted.startswith("hcis"):
        return False
    parts = dotted.strip(".").split(".")
    if "" in parts:
        return False
    base = BACKEND.joinpath(*parts)
    return base.with_suffix(".py").is_file() or base.is_dir()


def required_modules() -> list[str]:
    """必需模块 = 整棵 hcis 包里所有 import 与动态 import 字面量的并集，不是手抄清单。

    四种写法都要覆盖，漏一种就等于给那条路径关掉报警：
    - `from hcis.api.routes import audit as audit_routes` —— 子模块名在 alias 里，
      只记 node.module 会得到 `hcis.api.routes` 这个包名，九条静态路由一条都要求不到；
    - `from hcis.api.routes.health import router` —— 模块名在 node.module 上；
    - `OPTIONAL_ROUTERS = [(…, "hcis.api.routes.gates", "router"), …]` —— 运行期 importlib
      按字符串挂载，静态分析看不见，也正是当年静默丢包的那一批；
    - 函数体内的延迟 import（`from hcis.workers.engine import JobEngine`、
      `hcis.services.graph_scope`）—— 只扫入口文件会整类漏掉。

    alembic 的 `versions/000X_*.py` 不算必需项：文件名以数字开头，本来就不是可 import 的
    模块名（collect_submodules 收不到），它们作为 datas 随包，这里若要求就是假红。
    """
    names: set[str] = set()
    scanned = 0
    for source in sorted(PKG.rglob("*.py")):
        if "__pycache__" in source.parts or MIGRATIONS in source.parents or source == MIGRATIONS:
            continue
        scanned += 1
        tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                if real_module(node.module):
                    names.add(node.module.strip("."))
                for alias in node.names:
                    child = f"{node.module.strip('.')}.{alias.name}"
                    if real_module(child):
                        names.add(child)
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    if real_module(alias.name):
                        names.add(alias.name.strip("."))
            elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                value = node.value.strip(".")
                if value.startswith("hcis.") and real_module(value):
                    names.add(value)
    if not names:
        raise SystemExit(f"SPEC_ABORT 扫了 {scanned} 个文件却派生不出任何必需模块"
                         f"（读码方式错了，不是产品没了）")
    return sorted(n for n in names if not n.endswith(".router"))


required = required_modules()
collected = collect_submodules("hcis")
collected_set = set(collected)


def satisfied(name: str) -> bool:
    if name in collected_set:
        return True
    # 包目录本身不出现在 collect_submodules 的结果里时，它的任一子模块在场即算收到
    return any(child.startswith(name + ".") for child in collected_set)


missing = sorted(name for name in required if not satisfied(name))
if missing:
    raise SystemExit(f"SPEC_ABORT hcis 子模块没收全，缺：{missing}（共收到 {len(collected)} 个，"
                     f"要求 {len(required)} 个；检查 {BACKEND} 是否在 sys.path 上）")
print(f"SPEC OK：派生必需模块 {len(required)} 个全部在场；收集 hcis 子模块 {len(collected)} 个")

hiddenimports = list(collected) + collect_submodules("uvicorn") + [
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
# 打包取舍（写明，不是遗漏）：paddle/cv2/torch 这一类合计 ~500MB 且带 GPU DLL，收进来
# 会把"可运行的桌面应用"变成几 GB 的半成品；排除后适配器按名导入失败，后端本来就把它
# 显示成 UNAVAILABLE / RESOURCES_MISSING（不是静默降级），所以这个 exe 里的扫描-OCR 链
# 只能如实报"未接入"。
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
    name="HCIS-Runtime",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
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
    name="HCIS-Runtime",
)
