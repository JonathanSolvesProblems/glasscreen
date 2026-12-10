// Glasscreen live table. No framework: the page is one form, one list and one lens.
// The server keeps nothing between requests; the signed table state lives in this tab.

const $ = (id) => document.getElementById(id);
const KEY = "glasscreen.table";
const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;

let game = load() || { state: null, table: null, turns: [] };
let selected = null; // roll_id shown in the receipt

// ---------- helpers ----------

function load() {
  try { return JSON.parse(sessionStorage.getItem(KEY)); } catch { return null; }
}
function save() {
  try { sessionStorage.setItem(KEY, JSON.stringify(game)); } catch { /* storage full: the table still plays */ }
}
function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
// The narration is the model's: escaped, paragraphs kept, bold and italics kept, nothing restyled.
function prose(text) {
  return esc(text).trim().split(/\n{2,}/).map((p) => "<p>" + p
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/(^|[^*])\*(?!\s)(.+?)\*(?!\*)/g, "$1<em>$2</em>")
    .replace(/\n/g, "<br>") + "</p>").join("");
}
function signed(n) { return n > 0 ? `+${n}` : n < 0 ? `−${Math.abs(n)}` : "0"; }
function short(id) { return id ? `${id.slice(0, 8)}…${id.slice(-4)}` : ""; }
function el(html) { const t = document.createElement("template"); t.innerHTML = html.trim(); return t.content.firstElementChild; }

async function api(path, body) {
  const r = await fetch(path, body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) } : {});
  let data = null;
  try { data = await r.json(); } catch { /* not json */ }
  if (!r.ok) {
    const detail = data && (typeof data.detail === "string" ? data.detail : null);
    const err = new Error(detail || `The table could not reach the game master (HTTP ${r.status}). Nothing was rolled.`);
    err.status = r.status;
    throw err;
  }
  return data;
}

// ---------- the lens ----------

// Chips sit on the lens rings around the lamp; more than eight dice use a second ring.
function place(n) {
  const out = [];
  const rings = n > 8 ? [[0.24, Math.ceil(n / 2)], [0.39, Math.floor(n / 2)]] : [[0.31, n]];
  for (const [r, k] of rings) {
    for (let i = 0; i < k; i++) {
      const a = (-58 + (360 / k) * i + (r < 0.3 ? 20 : 0)) * Math.PI / 180;
      out.push([49.5 + r * 100 * Math.cos(a), 50.5 + r * 100 * Math.sin(a)]);  // the lamp sits at 49.5%, 50.5% of the drawing
    }
  }
  return out;
}

function chipSvg(refused) {
  // rings tighten toward the rim (charter law 11): gaps 6, 4, 3, 2
  const rings = [21, 25, 28, 30].map((r) => `<circle class="ring" cx="38" cy="38" r="${r}"/>`).join("");
  const sector = refused ? `<path class="sector" d="M 18.9 18.9 A 27 27 0 0 1 57.1 18.9"/>` : "";
  return `<svg viewBox="0 0 76 76" aria-hidden="true">
    <circle class="face" cx="38" cy="38" r="33"/>${rings}
    <circle class="rim" cx="38" cy="38" r="33"/>
    <line class="bar" x1="38" y1="4" x2="38" y2="72"/>${sector}
    <circle class="flare" cx="38" cy="38" r="16"/>
    <circle class="core" cx="38" cy="38" r="16"/></svg>`;
}

function renderLens(flash) {
  const last = game.turns[game.turns.length - 1];
  const chips = $("chips");
  chips.replaceChildren();
  const note = $("lens-note");
  if (!last) {
    note.textContent = "No dice yet. When the game master rolls, each die lands on the lens.";
    $("receipt").hidden = true;
    return;
  }
  const rolls = last.rolls || [];
  const refusedIds = new Set((last.gate_blocks || []).map((b) => b.roll_id).filter(Boolean));
  const pos = place(rolls.length);
  rolls.forEach((r, i) => {
    const li = el(`<li class="chip${flash ? " lit" : ""}" style="left:${pos[i][0]}%;top:${pos[i][1]}%;--d:${i * 110}ms">
      <button type="button" aria-expanded="false" aria-controls="receipt"
        aria-label="Roll ${esc(r.roll_id)}: ${esc(r.dice)} by ${esc(r.roller)}, total ${r.total}. Show its receipt.">
        ${chipSvg(refusedIds.has(r.roll_id))}<span class="total">${r.total}</span><span class="dice">${esc(r.dice)}</span>
      </button></li>`);
    li.querySelector("button").addEventListener("click", () => showReceipt(r.roll_id));
    chips.append(li);
  });
  if (!rolls.length) {
    note.textContent = "The game master rolled nothing this turn" + ((last.tool_calls || []).includes("no_roll_needed") ? " and said why: no die was needed." : ".");
  } else {
    note.textContent = `${rolls.length} ${rolls.length === 1 ? "die" : "dice"} this turn. Open one to see the span that recorded it.`;
  }
  if (flash && !reduced) {
    const mark = document.querySelector(".mark");
    mark.classList.remove("lit"); void mark.offsetWidth; mark.classList.add("lit");
  }
  showReceipt(selected && rolls.some((r) => r.roll_id === selected) ? selected : rolls[0]?.roll_id);
}

function showReceipt(rollId) {
  const box = $("receipt");
  const last = game.turns[game.turns.length - 1];
  const rolls = (last && last.rolls) || [];
  const r = rolls.find((x) => x.roll_id === rollId);
  document.querySelectorAll(".chip button").forEach((b, i) => b.setAttribute("aria-expanded", String((rolls[i] || {}).roll_id === rollId)));
  if (!r) { box.hidden = true; return; }
  selected = rollId;
  const faces = (r.faces || []).join(" + ");
  const sum = r.modifier ? `${faces} ${r.modifier < 0 ? "−" : "+"} ${Math.abs(r.modifier)} = ${r.total}` : `${faces} = ${r.total}`;
  const spent = (last.hp_changes || []).filter((h) => h.roll_id === r.roll_id);
  const span = r.span_id
    ? `<dt>Span</dt><dd class="rec">${esc(r.span_id)}</dd><dt>Trace</dt><dd class="rec">${esc(r.trace_id)}</dd>`
    : `<dt>Span</dt><dd>None: tracing was off for this table, so only the ledger holds this roll.</dd>`;
  box.innerHTML = `<h3><span class="rec">${esc(r.roll_id)}</span>, rolled by ${esc(r.roller)}</h3>
    <p class="why">${esc(r.reason)}</p>
    <dl><dt>Dice</dt><dd class="rec">${esc(r.dice)}</dd>
    <dt>Faces</dt><dd class="rec">${esc(sum)}</dd>
    ${spent.map((h) => `<dt>Paid for</dt><dd><span class="rec">${signed(h.change)}</span> hit points to ${esc(h.name)}</dd>`).join("")}
    ${span}</dl>`;
  box.hidden = false;
}

// ---------- the beam ----------

function notesFor(t) {
  const out = [];
  for (const h of t.hp_changes || []) {
    out.push(`<li class="hp">${esc(h.name)} <b class="rec">${signed(h.change)}</b> to <b class="rec">${h.hp_after}</b> hit points, paid by <span class="rec">${esc(h.roll_id || "no roll")}${h.dice ? " " + esc(h.dice) : ""}</span></li>`);
  }
  for (const b of t.gate_blocks || []) {
    out.push(`<li class="refused">Refused: ${esc(b.tool.replace(/_/g, " "))} on ${esc(b.name || "nobody")}${b.roll_id ? ` with <span class="rec">${esc(b.roll_id)}</span>` : ""}. <span class="why">${esc(b.message)}</span></li>`);
  }
  if (t.recovered === "recap") out.push(`<li>The game master stopped without telling this turn, so the scribe told it from the ledger.</li>`);
  if (t.recovered === "ledger") out.push(`<li>Told from the ledger alone. No model wrote this turn.</li>`);
  if (t.recovered === "rewrite" && t.draft) {
    out.push(`<li><details class="corrected"><summary>The first draft contradicted the table and was rewritten. Show the draft</summary><p class="draft">${esc(t.draft)}</p></details></li>`);
  }
  return out.length ? `<ul class="notes">${out.join("")}</ul>` : "";
}

function renderBeam() {
  const list = $("turns");
  list.replaceChildren();
  const n = game.turns.length;
  game.turns.forEach((t, i) => {
    const age = Math.min(2, n - 1 - i);
    list.append(el(`<li class="turn age-${age}">
      <span class="n">Turn <span class="rec">${t.turn}</span></span>
      <p class="you">${esc(t.player)}</p>
      <div class="told">${t.narration ? prose(t.narration) : "<p>The game master said nothing this turn.</p>"}</div>
      ${notesFor(t)}</li>`));
  });
  $("opening").hidden = n > 0;
  if (n) $("turns").lastElementChild.scrollIntoView({ block: "start", behavior: reduced ? "auto" : "smooth" });
}

function renderLedger() {
  const list = $("entries");
  list.replaceChildren();
  $("empty-ledger").hidden = game.turns.length > 0;
  for (const t of game.turns) {
    const rows = [];
    for (const r of t.rolls || []) {
      rows.push(`<tr><td class="rec">${esc(r.roll_id)}</td><td class="rec">${esc(r.dice)} = ${r.total}</td><td>${esc(r.roller)}, ${esc(r.reason)}</td><td class="rec ids">${r.span_id ? "span " + esc(r.span_id) : "no span"}</td></tr>`);
    }
    list.append(el(`<li class="entry"><span class="t">Turn <span class="rec">${t.turn}</span></span><div>
      <p class="said">${esc(t.player)}</p>
      ${rows.length ? `<table><tbody>${rows.join("")}</tbody></table>` : "<p>No roll.</p>"}
      ${notesFor(t)}
      ${t.trace_id ? `<p class="ids">Trace <span class="rec">${esc(t.trace_id)}</span>, ${esc(t.model || "")}, ${Number(t.seconds || 0).toFixed(1)} s</p>` : ""}
    </div></li>`));
  }
}

function renderParty() {
  const tbl = game.table;
  const dl = $("party");
  if (!tbl) { dl.replaceChildren(); return; }
  const row = (c, foe) => `<dt class="${foe ? "foe" : ""}">${esc(c.name)}</dt><dd>${c.down || c.hp <= 0 ? '<span class="down">down</span>' : `<span class="rec">${c.hp} / ${c.max_hp}</span>`}</dd>`;
  dl.innerHTML = tbl.party.map((c) => row(c, false)).join("") + tbl.foes.map((c) => row(c, true)).join("");
  $("left").textContent = tbl.turns_left;
}

function renderLog() {
  const rolls = game.turns.reduce((a, t) => a + (t.rolls || []).length, 0);
  const refused = game.turns.reduce((a, t) => a + (t.gate_blocks || []).length, 0);
  $("log").innerHTML = game.turns.length
    ? `Turn <span class="rec">${game.turns.length}</span>. <span class="rec">${rolls}</span> ${rolls === 1 ? "die" : "dice"} recorded${refused ? `, <span class="refused"><span class="rec">${refused}</span> refused</span>` : ""}.`
    : "The lamp is lit. Say what you do.";
}

function render(flash = false) {
  renderBeam(); renderLedger(); renderParty(); renderLens(flash); renderLog();
}

// ---------- actions ----------

async function newTable() {
  $("fault").hidden = true;
  const d = await api("/api/table", {});
  game = { state: d.state, table: d.table, turns: [] };
  selected = null;
  save();
  render();
}

async function act(text) {
  const form = $("act");
  $("go").disabled = true;
  $("say").readOnly = true;
  $("fault").hidden = true;
  $("waiting").hidden = false;
  $("glass").classList.add("choosing");
  try {
    if (!game.state) await newTable();
    const d = await api("/api/turn", { state: game.state, text });
    game.state = d.state;
    game.table = d.table;
    game.turns.push(d.turn);
    selected = null;
    save();
    $("say").value = "";
    $("chars").textContent = "0";
    render(true);
  } catch (e) {
    $("fault").textContent = e.message;
    $("fault").hidden = false;
  } finally {
    $("waiting").hidden = true;
    $("glass").classList.remove("choosing");
    $("go").disabled = false;
    $("say").readOnly = false;
    form.querySelector("textarea").focus({ preventScroll: true });
  }
}

$("act").addEventListener("submit", (e) => {
  e.preventDefault();
  const text = $("say").value.trim();
  if (text) act(text);
});
$("say").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); $("act").requestSubmit(); }
});
$("say").addEventListener("input", () => { $("chars").textContent = $("say").value.length; });
$("fresh").addEventListener("click", () => { sessionStorage.removeItem(KEY); newTable().catch((e) => { $("fault").textContent = e.message; $("fault").hidden = false; }); });

for (const b of document.querySelectorAll(".view")) {
  b.addEventListener("click", () => {
    const ledger = b.dataset.view === "ledger";
    $("ledger").hidden = !ledger;
    $("beam").hidden = ledger;
    document.querySelectorAll(".view").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
  });
}

$("theme").addEventListener("click", () => {
  const next = document.documentElement.dataset.theme === "day" ? "night" : "day";
  document.documentElement.dataset.theme = next;
  try { localStorage.setItem("glasscreen.theme", next); } catch { /* private mode */ }
  $("theme").textContent = next === "day" ? "Night view" : "Day view";
});
$("theme").textContent = document.documentElement.dataset.theme === "day" ? "Night view" : "Day view";

api("/api/health").then((h) => { if (h && h.model) $("model").textContent = h.model.split("/").pop(); }).catch(() => {});

render();
if (!game.state) newTable().catch((e) => { $("fault").textContent = e.message; $("fault").hidden = false; });
