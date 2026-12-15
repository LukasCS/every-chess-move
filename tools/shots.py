"""Draw the README pictures from site/report.json and shots/see_it_run.txt (real outputs of the sample run).

    python tools/shots.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from textshot import text_png  # noqa: E402

A, B = "#2f6f9f", "#c0563a"
NOTE = "Made-up sample: invented players and random legal moves. It tests the code, not how people play."


def fig(title):
    f = plt.figure(figsize=(12.8, 8.0), dpi=100)
    f.suptitle(title, size=14)
    f.text(0.02, 0.015, NOTE, size=10, color="#555")
    return f


def main() -> int:
    d = json.loads((ROOT / "site/report.json").read_text())
    out = ROOT / "shots"
    text_png((out / "see_it_run.txt").read_text(), str(out / "1-see-it-run.png"), "python tools/see_it_run.py  (2,000 made-up games)")

    f = fig(f"Destination square of all {d['totals']['moves']:,} moves in {d['totals']['games']:,} sample games")
    ax = f.add_axes([0.3, 0.08, 0.42, 0.8])
    grid = [[d["squares"].get(fl + str(rk), 0) for fl in "abcdefgh"] for rk in range(8, 0, -1)]
    im = ax.imshow(grid, cmap="Blues")
    ax.set_xticks(range(8), list("abcdefgh")); ax.set_yticks(range(8), [str(r) for r in range(8, 0, -1)])
    for i in range(8):
        for j in range(8):
            ax.text(j, i, f"{grid[i][j]:,}", ha="center", va="center", size=8, color="white" if grid[i][j] > max(map(max, grid)) * 0.55 else "black")
    f.colorbar(im, ax=ax, fraction=0.04)
    f.savefig(out / "2-squares.png"); plt.close(f)

    e = d["elo_gap"]
    f = fig("White's score by rating gap: Spark's count (bars) against the Elo formula (line)")
    ax = f.add_axes([0.08, 0.1, 0.88, 0.78])
    xs = [r["gap_bucket"] for r in e]
    ax.bar(xs, [r["white_score"] for r in e], width=70, color=A, label="white's score in the sample")
    ax.plot(xs, [r["expected"] for r in e], color=B, marker="o", label="Elo expected score")
    ax.set_xlabel("white rating minus black rating (grouped by 100; ends hold everything beyond 400)")
    ax.set_ylim(0, 1); ax.legend(loc="upper left")
    f.savefig(out / "3-rating-gap.png"); plt.close(f)

    o = d["openings"][::-1]
    f = fig("Most played opening families in the sample, and white's score")
    ax = f.add_axes([0.3, 0.08, 0.62, 0.82])
    ax.barh([x["family"] for x in o], [x["games"] for x in o], color=A)
    for i, x in enumerate(o):
        ax.text(x["games"] * 1.01, i, f"{x['games']:,} games, white {x['white_score']:.2f}", va="center", size=9)
    ax.set_xlim(0, max(x["games"] for x in o) * 1.35)
    f.savefig(out / "4-openings.png"); plt.close(f)

    lines = [f"{d['totals']['games']:,} games, {d['totals']['moves']:,} moves, {d['totals']['players']:,} players; "
             f"Spark time {d['seconds']} s on 4 cores", "", "Speed          games   white score   average half-moves"]
    lines += [f"{s['speed']:<12} {s['games']:>7,}   {s['white_score']:>11.3f}   {s['avg_plies']:>18.1f}" for s in d["speeds"]]
    lines += ["", "How games ended: " + ", ".join(f"{k} {v:,}" for k, v in sorted(d["terminations"].items(), key=lambda x: -x[1])),
              "Results: " + ", ".join(f"{k} {v:,}" for k, v in sorted(d["results"].items(), key=lambda x: -x[1])),
              "Mates by piece that moved: " + ", ".join(f"{k} {v:,}" for k, v in sorted(d["mates_by_piece"].items(), key=lambda x: -x[1])),
              "Castling: " + ", ".join(f"{k} {v:,}" for k, v in sorted(d["castles"].items())),
              "", "Most played moves: " + ", ".join(f"{m['san']} {m['count']:,}" for m in d["top_moves"][:12]), "", NOTE]
    text_png("\n".join(lines), str(out / "5-summary.png"), "python -m chessmoves.stats on the 20,000-game sample")
    print("wrote", sorted(p.name for p in out.glob("*.png")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
