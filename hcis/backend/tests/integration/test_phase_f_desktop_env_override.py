"""GAP-E32：桌面启动器说"高级用户可以自己指到别处"，那它必须真的指到别处。

实测经过：Phase F 的 F16 门给 exe 传了 HCIS_APP_CONFIG_DIR / HCIS_WORKSPACE_ROOT
两个覆盖，本意是把这次测量隔离在 scratch 里；结果 exe 旁边的
`desktop/dist/HCIS/runtime/workspace/` 里长出了一个真工作区，指针也指向它 ——
`prepare_env()` 返回的是硬编码的 runtime/*，`ensure_workspace()` 拿的正是这个返回值，
而环境变量只是被 setdefault 保留下来没人用。承诺与行为不一致，还把状态写进了交付树。

两条测试各钉一侧：
  * 给了覆盖 ⇒ 返回值就是覆盖目标（且环境变量没被改掉）
  * 没给覆盖 ⇒ 落在 exe 同级 runtime/，绝不落到 %APPDATA%\\HCIS
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

ROOT = Path(r"D:\Project\历史知识库")
DESKTOP = ROOT / "desktop"
BACKEND = ROOT / "hcis" / "backend"
for p in (str(BACKEND), str(DESKTOP)):
    if p not in sys.path:
        sys.path.insert(0, p)

_spec = importlib.util.spec_from_file_location("hcis_desktop", DESKTOP / "hcis_desktop.py")
launcher = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(launcher)


def test_explicit_overrides_are_the_ones_that_take_effect(tmp_path, monkeypatch):
    cfg = tmp_path / "given_config"
    ws = tmp_path / "given_workspace"
    monkeypatch.setenv("HCIS_APP_CONFIG_DIR", str(cfg))
    monkeypatch.setenv("HCIS_WORKSPACE_ROOT", str(ws))
    home = tmp_path / "exe_home"
    env = launcher.prepare_env(home)

    assert Path(env["config_dir"]) == cfg, env
    assert Path(env["workspace"]) == ws, env
    # 承诺的另一半：这两个目录必须是真被建出来的，ensure_workspace 才不会撞空目录
    assert cfg.is_dir() and ws.is_dir(), env
    # 而且环境变量必须仍然等于给进去的值（不能一份返回值、一份 env 互相打脸）
    assert os.environ["HCIS_APP_CONFIG_DIR"] == str(cfg)
    assert os.environ["HCIS_WORKSPACE_ROOT"] == str(ws)
    # exe 旁边不该长出没人认领的实例目录
    assert not (home / "runtime" / "workspace" / "workspace.json").exists()


def test_default_pins_the_instance_next_to_the_exe_not_the_user_pointer(tmp_path, monkeypatch):
    monkeypatch.delenv("HCIS_APP_CONFIG_DIR", raising=False)
    monkeypatch.delenv("HCIS_WORKSPACE_ROOT", raising=False)
    home = tmp_path / "exe_home"
    env = launcher.prepare_env(home)

    assert Path(env["config_dir"]) == home / "runtime" / "config", env
    assert Path(env["workspace"]) == home / "runtime" / "workspace", env
    appdata = Path(os.environ.get("APPDATA", "")) / "HCIS"
    assert appdata not in (Path(env["config_dir"]), Path(env["workspace"])), env
    assert os.environ["HCIS_APP_CONFIG_DIR"] == str(home / "runtime" / "config")
