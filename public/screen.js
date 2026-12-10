// The glass screen: five panes, one per creature at the table, and the dice standing behind them.
// Shared by the live table and the replay. Geometry is in percent of the drawing: public/art/screen.webp
// by night, public/art/screen-day.webp by day (each view has its own drawing, see tools/day_screen.py).

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

// The inside of each glass pane, measured on the drawing: left, width, top, bottom.
// `a` is the slope of the pane's top frame in degrees, so the name is written along the glass;
// `side` is where its dice throw their shadow, away from the lamp.
export const PANES = [
  { l: 13.6, w: 11.2, t: 7.9, b: 76.0, a: -8.3, side: -1 },
  { l: 28.1, w: 9.9, t: 6.6, b: 76.0, a: 9.5, side: -1 },
  { l: 41.6, w: 14.8, t: 7.6, b: 77.4, a: -7.5, side: -1, lamp: true },
  { l: 60.0, w: 9.0, t: 6.6, b: 76.4, a: 9.8, side: 1 },
  { l: 73.0, w: 16.0, t: 9.0, b: 72.2, a: 0, side: 1 },
];
export const PANES_DAY = [
  { l: 24.45, w: 8.47, t: 8.32, b: 59.9, a: 8.4, side: -1 },
  { l: 35.63, w: 7.69, t: 8.32, b: 58.4, a: -9.5, side: -1 },
  { l: 46.81, w: 11.44, t: 7.04, b: 57.3, a: 0, side: -1, lamp: true },
  { l: 61.14, w: 6.03, t: 8.32, b: 58.6, a: 11.7, side: 1 },
  { l: 69.78, w: 9.17, t: 8.64, b: 57.5, a: -3.9, side: 1 },
];
const panes = () => (document.documentElement.dataset.theme === "day" ? PANES_DAY : PANES);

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
  const cls = ["die", kind, opts.refused ? "refused" : "", opts.lit ? "lit" : ""].filter(Boolean).join(" ");
  const [x, y] = FACE[kind] || FACE.d20;
  return `<button type="button" class="${cls}" style="--d:${opts.delay || 0}ms;--r:${opts.rot || 0}deg" data-roll="${esc(opts.roll || "")}" aria-expanded="false" aria-label="${esc(label)}">
    <span class="body"></span><span class="ink"></span>
    <svg class="face" viewBox="0 0 100 100" aria-hidden="true"><text x="${x}" y="${y}">${esc(face)}</text></svg></button>`;
}

// Every die of a roll, each with its own face. A roll of 3d6 stands as three dice.
export function rollHtml(r, opts = {}) {
  const kind = kindOf(r.dice);
  const faces = (r.faces && r.faces.length ? r.faces : [r.total]).slice(0, 6);
  const label = `Roll ${r.roll_id} by ${r.roller}: ${r.dice}, ${faces.length > 1 ? "faces " + faces.join(" and ") : "face " + faces[0]}, total ${r.total}${opts.untold ? ", never told" : ""}${opts.refused ? ", refused by the table" : ""}. Show its receipt.`;
  const seed = [...String(r.roll_id || "")].reduce((a, c) => (a * 31 + c.charCodeAt(0)) % 9973, 7);
  const rot = (k) => ((seed + k * 5) % 13) - 6; // a few degrees either way, the same every time the roll is drawn
  return `<li class="roll" style="--k:${opts.k || 0}">${faces.map((f, k) => dieHtml(f, kind, label, { ...opts, roll: r.roll_id, rot: rot(k), delay: (opts.delay || 0) + k * 60 })).join("")}</li>`;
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
    <span class="hp">${down ? "down" : `<span class="num">${c.hp}/${c.max_hp}</span>`}</span>
    ${tallyHtml(Math.max(0, c.hp), c.max_hp)}</p>`;
}

// Draw the panes. `byPane` is a list of five lists of rolls; `stray` holds rolls for no one at the table.
export function renderPanes(host, creatures, byPane, stray, opts = {}) {
  host.innerHTML = panes().map((p, i) => {
    const c = creatures[i];
    if (!c) return "";
    const rolls = byPane[i] || [];
    return `<li class="pane${p.lamp ? " lamp" : ""}" style="left:${p.l}%;width:${p.w}%;top:${p.t}%;height:${p.b - p.t}%;--slope:${p.a}deg;--side:${p.side}"
      aria-label="${esc(c.name)}${c.hp == null ? "" : c.hp <= 0 ? ", down" : `, ${c.hp} of ${c.max_hp} hit points`}${rolls.length ? `, ${rolls.length} ${rolls.length === 1 ? "roll" : "rolls"} this turn` : ""}">
      ${whoHtml(c)}
      <ol class="dice">${rolls.map((r, k) => rollHtml(r, { ...opts, k, refused: opts.refusedIds?.has(r.roll_id), delay: k * 110 })).join("")}</ol></li>`;
  }).join("") + (stray && stray.length ? `<li class="pane stray" aria-label="Rolled for a creature not at the table">
      <p class="who"><span class="nm">Not at the table</span></p>
      <ol class="dice">${stray.map((r, k) => rollHtml(r, { ...opts, refused: opts.refusedIds?.has(r.roll_id), delay: k * 110 })).join("")}</ol></li>` : "");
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

// The receipt lies on the table in front of the screen; a thread of lamp light runs from the die down to it.
export function lead(stage, leader, button) {
  leader.hidden = !button || !stage.contains(button);
  if (leader.hidden || getComputedStyle(leader).display === "none") return;
  const s = stage.getBoundingClientRect();
  const b = button.getBoundingClientRect();
  const rc = stage.parentElement.querySelector(".receipt")?.getBoundingClientRect();
  leader.style.left = `${b.left + b.width / 2 - s.left}px`;
  if (rc && rc.top > b.bottom) { // the receipt lies below the screen
    // the thread starts under the pane's nearest die, so it never runs through another die
    const foot = Math.max(b.bottom, button.closest(".dice")?.getBoundingClientRect().bottom ?? b.bottom);
    leader.style.top = `${foot - s.top}px`;
    leader.style.height = `${Math.max(0, rc.top - foot - 6)}px`;
  } else {
    leader.style.top = "-26px";
    leader.style.height = `${b.top - s.top + 26}px`;
  }
}
