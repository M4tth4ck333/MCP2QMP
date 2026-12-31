import { render } from 'preact';
import { useState, useEffect, useCallback } from 'preact/hooks';

const GATEWAY_URL = 'http://127.0.0.1:4444';

const FAV_TARGETS = [
  'auto',
  'qemu',
  'scummvm',
  'romm',
  'pyboy',
  'sameboy',
  'advancedboy',
  'psx',
  'ppsspp',
  'dolphin',
  'ps2',
  'rpcs3',
];

function fetchWithTimeout(url, options = {}, timeoutMs = 4000) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  return fetch(url, { ...options, signal: controller.signal }).finally(() => clearTimeout(timer));
}

function ColabQMPApp() {
  const [target, setTarget] = useState('auto');
  const [command, setCommand] = useState('query-status');
  const [queryPath, setQueryPath] = useState('$.running');
  const [autoRenew, setAutoRenew] = useState(true);
  const [includeVm, setIncludeVm] = useState(true);
  const [result, setResult] = useState('Bereit für ContextForge / QMP-Abfrage...');
  const [isConnected, setIsConnected] = useState(false);
  const [busy, setBusy] = useState(false);

  const checkHealth = useCallback(() => {
    fetchWithTimeout(`${GATEWAY_URL}/health`, {}, 2500)
      .then((res) => setIsConnected(res.ok))
      .catch(() => setIsConnected(false));
  }, []);

  useEffect(() => {
    checkHealth();

    if (typeof chrome !== 'undefined' && chrome.storage?.local) {
      chrome.storage.local.get(
        ['lastTarget', 'lastCommand', 'lastQueryPath', 'autoRenew', 'includeVm'],
        (items) => {
          if (items.lastTarget && FAV_TARGETS.includes(items.lastTarget)) setTarget(items.lastTarget);
          if (items.lastCommand) setCommand(items.lastCommand);
          if (items.lastQueryPath) setQueryPath(items.lastQueryPath);
          if (typeof items.autoRenew === 'boolean') setAutoRenew(items.autoRenew);
          if (typeof items.includeVm === 'boolean') setIncludeVm(items.includeVm);
        }
      );
    }
  }, [checkHealth]);

  const persistState = (next) => {
    if (typeof chrome !== 'undefined' && chrome.storage?.local) {
      chrome.storage.local.set(next);
    }
  };

  const callTool = async (toolName, args) => {
    setBusy(true);
    setResult(`Rufe ${toolName} auf...`);
    try {
      const res = await fetchWithTimeout(
        `${GATEWAY_URL}/tools/${toolName}/call`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ arguments: args }),
        },
        8000
      );

      const text = await res.text();
      if (!res.ok) {
        setIsConnected(false);
        setResult(`HTTP ${res.status}: ${text || res.statusText}`);
        return;
      }

      setIsConnected(true);
      try {
        setResult(JSON.stringify(JSON.parse(text), null, 2));
      } catch {
        setResult(text);
      }
    } catch (err) {
      setIsConnected(false);
      const reason = err?.name === 'AbortError' ? 'Timeout' : err.message;
      setResult(`Gateway nicht erreichbar (${reason})`);
    } finally {
      setBusy(false);
    }
  };

  const handleExecuteQuery = () => {
    persistState({
      lastTarget: target,
      lastCommand: command,
      lastQueryPath: queryPath,
      autoRenew,
    });
    callTool('mcp2qmp.query_path', {
      target: target === 'auto' ? null : target,
      command,
      path: queryPath,
      auto_renew: autoRenew,
    });
  };

  const handleEnumerate = () => {
    persistState({ includeVm });
    callTool('mcp2qmp.enumerate_emulators', {
      include_vm: includeVm,
      roles: includeVm ? null : ['emulator'],
    });
  };

  return (
    <div style={{ width: '352px', padding: '16px', fontFamily: 'monospace', background: '#1e1e1e', color: '#d4d4d4', boxSizing: 'border-box' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '10px' }}>
        <h3 style={{ margin: 0, color: '#4ec9b0', fontSize: '14px' }}>
          MCP2QMP // ContextForge Bridge
        </h3>
        <button
          type="button"
          disabled={busy}
          onClick={checkHealth}
          style={{ background: '#2d2d2d', color: '#9cdcfe', border: '1px solid #444', borderRadius: '3px', padding: '2px 6px', fontSize: '10px', cursor: 'pointer' }}
        >
          Ping
        </button>
      </div>

      <div style={{ fontSize: '11px', marginBottom: '12px', color: isConnected ? '#b5cea8' : '#f44747' }}>
        Status: {isConnected ? '● Gateway Verbunden (:4444)' : '○ Getrennt'}
      </div>

      <label style={{ fontSize: '11px', color: '#9cdcfe' }}>FAV Target:</label>
      <select
        value={target}
        onChange={(e) => setTarget(e.target.value)}
        style={{ width: '100%', background: '#2d2d2d', color: '#fff', border: '1px solid #444', padding: '6px', margin: '4px 0 8px 0', borderRadius: '3px', boxSizing: 'border-box', fontSize: '12px' }}
      >
        {FAV_TARGETS.map((name) => (
          <option key={name} value={name}>
            {name}
          </option>
        ))}
      </select>

      <label style={{ fontSize: '11px', color: '#9cdcfe' }}>QMP Command:</label>
      <input
        type="text"
        value={command}
        onInput={(e) => setCommand(e.target.value)}
        style={{ width: '100%', background: '#2d2d2d', color: '#fff', border: '1px solid #444', padding: '6px', margin: '4px 0 8px 0', borderRadius: '3px', boxSizing: 'border-box', fontSize: '12px' }}
      />

      <label style={{ fontSize: '11px', color: '#9cdcfe' }}>JSONPath / Dunder-Pfad:</label>
      <input
        type="text"
        value={queryPath}
        onInput={(e) => setQueryPath(e.target.value)}
        style={{ width: '100%', background: '#2d2d2d', color: '#fff', border: '1px solid #444', padding: '6px', margin: '4px 0 8px 0', borderRadius: '3px', boxSizing: 'border-box', fontSize: '12px' }}
      />

      <div style={{ display: 'flex', gap: '12px', fontSize: '11px', marginBottom: '10px', color: '#cccccc' }}>
        <label style={{ display: 'flex', alignItems: 'center', gap: '4px', cursor: 'pointer' }}>
          <input type="checkbox" checked={autoRenew} onChange={(e) => setAutoRenew(e.target.checked)} />
          auto_renew
        </label>
        <label style={{ display: 'flex', alignItems: 'center', gap: '4px', cursor: 'pointer' }}>
          <input type="checkbox" checked={includeVm} onChange={(e) => setIncludeVm(e.target.checked)} />
          include_vm
        </label>
      </div>

      <div style={{ display: 'flex', gap: '8px' }}>
        <button
          disabled={busy}
          onClick={handleExecuteQuery}
          style={{ flex: 1, padding: '8px', background: '#0e639c', color: '#fff', border: 'none', borderRadius: '3px', cursor: busy ? 'wait' : 'pointer', fontWeight: 'bold' }}
        >
          Query
        </button>
        <button
          disabled={busy}
          onClick={handleEnumerate}
          style={{ flex: 1, padding: '8px', background: '#3a3d41', color: '#fff', border: '1px solid #555', borderRadius: '3px', cursor: busy ? 'wait' : 'pointer', fontWeight: 'bold' }}
        >
          Enumerate
        </button>
      </div>

      <div style={{ marginTop: '12px' }}>
        <span style={{ fontSize: '11px', color: '#858585' }}>Ergebnis:</span>
        <pre style={{ background: '#252526', padding: '8px', border: '1px solid #333', borderRadius: '3px', fontSize: '11px', maxHeight: '220px', overflow: 'auto', margin: '4px 0 0 0', color: '#ce9178' }}>
          {result}
        </pre>
      </div>
    </div>
  );
}

render(<ColabQMPApp />, document.getElementById('app'));
