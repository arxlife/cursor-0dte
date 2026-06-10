const $ = (id) => document.getElementById(id);

const state = {
  pnlCurve: [],
  trades: [],
  positions: [],
  logs: [],
};

function fmtMoney(n) {
  if (n == null || Number.isNaN(n)) return "—";
  const sign = n < 0 ? "-" : "";
  return `${sign}$${Math.abs(n).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

function fmtPrice(n) {
  if (n == null) return "—";
  return `$${Number(n).toFixed(2)}`;
}

function fmtPct(n) {
  if (n == null) return "—";
  const sign = n >= 0 ? "+" : "";
  return `${sign}${Number(n).toFixed(1)}%`;
}

function fmtTime(iso) {
  if (!iso) return "—";
  try {
    return new Date(iso).toLocaleTimeString("en-US", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
  } catch {
    return iso;
  }
}

function fmtHold(seconds) {
  if (seconds == null) return "—";
  const m = Math.floor(seconds / 60);
  const s = seconds % 60;
  return `${m}:${String(s).padStart(2, "0")}`;
}

function setPnlClass(el, value) {
  el.classList.remove("positive", "negative");
  if (value > 0) el.classList.add("positive");
  else if (value < 0) el.classList.add("negative");
}

function renderAccount(account) {
  if (!account) return;
  $("equity").textContent = fmtMoney(account.equity);
  $("dailyPnl").textContent = fmtMoney(account.daily_realized_pnl);
  setPnlClass($("dailyPnl"), account.daily_realized_pnl);
  $("tradeCount").textContent = account.daily_trades ?? 0;
  $("winRate").textContent = `${(account.win_rate ?? 0).toFixed(0)}%`;
}

function renderSnapshot(snap) {
  if (!snap) return;
  $("spyPrice").textContent = fmtPrice(snap.spy_price);
  $("vwap").textContent = fmtPrice(snap.vwap);
  $("rsi").textContent = Number(snap.rsi).toFixed(1);
  $("emaFast").textContent = fmtPrice(snap.ema_fast);
  $("emaSlow").textContent = fmtPrice(snap.ema_slow);
  $("bbLow").textContent = fmtPrice(snap.bb_lower);
  $("bbHigh").textContent = fmtPrice(snap.bb_upper);

  const dir = snap.direction || "flat";
  const tag = $("signalDir");
  tag.textContent = dir.toUpperCase();
  tag.className = `tag ${dir}`;

  const score = Number(snap.score) || 0;
  $("signalScore").textContent = score.toFixed(2);
  $("signalReason").textContent = snap.reason || "";

  const fill = $("scoreFill");
  fill.style.width = `${Math.min(score * 100, 100)}%`;
  fill.className = `score-fill ${dir}`;

  const grid = $("strategyGrid");
  grid.innerHTML = "";
  (snap.strategies || []).forEach((s) => {
    const card = document.createElement("div");
    card.className = "strategy-card";
    card.innerHTML = `
      <div class="name">${s.name.replace(/_/g, " ")}</div>
      <div class="dir ${s.direction}">${s.direction.toUpperCase()}</div>
      <div class="strength">Strength ${(s.strength * 100).toFixed(0)}%</div>
      <div class="reason">${s.reason}</div>
    `;
    grid.appendChild(card);
  });
}

function renderPositions(items) {
  state.positions = items || [];
  const body = $("positionsBody");
  $("openCount").textContent = `${state.positions.length} open`;

  let unrealized = 0;
  state.positions.forEach((p) => { unrealized += p.unrealized_pnl || 0; });
  $("unrealizedPnl").textContent = fmtMoney(unrealized);
  setPnlClass($("unrealizedPnl"), unrealized);

  if (!state.positions.length) {
    body.innerHTML = '<tr class="empty-row"><td colspan="8">No open positions</td></tr>';
    return;
  }

  body.innerHTML = state.positions.map((p) => {
    const pnlCls = p.unrealized_pnl >= 0 ? "pnl-pos" : "pnl-neg";
    return `<tr>
      <td>${p.symbol}</td>
      <td>${p.qty}</td>
      <td>${fmtPrice(p.entry_price)}</td>
      <td>${fmtPrice(p.current_price)}</td>
      <td class="${pnlCls}">${fmtMoney(p.unrealized_pnl)}</td>
      <td class="${pnlCls}">${fmtPct(p.unrealized_pnl_pct)}</td>
      <td>${fmtHold(p.hold_seconds)}</td>
      <td class="dim">${p.strategy_reason?.slice(0, 40) || ""}</td>
    </tr>`;
  }).join("");
}

function renderTrades(items) {
  state.trades = items || [];
  const body = $("tradesBody");
  if (!state.trades.length) {
    body.innerHTML = '<tr class="empty-row"><td colspan="8">No trades yet</td></tr>';
    return;
  }

  const sorted = [...state.trades].reverse();
  body.innerHTML = sorted.map((t) => {
    const pnlCls = t.pnl == null ? "" : t.pnl >= 0 ? "pnl-pos" : "pnl-neg";
    const evtCls = t.event_type === "entry" ? "event-entry" : "event-exit";
    return `<tr>
      <td>${fmtTime(t.timestamp)}</td>
      <td class="${evtCls}">${t.event_type.toUpperCase()}</td>
      <td>${t.symbol}</td>
      <td>${t.side.toUpperCase()}</td>
      <td>${t.qty}</td>
      <td>${fmtPrice(t.price)}</td>
      <td class="${pnlCls}">${t.pnl != null ? fmtMoney(t.pnl) : "—"}</td>
      <td class="dim">${t.reason?.slice(0, 50) || ""}</td>
    </tr>`;
  }).join("");
}

function renderLogs(logs) {
  state.logs = logs || [];
  const feed = $("activityFeed");
  if (!state.logs.length) {
    feed.innerHTML = '<li><span class="ts">—</span><span class="msg">Waiting for engine activity…</span></li>';
    return;
  }
  feed.innerHTML = [...state.logs].reverse().map((l) =>
    `<li><span class="ts">${fmtTime(l.ts)}</span><span class="msg">[${l.type}] ${l.message}</span></li>`
  ).join("");
}

function renderStatus(status) {
  const el = $("engineStatus");
  el.textContent = (status || "unknown").toUpperCase().replace(/_/g, " ");
  el.className = `status-pill ${status || ""}`;
}

function drawChart() {
  const canvas = $("pnlChart");
  const ctx = canvas.getContext("2d");
  const dpr = window.devicePixelRatio || 1;
  const rect = canvas.getBoundingClientRect();
  canvas.width = rect.width * dpr;
  canvas.height = rect.height * dpr;
  ctx.scale(dpr, dpr);

  const w = rect.width;
  const h = rect.height;
  ctx.clearRect(0, 0, w, h);

  const data = state.pnlCurve;
  if (data.length < 2) {
    ctx.fillStyle = "#6b7d8f";
    ctx.font = "12px IBM Plex Mono";
    ctx.fillText("P&L chart populates during session", 16, h / 2);
    return;
  }

  const values = data.map((p) => p.total_pnl);
  const min = Math.min(...values, 0);
  const max = Math.max(...values, 0);
  const pad = 20;
  const range = max - min || 1;

  const xStep = (w - pad * 2) / (data.length - 1);
  const y = (v) => pad + (h - pad * 2) * (1 - (v - min) / range);

  ctx.strokeStyle = "rgba(30, 40, 50, 0.8)";
  ctx.lineWidth = 1;
  const zeroY = y(0);
  ctx.beginPath();
  ctx.moveTo(pad, zeroY);
  ctx.lineTo(w - pad, zeroY);
  ctx.stroke();

  ctx.beginPath();
  data.forEach((p, i) => {
    const x = pad + i * xStep;
    const py = y(p.total_pnl);
    if (i === 0) ctx.moveTo(x, py);
    else ctx.lineTo(x, py);
  });
  ctx.strokeStyle = "#f0a500";
  ctx.lineWidth = 2;
  ctx.stroke();

  const last = data[data.length - 1];
  const lastY = y(last.total_pnl);
  ctx.fillStyle = last.total_pnl >= 0 ? "#2ee6a6" : "#ff5c7a";
  ctx.beginPath();
  ctx.arc(pad + (data.length - 1) * xStep, lastY, 4, 0, Math.PI * 2);
  ctx.fill();

  $("chartLegend").textContent = `Total P&L ${fmtMoney(last.total_pnl)} | ${data.length} ticks`;
}

function applyFullState(payload) {
  renderStatus(payload.engine_status);
  renderAccount(payload.account);
  renderSnapshot(payload.latest);
  renderPositions(payload.open_positions);
  renderTrades(payload.trades);
  state.pnlCurve = payload.pnl_curve || [];
  drawChart();
  renderLogs(payload.logs);
}

function handleMessage(msg) {
  const { type, payload } = msg;
  switch (type) {
    case "init":
      applyFullState(payload);
      break;
    case "snapshot":
      renderSnapshot(payload);
      break;
    case "account":
      renderAccount(payload);
      break;
    case "positions":
      renderPositions(payload.items);
      break;
    case "trade":
      state.trades.push(payload);
      renderTrades(state.trades);
      break;
    case "pnl":
      state.pnlCurve.push(payload);
      if (state.pnlCurve.length > 500) state.pnlCurve.shift();
      drawChart();
      break;
    case "status":
      renderStatus(payload.engine_status);
      break;
    case "log":
      state.logs.push({ ts: msg.ts, type: "log", message: payload.message });
      if (state.logs.length > 300) state.logs.shift();
      renderLogs(state.logs);
      break;
    case "error":
      renderStatus("error");
      state.logs.push({ ts: msg.ts, type: "error", message: payload.message });
      renderLogs(state.logs);
      break;
    default:
      break;
  }
}

function connect() {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  const ws = new WebSocket(`${proto}://${location.host}/ws`);

  ws.onopen = () => renderStatus("connected");
  ws.onclose = () => {
    renderStatus("disconnected");
    setTimeout(connect, 2000);
  };
  ws.onmessage = (ev) => {
    try {
      handleMessage(JSON.parse(ev.data));
    } catch (e) {
      console.error("Bad WS message", e);
    }
  };
}

window.addEventListener("resize", drawChart);
connect();
