## MCP2QMP

[![Python Version](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![Transport](https://img.shields.io/badge/transport-unix%20%7C%20vsock%20%7C%20cffi-informational.svg)](https://cffi.readthedocs.io/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Status](https://img.shields.io/badge/status-active-success.svg)]()

> **Bridging Model Context Protocol (MCP) with QEMU Monitor Protocol (QMP).**  
> Steuere virtuelle Maschinen, Emulations-Targets und Runtime-Zustände über `MCPQMPClient`, eine Dunder-DSL (`client.q...`), Pfadabfragen, `QMPLease`-Fenster und optionale Native-/Socket-Transporte – ohne repetitives JSON-Boilerplate.

```text
Chrome Extension (Preact) / Colab
        │
        ▼
MCP-Context-Forge (mcpgateway :4444)   <── Base Enumeration (tools/list, Virtual Server)
        │
        ├──► MCP2QMP Function Wrapper      <── Schema-Validierung + QMPLease
        │         ├──► MCPQMPClient (UNIX / VSOCK / cffi)
        │         └──► EmulationIterator (8→16→32-bit, VM)
        └──► Weitere MCP / REST / gRPC Backends
```

---

## Architektur & Funktionsweise

`MCP2QMP` trennt **Protokoll-/Pfad-Schicht**, **Transport-Adapter** und **Target-Plugins**. Statt an ein einzelnes Backend (nur `cffi` oder nur `pychromecast`) gekoppelt zu sein, lassen sich UNIX-Sockets, `AF_VSOCK`, FD-Passing, Mock-Transporte und optional `MCP2QMP._qmp_native` (`cffi` Out-of-Line) austauschen.

```mermaid
graph TD
    A[MCP Client / Agent / Script] -->|Dunder DSL / query_path / Lease| B(MCPQMPClient)
    B -->|Transport Interface| C1[Unix / VSOCK / FD Socket]
    B -.->|Optional Fast-Path| C2[_qmp_native / cffi]
    C1 -->|QMP JSON + Events| D[(QEMU QMP Socket)]
    C2 -->|QMP JSON + Events| D
    B --> E[EmulationIterator & PyBoyTestPlugin]
    E -->|Snapshots / BLE / Inputs| B
    B --> F[DOM / AST / ORM Export]
```

---

## Kernbausteine

- **`MCPQMPClient` & `QMPPathProxy`**: Dunder-Pfad-DSL (`client.q.status()`), `id`-Korrelation, Event-Demux (`{"event": ...}`) und `QMPLease` (`ttl_s`, `max_batch`, `renew()`).
- **Transport-Schicht**: Standard-UNIX-Socket ohne CFFI-Zwang, injizierbarer `transport`-Hook für Tests sowie optionaler `cffi`-Bridge-Pfad.
- **MCP-Context-Forge-Wrapper**: Typisierte Function-Wrapper (`mcp2qmp.enumerate_emulators`, `mcp2qmp.query_path`, `mcp2qmp.lease_state`) für Base Enumeration ohne offenen QMP-Passthrough.
- **Emulations-Iterator (`EmulationIterator`)**: Sortiert Targets nach Bit-Breite (`pyboy`, `sameboy` → `snes`, `amiga` → `ppsspp`, `dolphin` → `scummvm` als VM-Engine).
- **Plugin-Hooks (`PyBoyTestPlugin`)**: Entkoppelte Test- und Bridge-Schnittstelle für Frame-Ticks, Controller-Queues und BTLE-Notifications.
- **Chrome Extension (MV3 / Preact)**: Schlankes Popup + Service-Worker gegen `127.0.0.1:4444` (`manifest.json`).

---

## Schnellstart

        ```python
        from mcp_qmp import MCPQMPClient, QMPLease
        
        client = MCPQMPClient(
            "/tmp/qmp.sock",
            lease=QMPLease(server="srv-qemu2mcp", ttl_s=30.0, max_batch=64),
        )
        status = client.q.status()
        print(status["path"], status["value"])
        ```

### Bit-breiten-sortierter Emulations-Durchlauf
                
                ```python
                from mcp_qmp.emulation import EmulationIterator
                
                for target in EmulationIterator(include_vm=True):
                    print(target.bit_width, target.name, target.arch)
                ```
                
                ---

## Projektstruktur (Zielbild)
                
                ```text
                MCP2QMP/
                ├── .github/
                │   └── workflows/
                ├── .nvmrc
                ├── pyproject.toml
                ├── package.json
                ├── config/
                │   └── gateway.yaml                # MCP-Context-Forge (:4444)
                ├── src/
                │   └── mcp2qmp/
                │       ├── __init__.py
                │       ├── client.py               # MCPQMPClient, QMPPathProxy, QMPLease
                │       ├── emulation.py            # FAV_BACKENDS, EmulationTarget, EmulationIterator
                │       ├── forge_tools.py          # ContextForge-Wrapper (query_path, enumerate_emulators, lease_state)
                │       ├── importers/
                │       │   └── pyxel_gallery.py    # examples.yml & apps/manifest.yml aus external/pyxel-user-examples
                │       └── plugins/
                │           └── pyboy_plugin.py
                ├── extension/
                │   ├── manifest.json               # MV3-Config für ContextForge (127.0.0.1:4444 / localhost:4444)
                │   ├── popup.html
                │   ├── vite.config.js
                │   └── src/
                │       ├── popup.jsx
                │       └── background.js
                ├── external/
                │   └── pyxel-user-examples/        # Git-Submodule (eigene .venv / dist/)
                ├── tests/
                │   └── test_mcp_qmp.py
                ├── README.md
                └── LICENSE
                ```

## Roadmap

- [ ] Persistente Socket-Session mit Reader-Loop & Event-Queue
- [ ] Vollständiger JSONPath-Resolver statt Basis-Pfad-Lookup
- [ ] MCP-Context-Forge-Registrierung (`list_tools` / `call_tool` / `read_resource`)
- [ ] `DOM2ORM2OOP`-Serialisierung für Traces und Snapshots
