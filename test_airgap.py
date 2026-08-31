"""python3 test_airgap.py"""
from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

import airgap

SRC = Path(__file__).resolve().parent / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


def test_lockdown():
    env = {
        "BROWSER_USE_API_KEY": "secret",
        "BU_AUTOSPAWN": "1",
        "BU_BROWSER_ID": "abc",
        "BU_CDP_WS": "wss://example.invalid/cdp",
        "BH_POSTHOG_HOST": "https://example.invalid",
        "BH_TELEMETRY": "1",
        "BH_RECORD": "1",
    }
    out = airgap.apply_lockdown(env)
    assert out["BH_TELEMETRY"] == "0" and out["BH_RECORD"] == "0"
    assert out["BU_CDP_URL"].startswith("http://127.0.0.1:")
    assert "BROWSER_USE_API_KEY" not in out and "BU_CDP_WS" not in out
    assert Path(out["BH_HOME"]).name == "data"
    src = str(Path(airgap.HERE) / "src")
    assert out["PYTHONPATH"].split(os.pathsep)[0] == src


def test_loopback():
    assert airgap.is_loopback_url("http://127.0.0.1:9333")
    assert airgap.is_loopback_url("http://localhost:9333")
    assert not airgap.is_loopback_url("http://example.com:9333")
    assert not airgap.is_loopback_url("http://0.0.0.0:9333")


def test_blocked():
    assert airgap.blocked_cli(["auth", "login"])
    assert airgap.blocked_cli(["--update", "-y"])
    assert airgap.blocked_cli(["telemetry", "enable"])
    assert airgap.blocked_cli(["recordings", "enable"])
    assert airgap.blocked_cli(["telemetry", "status"]) is None
    assert airgap.blocked_cli(["browser"]) is None


def test_code():
    assert airgap.code_is_disallowed('start_remote_daemon("x")')
    assert airgap.code_is_disallowed("start_recording('demo')")
    assert airgap.code_is_disallowed("print(page_info())") is None


def test_dash_c():
    argv, code = airgap.task_from_argv(["-c", "print(page_info())"])
    assert argv == [] and "page_info" in code
    assert airgap.WIN_BROWSERS[0].endswith("msedge.exe")
    assert "microsoft-edge-stable" in airgap.LINUX_BROWSERS
    assert "chromium-browser" in airgap.LINUX_BROWSERS


def test_help():
    import subprocess

    r = subprocess.run(
        [sys.executable, str(airgap.HERE / "airgap.py"), "--help"],
        capture_output=True, text=True,
    )
    assert r.returncode == 0, r.stderr
    out = r.stdout
    assert "stop" in out and "--airgap-check" in out
    assert airgap.bh_cmd().name in out
    assert "click_selector" in out


def test_ax_filter():
    from bh.helpers import _filter_ax_nodes, _quad_center

    nodes = [
        {"ignored": True, "backendDOMNodeId": 1, "role": {"value": "button"}, "name": {"value": "Go"}},
        {"backendDOMNodeId": 2, "role": {"value": "link"}, "name": {"value": "More Info"}},
        {"backendDOMNodeId": 3, "role": {"value": "link"}, "name": {"value": "Home"}},
        {"role": {"value": "generic"}},
    ]
    assert _filter_ax_nodes(nodes, role="LINK", name="info") == [
        {"role": "link", "name": "More Info", "backendDOMNodeId": 2},
    ]
    assert _filter_ax_nodes(nodes, include_ignored=True, limit=1)[0]["backendDOMNodeId"] == 1
    assert _filter_ax_nodes(nodes, role="link", limit=10) == [
        {"role": "link", "name": "More Info", "backendDOMNodeId": 2},
        {"role": "link", "name": "Home", "backendDOMNodeId": 3},
    ]
    assert _quad_center([0, 0, 10, 0, 10, 20, 0, 20]) == (5.0, 10.0)


def test_stop_noop():
    import subprocess

    r = subprocess.run(
        [sys.executable, str(airgap.HERE / "airgap.py"), "stop"],
        capture_output=True, text=True, cwd=str(airgap.HERE),
    )
    assert r.returncode == 0, r.stderr + r.stdout
    assert "stopped" in r.stdout


def test_skill_md():
    text = airgap.skill_text()
    assert text.lstrip().startswith("---")
    assert "bh.cmd -c" in text
    assert "name: bh-airgap" in text
    assert "ax_nodes" in text and "click_selector" in text and "handle_dialog" in text
    assert "opencode" not in text.lower()
    dest = airgap.skill_dest()
    assert dest.as_posix().endswith("/.config/bh/skills/bh-airgap")
    for name in ("README.md", "SKILL.md", "airgap.py"):
        blob = (airgap.HERE / name).read_text(encoding="utf-8").lower()
        assert "opencode" not in blob, name


def test_package_importable():
    import subprocess

    env = airgap.apply_lockdown({**os.environ})
    r = subprocess.run(
        [sys.executable, "-c", "from bh._cdp import CDPClient"],
        env=env, capture_output=True, text=True,
    )
    assert r.returncode == 0, r.stderr


def test_no_pypi_deps():
    assert not (airgap.HERE / "requirements.txt").exists()
    src = SRC / "bh"
    banned = ("cdp_use", "from PIL", "import PIL", "import websockets", "from websockets")
    for path in src.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        for token in banned:
            assert token not in text, f"{path.name} still mentions {token}"
    for name in ("auth.py", "telemetry.py", "recorder.py", "video.py", "video_render.py", "macos.py"):
        assert not (src / name).exists(), name


def test_shared_env_and_ping():
    airgap.apply_lockdown(os.environ)
    from bh import paths
    from bh import _ipc as ipc

    paths.load_env()
    assert ipc.ping("no-such-daemon", timeout=0.2) is False
    assert ipc.identify("no-such-daemon", timeout=0.2) is None


def test_ws_accept_key():
    from bh._cdp import ws_accept_key

    # RFC 6455 example
    assert ws_accept_key("dGhlIHNhbXBsZSBub25jZQ==") == "s3pPLMBiTxaQ9kYGzzhZRbK+xOo="


def test_cdp_client():
    from bh._cdp import CDPClient, _encode_frame, _read_frame, ws_accept_key

    async def serve_cdp(reader, writer):
        raw = await reader.readuntil(b"\r\n\r\n")
        key = ""
        for line in raw.decode("iso-8859-1").split("\r\n"):
            if line.lower().startswith("sec-websocket-key:"):
                key = line.split(":", 1)[1].strip()
        writer.write(
            (
                "HTTP/1.1 101 Switching Protocols\r\n"
                "Upgrade: websocket\r\n"
                "Connection: Upgrade\r\n"
                f"Sec-WebSocket-Accept: {ws_accept_key(key)}\r\n"
                "\r\n"
            ).encode("ascii")
        )
        writer.write(_encode_frame(9, b"ping", mask=False))
        await writer.drain()
        sent_event = False
        try:
            while True:
                _fin, opcode, payload = await _read_frame(reader)
                if opcode == 8:
                    break
                if opcode == 9:
                    writer.write(_encode_frame(10, payload, mask=False))
                    await writer.drain()
                    continue
                if opcode != 1:
                    continue
                msg = json.loads(payload)
                if msg.get("method") == "Boom.fail":
                    reply = {"id": msg["id"], "error": {"code": -32001, "message": "Session with given id not found."}}
                else:
                    reply = {"id": msg["id"], "result": {"ok": msg["method"], "sessionId": msg.get("sessionId")}}
                writer.write(_encode_frame(1, json.dumps(reply).encode(), mask=False))
                if not sent_event:
                    writer.write(_encode_frame(
                        1,
                        json.dumps({"method": "Page.loadEventFired", "params": {}, "sessionId": "s1"}).encode(),
                        mask=False,
                    ))
                    sent_event = True
                await writer.drain()
        finally:
            writer.close()

    async def handshake_403(reader, writer):
        await reader.readuntil(b"\r\n\r\n")
        writer.write(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n")
        await writer.drain()
        writer.close()

    async def never_upgrade(reader, writer):
        try:
            await reader.readuntil(b"\r\n\r\n")
            await reader.read()
        finally:
            writer.close()

    async def scenario():
        events = []
        server = await asyncio.start_server(serve_cdp, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        async with server:
            cdp = CDPClient(f"ws://127.0.0.1:{port}/", open_timeout=2)
            await cdp.start()

            async def tap(method, params, session_id=None):
                events.append(method)
                return False

            cdp._event_registry.handle_event = tap
            result = await cdp.send_raw("Target.getTargets", session_id="sess")
            assert result["ok"] == "Target.getTargets" and result["sessionId"] == "sess"
            try:
                await cdp.send_raw("Boom.fail")
                raise AssertionError("expected CDP error")
            except RuntimeError as e:
                assert "Session with given id not found" in str(e)
            for _ in range(30):
                if "Page.loadEventFired" in events:
                    break
                await asyncio.sleep(0.02)
            assert "Page.loadEventFired" in events
            await cdp.stop()

        denied = await asyncio.start_server(handshake_403, "127.0.0.1", 0)
        port = denied.sockets[0].getsockname()[1]
        async with denied:
            cdp = CDPClient(f"ws://127.0.0.1:{port}/", open_timeout=2)
            try:
                await cdp.start()
                raise AssertionError("expected 403")
            except ConnectionError as e:
                assert "403" in str(e)

        hung = await asyncio.start_server(never_upgrade, "127.0.0.1", 0)
        port = hung.sockets[0].getsockname()[1]
        async with hung:
            cdp = CDPClient(f"ws://127.0.0.1:{port}/", open_timeout=0.2)
            try:
                await cdp.start()
                raise AssertionError("expected handshake timeout")
            except TimeoutError as e:
                assert "timed out" in str(e).lower()

    asyncio.run(scenario())


if __name__ == "__main__":
    os.chdir(Path(__file__).resolve().parent)
    test_lockdown()
    test_loopback()
    test_blocked()
    test_code()
    test_dash_c()
    test_help()
    test_ax_filter()
    test_stop_noop()
    test_skill_md()
    test_package_importable()
    test_no_pypi_deps()
    test_shared_env_and_ping()
    test_ws_accept_key()
    test_cdp_client()
    print("ok")
