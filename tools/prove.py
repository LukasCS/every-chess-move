"""Re-measure the README numbers: make the 20,000-game sample, read it with Spark, compare with the truth.

    python tools/prove.py          # about 3 minutes; writes tools/prove-result.json and work/sample-report.json

Every number it gives is about made-up games. On a real Lichess file, run instead:
    python -m chessmoves.fetch --month 2013-01
    python -m chessmoves.stats --pgn data/lichess_db_standard_rated_2013-01.pgn --out site/report.json

The page (site/report.json) shows the real January 2013 file, so this script leaves it alone.
"""
from __future__ import annotations

import json
import os
import platform
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from chessmoves.sample import make_sample  # noqa: E402
from chessmoves.stats import analyse  # noqa: E402

LABEL = ("Made-up sample data: 20,000 games with invented players and random legal moves after a short opening line. "
         "These numbers test the code; they say nothing about how people play.")


def main() -> int:
    pgn = ROOT / "work" / "sample-20000.pgn"
    t0 = time.perf_counter()
    truth = make_sample(20000, pgn, seed=25)
    made_s = round(time.perf_counter() - t0, 1)
    rep = analyse(str(pgn))
    rep["label"] = LABEL
    rep["source"] = "made-up sample (chessmoves/sample.py, seed 25)"
    (ROOT / "work" / "sample-report.json").write_text(json.dumps(rep, indent=1, default=str))
    same = {k: rep[k] == truth[tk] for k, tk in [("results", "results"), ("terminations", "terminations"),
            ("speeds_all", "speeds"), ("openings_all", "openings"), ("first_moves_all", "first_moves"),
            ("castles", "castles"), ("mates_by_piece", "mates_by_piece"), ("squares", "squares")]}
    out = {
        "games": rep["totals"]["games"], "moves": rep["totals"]["moves"], "made_games": truth["games"], "made_moves": truth["plies"],
        "games_with_clock_comments": truth["with_clocks"], "file_mb": round(rep["bytes"] / 1e6, 1),
        "counts_equal_to_python_chess": same, "spark_seconds": rep["seconds"],
        "games_per_second": round(rep["totals"]["games"] / rep["seconds"]),
        "moves_per_second": round(rep["totals"]["moves"] / rep["seconds"]), "sample_seconds": made_s,
        "spark": rep["spark"], "python": platform.python_version(), "cores": os.cpu_count(),
    }
    (ROOT / "tools" / "prove-result.json").write_text(json.dumps(out, indent=1))
    for k, v in out.items():
        print(f"{k}: {v}")
    return 0 if all(same.values()) and out["games"] == out["made_games"] and out["moves"] == out["made_moves"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
