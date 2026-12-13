// Glasscreen live table. No framework: the page is one form, one list and one glass screen.
// The server keeps nothing between requests; the signed table state lives in this tab.

import { sortRolls, renderPanes, rollHtml, paneName, lead, placeReceipt, showPane, watchPan, receiptParts, sumText, readbackHtml, wireReadback } from "/screen.js";

const $ = (id) => document.getElementById(id);
const KEY = "glasscreen.table";
const WAITING = "The game master is choosing. Every die it throws will stand at the foot of the glass.";
const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
const wide = matchMedia("(min-width: 1100px)");

let game = load() || { state: null, table: null, turns: [] };
let selected = null; // roll_id shown in the receipt under the screen
const panUpdate = watchPan($("stage"), $("pan-note"));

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
// The narration is the model's words, escaped. Its markdown is set as prose: emphasis markers and
// list bullets are dropped, every word and line is kept.
function inline(t) {
  return t.replace(/\*\*(.+?)\*\*/g, "$1").replace(/__(.+?)__/g, "$1").replace(/(^|[^*])\*(?!\s)(.+?)\*(?!\*)/g, "$1<em>$2</em>");
}
function prose(text) {
  return esc(text).trim().split(/\n{2,}/).map((block) => {
    const lines = block.split("\n").map((l) => l.trim().replace(/^(?:[-*•]|#{1,6})\s+/, "")).filter(Boolean);
    return `<p>${inline(lines.join("<br>"))}</p>`;
  }).join("");
}
function el(html) { const t = document.createElement("template"); t.innerHTML = html.trim(); return t.content.firstElementChild; }
const creatures = () => (game.table ? [...game.table.party, ...game.table.foes] : []);

async function api(path, body) {
  let r;
  try {
    r = await fetch(path, body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) } : {});
  } catch {
    throw Object.assign(new Error("The page could not reach the table. Check your connection, then send your move again."), { status: 0 });
  }
  let data = null;
  try { data = await r.json(); } catch { /* not json */ }
  if (!r.ok) {
    const detail = data && (typeof data.detail === "string" ? data.detail : null);
    // a state the server cannot verify: it restarted, or this tab's record is from another server
    // a 403 or 429 with no reason of its own comes from the host's firewall, before the server sees the move
    const msg = r.status === 400
      ? "The table no longer recognises this game; that happens when the server restarts. Start a new table to play on."
      : (r.status === 403 || r.status === 429) && !detail
        ? "The table takes at most 8 moves a minute from one address, and yours has reached that. Nothing was played. Wait a minute, then send your move again."
      : r.status < 500 || ((r.status === 503 || r.status === 504) && detail)
        ? detail || `The table refused the move (error ${r.status}).`
        : `The turn did not finish (error ${r.status}). No roll from it was kept at this table. Send your move again.`;
    throw Object.assign(new Error(msg), { status: r.status });
  }
  return data;
}

// A refusal in the player's words. The message the table gave the game master is kept in the ledger.
// An unknown roll can be one the game master named before rolling it, then rolled: say so, or the
// refusal under that die would call a die on the table "never made" (live table, 13 Dec 2026).
function refusalText(b, t) {
  const id = b.roll_id ? `<span class="rec">${esc(b.roll_id)}</span>` : "a roll";
  const to = esc(paneName(b.name || "nobody"));
  const verb = b.tool === "heal" ? "heal" : "damage";
  const what = {
    unknown_roll: (t?.rolls || []).some((r) => r.roll_id === b.roll_id)
      ? `The game master tried to ${verb} ${to} with ${id} before that roll was made.`
      : `The game master tried to ${verb} ${to} with ${id}, a roll that was never made.`,
    old_roll: `The game master tried to ${verb} ${to} with ${id}, a roll from an earlier turn.`,
    d20_as_amount: `The game master tried to use ${id}, a d20 that decides whether a blow lands, as the amount to ${verb} ${to}.`,
    roll_reused: `The game master tried to spend ${id} a second time, on ${to}. One roll pays once.`,
  }[b.kind] || `The game master tried to ${verb} ${to} with ${id}.`;
  return `${what} The table refused, and no hit point changed.`;
}

// A hit point change in the log's words: who, how much, and where it left them.
function changeText(h) {
  const n = Math.abs(h.change), pts = `<span class="num">${n}</span> hit ${n === 1 ? "point" : "points"}`;
  const left = h.hp_after <= 0 ? "is down" : `stands at <span class="num">${h.hp_after}</span>`;
  return `${esc(paneName(h.name))} ${h.change < 0 ? "lost" : "gained"} ${pts} and ${left}`;
}

// ---------- the receipt ----------

// The receipt reads as an entry in the keeper's log: what the roll was for, what the die said,
// what it paid for, and the span and trace that recorded it.
function receiptHtml(r, t, more = "") {
  const spent = (t.hp_changes || []).filter((h) => h.roll_id === r.roll_id);
  const refused = (t.gate_blocks || []).filter((b) => b.roll_id === r.roll_id);
  const why = String(r.reason || "A roll").trim();
  const ids = r.span_id
    ? `<p class="entry-line ids">Span <span class="rec">${esc(r.span_id)}</span><br>of trace <span class="rec">${esc(r.trace_id)}</span>.</p>`
    : `<p class="entry-line">No span: tracing was off for this table, so only the ledger holds this roll.</p>`;
  return receiptParts(`<h2 class="entry-head">${esc(why[0].toUpperCase() + why.slice(1))}</h2>
    <p class="entry-line"><span class="rec">${esc(r.roll_id)}</span> ${esc(r.roller)} rolled <span class="num">${esc(r.dice)}</span>: ${sumText(r)}.</p>
    ${spent.map((h) => `<p class="entry-line">It paid for ${changeText(h)}.</p>`).join("")}
    ${refused.map((b) => `<p class="entry-line refused">${refusalText(b, t)}</p>`).join("")}${more}`,
    `${ids}${readbackHtml(r)}`);
}

// ---------- the screen ----------

function renderScreen(flash) {
  const last = game.turns[game.turns.length - 1];
  const cs = creatures();
  const rolls = (last && last.rolls) || [];
  const refusedIds = new Set(((last && last.gate_blocks) || []).map((b) => b.roll_id).filter(Boolean));
  const { byPane, stray } = sortRolls(rolls, cs);
  renderPanes($("panes"), cs, byPane, stray, { refusedIds, lit: flash && !reduced });
  const first = $("panes").querySelector(".die.refused") || $("panes").querySelector(".die");
  showPane($("stage"), first ? first.closest(".pane") : null);
  $("panes").querySelectorAll(".die").forEach((b) => b.addEventListener("click", () => showReceipt(b.getAttribute("aria-expanded") === "true" ? null : b.dataset.roll, true)));

  const note = $("screen-note");
  note.hidden = !last; // before the first roll the empty panes say enough
  if (!last) note.textContent = "";
  else if (!rolls.length) note.textContent = (last.tool_calls || []).includes("no_roll_needed")
    ? "No die this turn: the game master said none was needed. The table cannot check that."
    : "No die this turn.";
  else note.textContent = rolls.length === 1
    ? "One die this turn. Open it to read the Sentry span that recorded it."
    : `${rolls.length} dice this turn. Open one to read the Sentry span that recorded it.`;
  panUpdate();

  if (flash && !reduced) {
    const f = $("stage");
    f.classList.remove("landed"); void f.offsetWidth; f.classList.add("landed");
  }
  showReceipt(selected && rolls.some((r) => r.roll_id === selected) ? selected : null, false);
}

function showReceipt(rollId, chosen) {
  const last = game.turns[game.turns.length - 1];
  const r = ((last && last.rolls) || []).find((x) => x.roll_id === rollId);
  const dice = $("panes").querySelectorAll(".die");
  dice.forEach((b) => b.setAttribute("aria-expanded", String(b.dataset.roll === rollId)));
  if (!r) { selected = null; $("receipt").hidden = true; $("screen-note").hidden = !last; placeReceipt($("stage"), $("receipt").parentElement); lead($("stage"), $("leader"), null); return; }
  selected = rollId;
  $("screen-note").hidden = true;
  const n = last.rolls.length;
  $("receipt").innerHTML = receiptHtml(r, last, n > 1 ? `<p class="entry-line more">One of <span class="num">${n}</span> rolls this turn. Each die opens its own record.</p>` : "");
  wireReadback($("receipt"));
  $("receipt").hidden = false;
  const die = [...dice].find((b) => b.dataset.roll === rollId);
  placeReceipt($("stage"), $("receipt").parentElement);
  lead($("stage"), $("leader"), die);
  if (chosen && !wide.matches) $("receipt").scrollIntoView({ block: "nearest", behavior: reduced ? "auto" : "smooth" });
}

// ---------- the beam ----------

function notesFor(t, ledger = false) {
  const out = [];
  for (const h of t.hp_changes || []) {
    out.push(`<li class="hp">${changeText(h)}, paid by ${h.roll_id ? `<span class="rec">${esc(h.roll_id)}</span>` : "no roll"}${h.dice ? ` <span class="num">${esc(h.dice)}</span>` : ""}</li>`);
  }
  for (const b of t.gate_blocks || []) {
    out.push(`<li class="refused">${refusalText(b, t)}${ledger ? ` <span class="why">The table told the game master: ${esc(b.message)}</span>` : ""}</li>`);
  }
  if (t.recovered === "recap") out.push(`<li>The game master stopped without telling this turn. The scribe, a second model with no dice, told it from the ledger, and its words were checked like the game master's.</li>`);
  if (t.recovered === "ledger") {
    const why = (t.error || "").startsWith("stopped after") ? "The turn ran past the table's time limit, so the table stopped it. "
      : t.error ? "The model could not finish this turn. " : "";
    out.push(`<li>${why}Told from the ledger alone. No model wrote this turn, and the dice it had rolled stand.</li>`);
  }
  if (t.recovered === "rewrite" && t.draft) {
    out.push(`<li><details class="corrected"><summary>The game master's draft said what the dice and the table did not, so the scribe retold it from the ledger. Show the draft</summary><p class="draft">${esc(t.draft)}</p></details></li>`);
  }
  return out.length ? `<ul class="notes">${out.join("")}</ul>` : "";
}

// On a phone the screen scrolls away, so each turn carries its own dice under the narration.
function stripHtml(t) {
  if (!(t.rolls || []).length) return "";
  const refusedIds = new Set((t.gate_blocks || []).map((b) => b.roll_id).filter(Boolean));
  // each roll carries its roller's name: under a turn there is no pane to say whose die it is
  const who = (r) => `<span class="strip-who" aria-hidden="true">${esc(paneName(r.who || r.roller || ""))}</span></li>`;
  return `<ol class="strip dice" aria-label="Dice rolled in turn ${t.turn}">${t.rolls.map((r) => rollHtml(r, { refused: refusedIds.has(r.roll_id) }).replace(/<\/li>$/, who(r))).join("")}</ol>
    <div class="strip-receipt" hidden></div>`;
}

// The game master's own last question, when it ended on one: it becomes the label of your move.
function askOf(t) {
  if (!t || !t.narration) return null;
  const plain = t.narration.replace(/\*+/g, "").trim();
  const m = /([^.!?\n]*\?)\s*$/.exec(plain);
  return m && m[1].trim().length <= 110 ? m[1].trim() : null;
}

// The narration as told, but a closing question that stands alone is not printed twice: it is the
// label of the move beside it (every word is still on the page).
function toldOf(t, latest) {
  if (!t.narration) return "<p>The game master said nothing this turn.</p>";
  const ask = latest && askOf(t);
  const paras = t.narration.trim().split(/\n{2,}/);
  if (ask && paras.length > 1 && paras[paras.length - 1].replace(/\*+/g, "").trim() === ask) paras.pop();
  return prose(paras.join("\n\n"));
}

// The latest turn stands under the screen, beside your move; the earlier ones follow below it, in order.
function renderBeam() {
  const list = $("turns");
  const past = $("past");
  list.replaceChildren();
  past.replaceChildren();
  const n = game.turns.length;
  game.turns.forEach((t, i) => {
    const age = Math.min(2, n - 1 - i);
    const li = el(`<li class="turn age-${age}">
      <span class="tn"><span class="vh">Turn </span>${t.turn}</span>
      <p class="you">${esc(t.player)}</p>
      <div class="told">${toldOf(t, i === n - 1)}</div>
      ${i < n - 1 ? stripHtml(t) : ""}${notesFor(t)}</li>`);
    li.querySelectorAll(".strip .die").forEach((b) => b.addEventListener("click", () => {
      const box = li.querySelector(".strip-receipt");
      const r = t.rolls.find((x) => x.roll_id === b.dataset.roll);
      const open = b.getAttribute("aria-expanded") === "true";
      li.querySelectorAll(".strip .die").forEach((d) => d.setAttribute("aria-expanded", String(!open && d.dataset.roll === r.roll_id)));
      box.innerHTML = open ? "" : receiptHtml(r, t);
      wireReadback(box);
      box.hidden = open;
    }));
    (i === n - 1 ? list : past).append(li);
  });
  // once play starts the scene steps aside; the page keeps its heading for anyone reading by headings
  $("scene").hidden = n > 0;
  $("setup").hidden = n > 0;
  $("title").classList.toggle("vh", n > 0);
  $("opening").classList.toggle("playing", n > 0);
  $("earlier").hidden = n < 2;
  $("fresh").parentElement.hidden = n === 0; // a table with no turn has nothing to throw away
}

function renderLedger() {
  const list = $("entries");
  list.replaceChildren();
  $("empty-ledger").hidden = game.turns.length > 0;
  for (const t of game.turns) {
    const rows = [];
    for (const r of t.rolls || []) {
      rows.push(`<tr><td class="rec">${esc(r.roll_id)}</td><td class="num">${esc(r.dice)} = ${r.total}</td><td>${esc(r.roller)}</td><td>${esc(r.reason)}</td><td class="ids">${r.span_id ? `span <span class="rec">${esc(r.span_id)}</span>` : "no span"}</td></tr>`);
    }
    list.append(el(`<li class="entry"><div>
      <p class="said"><span class="n">Turn <span class="num">${t.turn}</span></span>${esc(t.player)}</p>
      ${rows.length ? `<div class="rolls" role="region" tabindex="0" aria-label="Rolls in turn ${t.turn}"><table><tbody>${rows.join("")}</tbody></table></div>` : "<p>No roll.</p>"}
      ${notesFor(t, true)}
      ${t.trace_id ? `<p class="ids">Trace <span class="rec">${esc(t.trace_id)}</span>, ${esc(t.model || "")}, ${Number(t.seconds || 0).toFixed(1)} s</p>` : ""}
    </div></li>`));
  }
}

function renderLog() {
  const rolls = game.turns.reduce((a, t) => a + (t.rolls || []).length, 0);
  const refused = game.turns.reduce((a, t) => a + (t.gate_blocks || []).length, 0);
  $("log").innerHTML = game.turns.length
    ? `Turn <span class="num">${game.turns[game.turns.length - 1].turn || game.turns.length}</span> of <span class="num">${game.table ? game.table.turn + game.table.turns_left : 40}</span>, <span class="num">${rolls}</span> ${rolls === 1 ? "roll" : "rolls"} recorded so far${refused ? `, <span class="refused"><span class="num">${refused}</span> refused</span>` : ""}`
    : "";
  if (game.table) $("left").textContent = game.table.turns_left;
}

// The prompt is the game master's own last question when it asked one.
function renderAsk() {
  const last = game.turns[game.turns.length - 1];
  let ask = "What do Brannoc and Wisp do?";
  if (last && last.narration) ask = askOf(last) || "What do you do next?";
  $("ask").textContent = ask;
  $("say").placeholder = last ? "Say it in a sentence or two" : "Wisp sneaks down the stair first";
}

function render(flash = false) {
  renderBeam(); renderLedger(); renderScreen(flash); renderLog(); renderAsk();
}

// ---------- actions ----------

async function newTable() {
  $("fault").hidden = true;
  const d = await api("/api/table", {}).catch((e) => {
    if (e.status >= 500 && e.status !== 503) e.message = `The table could not be set up (error ${e.status}). Reload the page to try again.`;
    throw e;
  });
  game = { state: d.state, table: d.table, turns: [] };
  selected = null;
  save();
  render();
}

async function act(text) {
  $("go").disabled = true;
  $("say").readOnly = true;
  $("fault").hidden = true;
  $("waiting").hidden = false;
  $("waiting").textContent = WAITING;
  $("announce").textContent = "The game master is choosing.";
  const began = Date.now();
  const clock = setInterval(() => { // a long turn says it is still alive, and how long it can take
    const s = Math.round((Date.now() - began) / 1000);
    if (s >= 8) $("waiting").textContent = `The game master is still choosing, ${s} seconds so far. The table stops a turn at 90.`;
  }, 1000);
  $("stage").classList.add("choosing");
  try {
    if (!game.state) await newTable();
    const d = await api("/api/turn", { state: game.state, text });
    game.state = d.state;
    game.table = d.table;
    game.turns.push(d.turn);
    // under a wide screen the turn's first record is opened with it: the refused roll if there is one
    const refusedRoll = (d.turn.gate_blocks || []).map((b) => b.roll_id).find((id) => (d.turn.rolls || []).some((r) => r.roll_id === id));
    selected = wide.matches ? refusedRoll || (d.turn.rolls || [])[0]?.roll_id || null : null;
    save();
    $("say").value = "";
    $("chars").textContent = "0";
    $("chars-note").hidden = true;
    render(true);
    $("announce").textContent = `Turn ${d.turn.turn}. ${d.turn.narration || "The game master said nothing this turn."}`;
    scrollTo({ top: 0, behavior: reduced ? "auto" : "smooth" }); // the dice land on the screen: look at it
  } catch (e) {
    $("fault").textContent = e.message;
    $("fault").hidden = false;
  } finally {
    clearInterval(clock);
    $("waiting").hidden = true;
    $("stage").classList.remove("choosing");
    $("go").disabled = false;
    $("say").readOnly = false;
    $("say").focus({ preventScroll: true });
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
$("say").addEventListener("input", () => {
  const len = $("say").value.length;
  $("chars").textContent = len;
  $("chars-note").hidden = len < 200;
  if (!CSS.supports("field-sizing", "content")) { $("say").style.height = "auto"; $("say").style.height = Math.min(168, $("say").scrollHeight + 2) + "px"; }
});
// a game is thrown away only on a second press
let armed = null;
$("fresh").addEventListener("click", () => {
  const n = game.turns.length;
  if (n && !armed) {
    $("fresh").textContent = `Press again to throw away ${n === 1 ? "this turn" : `these ${n} turns`}`;
    armed = setTimeout(() => { armed = null; $("fresh").textContent = "Start a new table"; }, 5000);
    return;
  }
  clearTimeout(armed); armed = null;
  $("fresh").textContent = "Start a new table";
  sessionStorage.removeItem(KEY);
  newTable().catch((e) => { $("fault").textContent = e.message; $("fault").hidden = false; });
});

// the button says where it goes; its label alone carries the state (no aria-pressed, which would
// read "Back to the table, pressed")
$("behind").addEventListener("click", () => {
  const ledger = $("ledger").hidden;
  $("ledger").hidden = !ledger;
  $("room").classList.toggle("open-ledger", ledger); // the screen stays; the story steps aside for the ledger
  $("behind").setAttribute("aria-expanded", String(ledger));
  $("behind").textContent = ledger ? "Back to the table" : "Behind the screen";
});

$("theme").addEventListener("click", () => {
  const next = document.documentElement.dataset.theme === "day" ? "night" : "day";
  document.documentElement.dataset.theme = next;
  try { localStorage.setItem("glasscreen.theme", next); } catch { /* private mode */ }
  $("theme").textContent = next === "day" ? "Night view" : "Day view";
});
$("theme").textContent = document.documentElement.dataset.theme === "day" ? "Night view" : "Day view";

addEventListener("keydown", (e) => {
  if (e.key !== "Escape" || !selected) return;
  const b = [...$("panes").querySelectorAll(".die")].find((x) => x.dataset.roll === selected);
  showReceipt(null, false);
  b?.focus();
});

// the thread from receipt to die follows the die when the window changes size
const settleReceipt = () => {
  const b = [...$("panes").querySelectorAll(".die")].find((x) => x.dataset.roll === selected);
  placeReceipt($("stage"), $("receipt").parentElement);
  lead($("stage"), $("leader"), b);
};
addEventListener("resize", settleReceipt);
// a receipt grows when its span is read back from Sentry: its row under the table grows with it
new ResizeObserver(settleReceipt).observe($("receipt"));

api("/api/health").then((h) => {
  if (h && h.model) $("model").textContent = h.model.split("/").pop();
  if (h && (h.spend_ok === false || h.model_key === false)) { // say so before anyone types a move, and say which reason it is
    const why = h.model_key === false
      ? "This copy of the table has no model key, so it cannot play a turn."
      : h.spend_read_from_sentry === false
      ? "The table cannot read today's model spend from Sentry just now, so it is not starting turns. Reload in a few minutes."
      : "Today's model budget is spent, or held by turns being played right now. Reload in a minute; if it is spent, the table opens again at 00:00 UTC.";
    $("go").disabled = true;
    $("fault").innerHTML = `${why} <a href="/replay.html">The replay</a> still plays.`;
    $("fault").hidden = false;
  }
}).catch(() => {});

render();
if (!game.state) newTable().catch((e) => { $("fault").textContent = e.message; $("fault").hidden = false; });
