import { render } from 'preact';
import { useState, useEffect } from 'preact/hooks';

const GATEWAY_URL = 'http://127.0.0.1:4444';

function ColabQMPApp() {
  const [queryPath, setQueryPath] = useState('$.running');
  const [command, setCommand] = useState('query-status');
  const [result, setResult] = useState('Bereit für ContextForge / QMP-Abfrage...');
  const [isConnected, setIsConnected] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    fetch(`${GATEWAY_URL}/health`)
      .then((res) => setIsConnected(res.ok))
      .catch(() => setIsConnected(false));

    if (typeof chrome !== 'undefined' && chrome.storage?.local) {
      chrome.storage.local.get(['lastQueryPath', 'lastCommand'], (items) => {
        if (items.lastQueryPath) setQueryPath(items.lastQueryPath);
        if (items.lastCommand) setCommand(items.lastCommand);
      });
    }
  }, []);

  const persistQuery = (path, cmd) => {
    if (typeof chrome !== 'undefined' && chrome.storage?.local) {
      chrome.storage.local.set({ lastQueryPath: path, lastCommand: cmd });
    }
  };

  const callTool = async (toolName, args) => {
    setBusy(true);
    setResult(`Rufe ${toolName} auf...`);
    try {
      const res = await fetch(`${GATEWAY_URL}/tools/${toolName}/call`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ arguments: args }),
      });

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
      setResult(`Gateway nicht erreichbar: ${err.message}`);
    } finally {
      setBusy(false);
    }
  };

  const handleExecuteQuery = () => {
    persistQuery(queryPath, command);
    callTool('mcp2qmp.query_path', { path: queryPath, command });
  };

  const handleEnumerate = () => {
    callTool('mcp2qmp.enumerate_emulators', { include_vm: true });
  };

  return (
    <div style={{ width: '340px', padding: '16px', fontFamily: 'monospace', background: '#1e1e1e', color: '#d4d4d4', boxSizing: 'border-box' }}>
      <h3 style={{ margin: '0 0 10px 0', color: '#4ec9b0', fontSize: '14px' }}>
        MCP2QMP // ContextForge Bridge
      </h3>

      <div style={{ fontSize: '11px', marginBottom: '12px', color: isConnected ? '#b5cea8' : '#f44747' }}>
        Status: {isConnected ? '● Gateway Verbunden (:4444)' : '○ Getrennt'}
      </div>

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
        style={{ width: '100%', background: '#2d2d2d', color: '#fff', border: '1px solid #444', padding: '6px', margin: '4px 0 10px 0', borderRadius: '3px', boxSizing: 'border-box', fontSize: '12px' }}
      />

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
