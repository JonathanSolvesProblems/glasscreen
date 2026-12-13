// The glass screen: five panes, one per creature at the table, and the dice standing behind them.
// Shared by the live table and the replay. Geometry is in percent of the drawing (public/art/screen.webp,
// cut by tools/screen_art.py): one drawing, printed light on dark by night and dark on light by day.

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

// The glass inside each pane's frame, measured on the drawing: left, width, top, bottom.
// `side` is where its dice throw their shadow, away from the lamp behind the middle pane.
// The room's second column starts at the fourth pane's left edge (59.7%), in glasscreen.css.
export const PANES = [
  { l: 7.88, w: 14.97, t: 13.66, b: 58.01, side: -1 },
  { l: 25.85, w: 13.67, t: 13.66, b: 58.01, side: -1 },
  { l: 42.19, w: 14.26, t: 13.66, b: 58.01, side: -1, lamp: true },
  { l: 59.7, w: 14.78, t: 13.66, b: 58.01, side: 1 },
  { l: 77.02, w: 14.39, t: 13.66, b: 58.01, side: 1 },
];

// The name painted on the glass: the scenario's own short alias where the full name is long.
const SHORT = { "tide goblin 1": "Goblin 1", "tide goblin 2": "Goblin 2" };
export const paneName = (name) => SHORT[String(name).toLowerCase()] || name;

// Which pane a roll belongs to: the roller's name, an alias, or a name that starts with a creature's.
export function paneOf(roller, creatures) {
  const r = String(roller || "").toLowerCase().trim();
  if (!r) return -1;
  let i = creatures.findIndex((c) => c.name.toLowerCase() === r || (c.aliases || []).some((a) => a.toLowerCase() === r));
  if (i < 0) i = creatures.findIndex((c) => r.startsWith(c.name.toLowerCase() + " ") || r.endsWith(" " + c.name.toLowerCase()));
  if (i < 0 && /^goblin [12]$/.test(r)) i = creatures.findIndex((c) => c.name.toLowerCase() === "tide " + r);
  return i;
}

// The drawn die for a dice expression. Dice the table has no drawing for stand as a d20.
export function kindOf(dice) {
  const m = /d(\d+)/i.exec(String(dice || ""));
  const s = m ? Number(m[1]) : 20;
  return s === 6 ? "d6" : s === 8 ? "d8" : s === 4 ? "d4" : "d20";
}

// One die: its silhouette in the night, its engraving in the drawing's ink, and the face it shows.
// A die shows its own face, never the total: the modifier and the total are in the receipt.
// Where the number sits on each drawing: the d20's dark centre face, the d6's broad side, and so on.
const FACE = { d20: [50, 56], d6: [62, 60], d8: [50, 38], d4: [55, 66] };

export function dieHtml(face, kind, label, opts = {}) {
  const cls = ["die", kind, opts.refused ? "refused" : "", opts.untold ? "untold" : "", opts.lit ? "lit" : ""].filter(Boolean).join(" ");
  const [x, y] = FACE[kind] || FACE.d20;
  return `<button type="button" class="${cls}" style="--d:${opts.delay || 0}ms;--r:${opts.rot || 0}deg" data-roll="${esc(opts.roll || "")}" aria-expanded="false" aria-label="${esc(label)}">
    <span class="body"></span><span class="ink"></span>
    <svg class="face" viewBox="0 0 100 100" aria-hidden="true"><text x="${x}" y="${y}">${esc(face)}</text></svg></button>`;
}

// Every die of a roll, each with its own face. A roll of 3d6 stands as three dice.
export function rollHtml(r, opts = {}) {
  const kind = kindOf(r.dice);
  const faces = (r.faces && r.faces.length ? r.faces : [r.total]).slice(0, 6);
  const label = `Roll ${r.roll_id} by ${r.roller}: ${r.dice}, ${faces.length > 1 ? "faces " + faces.join(" and ") : "face " + faces[0]}, total ${r.total}${opts.untold ? ", never told to the player" : opts.refused ? ", refused by the table" : ""}. Show its receipt.`;
  const seed = [...String(r.roll_id || "")].reduce((a, c) => (a * 31 + c.charCodeAt(0)) % 9973, 7);
  const rot = (k) => ((seed + k * 5) % 13) - 6; // a few degrees either way, the same every time the roll is drawn
  const named = (k) => faces.length > 1 ? label.replace(". Show", `, die ${k + 1} of ${faces.length}. Show`) : label;
  return `<li class="roll" style="--k:${opts.k || 0}">${faces.map((f, k) => dieHtml(f, kind, named(k), { ...opts, roll: r.roll_id, rot: rot(k), delay: (opts.delay || 0) + k * 60 })).join("")}</li>`;
}

// Hit points kept the way a game master keeps them: a tally, four strokes and a fifth across,
// one stroke per hit point, drawn in the screen's ink while the creature still has it.
export function tallyHtml(hp, max) {
  const marks = [];
  for (let i = 0; i < max; i++) {
    const g = Math.floor(i / 5) * 19, j = i % 5, on = i < hp ? ' class="on"' : "";
    const lean = (((i * 7) % 5) - 2) * 0.3; // a hand never draws two strokes alike
    marks.push(j < 4
      ? `<line${on} x1="${(g + j * 3.6 + lean).toFixed(1)}" y1="1" x2="${(g + j * 3.6 - lean).toFixed(1)}" y2="11"/>`
      : `<line${on} x1="${g - 1.5}" y1="9.6" x2="${g + 12.4}" y2="2.4"/>`);
  }
  const w = Math.ceil(max / 5) * 19 - 5;
  return `<svg class="tally" viewBox="-2.5 0 ${w + 5} 12" aria-hidden="true">${marks.join("")}</svg>`;
}

export function whoHtml(c) {
  if (c.hp == null) return `<p class="who"><span class="nm">${esc(paneName(c.name))}</span></p>`; // a record that kept no hit points
  const down = c.down || c.hp <= 0;
  return `<p class="who${down ? " down" : ""}">
    <span class="nm">${esc(paneName(c.name))}</span>
    <span class="hp">${down ? "down" : `<span class="num" aria-hidden="true">${c.hp}/${c.max_hp}</span><span class="vh">${c.hp} of ${c.max_hp} hit points</span>`}</span>
    ${tallyHtml(Math.max(0, c.hp), c.max_hp)}</p>`;
}

// What a roll came to, in the log's words: what the dice showed, then what the modifier made of it.
// A die on the screen shows its own face, so the record says how the face became the total.
export function sumText(r) {
  const faces = r.faces && r.faces.length ? r.faces : [r.total];
  const num = (v) => `<span class="num">${esc(v)}</span>`;
  const shown = faces.length > 1
    ? `the dice showed ${faces.slice(0, -1).map(num).join(", ")} and ${num(faces[faces.length - 1])}`
    : `the die showed ${num(faces[0])}`;
  if (r.modifier) return `${shown}, ${r.modifier < 0 ? "minus" : "plus"} ${num(Math.abs(r.modifier))} made ${num(r.total)}`;
  return faces.length > 1 ? `${shown}, ${num(r.total)} in all` : shown;
}

// ---------- a receipt read back from Sentry ----------

// The receipt's last line offers to read the span back. The server asks Sentry's API for that one
// span and this prints what came back, in the log's own words, so the receipt above it can be
// checked against Sentry's copy. Keys and values are Sentry's; only the punctuation is mine.
export function readbackHtml(r) {
  if (!r.span_id || !r.trace_id) return "";
  // a die rolled moments ago: Sentry indexes a span a few minutes after it ends, so say so before the click
  const fresh = r.at && Date.now() / 1000 - r.at < 300;
  return `${fresh ? '<p class="entry-line more">Rolled under five minutes ago. Sentry usually returns a span a few minutes after its roll.</p>' : ""}<p class="entry-line"><button type="button" class="quiet readback" data-trace="${esc(r.trace_id)}" data-span="${esc(r.span_id)}">Read it back from Sentry</button></p>
    <div class="readback-out" aria-live="polite"></div>`;
}

// The two halves of a receipt: the table's own record of the roll, and Sentry's record of it.
// Under a wide screen they stand on the room's two column edges; on a narrow one, one under the other.
export function receiptParts(roll, sentry) {
  return `<div class="rcpt-roll">${roll}</div><div class="rcpt-span"><h3 class="entry-head second">Sentry’s record of it</h3>${sentry}</div>`;
}

// {"dice": "1d20+4", "faces": [5]} as: dice “1d20+4”, faces 5. A value that is not JSON is shown as it is.
function said(text) {
  let o;
  try { o = JSON.parse(text); } catch { return esc(text); }
  if (o === null || typeof o !== "object" || Array.isArray(o)) return esc(text);
  return Object.entries(o).map(([k, v]) => {
    const val = Array.isArray(v) ? v.join(" and ") : typeof v === "string" ? `“${v}”` : String(v);
    return k === "roll_id" ? `${esc(k)} <span class="rec">${esc(v)}</span>` : `${esc(k)} <span class="num">${esc(val)}</span>`;
  }).join(", ");
}

const clock = (d) => `${d.toISOString().slice(11, 19)} UTC`;
const day = (d) => d.toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });

// Sentry's search runs a few minutes behind a roll. While a receipt stays open the page asks again
// by itself, every half minute for ten minutes, so the record arrives without another press.
const AGAIN_MS = 30000, AGAIN_TIMES = 20;

export function wireReadback(host) {
  host.querySelectorAll("button.readback").forEach((b) => {
    let tries = 0, timer = null;
    const ask = async (byHand) => {
    clearTimeout(timer);
    if (!b.isConnected || !b.getClientRects().length) return; // the record was closed: stop asking
    if (byHand) tries = 0;
    const out = b.closest(".entry-line").nextElementSibling;
    b.disabled = true;
    b.textContent = "Asking Sentry";
    let line, wait = false;
    try {
      const r = await fetch(`/api/span?trace=${b.dataset.trace}&span=${b.dataset.span}`);
      const j = await r.json().catch(() => null);
      if (!r.ok) line = `<p class="entry-line">${esc((j && typeof j.detail === "string" && j.detail) || `Sentry could not be read just now (error ${r.status}). The ids above are still the record.`)}</p>`;
      else if (!j.found) {
        wait = ++tries < AGAIN_TIMES;
        line = `<p class="entry-line">${esc(j.why)} Asked at <span class="num">${clock(new Date(j.read_at))}</span>${wait ? "; the page asks again every half minute while this record is open" : ""}.</p>`;
      }
      else {
        const s = j.span, at = new Date(s.started * 1000);
        line = `<p class="entry-line">Sentry returned this at <span class="num">${clock(new Date(j.read_at))}</span> on <span class="num">${day(new Date(j.read_at))}</span>: ${esc(s.name)}, status ${esc(s.status)}, <span class="nb"><span class="num">${Number(s.duration_ms).toFixed(2)}</span> ms</span>, begun <span class="num">${clock(at)}</span> on <span class="num">${day(at)}</span>, environment ${esc(s.environment)}, release ${esc(s.release)}.</p>
          <p class="entry-line">It was asked for ${said(s.arguments || "")}.</p>
          <p class="entry-line">It answered ${said(s.result || "")}.</p>`;
        b.closest(".entry-line").hidden = true;
      }
    } catch {
      line = `<p class="entry-line">The server could not be reached, so Sentry was not asked. The ids above are still the record.</p>`;
    }
    out.innerHTML = line;
    b.disabled = false;
    b.textContent = "Ask Sentry again";
    if (wait) timer = setTimeout(() => ask(false), AGAIN_MS);
    };
    b.addEventListener("click", () => ask(true));
  });
}

// Draw the panes. `byPane` is a list of five lists of rolls; `stray` holds rolls for no one at the table.
// `refusedIds`: rolls the table refused (drawn red, a size larger). `untoldIds`: rolls the player was
// never told (drawn red, the same size: on the replay every die of a silent turn is one).
// A pane's dice stand in its dice box (glasscreen.css: .pane .dice, 6% past each side of the pane), sized
// in cqi of the stage like the pane's own width p.w. Two neighbouring boxes never meet, so a row kept
// inside its box never stands in front of a neighbour's dice.
const DIE = 5.3;   // a die's width in cqi (--die)
const GAP = 0.45;  // the widest gap between two dice in a row, in cqi; it shrinks with the dice (--crowd)
const BOX = 1.12;  // the dice box's width, in pane widths
const LAP = 0.22;  // the most of a die its neighbour in front may cover: a two-digit face stays whole
const SHOWN = 6;   // rollHtml draws at most six dice of one roll
const REFUSED = 1.18; // a refused die stands a size larger (glasscreen.css: .die.refused)

export function renderPanes(host, creatures, byPane, stray, opts = {}) {
  let seq = 0; // the dice land one after another across the whole screen, not pane by pane
  const each = (r) => ({ ...opts, refused: opts.refusedIds?.has(r.roll_id), untold: opts.untoldIds?.has(r.roll_id), delay: seq++ * 110 });
  host.innerHTML = PANES.map((p, i) => {
    const c = creatures[i];
    if (!c) return "";
    const rolls = byPane[i] || [];
    // the dice stand in one row at the pane's foot, inside the pane's dice box: past that they stand closer,
    // and once they would cover more than LAP of a neighbour they step down in size together, so no face
    // and no click target is hidden behind the die in front (a crowded pane read r16's 14 as 4), and no
    // die reaches the next pane's dice (r25 of Brannoc's once ran into Wisp's r13)
    // In die widths at full size: w, the dice themselves (a refused one counts 1.18); row, the box; g, a gap.
    // Everything in the row scales with the dice, so at size s the row is s * (w + (n-1)(g + lap)).
    let n = 0, w = 0;
    for (const r of rolls) {
      const k = Math.min(SHOWN, Math.max(1, (r.faces || []).length));
      n += k; w += k * (opts.refusedIds?.has(r.roll_id) ? REFUSED : 1);
    }
    const row = BOX * p.w / DIE, g = GAP / DIE;
    const slack = n > 1 ? (row - w) / (n - 1) - g : 0;   // the lap that fills the box exactly at full size
    const size = slack >= -LAP ? 1 : row / (w + (n - 1) * (g - LAP));
    const lap = slack >= 0 ? 0 : Math.max(-LAP, slack).toFixed(3);
    return `<li class="pane${p.lamp ? " lamp" : ""}" style="left:${p.l}%;width:${p.w}%;top:${p.t}%;height:${p.b - p.t}%;--side:${p.side};--lap:${lap};--crowd:${size.toFixed(3)};--step:${size < 1 ? 0 : 0.06}"
      aria-label="${esc(c.name)}${c.hp == null ? "" : c.hp <= 0 ? ", down" : `, ${c.hp} of ${c.max_hp} hit points`}${rolls.length ? `, ${rolls.length} ${rolls.length === 1 ? "roll" : "rolls"} this turn` : ""}">
      ${whoHtml(c)}
      <ol class="dice">${rolls.map((r, k) => rollHtml(r, { ...each(r), k })).join("")}</ol></li>`;
  }).join("") + (stray && stray.length ? `<li class="pane stray" aria-label="Rolled for a creature not at the table">
      <p class="who"><span class="nm">Not at the table</span></p>
      <ol class="dice">${stray.map((r) => rollHtml(r, each(r))).join("")}</ol></li>` : "");
}

// Sort a turn's rolls into the panes of whoever rolled them.
export function sortRolls(rolls, creatures) {
  const byPane = creatures.map(() => []);
  const stray = [];
  for (const r of rolls || []) {
    const i = paneOf(r.who || r.roller, creatures); // `who` is the server's own match, aliases included
    (i >= 0 && i < PANES.length ? byPane[i] : stray).push(r);
  }
  return { byPane, stray };
}

// The record of an opened die is set under the screen across the room's two columns: the roll on
// the first edge, Sentry's record of it on the second. A leader runs down from the die to the
// roll's heading, as an engraver labels a plate. The row it stands in is as tall as the record.
export function placeReceipt(stage, receipt) {
  if (!receipt) return;
  const screen = receipt.closest(".screen");
  screen?.style.removeProperty("--rr");
  if (getComputedStyle(receipt).position !== "absolute" || !receipt.offsetParent) return;
  const shown = [...receipt.children].some((c) => !c.hidden && c.textContent.trim());
  screen?.style.setProperty("--rr", shown ? `${Math.ceil(receipt.getBoundingClientRect().height) + 20}px` : "0px");
}

export function lead(stage, leader, button) {
  leader.hidden = !button || !stage.contains(button);
  if (leader.hidden || getComputedStyle(leader).display === "none") return;
  const s = stage.getBoundingClientRect();
  const b = button.getBoundingClientRect();
  const receipt = stage.parentElement.closest(".screen")?.querySelector(".receipt");
  let head = receipt?.querySelector("#receipt:not([hidden]) .entry-head");
  const x = b.left + b.width / 2;
  // with the record's two columns side by side, a die over the second points at Sentry's record of it,
  // so the leader's run along a heading never crosses the other heading
  const second = receipt?.querySelector("#receipt:not([hidden]) .entry-head.second");
  if (head && second && second.getBoundingClientRect().top < head.getBoundingClientRect().bottom
      && x >= second.parentElement.getBoundingClientRect().left - 16) head = second;
  leader.classList.remove("west", "east", "drop");
  if (head && head.getBoundingClientRect().top > b.bottom) {
    // the leader starts under the pane's nearest die, so it never runs through another die, and ends
    // on the record's heading: straight down onto it, or down and along to the end of its words
    const foot = Math.max(b.bottom, button.closest(".dice")?.getBoundingClientRect().bottom ?? b.bottom) + 4;
    const h = head.getBoundingClientRect();
    const range = document.createRange(); range.selectNodeContents(head);
    const words = range.getBoundingClientRect();
    if (x >= words.left - 2 && x <= words.right + 6) {
      leader.classList.add("drop");
      leader.style.left = `${x - s.left}px`; leader.style.width = "1px";
      leader.style.top = `${foot - s.top}px`; leader.style.height = `${Math.max(0, h.top - 6 - foot)}px`;
    } else {
      const east = x < words.left;
      const end = east ? words.left - 10 : words.right + 10;
      leader.classList.add(east ? "east" : "west");
      leader.style.left = `${Math.min(x, end) - s.left}px`;
      leader.style.width = `${Math.abs(x - end)}px`;
      leader.style.top = `${foot - s.top}px`;
      leader.style.height = `${Math.max(0, h.top + h.height / 2 - foot)}px`;
    }
  } else {
    leader.style.left = `${x - s.left}px`; leader.style.width = "1px";
    leader.style.top = "-26px";
    leader.style.height = `${b.top - s.top + 26}px`;
  }
}

// Below 900px the screen is wider than the window and pans: bring a pane into view, or, with none
// named, the first three panes where they fit and the two you play where they do not.
export function showPane(stage, el) {
  const pan = stage.parentElement;
  if (!pan || !pan.classList.contains("pan")) return;
  const pans = pan.scrollWidth > pan.clientWidth;
  pan.tabIndex = pans ? 0 : -1; // a keyboard can scroll it only when there is somewhere to scroll
  if (!pans) return;
  const w = stage.getBoundingClientRect().width;
  const end = (PANES[2].l + PANES[2].w - PANES[0].l) / 100 * w <= pan.clientWidth ? PANES[2] : PANES[1];
  const x = el
    ? el.getBoundingClientRect().left + el.getBoundingClientRect().width / 2 - stage.getBoundingClientRect().left
    : ((PANES[0].l + end.l + end.w) / 2 / 100) * w;
  pan.scrollLeft = Math.max(0, x - pan.clientWidth / 2);
}

// Below 900px the table is wider than the window. A line under it names who stands off each side
// and how many dice stand with them, and follows the table as it is swiped.
const listed = (a) => a.length < 2 ? a.join("") : `${a.slice(0, -1).join(", ")} and ${a[a.length - 1]}`;

export function panNote(stage) {
  const pan = stage.parentElement;
  if (!pan || !pan.classList.contains("pan") || pan.scrollWidth <= pan.clientWidth + 2) return "";
  const v = pan.getBoundingClientRect();
  const sides = { left: { names: [], dice: 0 }, right: { names: [], dice: 0 } };
  stage.querySelectorAll(".pane:not(.stray)").forEach((p) => {
    const b = p.getBoundingClientRect(), mid = b.left + b.width / 2;
    const side = mid < v.left ? sides.left : mid > v.right ? sides.right : null;
    if (!side) return;
    side.names.push(p.querySelector(".nm")?.textContent || "");
    side.dice += p.querySelectorAll(".die").length;
  });
  const say = (s, dir) => s.names.length
    ? `${listed(s.names)} ${s.names.length === 1 ? "stands" : "stand"} off to the ${dir}${s.dice ? `, with ${s.dice} ${s.dice === 1 ? "die" : "dice"}` : ""}` : "";
  const parts = [say(sides.left, "left"), say(sides.right, "right")].filter(Boolean);
  return parts.length ? `Swipe along the table: ${parts.join("; ")}.` : "";
}

export function watchPan(stage, note) {
  if (!note) return () => {};
  let queued = false;
  const update = () => { queued = false; const t = panNote(stage); note.textContent = t; note.hidden = !t; };
  const later = () => { if (!queued) { queued = true; requestAnimationFrame(update); } };
  stage.parentElement.addEventListener("scroll", later, { passive: true });
  addEventListener("resize", later);
  return update;
}
