// The replay: a recorded v1 session, turn by turn: what the player saw beside what the ledger holds.

import { sortRolls, renderPanes, lead, placeReceipt, showPane } from "/screen.js";

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const WORDS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen"];
const words = (n) => WORDS[n] || String(n);
const cap = (s) => s[0].toUpperCase() + s.slice(1);
const REPO = "https://github.com/JonathanSolvesProblems/glasscreen/blob/main/";
const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;

let data = null;
let current = 0;
let selected = null;

// The model's words, escaped; its markdown emphasis and bullets dropped, every word kept.
function prose(text) {
  return esc(text).trim().split(/\n{2,}/).map((p) => "<p>" + p
    .split("\n").map((l) => l.trim().replace(/^(?:[-*•]|#{1,6})\s+/, "")).filter(Boolean).join("<br>")
    .replace(/\*\*(.+?)\*\*/g, "$1") + "</p>").join("");
}

function show(i, flash = true) {
  current = i;
  selected = null;
  const t = data.turns[i];
  const silent = !t.narration;
  const n = t.rolls.length;
  $("headline").textContent = silent
    ? `${cap(words(n))} ${n === 1 ? "die" : "dice"} rolled and the player saw none`
    : `${cap(words(n))} ${n === 1 ? "die" : "dice"} rolled and the player was told`;
  $("lede").innerHTML = silent
    ? `Turn <span class="num">${t.turn}</span>: the player asked for the fight to be played out. The game master rolled ${words(n)} ${n === 1 ? "die" : "dice"}, then ran out of steps and said nothing.`
    : `Turn <span class="num">${t.turn}</span>: the game master rolled ${words(n)} ${n === 1 ? "die" : "dice"} and told the turn.`;
  const btn = (x, j) => `<button type="button" class="step${x.narration ? "" : " silent"}" aria-current="${j === i ? "step" : "false"}" aria-label="Turn ${x.turn}${x.narration ? "" : ", silent"}">${x.turn}</button>`;
  const list = data.turns.map(btn);
  const told = data.turns.filter((x) => x.narration).map((x) => x.turn);
  $("steps").innerHTML = `The record holds turns ${list.slice(0, -1).join(", ")} and ${list[list.length - 1]}. `
    + (told.length ? `The game master told only turn${told.length > 1 ? "s" : ""} ${told.join(" and ")}; the rest it rolled in silence.` : "The game master told none of them.");
  $("steps").querySelectorAll("button").forEach((b, j) => b.addEventListener("click", () => show(j)));
  $("turns").innerHTML = `<li class="turn age-0">
    <span class="tn"><span class="vh">Turn </span>${t.turn}</span>
    <p class="you">${esc(t.player)}</p>
    <div class="told">${silent ? `<p class="nothing">Nothing. The game master made fifteen model calls and stopped before writing a word.</p>` : prose(t.narration)}</div></li>`;

  // a die the player never heard about carries the red: every die of a silent turn
  const refusedIds = new Set(silent ? t.rolls.map((r) => r.roll_id) : []);
  const { byPane, stray } = sortRolls(t.rolls, data.creatures);
  renderPanes($("panes"), data.creatures, byPane, stray, { refusedIds, lit: flash && !reduced, untold: silent });
  showPane($("stage"), null);
  $("panes").querySelectorAll(".die").forEach((b) => b.addEventListener("click", () => receipt(b.dataset.roll)));
  $("screen-note").hidden = false;
  $("screen-note").textContent = "Open a die to read its record.";
  $("receipt").hidden = true;
  placeReceipt($("stage"), document.querySelector(".receipt"), null);
  lead($("stage"), $("leader"), null);
}

function receipt(rollId) {
  const t = data.turns[current];
  const r = t.rolls.find((x) => x.roll_id === rollId);
  if (!r) return;
  selected = rollId;
  const silent = !t.narration;
  const dice = $("panes").querySelectorAll(".die");
  dice.forEach((b) => b.setAttribute("aria-expanded", String(b.dataset.roll === rollId)));
  const faces = (r.faces || []).join(" + ");
  const sum = r.modifier ? `${faces} ${r.modifier < 0 ? "−" : "+"} ${Math.abs(r.modifier)} = ${r.total}` : `${faces} = ${r.total}`;
  const why = String(r.reason || "A roll").trim();
  $("receipt").innerHTML = `<h3 class="entry-head">${esc(why[0].toUpperCase() + why.slice(1))}</h3>
    <p class="entry-line"><span class="rec">${esc(r.roll_id)}</span> ${esc(r.roller)} rolled <span class="num">${esc(r.dice)}: ${esc(sum)}</span>.</p>
    <p class="entry-line${silent ? " refused" : ""}">${silent ? "Never told to the player." : "Told in the narration."}</p>
    <p class="entry-line">No span: this pilot ran before tracing was on.</p>`;
  $("receipt").hidden = false;
  $("screen-note").hidden = true;
  const die = [...dice].find((b) => b.dataset.roll === rollId);
  placeReceipt($("stage"), document.querySelector(".receipt"), die);
  lead($("stage"), $("leader"), die);
}

$("theme").addEventListener("click", () => {
  const next = document.documentElement.dataset.theme === "day" ? "night" : "day";
  document.documentElement.dataset.theme = next;
  try { localStorage.setItem("glasscreen.theme", next); } catch { /* private mode */ }
  $("theme").textContent = next === "day" ? "Night view" : "Day view";
});
$("theme").textContent = document.documentElement.dataset.theme === "day" ? "Night view" : "Day view";

addEventListener("resize", () => {
  const b = [...$("panes").querySelectorAll(".die")].find((x) => x.dataset.roll === selected);
  placeReceipt($("stage"), document.querySelector(".receipt"), b);
  lead($("stage"), $("leader"), b);
});

fetch("/replay.json").then((r) => r.json()).then((d) => {
  data = d;
  $("source").href = REPO + d.source;
  $("source").textContent = d.source;
  const first = d.turns.findIndex((t) => !t.narration);
  show(first < 0 ? 0 : first, false);
}).catch(() => { $("lede").textContent = "The recorded session could not be loaded."; });
