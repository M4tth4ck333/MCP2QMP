from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Iterator


@dataclass(frozen=True)
class EmulationTarget:
    name: str
    backend: str
    bit_width: int | None
    arch: str
    capabilities: tuple[str, ...] = ()
    meta: dict[str, Any] = field(default_factory=dict)

    @property
    def sort_key(self) -> tuple[int, int, str]:
        # None (VM-Abstraktionen wie ScummVM) ans Ende schieben
        if self.bit_width is None:
            return (1, 0, self.name)
        return (0, self.bit_width, self.name)


DEFAULT_TARGETS: tuple[EmulationTarget, ...] = (
    EmulationTarget("pyboy", "PyBoyTestPlugin", 8, "sm83-8bit", ("tick", "qmp_hook")),
    EmulationTarget("sameboy", "SameBoy", 8, "sm83-8bit", ("tick", "accuracy")),
    EmulationTarget("snes", "Libretro/SNES", 16, "65c816-16bit", ("frame",)),
    EmulationTarget("amiga", "FS-UAE/Amiga", 16, "m68k-16/32", ("adf", "uae")),
    EmulationTarget("ppsspp", "PPSSPP", 32, "mips-allegrex-32bit", ("jit", "savestate")),
    EmulationTarget("dolphin", "Dolphin", 32, "ppc-32/64-paired", ("gc", "wii", "jit")),
    EmulationTarget("scummvm", "ScummVM", None, "vm-engine", ("scripts", "saves")),
)


class EmulationIterator:
    """Iteriert Emulations-Targets aufsteigend nach Bit-Breite."""

    def __init__(
        self,
        targets: Iterable[EmulationTarget] = DEFAULT_TARGETS,
        *,
        include_vm: bool = True,
        max_bits: int | None = None,
    ) -> None:
        filtered: list[EmulationTarget] = []
        for t in targets:
            if t.bit_width is None and not include_vm:
                continue
            if max_bits is not None and t.bit_width is not None and t.bit_width > max_bits:
                continue
            filtered.append(t)

        self._targets: list[EmulationTarget] = sorted(filtered, key=lambda t: t.sort_key)
        self._index: int = 0

    def __iter__(self) -> Iterator[EmulationTarget]:
        self._index = 0
        return self

    def __next__(self) -> EmulationTarget:
        if self._index >= len(self._targets):
            raise StopIteration
        item = self._targets[self._index]
        self._index += 1
        return item

    def reset(self) -> None:
        self._index = 0

    def by_bit_width(self) -> dict[int | None, list[EmulationTarget]]:
        buckets: dict[int | None, list[EmulationTarget]] = {}
        for t in self._targets:
            buckets.setdefault(t.bit_width, []).append(t)
        return buckets

    def dispatch(
        self,
        runner: Callable[[EmulationTarget], Any],
    ) -> list[tuple[str, Any]]:
        return [(t.name, runner(t)) for t in self]
