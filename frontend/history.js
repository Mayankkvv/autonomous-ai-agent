// A browser conversation can span multiple server sessions after a redeploy.
// Record each message separately so concurrent tabs cannot overwrite one another.
const historyStore = (() => {
  let connection;
  function open() {
    return connection ??= new Promise((resolve, reject) => {
      const request = indexedDB.open('agentos-history', 1);
      request.onupgradeneeded = () => request.result.createObjectStore('messages', {keyPath: 'id'});
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error);
    });
  }

  async function transaction(mode, work) {
    const db = await open();
    return new Promise((resolve, reject) => {
      const tx = db.transaction('messages', mode);
      const request = work(tx.objectStore('messages'));
      tx.oncomplete = () => resolve(request?.result);
      tx.onabort = () => reject(tx.error);
    });
  }

  return {
    read: () => transaction('readonly', store => store.getAll()),
    save: rows => transaction('readwrite', store => {
      for (const row of rows) store.put(row);
    }),
  };
})();

function parseTime(value) {
  // Historical API values are UTC ISO strings without a zone.
  if (!value) return NaN;
  return Date.parse(/(Z|[+-]\d\d:\d\d)$/i.test(value) ? value : value + 'Z');
}

function formatTime(value) {
  const ms = parseTime(value);
  return Number.isFinite(ms)
    ? new Date(ms).toLocaleString(undefined, {
        day: 'numeric', month: 'short', year: 'numeric', hour: 'numeric', minute: '2-digit',
      })
    : 'Unknown time';
}

function groupSessions(messages) {
  const groups = new Map();
  for (const msg of messages.sort((a, b) => parseTime(a.timestamp) - parseTime(b.timestamp)
      || a.id.localeCompare(b.id))) {
    let session = groups.get(msg.thread);
    if (!session) {
      session = {id: msg.thread, created: msg.created || msg.timestamp, history: []};
      groups.set(msg.thread, session);
    }
    session.history.push(msg);
    session.serverId = msg.serverId;
    session.updated = msg.timestamp;
  }
  return [...groups.values()].sort((a, b) => parseTime(b.updated) - parseTime(a.updated));
}

let threadId = null;
let refreshId = 0;
const unsaved = new Map();

async function saveMessages(rows) {
  for (const msg of rows) unsaved.set(msg.id, msg);
  const pending = [...unsaved.values()];
  try {
    await historyStore.save(pending);
    for (const msg of pending) unsaved.delete(msg.id);
  } catch {
    showToast('Browser storage unavailable. Export your chats before leaving.');
  }
  await loadSessions();
}

async function loadSessions() {
  const version = ++refreshId;
  let rows = [];
  try {
    rows = await historyStore.read();
  } catch {
    showToast('Browser storage unavailable. Chats will only last while this page is open.');
  }
  if (version !== refreshId) return;
  const messages = new Map(rows.map(row => [row.id, row]));
  for (const [id, row] of unsaved) messages.set(id, row);
  allSessions = groupSessions([...messages.values()]);
  document.getElementById('statSessions').textContent = allSessions.length;
  document.getElementById('statMessages').textContent = messages.size;
  renderSessions();
}

function renderSessions() {
  const el = document.getElementById('sessionsList');
  el.replaceChildren();
  if (!allSessions.length) el.textContent = 'No sessions yet';
  for (const s of allSessions) {
    const item = document.createElement('button');
    item.className = 'session-item' + (s.id === threadId ? ' active' : '');
    const title = document.createElement('div');
    title.className = 'session-item-title';
    title.textContent = s.history[0].content.slice(0, 100);
    const meta = document.createElement('div');
    meta.className = 'session-item-meta';
    meta.textContent = s.history.length + (s.history.length === 1 ? ' message' : ' messages')
      + ' · ' + formatTime(s.created);
    item.title = title.textContent + '\nCreated ' + formatTime(s.created)
      + '\nLast active ' + formatTime(s.updated);
    item.append(title, meta);
    item.onclick = () => switchSession(s);
    el.append(item);
  }
}

function switchSession(session) {
  if (isLoading) return showToast('Wait for the current answer before switching sessions.');
  threadId = session.id;
  currentSession = session.serverId || null;
  renderHistory(session.history);
  renderSessions();
  document.getElementById('sessionInfo').textContent = 'Created ' + formatTime(session.created);
  document.querySelector('.sidebar').classList.remove('open');
}

function exportChats() {
  const data = allSessions.map(s => ({summary: {session_id: s.id, created_at: s.created}, history: s.history}));
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob([JSON.stringify(data)], {type:'application/json'}));
  link.download = 'agentos-chats.json';
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

async function importChats(input) {
  const file = input.files[0];
  if (!file) return;
  input.value = '';
  try {
    const data = JSON.parse(await file.text());
    const rows = [];
    const existing = new Set(allSessions.flatMap(s => s.history.map(m => m.id)));
    for (const {summary, history} of data) {
      const thread = summary.session_id;
      if (!/^[\da-f-]{36}$/i.test(thread) || !Array.isArray(history)) throw Error();
      history.forEach((msg, i) => {
        if (!['user', 'assistant'].includes(msg.role) || typeof msg.content !== 'string'
            || !Number.isFinite(parseTime(msg.timestamp))) throw Error();
        const id = typeof msg.id === 'string' && msg.id.startsWith(thread + ':')
          ? msg.id : thread + ':' + String(i).padStart(10, '0');
        if (existing.has(id)) return;
        existing.add(id);
        rows.push({id, thread, timestamp: msg.timestamp, created: summary.created_at,
          role: msg.role, content: msg.content, metadata: msg.metadata || {}});
      });
    }
    if (!rows.length) return showToast('No new messages to import.');
    await saveMessages(rows);
    if (!unsaved.size) showToast('Imported ' + rows.length + ' messages.', 'success');
  } catch {
    showToast('Could not read this chat backup.');
  }
}
