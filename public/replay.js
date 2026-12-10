// The replay: a recorded v1 session, turn by turn: what the player saw beside what the ledger holds.

import { place, chipSvg } from "/lens.js";

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const WORDS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen"];
const words = (n) => WORDS[n] || String(n);
const REPO = "https://github.com/JonathanSolvesProblems/glasscreen/blob/main/";

let data = null;
let current = 0;

function prose(text) {
  return esc(text).trim().split(/\n{2,}/).map((p) => "<p>" + p
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>").replace(/\n/g, "<br>") + "</p>").join("");
}

function show(i) {
  current = i;
  const t = data.turns[i];
  const silent = !t.narration;
  const n = t.rolls.length;
  $("headline").textContent = silent ? "The player saw no dice" : "The player saw this turn";
  $("lede").innerHTML = silent
    ? `Turn <span class="rec">${t.turn}</span>: the player asked for the fight to be played out. The game master rolled ${words(n)} ${n === 1 ? "die" : "dice"}, then ran out of steps and said nothing. The ledger holds every one.`
    : `Turn <span class="rec">${t.turn}</span>: the game master rolled ${words(n)} ${n === 1 ? "die" : "dice"} and told the turn.`;
  $("steps").innerHTML = data.turns.map((x, j) =>
    `<button type="button" class="quiet step" aria-current="${j === i ? "step" : "false"}">Turn <span class="rec">${x.turn}</span>${x.narration ? "" : ", silent"}</button>`).join(" · ");
  $("steps").querySelectorAll("button").forEach((b, j) => b.addEventListener("click", () => show(j)));
  $("turns").innerHTML = `<li class="turn age-0">
    <p class="you"><span class="n">Turn <span class="rec">${t.turn}</span></span>${esc(t.player)}</p>
    <div class="told">${silent ? `<p class="nothing">Nothing. The game master made fifteen model calls and stopped before writing a word.</p>` : prose(t.narration)}</div></li>`;

  const pos = place(n);
  const chips = $("chips");
  chips.replaceChildren();
  t.rolls.forEach((r, k) => {
    const li = document.createElement("li");
    li.className = "chip lit";
    li.style.cssText = `left:${pos[k][0]}%;top:${pos[k][1]}%;--d:${k * 70}ms`;
    li.innerHTML = `<button type="button" aria-expanded="false" aria-label="Roll ${esc(r.roll_id)}: ${esc(r.dice)} by ${esc(r.roller)}, total ${r.total}${silent ? ", never told" : ""}. Show its record.">${chipSvg({ total: r.total, dice: r.dice, refused: silent })}</button>`;
    li.querySelector("button").addEventListener("click", () => receipt(r, silent));
    chips.append(li);
  });
  $("lens-note").hidden = false;
  $("lens-note").textContent = silent
    ? `${words(n)[0].toUpperCase() + words(n).slice(1)} dice in the ledger, none told. The red sector marks a die the player never heard about. Open one to read its record.`
    : `${words(n)[0].toUpperCase() + words(n).slice(1)} ${n === 1 ? "die" : "dice"} in the ledger, told in the narration.`;
  $("receipt").hidden = true;
}

function receipt(r, silent) {
  document.querySelectorAll(".chip button").forEach((b) => b.setAttribute("aria-expanded", String(b.getAttribute("aria-label").startsWith(`Roll ${r.roll_id}:`))));
  const faces = (r.faces || []).join(" + ");
  const sum = r.modifier ? `${faces} ${r.modifier < 0 ? "−" : "+"} ${Math.abs(r.modifier)} = ${r.total}` : `${faces} = ${r.total}`;
  $("receipt").innerHTML = `<h3><span class="rec">${esc(r.roll_id)}</span>, rolled by ${esc(r.roller)}</h3>
    <p class="why">${esc(r.reason)}</p>
    <dl><dt>Dice</dt><dd class="rec">${esc(r.dice)}</dd><dt>Faces</dt><dd class="rec">${esc(sum)}</dd>
    <dt>Told</dt><dd>${silent ? '<span class="refused">never</span>' : "in the narration"}</dd>
    <dt>Span</dt><dd>none: this pilot ran before tracing was on</dd></dl>`;
  $("receipt").hidden = false;
  $("lens-note").hidden = true;
}

$("theme").addEventListener("click", () => {
  const next = document.documentElement.dataset.theme === "day" ? "night" : "day";
  document.documentElement.dataset.theme = next;
  try { localStorage.setItem("glasscreen.theme", next); } catch { /* private mode */ }
  $("theme").textContent = next === "day" ? "Night view" : "Day view";
});
$("theme").textContent = document.documentElement.dataset.theme === "day" ? "Night view" : "Day view";

fetch("/replay.json").then((r) => r.json()).then((d) => {
  data = d;
  $("source").href = REPO + d.source;
  $("source").textContent = d.source;
  const first = d.turns.findIndex((t) => !t.narration);
  show(first < 0 ? 0 : first);
}).catch(() => { $("lede").textContent = "The recorded session could not be loaded."; });
