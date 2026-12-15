"""Check a report made from a real Lichess file against an independent count by python-chess.

    python tools/check_real.py --pgn data/lichess_db_standard_rated_2013-01.pgn --report site/report.json

python-chess reads every game in the file and plays every move out on a board; the counts it makes this way are
compared with the ones Spark made from the text: games, moves, results, endings, opening families, first moves,
castling, mates by the piece that moved, and the destination square of every move. Spark is not used here.
Exits 0 only when every group is equal. Uses several processes (--workers, default 8).
"""
from __future__ import annotations

import argparse
import io
import json
import sys
import time
from collections import Counter
from multiprocessing import Pool
from pathlib import Path

import chess
import chess.pgn


def chunks(pgn: Path, size: int = 4_000_000):
    """Yield pieces of the file that each hold whole games (split before a line starting with [Event )."""
    buf = ""
    with pgn.open(encoding="utf-8", errors="replace") as f:
        while True:
            block = f.read(size)
            if not block:
                break
            buf += block
            cut = buf.rfind("\n[Event ")
            if cut > 0:
                yield buf[: cut + 1]
                buf = buf[cut + 1:]
    if buf.strip():
        yield buf


def count(text: str) -> dict:
    t = {"games": 0, "moves": 0, "parse_errors": 0}
    groups = {k: Counter() for k in ("results", "terminations", "openings_all", "first_moves_all", "castles", "squares",
                                       "mates_by_piece")}
    stream = io.StringIO(text)
    while True:
        game = chess.pgn.read_game(stream)
        if game is None:
            break
        h = game.headers
        t["games"] += 1
        t["parse_errors"] += bool(game.errors)
        groups["results"][h.get("Result", "")] += 1
        groups["terminations"][h.get("Termination", "")] += 1
        family = h.get("Opening", "").split(":")[0]
        if family:
            groups["openings_all"][family] += 1
        board = game.board()
        moved = None
        for i, mv in enumerate(game.mainline_moves()):
            if i == 0:
                groups["first_moves_all"][board.san(mv)] += 1
            if board.is_castling(mv):
                side = "white" if board.turn == chess.WHITE else "black"
                groups["castles"][f"{side} {'O-O-O' if board.is_queenside_castling(mv) else 'O-O'}"] += 1
                dest = chess.square_name(chess.square(6 if chess.square_file(mv.to_square) > 4 else 2,
                                                      chess.square_rank(mv.from_square)))
            else:
                dest = chess.square_name(mv.to_square)
            groups["squares"][dest] += 1
            moved = board.piece_at(mv.from_square).piece_type
            board.push(mv)
            t["moves"] += 1
        if moved is not None and board.is_checkmate():
            groups["mates_by_piece"][chess.piece_name(moved)] += 1
    t.update(groups)
    return t


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pgn", required=True)
    ap.add_argument("--report", default="site/report.json")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out", help="also write the comparison as JSON here")
    a = ap.parse_args()
    t0 = time.perf_counter()
    total = {"games": 0, "moves": 0, "parse_errors": 0}
    groups: dict[str, Counter] = {}
    with Pool(a.workers) as pool:
        for part in pool.imap_unordered(count, chunks(Path(a.pgn))):
            for k, v in part.items():
                if isinstance(v, Counter):
                    groups.setdefault(k, Counter()).update(v)
                else:
                    total[k] += v
    rep = json.loads(Path(a.report).read_text())
    checks = {"games": (total["games"], rep["totals"]["games"]), "moves": (total["moves"], rep["totals"]["moves"])}
    ok = True
    print(f"python-chess read {total['games']:,} games and {total['moves']:,} moves in "
          f"{time.perf_counter() - t0:.1f} s ({total['parse_errors']} games with parse errors)")
    for name, (mine, spark) in checks.items():
        same = mine == spark
        ok &= same
        print(f"{'PASS' if same else 'FAIL'}  {name}: python-chess {mine:,}, Spark {spark:,}")
    result = {"games": total["games"], "moves": total["moves"], "parse_errors": total["parse_errors"], "groups": {}}
    for k, mine in sorted(groups.items()):
        spark = {str(x): y for x, y in rep[k].items()}
        mine_d = {str(x): y for x, y in mine.items()}
        same = mine_d == spark
        ok &= same
        result["groups"][k] = same
        diff = {x: (mine_d.get(x), spark.get(x)) for x in set(mine_d) | set(spark) if mine_d.get(x) != spark.get(x)}
        print(f"{'PASS' if same else 'FAIL'}  {k}: {len(mine_d)} values, {sum(mine_d.values()):,} counted"
              + ("" if same else f"; differ (python-chess, Spark): {dict(list(diff.items())[:8])}"))
    result["all_equal"] = ok
    if a.out:
        Path(a.out).write_text(json.dumps(result, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
