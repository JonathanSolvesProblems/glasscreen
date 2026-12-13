// The replay: a recorded v1 session, turn by turn: what the player saw beside what the ledger holds,
// the same turn 7 played by release v2 (same model, seed and line), to show what changed, and a release v2
// turn from another game that ran out of calls the same way and reached the player in the scribe's words.

import { sortRolls, renderPanes, lead, placeReceipt, showPane, watchPan, receiptParts, sumText, readbackHtml, wireReadback } from "/screen.js";

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const WORDS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen"];
const words = (n) => WORDS[n] || String(n);
const cap = (s) => s[0].toUpperCase() + s.slice(1);
const REPO = "https://github.com/JonathanSolvesProblems/glasscreen/blob/main/";
const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;

let data = null;
let views = [];   // the v1 turns, then release v2's turn 7 and the told turn when the record has them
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
  const limit = /made (\d+) model calls/.exec(t.error || "");
  const calls = limit ? `${words(+limit[1])} model calls` : t.llm_calls ? `${words(t.llm_calls)} model calls` : "its model calls";
  if (/MaxTurnsExceeded/.test(t.error || "")) return `reached its limit of ${calls} before it told the turn`;
  if (t.error) return `stopped on an error (${esc(String(t.error).split(":")[0])}) before it told the turn`;
  return `made ${calls}, then sent an empty reply`;
}

// hit point changes the ledger holds for a turn, in words
function changes(t) {
  return (t.hp_changes || []).map((h) => `${esc(h.name)} went from <span class="num">${h.before}</span> to <span class="num">${h.after}</span> hit points`);
}

// Release v2's turn: why the table printed its ledger, from the check event Sentry keeps (the turn
// record keeps no words that failed). A figure the turn passed through on the way is said to be so.
function checked(t) {
  const out = [];
  for (const c of t.checks || []) {
    if (c.where !== "scribe") continue;
    const table = /^(\d+)\/(\d+)$/.exec(c.table || "");
    out.push(`<p class="why">The scribe told the turn first, and the table&#39;s check turned it down for one sentence: &ldquo;${esc(c.text)}&rdquo; The table had ${esc(c.name)} at ${table ? `<span class="num">${table[1]}</span> of <span class="num">${table[2]}</span> hit points` : esc(c.table)}. When the scribe&#39;s words fail, the table prints its ledger.</p>`);
    const said = /\d+/.exec(c.said || "");
    const via = said && (t.hp_changes || []).find((h) => h.name === c.name && h.after === +said[0] && h.roll_id);
    if (c.kind === "hp" && via) {
      out.push(`<p class="why">That sentence was true when it was said: ${esc(c.name)} was at <span class="num">${via.after}</span> after roll <span class="rec">${esc(via.roll_id)}</span>. The check reads every hit point figure against the end of the turn, so it can turn down a true one. In this record run that happened once, on this turn; Sentry keeps the event under issue <span class="rec">${esc(c.issue)}</span>.</p>`);
    }
  }
  return out.join("");
}

const label = (x) => x === data.fix ? `Turn ${x.turn} in release ${x.release}` : x === data.told ? `Turn ${x.turn}, another game` : `Turn ${x.turn}`;
const hashOf = (x) => x === data.fix ? "#v2" : x === data.told ? "#told" : `#turn-${x.turn}`;

function show(i, flash = true) {
  current = i;
  selected = null;
  const t = views[i];
  const fixed = t === data.fix;
  const scribed = t === data.told;   // the scribe's telling reached the player
  const silent = !t.narration;
  const n = t.rolls.length;
  const hp = changes(t);
  const dice = `${n === 1 ? "die" : "dice"}`;
  $("headline").textContent = fixed ? `${cap(words(n))} ${dice} rolled and the player got the ledger`
    : scribed ? `${cap(words(n))} ${dice} rolled and the scribe told every one`
    : silent ? `${cap(words(n))} ${dice} rolled and the player saw none`
    : `${cap(words(n))} ${dice} rolled and the player was told`;
  $("lede").innerHTML = fixed
    ? `Turn <span class="num">${t.turn}</span> again, in release ${esc(t.release)}: the same model, seed and line. The game master again ${stopped(t)}. This time the player got every die and every hit point change it paid for.`
    : scribed
    ? `Turn <span class="num">${t.turn}</span> of another game in release ${esc(t.release)}, ${esc(String(t.model).split("/").pop())} again, on seed <span class="num">${t.seed}</span>. The game master ${stopped(t)}. The scribe told it from the ledger: every die, and every hit point change a die paid for.`
    : silent
    ? `Turn <span class="num">${t.turn}</span>. The game master rolled ${words(n)} ${dice}, ${stopped(t)}. The player was told nothing.`
    : `Turn <span class="num">${t.turn}</span>. The game master rolled ${words(n)} ${dice} and told the turn.`;
  $("log").textContent = fixed ? `The same turn in release ${t.release}` : scribed ? `Another game in release ${t.release}` : "A traced session of release v1";
  document.title = `Glasscreen replay: ${$("headline").textContent.toLowerCase()}`;

  const btn = (x, j) => `<li${x === data.fix || x === data.told ? ' class="then"' : ""}><button type="button" class="step${x.narration ? "" : " silent"}" aria-current="${j === i ? "step" : "false"}">${esc(label(x))}${x.narration ? "" : '<span class="vh">, silent</span>'}</button></li>`;
  $("steps").innerHTML = views.map(btn).join("");
  const told = data.turns.filter((x) => x.narration).map((x) => x.turn);
  const quiet = data.turns.filter((x) => !x.narration).map((x) => x.turn);
  const turnsOf = (xs) => `turn${xs.length > 1 ? "s" : ""} ${xs.join(" and ")}`;
  const said = told.length && quiet.length ? `the game master told ${turnsOf(told)} and rolled ${turnsOf(quiet)} in silence`
    : told.length ? "the game master told every one of them" : "the game master told none of them";
  $("steps-note").textContent = `Turns ${data.turns[0].turn} to ${data.turns[data.turns.length - 1].turn} of release v1's ${data.session_turns || 24}: ${said}.`
    + (data.fix ? ` Release ${data.fix.release} played turn ${data.fix.turn} again with the same model, seed and line.` : "")
    + (data.told ? ` In another of its games, turn ${data.told.turn} ran out of calls too, and the scribe told it.` : "");
  // the list is rebuilt on every step, so focus is handed to the new button for the same view
  $("steps").querySelectorAll("button").forEach((b, j) => b.addEventListener("click", () => {
    history.replaceState(null, "", hashOf(views[j]));
    show(j);
    $("steps").querySelectorAll("button")[j].focus();
  }));
  const base = data.fix?.turn ?? 7;   // the turn release v1 left silent and v2 played again
  $("after-link").textContent = fixed ? "See the same turn in release v1" : scribed ? `See turn ${base}, which release v1 never told` : `See turn ${base} played in release v2`;
  $("after-link").href = fixed ? `#turn-${t.turn}` : scribed ? `#turn-${base}` : "#v2";
  $("after-link").parentElement.hidden = !data.fix;

  $("turns").innerHTML = `<li class="turn age-0">
    <span class="tn"><span class="vh">Turn </span>${t.turn}</span>
    <p class="you">${esc(t.player)}</p>
    <div class="told">${silent ? `<p class="nothing">Nothing. The game master ${stopped(t)}.${hp.length ? ` The ledger says ${hp.join(" and ")}.` : ""}</p>` : prose(t.narration)}</div>
    ${fixed ? checked(t) : ""}</li>`;

  // a die the player never heard about carries the red: every die of a silent turn. v1 had no
  // gate, so these are untold, never "refused"; release v2 told every die, so none is red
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
  const t = views[current];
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
  const why = String(r.reason || "A roll").trim();
  const n = t.rolls.length;
  const paid = (t.hp_changes || []).filter((h) => h.roll_id === r.roll_id)
    .map((h) => `${esc(h.name)} going from <span class="num">${h.before}</span> to <span class="num">${h.after}</span> hit points`);
  const how = silent ? "Never told to the player." : t.recovered === "ledger" ? "Told in the ledger the table printed."
    : t.recovered === "recap" ? "Told in the scribe&#39;s retelling." : "Told in the narration.";
  // release v2 moves hit points only with a roll id: a damage roll nothing was paid with never moved them
  // (a d20 decides whether a hit lands and never pays damage; a heal roll is not damage)
  const unpaid = !paid.length && t.release === "v2" && /damage/i.test(why) && !/heal/i.test(why) && !/d20/i.test(r.dice || "");
  $("receipt").innerHTML = receiptParts(`<h2 class="entry-head">${esc(why[0].toUpperCase() + why.slice(1))}</h2>
    <p class="entry-line"><span class="rec">${esc(r.roll_id)}</span> ${esc(r.roller)} rolled <span class="num">${esc(r.dice)}</span>: ${sumText(r)}.</p>
    <p class="entry-line${silent ? " refused" : ""}">${how}</p>
    ${paid.length ? `<p class="entry-line">This die paid for ${paid.join(" and ")}.</p>` : ""}
    ${unpaid ? `<p class="entry-line">Rolled for damage, but no hit point change was paid with it before the turn ended, so no hit points moved.</p>` : ""}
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

// #v2 opens release v2's turn, #turn-7 a v1 turn; anything else opens the first silent turn
function fromHash() {
  const h = location.hash;
  const at = h === "#v2" && data.fix ? views.indexOf(data.fix) : h === "#told" && data.told ? views.indexOf(data.told)
    : data.turns.findIndex((t) => `#turn-${t.turn}` === h);
  if (at >= 0) return at;
  const first = data.turns.findIndex((t) => !t.narration);
  return first < 0 ? 0 : first;
}
// a link low on the page changes the turn at the top, so the page goes back up to the turn it opened
addEventListener("hashchange", () => {
  if (!data) return;
  show(fromHash());
  scrollTo({ top: 0, behavior: reduced ? "auto" : "smooth" });
  $("headline").focus({ preventScroll: true });
});

fetch("/replay.json").then((r) => r.json()).then((d) => {
  data = d;
  views = [...d.turns, d.fix, d.told].filter(Boolean);
  $("source").href = REPO + d.source;
  $("source").textContent = d.source;
  if (d.fix) {
    $("fix-source").href = REPO + d.fix.source;
    $("fix-source").textContent = d.fix.source;
  }
  $("fix-foot").hidden = !d.fix;
  if (d.told) {
    $("told-foot").innerHTML = `Turn <span class="num">${d.told.turn}</span> of another game was played in the same record run of release ${esc(d.told.release)}, ${esc(String(d.told.model).split("/").pop())} on seed <span class="num">${d.told.seed}</span>. The game master ${stopped(d.told)}; the scribe told its <span class="num">${d.told.rolls.length}</span> dice, and its words passed the table&#39;s checks. Its record is <a href="${REPO + esc(d.told.source)}">${esc(d.told.source)}</a>.`;
  }
  $("told-foot").hidden = !d.told;
  show(fromHash(), false);
}).catch(() => { $("lede").textContent = "The recorded session could not be loaded."; });
