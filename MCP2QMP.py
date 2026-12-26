from __future__ import annotations

import json
import socket
import time
from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class QMPLease:
    server: str = "srv-qemu2mcp"
    ttl_s: float = 30.0
    max_batch: int = 64
    capabilities: tuple[str, ...] = ("query_path", "trace_window", "handshake")
    issued_at: float = field(default_factory=time.monotonic)

    def expired(self) -> bool:
        return (time.monotonic() - self.issued_at) > self.ttl_s


class QMPPathProxy:
    def __init__(self, client: MCPQMPClient, path: str = "$") -> None:
        object.__setattr__(self, "_client", client)
        object.__setattr__(self, "_path", path)

    def __getattr__(self, name: str) -> QMPPathProxy:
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

    def __call__(self, **kwargs: Any) -> Any:
        client = object.__getattribute__(self, "_client")
        path = object.__getattribute__(self, "_path")
        return client.query_path(path, **kwargs)

    def __repr__(self) -> str:
        path = object.__getattribute__(self, "_path")
        return f"QMPPathProxy({path!r})"


class MCPQMPClient:
    def __init__(
        self,
        socket_path: str,
        *,
        timeout_s: float = 5.0,
        lease: QMPLease | None = None,
        transport: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
    ) -> None:
        self.socket_path = socket_path
        self.timeout_s = timeout_s
        self.lease = lease or QMPLease()
        self._transport = transport

    def _check_lease(self) -> None:
        if self.lease.expired():
            raise TimeoutError(f"QMP lease expired for {self.lease.server}")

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

    def execute_raw(self, cmd_dict: dict[str, Any]) -> dict[str, Any]:
        self._check_lease()
        if self._transport is not None:
            return self._transport(cmd_dict)

        buf = bytearray()
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(self.timeout_s)
            s.connect(self.socket_path)
            self._recv_json_line(s, buf)  # QMP greeting
            s.sendall(json.dumps({"execute": "qmp_capabilities"}).encode("utf-8") + b"\n")
            caps_resp = self._recv_json_line(s, buf)
            if "error" in caps_resp:
                raise RuntimeError(f"qmp_capabilities failed: {caps_resp['error']}")

            s.sendall(json.dumps(cmd_dict).encode("utf-8") + b"\n")
            return self._recv_json_line(s, buf)

    def query_path(self, jspath: str, *, command: str = "query-status", **kwargs: Any) -> Any:
        payload: dict[str, Any] = {"execute": command}
        if kwargs:
            payload["arguments"] = kwargs
        raw = self.execute_raw(payload)
        data = raw.get("return", raw)
        # Platzhalter bis jsonpath-ng / eigener Resolver eingebunden ist:
        return {"path": jspath, "data": data}

    @property
    def q(self) -> QMPPathProxy:
        return QMPPathProxy(self, "$")
