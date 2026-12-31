from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Iterator


@dataclass(frozen=True)
class EmulationTarget:
    name: str
    backend: str
    bit_width: int | None
    arch: str
    role: str = "emulator"
    vm_rank: int = 99
    capabilities: tuple[str, ...] = ()
    meta: dict[str, Any] = field(default_factory=dict)

    @property
    def sort_key(self) -> tuple[int, int, int, str]:
        if self.bit_width is None:
            return (1, self.vm_rank, 0, self.name)
        return (0, self.bit_width, self.vm_rank, self.name)


FAV_BACKENDS: tuple[EmulationTarget, ...] = (
    EmulationTarget("pyboy", "PyBoy", 8, "sm83-8bit", "emulator", 10, ("tick", "qmp_hook")),
    EmulationTarget("sameboy", "SameBoy", 8, "sm83-8bit", "emulator", 11, ("tick", "accuracy")),
    EmulationTarget("advancedboy", "AdvancedBoy", 32, "arm7tdmi-32bit", "emulator", 20, ("gba",)),
    EmulationTarget("psx", "PSX", 32, "mips-r3000a-32bit", "emulator", 21, ("cdrom", "savestate")),
    EmulationTarget("ppsspp", "PPSSPP", 32, "mips-allegrex-32bit", "emulator", 22, ("jit", "savestate")),
    EmulationTarget("dolphin", "Dolphin", 32, "ppc-32-64paired", "emulator", 23, ("gc", "wii", "jit")),
    EmulationTarget("ps2", "PS2", 64, "emotion-engine-simd", "emulator", 30, ("gs", "savestate")),
    EmulationTarget("rpcs3", "RPCS3", 64, "cell-be-spu", "emulator", 31, ("lle", "hle")),
    EmulationTarget("qemu", "QEMU", None, "hypervisor-qmp", "hypervisor", 1, ("qmp", "vsock", "unix")),
    EmulationTarget("scummvm", "ScummVM", None, "vm-engine", "vm", 2, ("scripts", "saves")),
    EmulationTarget("romm", "RomM", None, "library-catalog", "catalog", 3, ("roms", "metadata")),
)


class EmulationIterator:
    """Iteriert die FAV-Backends aufsteigend nach Bit-Breite, gefolgt von VM/Host/Katalog."""

    def __init__(
        self,
        targets: Iterable[EmulationTarget] = FAV_BACKENDS,
        *,
        roles: set[str] | None = None,
        max_bits: int | None = None,
    ) -> None:
        filtered: list[EmulationTarget] = []
        for target in targets:
            if roles is not None and target.role not in roles:
                continue
            if max_bits is not None and target.bit_width is not None and target.bit_width > max_bits:
                continue
            filtered.append(target)

        self._targets = sorted(filtered, key=lambda t: t.sort_key)
        self._index = 0

    def __iter__(self) -> Iterator[EmulationTarget]:
        self._index = 0
        return self

    def __next__(self) -> EmulationTarget:
        if self._index >= len(self._targets):
            raise StopIteration
        item = self._targets[self._index]
        self._index += 1
        return item

    def dispatch(self, runner: Callable[[EmulationTarget], Any]) -> list[tuple[str, Any]]:
        return [(target.name, runner(target)) for target in self]
