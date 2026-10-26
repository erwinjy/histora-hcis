# -*- coding: utf-8 -*-
"""loopback 访问控制的定向测试。

判据的形状由实测决定（desktop/d1/d13_loopback_security.py 的探针）：装中间件之前，
`Host: evil.example` 的 POST 会 200 并真落库；装完之后必须 403。所以这里除了逐条
正/负例，还带一条**撤除对照**：同一个 app 不装中间件时，那些负例必须变回 200 ——
否则"被拒"可能来自别处（比如 TestClient 的默认 Host），这条测试就是恒绿的装饰。
"""
from __future__ import annotations

import json
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

DESKTOP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(DESKTOP))

import hcis_desktop as launcher  # noqa: E402

NONCE = "test-owner-nonce"
PORT = 8791
OWNER_HEADER = launcher.OWNER_HEADER
LOOPBACK = f"127.0.0.1:{PORT}"
EVIL_ORIGIN = "http://evil.example"
ALLOWED_ORIGIN = f"http://127.0.0.1:{PORT}"

MUTATIONS: list[str] = []


def make_app(*, install: bool = True, nonce: str | None = NONCE,
             bound_port: int | None = PORT) -> FastAPI:
    app = FastAPI()
    MUTATIONS.clear()

    @app.get("/api/probe")
    def read_probe():
        return {"ok": True, "mutations": len(MUTATIONS)}

    @app.post("/api/probe")
    def write_probe(payload: dict):
        MUTATIONS.append(str(payload.get("tag", "")))
        return {"ok": True, "landed": True}

    if install:
        launcher.install_local_access_guard(app, owner_nonce=nonce, bound_port=bound_port)
    return app


@pytest.fixture()
def guarded():
    with TestClient(make_app()) as client:
        yield client


@pytest.fixture()
def unguarded():
    with TestClient(make_app(install=False)) as client:
        yield client


# ------------------------------------------------------------------ split_host
@pytest.mark.parametrize("header,expected", [
    ("127.0.0.1:8791", ("127.0.0.1", 8791)),
    ("localhost:8791", ("localhost", 8791)),
    ("[::1]:8791", ("::1", 8791)),
    ("::1", ("::1", None)),
    ("evil.example", ("evil.example", None)),
    ("evil.example:8791", ("evil.example", 8791)),
    ("127.0.0.1", ("127.0.0.1", None)),
    ("127.0.0.1:not-a-port", ("127.0.0.1", None)),
    ("", ("", None)),
    (None, ("", None)),
    ("  127.0.0.1:8791  ", ("127.0.0.1", 8791)),
])
def test_split_host_shapes(header, expected):
    """裸 IPv6 不能被读成"主机 :: 端口 1"——那会让 `::1` 撞上端口不匹配的分支。"""
    assert launcher.split_host(header) == expected


# ------------------------------------------------------------------ 放行
def test_loopback_get_without_origin_is_allowed(guarded):
    response = guarded.get("/api/probe", headers={"Host": LOOPBACK})
    assert response.status_code == 200


def test_allowed_origin_post_with_correct_nonce_is_allowed(guarded):
    response = guarded.post("/api/probe", headers={"Host": LOOPBACK, "Origin": ALLOWED_ORIGIN,
                                                   OWNER_HEADER: NONCE}, json={"tag": "ok"})
    assert response.status_code == 200
    assert MUTATIONS == ["ok"], "放行了却没落库，说明这条正例没有牙齿"


def test_tauri_origin_is_allowed(guarded):
    response = guarded.post("/api/probe", headers={"Host": LOOPBACK,
                                                   "Origin": "http://tauri.localhost",
                                                   OWNER_HEADER: NONCE}, json={"tag": "tauri"})
    assert response.status_code == 200


def test_preflight_is_not_blocked_by_the_write_credential(guarded):
    """预检永远不带自定义头（浏览器禁止），所以 OPTIONS 不能要求归属凭据。"""
    response = guarded.options("/api/probe", headers={
        "Host": LOOPBACK, "Origin": ALLOWED_ORIGIN,
        "Access-Control-Request-Method": "POST"})
    assert response.status_code in (200, 405)


# ------------------------------------------------------------------ 拒绝
def refuse_case(client, method, path, headers, expected_code, **kwargs):
    call = getattr(client, method)
    response = call(path, headers=dict({"Host": LOOPBACK}, **headers), **kwargs)
    assert response.status_code == 403, f"{expected_code}: 实际 {response.status_code}"
    assert response.json()["detail"]["code"] == expected_code
    return response


def test_foreign_host_is_refused(guarded):
    refuse_case(guarded, "get", "/api/probe", {"Host": "evil.example"}, "HOST_NOT_ALLOWED")


def test_foreign_host_post_never_lands(guarded):
    refuse_case(guarded, "post", "/api/probe", {"Host": "evil.example", "Origin": EVIL_ORIGIN,
                                                OWNER_HEADER: NONCE},
                "HOST_NOT_ALLOWED", json={"tag": "rebinding"})
    assert MUTATIONS == [], "DNS rebinding 形状的写入落库了"


def test_host_port_mismatch_is_refused(guarded):
    refuse_case(guarded, "get", "/api/probe", {"Host": "127.0.0.1:9999"}, "HOST_PORT_MISMATCH")


def test_ipv6_loopback_host_is_allowed(guarded):
    response = guarded.get("/api/probe", headers={"Host": f"[::1]:{PORT}"})
    assert response.status_code == 200


def test_evil_origin_post_is_refused(guarded):
    refuse_case(guarded, "post", "/api/probe", {"Origin": EVIL_ORIGIN, OWNER_HEADER: NONCE},
                "ORIGIN_NOT_ALLOWED", json={"tag": "evil"})
    assert MUTATIONS == []


def test_evil_origin_get_is_refused(guarded):
    refuse_case(guarded, "get", "/api/probe", {"Origin": EVIL_ORIGIN}, "ORIGIN_NOT_ALLOWED")


def test_write_without_credential_is_refused(guarded):
    refuse_case(guarded, "post", "/api/probe", {"Origin": ALLOWED_ORIGIN},
                "OWNER_CREDENTIAL_REQUIRED", json={"tag": "anon"})
    assert MUTATIONS == []


def test_write_with_wrong_credential_is_refused(guarded):
    refuse_case(guarded, "post", "/api/probe", {"Origin": ALLOWED_ORIGIN,
                                                OWNER_HEADER: "not-the-nonce"},
                "OWNER_CREDENTIAL_MISMATCH", json={"tag": "wrong"})
    assert MUTATIONS == []


def test_every_write_method_requires_the_credential(guarded):
    """PUT/PATCH/DELETE 也必须是写入；只挡 POST 等于留了三扇门。"""
    app = make_app()

    @app.put("/api/probe")
    @app.patch("/api/probe")
    @app.delete("/api/probe")
    def other_writes():
        return {"ok": True}

    with TestClient(app) as client:
        for method in ("put", "patch", "delete"):
            response = getattr(client, method)("/api/probe", headers={"Host": LOOPBACK})
            assert response.status_code == 403, f"{method.upper()} 没被当成写入"
            assert response.json()["detail"]["code"] == "OWNER_CREDENTIAL_REQUIRED"


# ------------------------------------------------------------------ fail closed
def test_without_a_negotiated_nonce_writes_are_refused_but_reads_still_work():
    with TestClient(make_app(nonce=None)) as client:
        assert client.get("/api/probe", headers={"Host": LOOPBACK}).status_code == 200
        response = client.post("/api/probe", headers={"Host": LOOPBACK,
                                                      OWNER_HEADER: "anything"},
                               json={"tag": "x"})
        assert response.status_code == 403
        assert response.json()["detail"]["code"] == "WRITE_REQUIRES_OWNER_NONCE"


def test_without_a_bound_port_only_the_hostname_is_checked():
    """bound_port 未知时不能顺手把端口校验也关掉 Host 校验；外域 Host 仍须被拒。"""
    with TestClient(make_app(bound_port=None)) as client:
        assert client.get("/api/probe", headers={"Host": "evil.example"}).status_code == 403
        assert client.get("/api/probe", headers={"Host": "127.0.0.1:1"}).status_code == 200


# ------------------------------------------------------------------ 撤除对照
def test_withdrawal_control_the_same_requests_pass_without_the_guard(unguarded):
    """把中间件摘掉，上面那些负例必须变回 200。

    这一条证明拒绝确实来自这个中间件，而不是 TestClient/uvicorn 的默认行为
    （TestClient 默认 Host 是 testserver，若不显式覆盖，正例反而会被误拒）。
    """
    assert unguarded.get("/api/probe", headers={"Host": "evil.example"}).status_code == 200
    assert unguarded.post("/api/probe", headers={"Host": "evil.example",
                                                 "Origin": EVIL_ORIGIN},
                          json={"tag": "rebinding"}).status_code == 200
    assert unguarded.post("/api/probe", headers={"Host": LOOPBACK},
                          json={"tag": "anon"}).status_code == 200
    assert MUTATIONS == ["rebinding", "anon"], "撤除对照没真的写入，负例的红可能来自别处"


def test_guard_policy_is_recorded_on_app_state():
    app = make_app()
    policy = app.state.histora_local_guard
    assert policy["guard"] == "histora-local-access/v1"
    assert policy["owner_credential_enforced_on_writes"] is True
    assert policy["bound_port"] == PORT
    assert ALLOWED_ORIGIN in policy["allowed_origins"]
    assert EVIL_ORIGIN not in policy["allowed_origins"]


# ------------------------------------------------- 真套接字层：拒绝必须送达为具名 403
# TestClient 是进程内的，量不到 TCP 层的形状。而 D1-2 的 p5 腿实测到的正是传输层：
# urllib POST 一个带体的请求、没带归属凭据，本该收到 OWNER_CREDENTIAL_REQUIRED，
# 收到的却是 ConnectionAbortedError(WinError 10053) —— 服务端在客户端还在写 body 时
# 就关了连接，具名拒绝码被传输错误整个吃掉。所以这一条必须起真服务器、用 urllib 量。
@pytest.fixture(scope="module")
def live_server():
    import socket as _socket

    import uvicorn

    # 守卫的 bound_port 必须等于真实监听端口，否则每条请求都撞 HOST_PORT_MISMATCH，
    # 那量到的就是测试自己搭错了，不是产品的行为。所以先占一个空闲端口再建 app。
    probe = _socket.socket(_socket.AF_INET, _socket.SOCK_STREAM)
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()

    app = make_app(bound_port=port)
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error",
                            access_log=False)
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 30
    while time.time() < deadline and not server.started:
        time.sleep(0.1)
    assert server.started, "测试服务器没起来，这一条量不了（不是产品通过了）"
    yield port
    server.should_exit = True
    thread.join(timeout=15)


def _urllib_post(port: int, body: bytes, headers: dict):
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}/api/probe", data=body,
        headers=dict({"content-type": "application/json", "Host": f"127.0.0.1:{port}"},
                     **headers), method="POST")
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return {"kind": "status", "status": response.status,
                    "body": response.read().decode("utf-8", "replace")}
    except urllib.error.HTTPError as exc:
        return {"kind": "http_error", "status": exc.code,
                "body": exc.read().decode("utf-8", "replace")}
    except OSError as exc:
        # 这就是修复前的形状：连接被中止/重置，具名码根本没送到客户端
        return {"kind": "transport_error", "error": f"{type(exc).__name__}: {exc}"}


def test_refused_write_with_a_body_still_delivers_the_named_code(live_server):
    result = _urllib_post(live_server, json.dumps({"tag": "anon"}).encode(), {})
    assert result["kind"] != "transport_error", (
        "拒绝没有作为 HTTP 应答送达，客户端只看到传输错误：%s" % result.get("error"))
    assert result["status"] == 403
    assert json.loads(result["body"])["detail"]["code"] == "OWNER_CREDENTIAL_REQUIRED"


def test_refused_write_with_wrong_credential_delivers_its_own_code(live_server):
    result = _urllib_post(live_server, json.dumps({"tag": "x"}).encode(),
                          {OWNER_HEADER: "not-the-nonce"})
    assert result["kind"] != "transport_error", result.get("error")
    assert result["status"] == 403
    assert json.loads(result["body"])["detail"]["code"] == "OWNER_CREDENTIAL_MISMATCH"


def test_authorized_write_over_a_real_socket_still_succeeds(live_server):
    """正对照：同一条真套接字路径上，带对凭据的写入必须 200。
    否则上面两条"具名码送达了"可能只是因为服务器把所有 POST 都拒了。"""
    result = _urllib_post(live_server, json.dumps({"tag": "ok"}).encode(),
                          {OWNER_HEADER: NONCE})
    assert result["kind"] == "status", result
    assert result["status"] == 200
    assert MUTATIONS == ["ok"]


def test_large_body_refusal_still_delivers_the_named_code(live_server):
    """大体量的被拒写入也必须把具名码送达客户端。

    实测（D1_3R_P5_REPRO.json，修 drain 之前的随包运行时）：165 字节的被拒 POST
    能拿到干净的 403 OWNER_CREDENTIAL_REQUIRED，而 200KB 的被拒 POST 拿到的是
    ConnectionResetError [WinError 10054] —— 具名码整个被传输错误吃掉。
    所以这条必须用**大体**，小体测不出这个缺陷。

    我另外试过用"摘掉 drain 的裸 app"做撤除对照，但那个对照**没能复现**传输错误
    （裸 app 与随包运行时的中间件栈不同），所以我没有把它当成证据留在这里，
    也没有据此断言 drain 就是唯一成因。before/after 的实证在真随包运行时上：
    修之前 200KB → transport_error，修之后 → 403。
    """
    big = b'{"tag": "' + b"x" * 200_000 + b'"}'
    result = _urllib_post(live_server, big, {})
    assert result["kind"] != "transport_error", (
        "大体量被拒写入没有作为 HTTP 应答送达：%s" % result.get("error"))
    assert result["status"] == 403
    assert json.loads(result["body"])["detail"]["code"] == "OWNER_CREDENTIAL_REQUIRED"
