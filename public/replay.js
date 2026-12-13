// The replay: a recorded v1 session, turn by turn: what the player saw beside what the ledger holds.

import { sortRolls, renderPanes, lead, placeReceipt, showPane, watchPan, receiptParts, readbackHtml, wireReadback } from "/screen.js";

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const WORDS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen"];
const words = (n) => WORDS[n] || String(n);
const cap = (s) => s[0].toUpperCase() + s.slice(1);
const REPO = "https://github.com/JonathanSolvesProblems/glasscreen/blob/main/";
const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;

let data = null;
let current = 0;
let selected = null;
const panUpdate = watchPan($("stage"), $("pan-note"));

// The model's words, escaped; its markdown emphasis and bullets dropped, every word kept.
function prose(text) {
  return esc(text).trim().split(/\n{2,}/).map((p) => "<p>" + p
    .split("\n").map((l) => l.trim().replace(/^(?:[-*•]|#{1,6})\s+/, "")).filter(Boolean).join("<br>")
    .replace(/\*\*(.+?)\*\*/g, "$1") + "</p>").join("");
}

// why a silent turn ended, from what the record holds, never assumed
function stopped(t) {
  const calls = t.llm_calls ? `${words(t.llm_calls)} model calls` : "its model calls";
  if (/MaxTurnsExceeded/.test(t.error || "")) return `reached its limit of ${calls} before it told the turn`;
  if (t.error) return `stopped on an error (${esc(String(t.error).split(":")[0])}) before it told the turn`;
  return `made ${calls}, then sent an empty reply`;
}

// hit point changes the ledger holds for a turn, in words
function changes(t) {
  return (t.hp_changes || []).map((h) => `${esc(h.name)} went from <span class="num">${h.before}</span> to <span class="num">${h.after}</span> hit points`);
}

function show(i, flash = true) {
  current = i;
  selected = null;
  const t = data.turns[i];
  const silent = !t.narration;
  const n = t.rolls.length;
  const hp = changes(t);
  $("headline").textContent = silent
    ? `${cap(words(n))} ${n === 1 ? "die" : "dice"} rolled and the player saw none`
    : `${cap(words(n))} ${n === 1 ? "die" : "dice"} rolled and the player was told`;
  $("lede").innerHTML = silent
    ? `Turn <span class="num">${t.turn}</span>. The game master rolled ${words(n)} ${n === 1 ? "die" : "dice"}, ${stopped(t)}. The player was told nothing.`
    : `Turn <span class="num">${t.turn}</span>. The game master rolled ${words(n)} ${n === 1 ? "die" : "dice"} and told the turn.`;
  const btn = (x, j) => `<button type="button" class="step${x.narration ? "" : " silent"}" aria-current="${j === i ? "step" : "false"}" aria-label="Turn ${x.turn}${x.narration ? "" : ", silent"}">${x.turn}</button>`;
  const list = data.turns.map(btn);
  const told = data.turns.filter((x) => x.narration).map((x) => x.turn);
  $("steps").innerHTML = `This replay shows turns ${list.slice(0, -1).join(", ")} and ${list[list.length - 1]} of the session's ${data.session_turns || 24}. `
    + (told.length ? `The game master told only turn${told.length > 1 ? "s" : ""} ${told.join(" and ")} of these; the rest it rolled in silence.` : "The game master told none of them.");
  // the list is rebuilt on every step, so focus is handed to the new button for the same turn
  $("steps").querySelectorAll("button").forEach((b, j) => b.addEventListener("click", () => { show(j); $("steps").querySelectorAll("button")[j].focus(); }));
  $("turns").innerHTML = `<li class="turn age-0">
    <span class="tn"><span class="vh">Turn </span>${t.turn}</span>
    <p class="you">${esc(t.player)}</p>
    <div class="told">${silent ? `<p class="nothing">Nothing. The game master ${stopped(t)}.${hp.length ? ` The ledger says ${hp.join(" and ")}.` : ""}</p>` : prose(t.narration)}</div></li>`;

  // a die the player never heard about carries the red: every die of a silent turn. v1 had no
  // gate, so these are untold, never "refused"
  const { byPane, stray } = sortRolls(t.rolls, data.creatures);
  renderPanes($("panes"), data.creatures, byPane, stray, { untoldIds: new Set(silent ? t.rolls.map((r) => r.roll_id) : []), lit: flash && !reduced, untold: silent });
  showPane($("stage"), null);
  $("panes").querySelectorAll(".die").forEach((b) => b.addEventListener("click", () => receipt(b.getAttribute("aria-expanded") === "true" ? null : b.dataset.roll)));
  $("screen-note").hidden = false;
  $("screen-note").textContent = "Open a die to read its record.";
  panUpdate();
  $("receipt").hidden = true;
  placeReceipt($("stage"), document.querySelector(".receipt"));
  lead($("stage"), $("leader"), null);
}

function receipt(rollId) {
  const t = data.turns[current];
  const r = t.rolls.find((x) => x.roll_id === rollId);
  if (!r) {
    selected = null;
    $("panes").querySelectorAll(".die").forEach((b) => b.setAttribute("aria-expanded", "false"));
    $("receipt").hidden = true;
    $("screen-note").hidden = false;
    placeReceipt($("stage"), document.querySelector(".receipt"));
    lead($("stage"), $("leader"), null);
    return;
  }
  selected = rollId;
  const silent = !t.narration;
  const dice = $("panes").querySelectorAll(".die");
  dice.forEach((b) => b.setAttribute("aria-expanded", String(b.dataset.roll === rollId)));
  const faces = (r.faces || []).join(" + ");
  const sum = r.modifier ? `${faces} ${r.modifier < 0 ? "−" : "+"} ${Math.abs(r.modifier)} = ${r.total}` : `${faces} = ${r.total}`;
  const why = String(r.reason || "A roll").trim();
  const n = t.rolls.length;
  $("receipt").innerHTML = receiptParts(`<h2 class="entry-head">${esc(why[0].toUpperCase() + why.slice(1))}</h2>
    <p class="entry-line"><span class="rec">${esc(r.roll_id)}</span> ${esc(r.roller)} rolled <span class="num">${esc(r.dice)}: ${esc(sum)}</span>.</p>
    <p class="entry-line${silent ? " refused" : ""}">${silent ? "Never told to the player." : "Told in the narration."}</p>
    ${n > 1 ? `<p class="entry-line more">One of <span class="num">${n}</span> rolls this turn. Each die opens its own record.</p>` : ""}`,
    r.span_id
      ? `<p class="entry-line ids">Span <span class="rec">${esc(r.span_id)}</span><br>of trace <span class="rec">${esc(r.trace_id)}</span>.</p>${readbackHtml(r)}`
      : `<p class="entry-line">No span: this pilot ran before tracing was switched on, so only the ledger holds this roll.</p>`);
  wireReadback($("receipt"));
  $("receipt").hidden = false;
  $("screen-note").hidden = true;
  const die = [...dice].find((b) => b.dataset.roll === rollId);
  placeReceipt($("stage"), document.querySelector(".receipt"));
  lead($("stage"), $("leader"), die);
}

$("theme").addEventListener("click", () => {
  const next = document.documentElement.dataset.theme === "day" ? "night" : "day";
  document.documentElement.dataset.theme = next;
  try { localStorage.setItem("glasscreen.theme", next); } catch { /* private mode */ }
  $("theme").textContent = next === "day" ? "Night view" : "Day view";
});
$("theme").textContent = document.documentElement.dataset.theme === "day" ? "Night view" : "Day view";

addEventListener("keydown", (e) => { if (e.key === "Escape" && selected) { const b = [...$("panes").querySelectorAll(".die")].find((x) => x.dataset.roll === selected); receipt(null); b?.focus(); } });

const settleReceipt = () => {
  const b = [...$("panes").querySelectorAll(".die")].find((x) => x.dataset.roll === selected);
  placeReceipt($("stage"), document.querySelector(".receipt"));
  lead($("stage"), $("leader"), b);
};
addEventListener("resize", settleReceipt);
// a receipt grows when its span is read back from Sentry: its row under the table grows with it
new ResizeObserver(settleReceipt).observe($("receipt"));

fetch("/replay.json").then((r) => r.json()).then((d) => {
  data = d;
  $("source").href = REPO + d.source;
  $("source").textContent = d.source;
  const first = d.turns.findIndex((t) => !t.narration);
  show(first < 0 ? 0 : first, false);
}).catch(() => { $("lede").textContent = "The recorded session could not be loaded."; });
