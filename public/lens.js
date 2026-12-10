// The lens: where each die lands, and the chip that draws it. Shared by the table and the replay.

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

// Chips sit on the lens rings around the lamp (49.5%, 50.5% of the drawing), on the arc from the
// lower left over the top to the upper right: the right of the lens runs off the page on wide
// screens and the brass plate sits on the lower left. More than seven dice use a second ring.
export function place(n) {
  const out = [];
  // [radius, count, first angle, last angle]; angles in degrees, -90 is straight up
  const rings = n > 7 ? [[0.25, Math.ceil(n / 2), -200, -25], [0.40, Math.floor(n / 2), -196, -62]] : [[0.32, n, -197, -40]];
  rings.forEach(([r, k, from, to]) => {
    for (let i = 0; i < k; i++) {
      const a = (from + (to - from) * (i + 0.5) / k) * Math.PI / 180;
      out.push([49.5 + r * 100 * Math.cos(a), 50.5 + r * 100 * Math.sin(a)]);
    }
  });
  return out;
}

// rings tighten toward the rim (charter law 11): gaps 6, 4, 3, 2
export function chipSvg({ total, dice, refused }) {
  const rings = [21, 25, 28, 30].map((r) => `<circle class="ring" cx="38" cy="38" r="${r}"/>`).join("");
  const sector = refused ? `<path class="sector" d="M 18.9 18.9 A 27 27 0 0 1 57.1 18.9"/>` : "";
  return `<svg viewBox="0 0 76 76" aria-hidden="true">
    <circle class="face" cx="38" cy="38" r="33"/>${rings}
    <circle class="rim" cx="38" cy="38" r="33"/>
    <line class="bar" x1="38" y1="4" x2="38" y2="72"/>${sector}
    <circle class="flare" cx="38" cy="38" r="16"/>
    <circle class="core" cx="38" cy="38" r="16"/>
    <text class="total" x="38" y="39">${esc(total)}</text>
    <text class="dice" x="38" y="88">${esc(dice)}</text></svg>`;
}
