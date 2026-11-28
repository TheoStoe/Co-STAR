'use strict';

const $ = (id) => document.getElementById(id);
const ui = {
  start: $('start'), stop: $('stop'), status: $('status'), speakBriefing: $('speakBriefing'), fastHints: $('fastHints'), cerebrasLlm: $('cerebrasLlm'),
  error: $('error'), errorText: $('errorText'),
  briefing: $('briefing'), prompt: $('prompt'), transcript: $('transcript'), tsec: $('tsec'),
  hint: $('hint'), hintTag: $('hintTag'), older: $('older'), latRows: $('latRows'),
};

let ws = null;
let playCtx = null;   // playback context, created on the Start click (user gesture)
let mic = null;       // {stream, ctx, node}
let openingPrompt = '';

// ---------- status and errors ----------

function setStatus(text, cls = '') {
  ui.status.textContent = text;
  ui.status.className = cls;
}

function showError(msg) {
  ui.errorText.textContent = msg;
  ui.error.classList.add('show');
}
$('errorClose').onclick = () => ui.error.classList.remove('show');

// ---------- toggles: "speak briefing hints too" and "fast hints" (remembered in this browser) ----------

const toggles = () => ({ speak_briefing: ui.speakBriefing.checked, fast_hints: ui.fastHints.checked, cerebras_llm: ui.cerebrasLlm.checked });
for (const box of [ui.speakBriefing, ui.fastHints, ui.cerebrasLlm]) {
  try { const v = localStorage.getItem(box.id); if (v !== null) box.checked = v === '1'; } catch (e) {} // storage may be blocked; no stored value keeps the default
  box.onchange = () => {
    try { localStorage.setItem(box.id, box.checked ? '1' : '0'); } catch (e) {}
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ type: 'config', ...toggles() })); // applies to the running session
    }
  };
}

// ---------- start / stop ----------

ui.start.onclick = async () => {
  ui.start.disabled = true;
  ui.error.classList.remove('show');
  // Both contexts are created inside the click so they are allowed to run.
  if (!playCtx) playCtx = new AudioContext({ latencyHint: 'interactive' });
  playCtx.resume();
  const capCtx = new AudioContext({ sampleRate: 16000 });
  capCtx.resume();
  try {
    await openSocket();
    await startMic(capCtx);
    resetConversation();
    ws.send(JSON.stringify({ type: 'start', ...toggles() }));
    mic.node.port.onmessage = (e) => { if (ws && ws.readyState === WebSocket.OPEN) ws.send(e.data); };
    ui.stop.disabled = false;
  } catch (err) {
    showError('Could not start: ' + (err && err.message ? err.message : err));
    releaseMic();
    capCtx.close().catch(() => {});
    ui.start.disabled = false;
  }
};

ui.stop.onclick = () => {
  if (ws && ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify({ type: 'stop' }));
  releaseMic();
  stopHintAudio();
  ui.stop.disabled = true;
  ui.start.disabled = false;
};

function openSocket() {
  if (ws && ws.readyState === WebSocket.OPEN) return Promise.resolve();
  return new Promise((resolve, reject) => {
    setStatus('connecting');
    const sock = new WebSocket(`ws://${location.host}/ws`);
    sock.binaryType = 'arraybuffer';
    sock.onopen = () => { ws = sock; setStatus('connected'); resolve(); };
    sock.onerror = () => reject(new Error('WebSocket connection failed'));
    sock.onclose = () => {
      if (ws === sock) ws = null;
      setStatus('disconnected', 'bad');
      releaseMic();
      stopHintAudio();
      ui.stop.disabled = true;
      ui.start.disabled = false;
    };
    sock.onmessage = (e) => {
      if (typeof e.data === 'string') onJson(JSON.parse(e.data));
      else onAudioChunk(e.data);
    };
  });
}

async function startMic(capCtx) {
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: { channelCount: 1, echoCancellation: false, noiseSuppression: false, autoGainControl: true },
  });
  mic = { stream, ctx: capCtx, node: null };
  await capCtx.audioWorklet.addModule('/static/mic-worklet.js');
  const src = capCtx.createMediaStreamSource(stream);
  const node = new AudioWorkletNode(capCtx, 'mic-processor', { channelCount: 1, channelCountMode: 'explicit' });
  src.connect(node);
  node.connect(capCtx.destination); // the worklet outputs silence; the connection keeps it pulled
  mic.node = node;
}

function releaseMic() {
  if (!mic) return;
  mic.stream.getTracks().forEach((t) => t.stop());
  if (mic.node) mic.node.port.onmessage = null;
  mic.ctx.close().catch(() => {});
  mic = null;
}

// ---------- server messages ----------

function onJson(m) {
  switch (m.type) {
    case 'ready':
      ui.briefing.textContent = m.briefing || '';
      openingPrompt = m.opening_prompt || '';
      if (!ui.transcript.children.length) ui.prompt.textContent = openingPrompt;
      break;
    case 'status':
      if (m.state === 'listening') setStatus('listening', 'listening');
      else if (m.state === 'preparing') setStatus('preparing audio…');
      else setStatus(m.state || 'stopped');
      break;
    case 'partial': showPartial(m.turn_index, m.text); break;
    case 'turn': addTurn(m.turn_index, m.text, m.role); break;
    case 'role': setRole(m.turn_index, m.role); break;
    case 'hint': showHint(m.text, m.spoken, m.parts_spoken); break;
    case 'audio_start': beginHintAudio(m.hint_id, m.sample_rate); break;
    case 'audio_end': if (hint && hint.id === m.hint_id) hint.receiving = false; break;
    case 'latency': addLatency(m.row); break;
    case 'error': showError(m.message); break;
  }
}

// ---------- transcript ----------

const turns = new Map(); // turn_index -> {el, role}
let partialEl = null;
let partialTurn = -1;

function resetConversation() {
  turns.clear();
  ui.transcript.replaceChildren();
  partialEl = null;
  partialTurn = -1;
  ui.prompt.textContent = openingPrompt;
  hintBlocks = null;
  ui.hint.replaceChildren();
  ui.hintTag.textContent = '';
  ui.older.replaceChildren();
}

function lineEl(role, text, cls) {
  const div = document.createElement('div');
  div.className = cls;
  const r = document.createElement('span');
  r.className = 'role';
  r.textContent = role || '…';
  div.append(r, document.createTextNode(text));
  return div;
}

function scrollDown() { ui.tsec.scrollTop = ui.tsec.scrollHeight; }

function showPartial(idx, text) {
  if (turns.has(idx)) return; // late partial for a finished turn
  const el = lineEl(null, text, 'partial');
  if (partialEl) partialEl.replaceWith(el); else ui.transcript.append(el);
  partialEl = el;
  partialTurn = idx;
  scrollDown();
}

function addTurn(idx, text, role) {
  ui.prompt.textContent = '';
  const known = turns.get(idx);
  role = role || (known && known.role) || null; // a role may already have arrived
  const el = lineEl(role, text, role || '');
  if (known && known.el) known.el.replaceWith(el);
  else if (partialEl) partialEl.before(el);
  else ui.transcript.append(el);
  turns.set(idx, { el, role });
  if (partialEl && partialTurn <= idx) { partialEl.remove(); partialEl = null; partialTurn = -1; }
  scrollDown();
}

function setRole(idx, role) {
  const t = turns.get(idx);
  if (!t) { turns.set(idx, { el: null, role }); return; }
  t.role = role;
  if (t.el) {
    t.el.className = role || '';
    t.el.querySelector('.role').textContent = role || '…';
  }
}

// ---------- hint note ----------

let hintBlocks = null; // hint on show: one array of lines per question (a combined hint has several)

function hintLineEl(line) {
  const div = document.createElement('div');
  div.className = 'hline';
  const span = document.createElement('span'); // one plain text per line, same size for all words (the app will show it the same way)
  span.className = 'hvalue';
  span.textContent = line;
  div.append(span);
  return div;
}

function showHint(text, spoken, partsSpoken) {
  if (hintBlocks) {
    const li = document.createElement('li');
    li.textContent = hintBlocks.map((b) => b.join(' · ')).join('  |  ');
    ui.older.prepend(li);
  }
  // Several questions in one turn: blocks separated by a blank line, in spoken order.
  hintBlocks = String(text || '').split(/\n\s*\n/).map((b) => b.split('\n').map((s) => s.trim()).filter(Boolean)).filter((b) => b.length);
  const mixed = Array.isArray(partsSpoken) && partsSpoken.includes(true) && partsSpoken.includes(false);
  ui.hint.classList.toggle('multi', hintBlocks.length > 1);
  ui.hint.replaceChildren(...hintBlocks.map((lines, i) => {
    const block = document.createElement('div');
    block.className = 'hblock';
    if (mixed && !partsSpoken[i]) {  // the earbud skips this part (briefing fact)
      const tag = document.createElement('div');
      tag.className = 'hpart';
      tag.textContent = 'screen only';
      block.append(tag);
    }
    block.append(...lines.map(hintLineEl));
    return block;
  }));
  ui.hintTag.textContent = mixed ? 'partly spoken' : spoken ? 'spoken' : 'screen only';
  ui.hintTag.className = spoken ? 'spoken' : 'screen';
  ui.hint.classList.remove('flash');
  void ui.hint.offsetWidth; // restart the CSS animation
  ui.hint.classList.add('flash');
}

// ---------- hint audio playback ----------

let hint = null; // {id, rate, arrivedAt, nextTime, leftover, sent, receiving, sources}

function beginHintAudio(id, rate) {
  // A hint whose audio has fully arrived plays to the end (two fast hints of one turn play back to back);
  // one still arriving was cut off by the server and stops now.
  const prev = hint;
  if (prev && prev.receiving) stopHintAudio();
  hint = { id, rate: rate || 24000, arrivedAt: performance.now(), nextTime: prev && !prev.receiving ? prev.nextTime : 0,
           leftover: null, sent: false, receiving: true, sources: prev && !prev.receiving ? prev.sources : new Set() };
}

function stopHintAudio() {
  if (!hint) return;
  for (const s of hint.sources) { try { s.stop(); } catch (e) {} }
  hint = null;
}

function onAudioChunk(buf) {
  if (!hint || !hint.receiving || !playCtx) return;
  let bytes = new Uint8Array(buf);
  if (hint.leftover !== null) {
    const joined = new Uint8Array(bytes.length + 1);
    joined[0] = hint.leftover;
    joined.set(bytes, 1);
    bytes = joined;
    hint.leftover = null;
  }
  if (bytes.length % 2) { hint.leftover = bytes[bytes.length - 1]; bytes = bytes.subarray(0, bytes.length - 1); }
  const n = bytes.length / 2;
  if (!n) return;

  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.length);
  const ab = playCtx.createBuffer(1, n, hint.rate);
  const data = ab.getChannelData(0);
  for (let i = 0; i < n; i++) data[i] = view.getInt16(i * 2, true) / 32768;

  const src = playCtx.createBufferSource();
  src.buffer = ab;
  src.connect(playCtx.destination);
  const h = hint;
  src.onended = () => h.sources.delete(src);
  h.sources.add(src);

  const now = playCtx.currentTime;
  h.nextTime = Math.max(now + 0.02, h.nextTime);
  src.start(h.nextTime);

  if (!h.sent) {
    h.sent = true;
    // Map the scheduled context time to performance.now() via currentTime (excludes output latency on purpose).
    const startPerf = performance.now() + (h.nextTime - now) * 1000;
    const out = typeof playCtx.outputLatency === 'number' ? playCtx.outputLatency * 1000 : null;
    ws && ws.send(JSON.stringify({
      type: 'playback_started', hint_id: h.id,
      client_delay_ms: Math.round((startPerf - h.arrivedAt) * 10) / 10,
      output_latency_ms: out === null ? null : Math.round(out * 10) / 10,
    }));
  }
  h.nextTime += ab.duration;
}

// ---------- latency table ----------

const latRows = [];
const COLS = ['speech_end_to_audio_ms', 'flux_eot_delay_ms', 'classifier_ms', 'llm_first_token_ms', 'hint_text_sent_ms',
              'tts_first_byte_ms', 'playback_start_ms', 'output_latency_ms'];
const PATHS = ['catalog early', 'catalog', 'llm cerebras', 'llm haiku'];
const pathText = (r) => (r.early ? 'catalog early' : r.path === 'llm' && r.llm ? `llm ${r.llm}` : r.path || ''); // early cues went out before EndOfTurn

const fmt = (v) => (v === null || v === undefined || Number.isNaN(Number(v)) ? '–' : String(Math.round(Number(v))));

function median(vals) {
  const v = vals.filter((x) => x !== null && x !== undefined && !Number.isNaN(Number(x))).map(Number).sort((a, b) => a - b);
  if (!v.length) return null;
  const mid = v.length >> 1;
  return v.length % 2 ? v[mid] : (v[mid - 1] + v[mid]) / 2;
}

function rowEl(label, path, values, cls) {
  const tr = document.createElement('tr');
  if (cls) tr.className = cls;
  for (const text of [label, path]) {
    const td = document.createElement('td');
    td.textContent = text;
    tr.append(td);
  }
  for (const v of values) {
    const c = document.createElement('td');
    c.textContent = fmt(v);
    tr.append(c);
  }
  return tr;
}

function addLatency(row) {
  latRows.push(row);
  const out = [];
  for (const r of latRows.slice(-10).reverse()) {
    const h = r.hint || '';
    const label = (h.length > 48 ? h.slice(0, 47) + '…' : h) + (r.hint_count > 1 ? ` (${r.hint_count} hints)` : '');
    out.push(rowEl(label, pathText(r), COLS.map((c) => r[c])));
  }
  const medianRow = (label, rows, cls) =>
    rowEl(`${label} (${rows.length})`, '', COLS.map((c) => median(rows.map((r) => r[c]))), cls);
  out.push(medianRow('median', latRows, 'median'));
  for (const p of PATHS) out.push(medianRow(`median ${p}`, latRows.filter((r) => pathText(r) === p), 'median-path'));
  ui.latRows.replaceChildren(...out);
}
