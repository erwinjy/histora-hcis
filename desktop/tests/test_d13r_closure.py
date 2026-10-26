# -*- coding: utf-8 -*-
"""Owner 2026-10-23「RC1-D13-29」PHASE 6：正常关闭的定向测试。

这里量的是三件各自会单独坏掉的事：
① 有一条**只有外壳能触发**的正常退出入口（否则 PHASE 6 的收尾代码永远轮不到执行 ——
   外壳原来只会 `taskkill /T /F`，实测每次"用户关窗口"都留一份未合并 WAL）；
② 收尾用的检查点按 SQLite 自己的结果列判定（`_checkpoint_and_read_results` 那边已测，
   这里测的是 `shutdown_checkpoint` 的**该不该动手**与动手之后的披露）；
③ 这条通道只能是**写方法**。归属凭据只在 `WRITE_METHODS` 上被强制，注册成 GET 的话
   既绕过凭据、又会被 SPA 的 catch-all（它接管所有 GET 路径）吃掉 —— 那种写法下
   "只有拿着本轮凭据的外壳能安排这次退出"这句话就是假的。所以这里除了正/负例，
   还带一条 GET 同路径必须 404 的对照，以及一条对着源码钉方法与路径的静态守卫。

判据一律双向：正例放行 + 反例变红 + 撤除对照（不装中间件时那条 POST 必须变回成功），
否则"被拒"可能来自 TestClient 的默认行为，这条测试就成了恒绿的装饰。
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

DESKTOP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(DESKTOP))

import hcis_desktop as launcher  # noqa: E402

NONCE = "closure-owner-nonce"
PORT = 8793
ROUTE = launcher.SHUTDOWN_ROUTE


class FakeServer:
    def __init__(self):
        self.should_exit = False


def build(*, nonce: str | None = NONCE, armed: bool = True,
          guard: bool = True) -> tuple[FastAPI, dict]:
    """按 `build_app` 的真实形状摆一个应用：先注册退出通道，再注册 SPA 的 catch-all。

    两个顺序都摆了一遍：catch-all 是 **GET** 路由，POST 不会被它吃掉；
    这条不是洁癖 —— 把退出通道注册成 GET 的那一种写法，正是会落到 catch-all 手里的写法。
    """
    app = FastAPI()
    holder: dict = {"server": FakeServer() if armed else None, "requested_at": None}
    launcher.install_shutdown_route(app, holder)

    @app.get("/{fallback:path}", include_in_schema=False)
    def spa_fallback(fallback: str):  # noqa: ARG001
        if fallback.split("/", 1)[0] in ("api", "health"):
            return JSONResponse({"detail": {"code": "NO_ROUTE", "path": "/" + fallback}},
                                status_code=404)
        return {"shell": True}

    if guard:
        launcher.install_local_access_guard(app, owner_nonce=nonce, bound_port=PORT)
    return app, holder


def post(client: TestClient, headers: dict | None = None):
    return client.post(ROUTE, headers={"host": f"127.0.0.1:{PORT}", **(headers or {})})


# ------------------------------------------------------------------ 触发通道
def test_shutdown_route_answers_409_until_the_server_is_armed():
    app, holder = build(armed=False)
    with TestClient(app) as client:
        answer = post(client, {"x-histora-owner": NONCE})
    assert answer.status_code == 409, answer.text
    assert answer.json()["detail"]["code"] == "SHUTDOWN_NOT_ARMED"
    assert holder["requested_at"] is None, "没装配好就声称已经安排了退出"


def test_shutdown_route_asks_the_server_to_exit_and_says_what_it_is_not():
    app, holder = build()
    with TestClient(app) as client:
        answer = post(client, {"x-histora-owner": NONCE})
    assert answer.status_code == 200, answer.text
    body = answer.json()
    assert body["accepted"] is True and body["mode"] == "graceful"
    assert holder["server"].should_exit is True, "200 但没真的安排退出 = 空头承诺"
    assert isinstance(holder["requested_at"], float)
    # 这条声明是判据的一部分：收尾不是恢复的替代品（Owner PHASE 6 原话）。
    assert "不是恢复的替代品" in body["then"]


def test_only_the_holder_of_the_owner_credential_can_trigger_it():
    app, holder = build()
    with TestClient(app) as client:
        bare = post(client)
        wrong = post(client, {"x-histora-owner": "a-different-instances-nonce"})
    assert bare.status_code == 403 and bare.json()["detail"]["code"] == "OWNER_CREDENTIAL_REQUIRED"
    assert wrong.status_code == 403
    assert wrong.json()["detail"]["code"] == "OWNER_CREDENTIAL_MISMATCH"
    assert holder["server"].should_exit is False, "被拒的两发都不许已经安排退出"


def test_the_guard_itself_is_what_refuses_not_the_test_client():
    """撤除对照：不装中间件时同一条 POST 必须成功。否则上面的 403 可能来自别处。"""
    app, holder = build(guard=False)
    with TestClient(app) as client:
        answer = post(client)
    assert answer.status_code == 200, answer.text
    assert holder["server"].should_exit is True


def test_no_nonce_negotiated_means_no_graceful_exit_channel():
    """`--owner-nonce` 缺席（裸跑）时写入一律 WRITE_REQUIRES_OWNER_NONCE：
    这条通道不能变成"任何本机进程都能关掉服务"的后门。"""
    app, holder = build(nonce=None)
    with TestClient(app) as client:
        answer = post(client, {"x-histora-owner": NONCE})
    assert answer.status_code == 403
    assert answer.json()["detail"]["code"] == "WRITE_REQUIRES_OWNER_NONCE"
    assert holder["server"].should_exit is False


# ------------------------------------------------------------------ 注册顺序
def test_the_channel_is_write_only_so_the_credential_gate_actually_applies():
    """退出通道必须是写方法：`install_local_access_guard` 只对 WRITE_METHODS 查归属凭据。

    注册成 GET 的话，同一条路径既会被 SPA 的 catch-all 接管（它匹配所有 GET 路径），
    又完全绕过凭据 —— 那时候"只有外壳能安排这次退出"这句话就是假的。
    """
    app, holder = build()
    with TestClient(app) as client:
        answer = client.get(ROUTE, headers={"host": f"127.0.0.1:{PORT}",
                                            "x-histora-owner": NONCE})
    assert answer.status_code == 404, "GET 也能触发 = 这条通道在凭据门禁之外"
    assert holder["server"].should_exit is False


def test_the_route_is_a_post_on_the_declared_path():
    """静态守卫：装饰的方法与路径写错一个，上面那些行为测试就会因为别的原因变红，
    所以这里直接对着源码再钉一遍。"""
    tree = ast.parse((DESKTOP / "hcis_desktop.py").read_text(encoding="utf-8"))
    maker = next(node for node in ast.walk(tree)
                 if isinstance(node, ast.FunctionDef) and node.name == "install_shutdown_route")
    methods = []
    for node in ast.walk(maker):
        if (isinstance(node, ast.FunctionDef) and node.decorator_list
                and isinstance(node.decorator_list[0], ast.Call)):
            call = node.decorator_list[0]
            first = call.args[0] if call.args else None
            # 路径可能是字面量，也可能是那个常量名 —— 两种都要认，但常量名要能对上常量本身。
            path = (first.value if isinstance(first, ast.Constant) else
                    first.id if isinstance(first, ast.Name) else None)
            methods.append((getattr(call.func, "attr", ""), path))
    assert methods == [("post", "SHUTDOWN_ROUTE")], methods
    assert launcher.SHUTDOWN_ROUTE == "/api/desktop/shutdown"


def test_build_app_wires_the_holder_so_the_channel_is_not_permanently_409():
    source = (DESKTOP / "hcis_desktop.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    build_app = next(node for node in ast.walk(tree)
                     if isinstance(node, ast.FunctionDef) and node.name == "build_app")
    wired = [node for node in ast.walk(build_app)
             if isinstance(node, ast.Call)
             and getattr(node.func, "id", "") == "install_shutdown_route"]
    assert len(wired) == 1, "build_app 里这条通道的注册应当恰好一次，实测 %d 次" % len(wired)
    # 而且 _serve 必须真的把 holder 交出去、并在 uvicorn 起来后填上 server，
    # 否则那条路由只会恒回 409。
    serve = next(node for node in ast.walk(tree)
                 if isinstance(node, ast.FunctionDef) and node.name == "_serve")

    def holds_server(node: ast.AST) -> bool:
        target = node.targets[0] if (isinstance(node, ast.Assign) and node.targets) else None
        return (isinstance(target, ast.Subscript)
                and isinstance(target.value, ast.Name)
                and target.value.id == "shutdown_holder"
                and isinstance(target.slice, ast.Constant)
                and target.slice.value == "server")

    armed = [node.lineno for node in ast.walk(serve) if holds_server(node)]
    server_built = [node.lineno for node in ast.walk(serve)
                    if isinstance(node, ast.Call)
                    and getattr(node.func, "attr", "") == "Server"]
    handed_over = [node.lineno for node in ast.walk(serve)
                   if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "build_app"
                   and len(node.args) == 3
                   and getattr(node.args[2], "id", "") == "shutdown_holder"]
    assert armed and server_built and min(armed) > max(server_built), (
        "holder[\"server\"] 必须在 uvicorn.Server 建好之后赋值，否则路由永远 409")
    assert len(handed_over) == 1, "build_app 必须把 shutdown holder 交出去，实测 %d 处" % (
        len(handed_over))


# ------------------------------------------------------------------ 收尾的边界
def test_checkpoint_modes_and_budget_are_named_fields_not_defaults():
    # 判据要读的键必须**在场**；缺席与 0 是两件事（`.get(...)` 不许混）。
    root = DESKTOP.parent / "temp" / "d13r" / ("closure-" + __name__)
    root.mkdir(parents=True, exist_ok=True)
    result = launcher.shutdown_checkpoint(root / "不在.db", root, root / "runtime")
    for key in ("attempted", "reason", "state_at_shutdown", "steps", "complete",
                "substitute_for_recovery"):
        assert key in result, "缺键 %s：信封里那条读数就只能是猜的" % key
    assert result["reason"] == "NO_DATABASE"
    assert result["state_at_shutdown"] is None, "查不到状态要写 None，不许写空字符串冒充测过"
    assert result["substitute_for_recovery"] is False
    assert launcher.SHUTDOWN_CHECKPOINT_MODES[0] == "PASSIVE", (
        "第一段就该是 PASSIVE：它不会为了收住文件去等别的读者")
    assert "TRUNCATE" in launcher.SHUTDOWN_CHECKPOINT_MODES
    assert launcher.SHUTDOWN_CHECKPOINT_BUDGET_SECS > 0, "预算为 0 = 这条优化根本不执行"


def test_the_closure_line_is_printed_and_names_the_outcome():
    """收尾失败也要印出来（Owner：logged and disclosed, not hidden）。
    这条对着 _serve 的源码量：print 里必须带 reason 与 complete，而不是一句"已收尾"。"""
    source = (DESKTOP / "hcis_desktop.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    serve = next(node for node in ast.walk(tree)
                 if isinstance(node, ast.FunctionDef) and node.name == "_serve")
    disclosed = []
    for node in ast.walk(serve):
        if (isinstance(node, ast.Call) and getattr(node.func, "id", "") == "print"
                and "关闭收尾" in ast.dump(node)):
            disclosed.append(ast.unparse(node))
    assert len(disclosed) == 1, "关闭收尾的披露语句应当只有一处，实测 %d 处" % len(disclosed)
    text = disclosed[0]
    for token in ("reason", "state_at_shutdown", "complete", "steps"):
        assert token in text, "披露里少了 %s：这条优化会静默失败" % token
    assert "不是恢复的替代品" in text, "收尾的披露必须自己说清它不是恢复"
