"""Stdlib Chrome DevTools Protocol client: JSON-RPC over a WebSocket.

Replaces cdp-use + websockets for the subset daemon.py actually uses
(start / send_raw / monkey-patchable _event_registry.handle_event).
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import os
import socket
import ssl
from urllib.parse import urlparse

# RFC 6455
_WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
_OP_CONT, _OP_TEXT, _OP_BIN, _OP_CLOSE, _OP_PING, _OP_PONG = 0, 1, 2, 8, 9, 10
_MAX_FRAME = 100 * 1024 * 1024  # screenshots; same default as cdp-use
# ponytail: no client keepalive pings (Chrome pings; loopback TCP is enough).
# Upgrade: periodic ping if a proxy ever sits in front and goes silent.


def ws_accept_key(key: str) -> str:
    digest = hashlib.sha1((key + _WS_GUID).encode("ascii")).digest()
    return base64.b64encode(digest).decode("ascii")


def _encode_frame(opcode: int, payload: bytes, *, fin: bool = True, mask: bool = True) -> bytes:
    payload = bytes(payload)
    first = (0x80 if fin else 0) | (opcode & 0x0F)
    n = len(payload)
    masked = 0x80 if mask else 0
    if n < 126:
        hdr = bytes((first, masked | n))
    elif n < 65536:
        hdr = bytes((first, masked | 126)) + n.to_bytes(2, "big")
    else:
        hdr = bytes((first, masked | 127)) + n.to_bytes(8, "big")
    if not mask:
        return hdr + payload
    key = os.urandom(4)
    return hdr + key + bytes(payload[i] ^ key[i % 4] for i in range(n))


async def _read_frame(reader: asyncio.StreamReader, max_size: int = _MAX_FRAME):
    hdr = await reader.readexactly(2)
    fin = bool(hdr[0] & 0x80)
    opcode = hdr[0] & 0x0F
    masked = bool(hdr[1] & 0x80)
    n = hdr[1] & 0x7F
    if n == 126:
        n = int.from_bytes(await reader.readexactly(2), "big")
    elif n == 127:
        n = int.from_bytes(await reader.readexactly(8), "big")
    if n > max_size:
        raise ConnectionError(f"WebSocket frame too large ({n} bytes)")
    if opcode >= 8 and n > 125:
        raise ConnectionError("WebSocket control frame too large")
    key = await reader.readexactly(4) if masked else b""
    payload = await reader.readexactly(n)
    if key:
        payload = bytes(payload[i] ^ key[i % 4] for i in range(n))
    return fin, opcode, payload


def _hostport(parsed):
    host = parsed.hostname or "127.0.0.1"
    default = 443 if parsed.scheme == "wss" else 80
    port = parsed.port or default
    hdr = f"[{host}]:{port}" if ":" in host else f"{host}:{port}"
    return host, port, hdr


class _WS:
    def __init__(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter, max_size: int):
        self._reader = reader
        self._writer = writer
        self._max = max_size

    @classmethod
    async def connect(cls, url: str, *, open_timeout: float, extra_headers=None, max_size: int = _MAX_FRAME):
        parsed = urlparse(url)
        if parsed.scheme not in {"ws", "wss"}:
            raise ValueError(f"unsupported WebSocket URL: {url}")
        host, port, host_hdr = _hostport(parsed)
        path = parsed.path or "/"
        if parsed.query:
            path += "?" + parsed.query
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        origin = ("https" if parsed.scheme == "wss" else "http") + "://" + host_hdr
        lines = [
            f"GET {path} HTTP/1.1",
            f"Host: {host_hdr}",
            "Upgrade: websocket",
            "Connection: Upgrade",
            f"Sec-WebSocket-Key: {key}",
            "Sec-WebSocket-Version: 13",
            f"Origin: {origin}",
        ]
        if extra_headers:
            lines.extend(f"{k}: {v}" for k, v in extra_headers.items())
        req = ("\r\n".join(lines) + "\r\n\r\n").encode("ascii")
        ssl_ctx = ssl.create_default_context() if parsed.scheme == "wss" else None

        async def handshake():
            reader, writer = await asyncio.open_connection(host, port, ssl=ssl_ctx)
            ok = False
            try:
                sock = writer.get_extra_info("socket")
                if sock is not None:
                    try:
                        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                    except OSError:
                        pass
                writer.write(req)
                await writer.drain()
                raw = await reader.readuntil(b"\r\n\r\n")
                status = raw.split(b"\r\n", 1)[0].decode("ascii", "replace")
                parts = status.split(None, 2)
                code = parts[1] if len(parts) > 1 else ""
                if code != "101":
                    raise ConnectionError(f"CDP handshake HTTP {code}: {status}")
                accept = ""
                for line in raw.decode("iso-8859-1").split("\r\n")[1:]:
                    if line.lower().startswith("sec-websocket-accept:"):
                        accept = line.split(":", 1)[1].strip()
                        break
                if accept != ws_accept_key(key):
                    raise ConnectionError("CDP handshake: bad Sec-WebSocket-Accept")
                ok = True
                return reader, writer
            finally:
                if not ok:
                    writer.close()

        try:
            reader, writer = await asyncio.wait_for(handshake(), timeout=open_timeout)
        except asyncio.TimeoutError as e:
            raise TimeoutError("timed out during opening handshake") from e
        return cls(reader, writer, max_size)

    async def send_text(self, text: str) -> None:
        self._writer.write(_encode_frame(_OP_TEXT, text.encode("utf-8")))
        await self._writer.drain()

    async def recv_text(self) -> str:
        buf = bytearray()
        started = None
        while True:
            fin, opcode, payload = await _read_frame(self._reader, self._max)
            if opcode == _OP_PING:
                self._writer.write(_encode_frame(_OP_PONG, payload))
                await self._writer.drain()
                continue
            if opcode == _OP_PONG:
                continue
            if opcode == _OP_CLOSE:
                raise ConnectionError("WebSocket closed")
            if opcode == _OP_CONT:
                if started is None:
                    raise ConnectionError("orphan WebSocket continuation")
                buf.extend(payload)
            elif opcode in (_OP_TEXT, _OP_BIN):
                if started is not None:
                    raise ConnectionError("incomplete WebSocket fragment")
                started = opcode
                buf = bytearray(payload)
            else:
                continue
            if len(buf) > self._max:
                raise ConnectionError("WebSocket message too large")
            if fin and started is not None:
                return bytes(buf).decode("utf-8")

    async def close(self) -> None:
        try:
            self._writer.write(_encode_frame(_OP_CLOSE, b"\x03\xe8"))
            await self._writer.drain()
        except Exception:
            pass
        self._writer.close()
        try:
            await self._writer.wait_closed()
        except Exception:
            pass


class _EventRegistry:
    async def handle_event(self, method, params, session_id=None):
        return False


class CDPClient:
    def __init__(self, url: str, additional_headers=None, max_ws_frame_size: int = _MAX_FRAME, open_timeout: float = 10):
        self.url = url
        self.additional_headers = additional_headers
        self.max_ws_frame_size = max_ws_frame_size
        self.open_timeout = open_timeout
        self.ws = None
        self.msg_id = 0
        self.pending_requests = {}
        self._message_handler_task = None
        self._event_registry = _EventRegistry()

    async def start(self):
        if self.ws is not None:
            raise RuntimeError("Client is already started")
        self.ws = await _WS.connect(
            self.url,
            open_timeout=self.open_timeout,
            extra_headers=self.additional_headers,
            max_size=self.max_ws_frame_size,
        )
        self._message_handler_task = asyncio.create_task(self._handle_messages())

    async def stop(self):
        if self._message_handler_task:
            self._message_handler_task.cancel()
            try:
                await self._message_handler_task
            except asyncio.CancelledError:
                pass
            self._message_handler_task = None
        self._fail_pending(ConnectionError("Client is stopping"))
        if self.ws:
            await self.ws.close()
            self.ws = None

    def _fail_pending(self, exc):
        for fut in self.pending_requests.values():
            if not fut.done():
                fut.set_exception(exc)
        self.pending_requests.clear()

    async def _handle_messages(self):
        try:
            while True:
                data = json.loads(await self.ws.recv_text())
                if "id" in data and data["id"] in self.pending_requests:
                    fut = self.pending_requests.pop(data["id"])
                    if fut.done():
                        continue
                    if "error" in data:
                        fut.set_exception(RuntimeError(data["error"]))
                    else:
                        fut.set_result(data.get("result", {}))
                elif "method" in data:
                    await self._event_registry.handle_event(
                        data["method"], data.get("params", {}), data.get("sessionId")
                    )
        except asyncio.CancelledError:
            self._fail_pending(ConnectionError("Client is stopping"))
            raise
        except Exception as e:
            self._fail_pending(e)

    async def send_raw(self, method: str, params=None, session_id=None):
        if not self.ws:
            raise RuntimeError("Client is not started. Call start() first.")
        self.msg_id += 1
        msg = {"id": int(self.msg_id), "method": method, "params": params or {}}
        if session_id:
            msg["sessionId"] = session_id
        fut = asyncio.get_running_loop().create_future()
        self.pending_requests[self.msg_id] = fut
        await self.ws.send_text(json.dumps(msg))
        return await fut
