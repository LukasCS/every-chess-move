"use strict";
const fmt = (n) => Number(n).toLocaleString("en-US");
const pct = (x) => (100 * x).toFixed(1) + " %";
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const $ = (id) => document.getElementById(id);
const table = (head, rows) => "<table><tr>" + head.map((h) => `<th>${esc(h)}</th>`).join("") + "</tr>" +
  rows.map((r) => "<tr>" + r.map((c) => `<td>${esc(c)}</td>`).join("") + "</tr>").join("") + "</table>";

function bars(items, opts = {}) {
  const w = 900, rowH = 22, left = opts.left || 230, max = Math.max(...items.map((i) => i.value)) || 1;
  let s = `<svg viewBox="0 0 ${w} ${items.length * rowH + 10}" width="100%" role="img" aria-label="${esc(opts.title || "")}">`;
  items.forEach((it, i) => {
    const y = i * rowH + 5, bw = ((w - left - (opts.right || 140)) * it.value) / max;
    s += `<text x="${left - 8}" y="${y + 14}" text-anchor="end">${esc(it.label)}</text>`;
    s += `<rect class="bar-a" x="${left}" y="${y + 3}" width="${bw}" height="${rowH - 7}" rx="2"></rect>`;
    s += `<text x="${left + bw + 6}" y="${y + 14}">${esc(it.text || fmt(it.value))}</text>`;
  });
  return s + "</svg>";
}

function eloChart(rows) {
  const w = 900, h = 300, l = 50, b = 30, t = 10, n = rows.length, bw = (w - l - 10) / n;
  const y = (v) => t + (h - t - b) * (1 - v);
  let s = `<svg viewBox="0 0 ${w} ${h}" width="100%" role="img" aria-label="white score by rating gap">`;
  [0, 0.25, 0.5, 0.75, 1].forEach((v) => { s += `<text x="${l - 6}" y="${y(v) + 4}" text-anchor="end">${v}</text>`; });
  let path = "";
  rows.forEach((r, i) => {
    const x = l + i * bw;
    s += `<rect class="bar-a" x="${x + 4}" y="${y(r.white_score)}" width="${bw - 8}" height="${y(0) - y(r.white_score)}"></rect>`;
    s += `<text x="${x + bw / 2}" y="${h - 10}" text-anchor="middle">${r.gap_bucket > 0 ? "+" : ""}${r.gap_bucket}</text>`;
    path += `${i ? "L" : "M"}${x + bw / 2},${y(r.expected)}`;
  });
  return s + `<path d="${path}" fill="none" stroke="currentColor" stroke-width="2" style="fill:none;stroke:var(--b)"></path></svg>`;
}

fetch("report.json").then((r) => r.json()).then((d) => {
  if (d.label) { $("label").hidden = false; $("label").textContent = d.label; }
  const t = d.totals;
  $("totals").innerHTML = [[fmt(t.games), "games"], [fmt(t.moves), "moves (half-moves)"], [fmt(t.players), "players"],
    [pct(d.capture_share), "of moves capture a piece"], [d.seconds + " s", "Spark time for every count on this page"],
    [(d.bytes / 1e6).toFixed(1) + " MB", d.source]]
    .map(([v, s]) => `<div class="card"><b>${esc(v)}</b><span>${esc(s)}</span></div>`).join("");

  const max = Math.max(...Object.values(d.squares));
  let board = "<div class=\"board\">";
  for (let rank = 8; rank >= 1; rank--) {
    board += `<div>${rank}</div>`;
    for (const f of "abcdefgh") {
      const n = d.squares[f + rank] || 0, a = 0.12 + 0.88 * (n / max);
      board += `<div class="sq" title="${f}${rank}: ${fmt(n)}" style="background:rgba(47,111,159,${a.toFixed(3)})">${f}${rank}</div>`;
    }
  }
  board += "<div></div>" + [..."abcdefgh"].map((f) => `<div>${f}</div>`).join("") + "</div>";
  $("board").innerHTML = board;
  $("pieces").innerHTML = "<h3>Moves by piece</h3>" + bars(Object.entries(d.pieces_moved).sort((a, b) => b[1] - a[1]).map(([k, v]) => ({ label: k, value: v })));

  $("elo").innerHTML = eloChart(d.elo_gap) + table(["Rating gap", "Games", "White's score", "Elo expects"],
    d.elo_gap.map((r) => [r.gap_bucket, fmt(r.games), r.white_score.toFixed(3), r.expected.toFixed(3)]));
  $("openings").innerHTML = "<h3>Most played openings</h3>" + table(["Opening", "Games", "White's score"],
    d.openings.map((o) => [o.family, fmt(o.games), o.white_score == null ? "-" : o.white_score.toFixed(3)]));
  $("first").innerHTML = "<h3>First moves</h3>" + bars(d.first_moves.map((m) => ({ label: m.move, value: m.games,
    text: `${fmt(m.games)} games, white scores ${m.white_score == null ? "-" : m.white_score.toFixed(2)}` })), { left: 80, right: 240 });

  $("speeds").innerHTML = "<h3>Speed</h3>" + table(["Speed", "Games", "White's score", "Average half-moves"],
    d.speeds.map((s) => [s.speed, fmt(s.games), s.white_score == null ? "-" : s.white_score.toFixed(3), s.avg_plies.toFixed(1)]));
  $("length").innerHTML = "<h3>Game length (half-moves)</h3>" + bars(d.length_histogram.map((b) => ({ label: `${b.plies_from} to ${b.plies_from + 9}`, value: b.games })), { left: 110 });
  $("endings").innerHTML = "<h3>Results, endings, mates and castling</h3>" +
    table(["Result", "Games"], Object.entries(d.results).sort((a, b) => b[1] - a[1]).map(([k, v]) => [k, fmt(v)])) +
    table(["How it ended", "Games"], Object.entries(d.terminations).sort((a, b) => b[1] - a[1]).map(([k, v]) => [k, fmt(v)])) +
    table(["Piece that gave mate", "Games"], Object.entries(d.mates_by_piece).sort((a, b) => b[1] - a[1]).map(([k, v]) => [k, fmt(v)])) +
    table(["Castling", "Times"], Object.entries(d.castles).sort().map(([k, v]) => [k, fmt(v)]));
  $("topmoves").innerHTML = bars(d.top_moves.map((m) => ({ label: m.san, value: m.count })), { left: 80 });
  $("hours").innerHTML = bars(Array.from({ length: 24 }, (_, h) => ({ label: String(h).padStart(2, "0") + ":00", value: d.by_hour[h] || 0 })), { left: 80 });
  $("foot").textContent = `Spark ${d.spark}. Source file: ${d.source}. Code: MIT licence.`;
}).catch((e) => { document.querySelector("main").textContent = "Could not read report.json: " + e; });
