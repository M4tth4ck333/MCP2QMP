from __future__ import annotations

import json
import socket
import time
from dataclasses import dataclass, field
from typing import Any, Callable


def _resolve_simple_path(data: Any, path: str) -> Any:
    if path in ("", "$"):
        return data
    cur = data
    tokens: list[str | int] = []
    i = 1 if path.startswith("$.") else 0
    buf = ""
    while i < len(path):
        ch = path[i]
        if ch == ".":
            if buf:
                tokens.append(buf)
                buf = ""
        elif ch == "[":
            if buf:
                tokens.append(buf)
                buf = ""
            end = path.find("]", i + 1)
            if end == -1:
                return None
            raw_idx = path[i + 1 : end].strip("'\"")
            if raw_idx.isdigit():
                tokens.append(int(raw_idx))
            elif raw_idx.startswith("-") and raw_idx[1:].isdigit():
                tokens.append(int(raw_idx))
            else:
                tokens.append(raw_idx)
            i = end
        else:
            buf += ch
        i += 1
    if buf:
        tokens.append(buf)

    for tok in tokens:
        if isinstance(tok, int) and isinstance(cur, list):
            if -len(cur) <= tok < len(cur):
                cur = cur[tok]
            else:
                return None
        elif isinstance(cur, dict) and tok in cur:
            cur = cur[tok]
        else:
            return None
    return cur


@dataclass
class QMPLease:
    server: str = "srv-qemu2mcp"
    ttl_s: float = 30.0
    max_batch: int = 64
    capabilities: tuple[str, ...] = ("query_path", "trace_window", "handshake")
    issued_at: float = field(default_factory=time.monotonic)
    used_in_window: int = 0

    def expired(self) -> bool:
        return (time.monotonic() - self.issued_at) > self.ttl_s

    def renew(self) -> None:
        self.issued_at = time.monotonic()
        self.used_in_window = 0

    def consume(self, count: int = 1) -> None:
        if self.expired():
            raise TimeoutError(f"QMP lease expired for {self.server}")
        if self.used_in_window + count > self.max_batch:
            raise RuntimeError(f"QMP lease batch limit ({self.max_batch}) exceeded")
        self.used_in_window += count


class QMPPathProxy:
    def __init__(self, client: MCPQMPClient, path: str = "$") -> None:
        object.__setattr__(self, "_client", client)
        object.__setattr__(self, "_path", path)

    def __getattr__(self, name: str) -> QMPPathProxy:
        if name.startswith("__") and name.endswith("__"):
            raise AttributeError(name)
        client = object.__getattribute__(self, "_client")
        path = object.__getattribute__(self, "_path")
        return QMPPathProxy(client, f"{path}.{name}")

    def __getitem__(self, key: int | str) -> QMPPathProxy:
        client = object.__getattribute__(self, "_client")
        path = object.__getattribute__(self, "_path")
        if isinstance(key, int):
            sub = f"[{key}]"
        else:
            escaped = str(key).replace("\\", "\\\\").replace("'", "\\'")
            sub = f"['{escaped}']"
        return QMPPathProxy(client, f"{path}{sub}")

    def __call__(
        self,
        *,
        qmp_command: str = "query-status",
        auto_renew: bool = False,
        **kwargs: Any,
    ) -> Any:
        client = object.__getattribute__(self, "_client")
        path = object.__getattribute__(self, "_path")
        return client.query_path(path, command=qmp_command, auto_renew=auto_renew, **kwargs)

    def __repr__(self) -> str:
        path = object.__getattribute__(self, "_path")
        return f"QMPPathProxy({path!r})"


class MCPQMPClient:
    def __init__(
        self,
        socket_path: str,
        *,
        target: str | None = None,
        timeout_s: float = 5.0,
        lease: QMPLease | None = None,
        transport: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
        on_event: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        self.socket_path = socket_path
        self.target = target
        self.timeout_s = timeout_s
        self.lease = lease or QMPLease()
        self._transport = transport
        self._on_event = on_event
        self._seq = 0
        self._sock: socket.socket | None = None
        self._buf = bytearray()
        self._handshake_done = False

    def _next_id(self) -> str:
        self._seq += 1
        return f"mcp-{self._seq}"

    def _recv_json_line(self, sock: socket.socket, buf: bytearray) -> dict[str, Any]:
        while b"\n" not in buf:
            chunk = sock.recv(4096)
            if not chunk:
                raise ConnectionError("QMP socket closed unexpectedly")
            buf.extend(chunk)
        line, rest = bytes(buf).split(b"\n", 1)
        buf.clear()
        buf.extend(rest)
        return json.loads(line.decode("utf-8"))

    def _recv_response(self, sock: socket.socket, buf: bytearray, expected_id: str | None) -> dict[str, Any]:
        while True:
            msg = self._recv_json_line(sock, buf)
            if "event" in msg:
                if self._on_event is not None:
                    self._on_event(msg)
                continue
            if expected_id is None or msg.get("id") == expected_id:
                return msg

    def _ensure_socket(self) -> socket.socket:
        if self._sock is not None:
            return self._sock

        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(self.timeout_s)
        try:
            sock.connect(self.socket_path)
            self._buf.clear()
            self._recv_json_line(sock, self._buf)  # greeting

            caps_id = self._next_id()
            sock.sendall((json.dumps({"execute": "qmp_capabilities", "id": caps_id}) + "\n").encode("utf-8"))
            caps_resp = self._recv_response(sock, self._buf, caps_id)
            if "error" in caps_resp:
                raise RuntimeError(f"qmp_capabilities failed: {caps_resp['error']}")
        except Exception:
            sock.close()
            raise

        self._sock = sock
        self._handshake_done = True
        return sock

    def close(self) -> None:
        if self._sock is not None:
            try:
                self._sock.close()
            finally:
                self._sock = None
                self._handshake_done = False
                self._buf.clear()

    def execute_raw(
        self,
        cmd_dict: dict[str, Any],
        *,
        auto_renew: bool = False,
    ) -> dict[str, Any]:
        if auto_renew and self.lease.expired():
            self.lease.renew()
        self.lease.consume(1)

        payload = dict(cmd_dict)
        req_id = payload.setdefault("id", self._next_id())
        if self.target is not None:
            payload.setdefault("_target", self.target)

        if self._transport is not None:
            resp = self._transport(payload)
            if "error" in resp:
                raise RuntimeError(f"QMP command {payload.get('execute')} failed: {resp['error']}")
            return resp

        try:
            sock = self._ensure_socket()
            sock.sendall((json.dumps(payload) + "\n").encode("utf-8"))
            resp = self._recv_response(sock, self._buf, req_id)
        except Exception:
            self.close()
            raise

        if "error" in resp:
            raise RuntimeError(f"QMP command {payload.get('execute')} failed: {resp['error']}")
        return resp

    def query_path(
        self,
        jspath: str,
        *,
        command: str = "query-status",
        auto_renew: bool = False,
        **kwargs: Any,
    ) -> Any:
        payload: dict[str, Any] = {"execute": command}
        if kwargs:
            payload["arguments"] = kwargs
        raw = self.execute_raw(payload, auto_renew=auto_renew)
        data = raw.get("return", raw)
        return {
            "path": jspath,
            "target": self.target,
            "value": _resolve_simple_path(data, jspath),
            "data": data,
        }

    @property
    def q(self) -> QMPPathProxy:
        return QMPPathProxy(self, "$")

    def __enter__(self) -> MCPQMPClient:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()
