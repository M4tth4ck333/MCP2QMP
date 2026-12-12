## MCP2QMP

#[![Python Version](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
#[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
#[![Status](https://img.shields.io/badge/status-active-success.svg)]()

> **Bridging Model Context Protocol (MCP) with QEMU Monitor Protocol (QMP).**  
> Steuere virtuelle Maschinen und inspiziere QEMU-Zustände über eine Python-native Dunder-DSL, JSONPath-Abfragen und geplante ORM-Strukturen – ohne repetitives JSON-Boilerplate.

---

## Architektur & Funktionsweise

`MCP2QMP` sitzt zwischen einem Aufrufer (z. B. einem MCP-Client, Agenten oder lokalen Skript) und dem QMP-Socket einer laufenden QEMU-Instanz. Anfragen werden über eine pfadbasierte DSL geformt, über den Socket gesendet und als geprüfte Python-Datenstrukturen zurückgegeben.

```mermaid
graph TD
    A[MCP Client / Agent / Script] -->|Dunder DSL / query_path| B(MCPQMPClient)
    B -->|QMP JSON Commands| C[(QEMU QMP Socket)]
    C -->|Zustandsdaten & Events| B
    B -->|Python-Objekte / Werte| A

```

---

## Warum MCP2QMP?

Direkt gegen den rohen QMP-Socket zu arbeiten führt im Alltag schnell zu Reibung:

* **Repetitives JSON- & Socket-Handling:** Handshake, Capability-Negotiation und JSON-Parsing wiederholen sich ständig.
* **Unübersichtliche Pfad- & Strukturlogik:** Verschachtelte Antworten aus QEMU sind ohne saubere Pfadabfragen schwer lesbar.
* **Schlechte Nachvollziehbarkeit:** Roh-Payloads lassen sich ohne strukturierte Abfragen schwer in Zustands- oder `DOM2ORM`/`JSONPath`-Pipelines einhängen.

---

## Kernkonzepte

### 1. `QMPPathProxy` & Dunder-DSL

Über `QMPPathProxy` lassen sich Pfade natürlich über Python-Ausdrücke aufbauen:

* **Attribute:** `client.q.status.running`
* **Indizes:** `client.q.cpu[0]`
* **Schlüssel:** `client.q['status']['running']`

### 2. Query-API (`query_path`)

Die zentrale Auswertung läuft über `MCPQMPClient.query_path()` und wertet abgefragte QEMU-Strukturen pfadbasiert aus, damit Aufrufe reproduzierbar und leicht weiterverarbeitbar bleiben.

### 3. Objektorientiertes Mapping (`client.vm`)

Aufbauend auf den abgefragten Zuständen ist ein objektorientierter bzw. ORM-naher Zugriff vorgesehen:

```python
client.vm.status.running
client.vm.devices.cpu[0]

```

---

## Schnellstart

### Voraussetzungen

* **Python 3.10+**
* **QEMU** mit aktiviertem QMP-Socket (z. B. Unix-Socket unter `/tmp/qmp.sock`)

QEMU mit QMP-Socket starten:

```bash
qemu-system-x86_64 \
  -m 512M \
  -nographic \
  -qmp unix:/tmp/qmp.sock,server,nowait

```

### Beispiel in Python

```python
from MCP2QMP import MCPQMPClient

client = MCPQMPClient("/tmp/qmp.sock")

is_running = client.q.status.running()
print("Running:", is_running)

thread_id = client.q.cpu[0].pcpu[0].thread_id()
print("CPU Thread ID:", thread_id)

```

---

## Hinweise zum Betrieb

* **Zugriffsrechte:** Ein QMP-Socket kontrolliert den Zustand der VM – halte Socket-Pfade und Dateirechte lokal sauber eingeschränkt.
* **Kopplung mit größeren Runtimes:** `MCP2QMP` lässt sich gut als QEMU-Adapter hinter einem Orchestrator (z. B. `MetaKernel`, `DOM2ORM`/`JSONPath` oder Agenten-Leitplanken) einsetzen, um VM-Zustände sichtbar zu machen.

---

## Mitwirken (Contributing)

Issues und Pull Requests sind willkommen – besonders rund um die `client.vm`-ORM-Schicht, Fehler-/Timeout-Handling und weitere QMP-Abfragen.

## Lizenz

Veröffentlicht unter der [MIT License](https://www.google.com/search?q=LICENSE)
