const DATA_URL = "data/momentum.json";
let marketData = { stocks: [] };
let currentView = "overview";
const $ = (id) => document.getElementById(id);
const fmt = (v, digits=2) => v == null || v === "" || !Number.isFinite(Number(v)) ? "—" : Number(v).toFixed(digits);
const pct = (v) => v == null ? "—" : `${fmt(v)}%`;
const signClass = (v) => Number(v) >= 0 ? "positive" : "negative";

async function loadData() {
  $("content").innerHTML = '<div class="empty">Loading market data…</div>';
  try {
    const response = await fetch(`${DATA_URL}?t=${Date.now()}`);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    marketData = await response.json();
    render();
  } catch (error) {
    $("content").innerHTML = `<div class="empty">Could not load data/momentum.json. Run the GitHub Actions refresh workflow first.<br><small>${error.message}</small></div>`;
  }
}
function showWarnings() {
  const warnings = marketData.warnings || [];
  $("warnings").hidden = warnings.length === 0;
  $("warnings").innerHTML = warnings.length ? `<strong>Data notes</strong><ul>${warnings.map(w=>`<li>${escapeHtml(w)}</li>`).join("")}</ul>` : "";
}
function escapeHtml(value) { return String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c])); }
function setView(view) {
  currentView = view;
  document.querySelectorAll(".tab").forEach(b => b.classList.toggle("active", b.dataset.view === view));
  render();
}
function stockTable(rows) {
  if (!rows.length) return '<div class="empty">No stocks match this view in the latest data refresh.</div>';
  const body = rows.map(s => `<tr>
    <td><span class="symbol">${escapeHtml(s.symbol)}</span><span class="sub">${escapeHtml(s.company)}</span></td>
    <td>${fmt(s.price)}</td><td>${fmt(s.sma20)}</td><td>${fmt(s.sma50)}</td><td>${fmt(s.sma200)}</td>
    <td class="${signClass(s.rs3m_vs_nifty)}">${pct(s.rs3m_vs_nifty)}</td>
    <td class="${signClass(s.rs6m_vs_nifty)}">${pct(s.rs6m_vs_nifty)}</td>
    <td>${fmt(s.rsi14,1)}</td><td>${fmt(s.volume_ratio,2)}x</td>
    <td>₹${fmt(s.avg_traded_value20_cr,1)} Cr</td><td>${fmt(s.up_down_volume_ratio20,2)}x <span class="sub">${s.accumulation_positive?"Accumulation":s.accumulation_negative?"Distribution":"Neutral / N.A."}</span></td>
    <td>${s.volume_expansion?"Yes":"No"}</td><td>${pct(s.risk_pct)}</td><td><span class="tag ${s.confirmed_entry?'entry':s.pullback_watch?'watch':''}">${escapeHtml(s.status)}</span></td>
  </tr>`).join("");
  return `<div class="table-wrap"><table><thead><tr><th>Stock</th><th>Price</th><th>SMA 20</th><th>SMA 50</th><th>SMA 200</th><th>RS vs Nifty 3M</th><th>RS vs Nifty 6M</th><th>RSI 14</th><th>Vol ratio</th><th>Avg turnover 20D</th><th>Up/down vol 20D</th><th>Vol expansion</th><th>Stop risk</th><th>Classification</th></tr></thead><tbody>${body}</tbody></table></div>`;
}
function heading(title, desc) { $("view-title").innerHTML = `<div><h2>${title}</h2><p>${desc}</p></div>`; }

function rulesPanel(view) {
  const r = marketData.rules || {};
  const turnover = fmt(r.min_avg_traded_value20_cr ?? 5, 1);
  const sma20 = fmt(r.pullback_sma20_pct ?? 3, 1), sma50 = fmt(r.pullback_sma50_pct ?? 4, 1);
  const maxRisk = fmt(r.max_stop_pct ?? 7, 1), topRS = fmt(r.top_rs_percentile ?? 30, 0);
  const accumDays = fmt(r.accumulation_lookback ?? 20, 0), expansion = fmt(r.volume_expansion_ratio ?? 1.2, 2);
  const cards = {
    overview: ["How the scanner works", [
      "Stage 1 — Trend + relative strength + liquidity: price above SMA50 and SMA200; SMA50 above SMA200 and rising; positive 3M and 6M relative strength versus Nifty; top " + topRS + "% RS group; 20-day average traded value at least ₹" + turnover + " crore.",
      "Stage 2 — Pullback watch: within " + sma20 + "% of SMA20 or " + sma50 + "% of SMA50; RSI 38–65; latest volume below 1.15× its 20-day average.",
      "Stage 3 — Confirmed candidate: pullback conditions plus close above SMA20 and previous close, RSI above 45, and estimated stop risk between 0% and " + maxRisk + "%.",
      "Volume context: up-day/down-day average volume ratio over " + accumDays + " sessions is informational (above 1.15 accumulation-leaning; below 0.85 distribution-leaning). Volume expansion is flagged at ≥" + expansion + "×, not required for a candidate."
    ]],
    leaders: ["Momentum leaders — inclusion rules", [
      "Price > SMA50 and SMA200; SMA50 > SMA200 and SMA50 is higher than 20 sessions ago.",
      "3M and 6M relative strength versus Nifty must both be positive; stocks are ranked by the average of the two RS readings.",
      "Only the top " + topRS + "% of eligible RS scores are shown.",
      "Liquidity gate: 20-session average traded value ≥ ₹" + turnover + " crore/day (average close × volume)."
    ]],
    pullbacks: ["Pullback watch — inclusion rules", [
      "Must first qualify as a Stage 1 momentum leader, including the liquidity gate.",
      "Price must be within " + sma20 + "% of SMA20 OR within " + sma50 + "% of SMA50.",
      "RSI(14) must be 38–65 and latest session volume must be below 1.15× its 20-session average.",
      "Up-day/down-day volume ratio is contextual only; it does not remove a stock from this tab."
    ]],
    entries: ["Confirmed candidates — inclusion rules", [
      "Must pass every Pullback Watch condition.",
      "Latest completed close must be above both SMA20 and the previous session close; RSI(14) must be above 45.",
      "Initial stop estimate = 20-session swing low − 0.5 × ATR(14). Estimated stop risk must be positive and ≤" + maxRisk + "%.",
      "Volume expansion ≥" + expansion + "× is a separate participation flag only. It is NOT mandatory because a high-volume breakout day can conflict with the low-volume pullback condition.",
      "This is a rule-confirmed shortlist, not an automatic BUY signal. Check resistance, reward/risk, news, earnings and live liquidity."
    ]],
    trades: ["Trade journal — usage notes", [
      "This tab does not generate signals; it records positions entered manually.",
      "Entries are stored in this browser's local storage only; they are not synced to GitHub or backed up.",
      "Displayed P&L is gross and excludes brokerage, taxes, slippage and dividends."
    ]]
  };
  const [title, lines] = cards[view] || cards.overview;
  return `<div class="rules-panel"><h3>${title}</h3><ul>${lines.map(x=>`<li>${escapeHtml(x)}</li>`).join("")}</ul></div>`;
}

function render() {
  const stocks = marketData.stocks || [];
  const leaders = stocks.filter(s=>s.trend_ok && s.rs_leader).sort((a,b)=>(b.rs_score||0)-(a.rs_score||0));
  const pullbacks = stocks.filter(s=>s.pullback_watch).sort((a,b)=>(b.rs_score||0)-(a.rs_score||0));
  const entries = stocks.filter(s=>s.confirmed_entry).sort((a,b)=>(b.rs_score||0)-(a.rs_score||0));
  $("asof").textContent = marketData.data_as_of || "—";
  $("downloaded").textContent = marketData.downloaded_count ?? "—";
  $("leaders-count").textContent = leaders.length;
  $("entries-count").textContent = entries.length;
  const regime = marketData.market_regime || "UNKNOWN";
  $("regime").textContent = regime;
  $("regime").className = "pill " + (regime==="BULLISH"?"bullish":regime==="BEARISH"?"bearish":regime==="CAUTIOUS"?"cautious":"neutral");
  showWarnings();
  if (currentView === "leaders") { heading("Momentum leaders","Trend-qualified stocks ranked by relative strength versus the Nifty."); $("content").innerHTML=rulesPanel("leaders")+stockTable(leaders); }
  else if (currentView === "pullbacks") { heading("Pullback watchlist","Strong relative-strength stocks approaching their 20-day or 50-day average."); $("content").innerHTML=rulesPanel("pullbacks")+stockTable(pullbacks); }
  else if (currentView === "entries") { heading("Confirmed candidates","Rule-confirmed candidates with initial stop-risk within the configured threshold. Not automatic buy signals."); $("content").innerHTML=rulesPanel("entries")+stockTable(entries); }
  else if (currentView === "trades") renderTrades();
  else {
    heading("Market overview","A quick view of market regime and the strongest current candidates.");
    $("content").innerHTML = rulesPanel("overview")+`<div class="panel"><h3>Market regime: ${escapeHtml(regime)}</h3><p class="sub">Regime uses Nifty 50 relative to its 50-day and 200-day averages. CAUTIOUS/BEARISH regimes warrant extra selectivity.</p></div><div class="panel"><h3>Top momentum leaders</h3>${stockTable(leaders.slice(0,12))}</div><div class="panel"><h3>Pullback watch</h3>${stockTable(pullbacks.slice(0,12))}</div><div class="panel"><h3>Confirmed candidates</h3>${stockTable(entries.slice(0,12))}</div>`;
  }
}
function readTrades() { try { return JSON.parse(localStorage.getItem("momentumTrades") || "[]"); } catch { return []; } }
function saveTrades(trades) { localStorage.setItem("momentumTrades", JSON.stringify(trades)); }
function renderTrades() {
  heading("Trade journal","Manual tracking stored in this browser only; it is not synced to GitHub.");
  const trades=readTrades(), closed=trades.filter(t=>t.exit), wins=closed.filter(t=>Number(t.pnl)>0);
  const total=closed.reduce((a,t)=>a+Number(t.pnl||0),0);
  const open=trades.filter(t=>!t.exit);
  const form='<form id="trade-form" class="trade-form"><input name="symbol" placeholder="Symbol" required><input name="entry" type="number" step="0.01" placeholder="Entry price" required><input name="stop" type="number" step="0.01" placeholder="Initial stop" required><input name="qty" type="number" min="1" step="1" placeholder="Quantity" required><button class="button" type="submit">Add trade</button></form>';
  const stats=`<div class="trade-stats"><div class="metric"><span>Open trades</span><strong>${open.length}</strong></div><div class="metric"><span>Closed win rate</span><strong>${closed.length?fmt(wins.length/closed.length*100,1)+"%":"—"}</strong></div><div class="metric"><span>Realised P&amp;L (gross)</span><strong class="${signClass(total)}">₹${fmt(total)}</strong></div></div>`;
  const rows=trades.map((t,i)=>`<tr><td>${escapeHtml(t.symbol)}</td><td>${fmt(t.entry)}</td><td>${fmt(t.stop)}</td><td>${t.qty}</td><td>${t.exit?fmt(t.exit):"OPEN"}</td><td>${t.exit? "₹"+fmt(t.pnl):"—"}</td><td>${t.exit?"":`<button class="button secondary" data-close="${i}">Close</button>`} <button class="button secondary" data-delete="${i}">Delete</button></td></tr>`).join("");
  $("content").innerHTML=rulesPanel("trades")+`${stats}<div class="panel"><h3>Record a position</h3>${form}<small class="sub">Enter exit price when closing a trade. P&amp;L excludes brokerage, taxes and slippage.</small></div><div class="table-wrap"><table><thead><tr><th>Symbol</th><th>Entry</th><th>Initial stop</th><th>Qty</th><th>Exit</th><th>Gross P&amp;L</th><th>Actions</th></tr></thead><tbody>${rows||'<tr><td colspan="7">No trades recorded yet.</td></tr>'}</tbody></table></div>`;
  $("trade-form").addEventListener("submit",e=>{e.preventDefault();const f=new FormData(e.currentTarget);const entry=Number(f.get("entry")),stop=Number(f.get("stop")),qty=Number(f.get("qty"));if(entry<=0||stop<=0||qty<=0||stop>=entry){alert("Check values: entry and quantity must be positive, and stop must be below entry.");return;}trades.push({symbol:String(f.get("symbol")).toUpperCase().trim(),entry,stop,qty,created:new Date().toISOString()});saveTrades(trades);renderTrades();});
  $("content").querySelectorAll("[data-close]").forEach(b=>b.addEventListener("click",()=>{const i=Number(b.dataset.close),exit=Number(prompt("Enter exit price"));if(!Number.isFinite(exit)||exit<=0)return;trades[i].exit=exit;trades[i].pnl=(exit-trades[i].entry)*trades[i].qty;saveTrades(trades);renderTrades();}));
  $("content").querySelectorAll("[data-delete]").forEach(b=>b.addEventListener("click",()=>{if(confirm("Delete this journal entry?")){trades.splice(Number(b.dataset.delete),1);saveTrades(trades);renderTrades();}}));
}
document.querySelectorAll(".tab").forEach(b=>b.addEventListener("click",()=>setView(b.dataset.view)));
$("reload").addEventListener("click",loadData);
loadData();
