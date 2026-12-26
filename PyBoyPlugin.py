from __future__ import annotations

from dataclasses import dataclass
from typing import Any


class PyBoyGameWrapperBase:
    """Minimale Basisklasse für lokale Tests ohne hartes PyBoy-Runtime-Binding."""

    def tick(self, frames: int = 1, *, render: bool = True) -> bool:
        raise NotImplementedError


class BLETransportMixin:
    """Marker-/Transport-Mixin für BTLE/Bleak-nahe Capability-Erkennung."""

    async def notify(self, characteristic_uuid: str, payload: bytes) -> None:
        raise NotImplementedError


class GameControllerBase:
    """Eingabe-Schnittstelle für Gamepad-/JoyShock-Mappings."""

    def press(self, button: str, *, hold_frames: int = 1) -> None:
        raise NotImplementedError


@dataclass
class QMPFrameState:
    frame: int
    running: bool
    last_button: str | None = None


class PyBoyTestPlugin(PyBoyGameWrapperBase, BLETransportMixin, GameControllerBase):
    """Test-Plugin für PyBoy + BTLE + GameController + Async-I/O + MCP2QMP-Hooks."""

    def __init__(self, rom_path: str, *, qmp_socket: str | None = None) -> None:
        self.rom_path = rom_path
        self.qmp_socket = qmp_socket
        self.pyboy: Any = None
        self.state = QMPFrameState(frame=0, running=False)
        self._queue: list[str] = []

    def start(self) -> None:
        self.state.running = True

    def stop(self) -> None:
        self.state.running = False

    def press(self, button: str, *, hold_frames: int = 1) -> None:
        self.state.last_button = button
        self._queue.extend([button] * max(1, hold_frames))

    def tick(self, frames: int = 1, *, render: bool = True) -> bool:
        if not self.state.running:
            return False
        self.state.frame += max(1, frames)
        if self._queue:
            self._queue.pop(0)
        return True

    def snapshot(self) -> dict[str, Any]:
        return {
            "rom": self.rom_path,
            "qmp_socket": self.qmp_socket,
            "frame": self.state.frame,
            "running": self.state.running,
            "queued_inputs": len(self._queue),
            "last_button": self.state.last_button,
        }

    async def notify(self, characteristic_uuid: str, payload: bytes) -> None:
        _ = (characteristic_uuid, payload)
