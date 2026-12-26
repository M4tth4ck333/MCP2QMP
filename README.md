## MCP2QMP

[![Python Version](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![CFFI](https://img.shields.io/badge/native-cffi%20out--of--line-informational.svg)](https://cffi.readthedocs.io/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Status](https://img.shields.io/badge/status-active-success.svg)]()

> **Bridging Model Context Protocol (MCP) with QEMU Monitor Protocol (QMP).**  
> Steuere virtuelle Maschinen und inspiziere QEMU-Zustände über ein native-kompiliertes Python-Modul (`cffi`), eine Dunder-DSL, JSONPath-Abfragen und geplante ORM-Strukturen – ohne repetitives JSON-Boilerplate.

---

## Architektur & Funktionsweise

`MCP2QMP` kombiniert einen schlanken C-Socket-/QMP-Bridge (`MCP2QMP._qmp_native`, gebaut per `cffi` Out-of-Line API Mode) mit einer Python-Schicht für Aufrufer wie MCP-Clients, Agenten oder lokale Skripte.

```mermaid
graph TD
    A[MCP Client / Agent / Script] -->|Dunder DSL / query_path| B(MCPQMPClient)
    B -->|cffi Bridge| C[_qmp_native / qmp_bridge.c]
    C -->|QMP JSON Commands| D[(QEMU QMP Socket)]
    D -->|Zustandsdaten & Events| C
    C --> B
    B -->|Python-Objekte / Werte| A
