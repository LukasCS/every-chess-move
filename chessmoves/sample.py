"""Make a sample games file in the Lichess monthly PGN format, plus the true counts to check against.

    python -m chessmoves.sample --games 20000 --out work/sample.pgn

The games are made up: players, ratings, dates and results are invented, and after a short opening line from a
small book the moves are chosen at random among the legal ones (captures, checks and mates a little more often).
So the numbers this file gives say nothing about how people play chess. It exists to test the Spark code before
it runs on a real Lichess file. Half the games carry clock comments, as Lichess files have since 2017, and half
do not, as in the oldest files.

Next to the PGN it writes NAME.truth.json: counts made while the games were played out with python-chess,
independently of the Spark code that later reads the file.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import random
from collections import Counter
from pathlib import Path

import chess

# Opening lines: ECO code, name in the Lichess style, moves in SAN. Names and moves are standard chess knowledge.
BOOK = [
    ("C50", "Italian Game", "e4 e5 Nf3 Nc6 Bc4"),
    ("C54", "Italian Game: Classical Variation, Giuoco Pianissimo", "e4 e5 Nf3 Nc6 Bc4 Bc5 c3 Nf6 d3"),
    ("C60", "Ruy Lopez", "e4 e5 Nf3 Nc6 Bb5"),
    ("C65", "Ruy Lopez: Berlin Defense", "e4 e5 Nf3 Nc6 Bb5 Nf6"),
    ("C42", "Petrov's Defense", "e4 e5 Nf3 Nf6"),
    ("C44", "Scotch Game", "e4 e5 Nf3 Nc6 d4"),
    ("C20", "King's Pawn Game", "e4 e5"),
    ("B01", "Scandinavian Defense", "e4 d5"),
    ("B10", "Caro-Kann Defense", "e4 c6"),
    ("B20", "Sicilian Defense", "e4 c5"),
    ("B90", "Sicilian Defense: Najdorf Variation", "e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6"),
    ("B22", "Sicilian Defense: Alapin Variation", "e4 c5 c3"),
    ("C00", "French Defense", "e4 e6"),
    ("C02", "French Defense: Advance Variation", "e4 e6 d4 d5 e5"),
    ("B07", "Pirc Defense", "e4 d6 d4 Nf6 Nc3 g6"),
    ("B00", "Owen Defense", "e4 b6"),
    ("D02", "Queen's Pawn Game: London System", "d4 d5 Nf3 Nf6 Bf4"),
    ("D06", "Queen's Gambit", "d4 d5 c4"),
    ("D30", "Queen's Gambit Declined", "d4 d5 c4 e6"),
    ("D20", "Queen's Gambit Accepted", "d4 d5 c4 dxc4"),
    ("D10", "Slav Defense", "d4 d5 c4 c6"),
    ("E60", "King's Indian Defense", "d4 Nf6 c4 g6"),
    ("A45", "Indian Defense", "d4 Nf6"),
    ("A80", "Dutch Defense", "d4 f5"),
    ("A10", "English Opening", "c4"),
    ("A04", "Zukertort Opening", "Nf3"),
    ("A00", "Van't Kruijs Opening", "e3"),
    ("A40", "Horwitz Defense", "d4 e6"),
]
# Base minutes + increment seconds, the way Lichess writes TimeControl ("300+3").
TIME_CONTROLS = [(60, 0), (120, 1), (180, 0), (180, 2), (300, 0), (300, 3), (600, 0), (600, 5), (900, 10), (1800, 0)]
SYLLABLES = ["ka", "ro", "mi", "zen", "tor", "lu", "vex", "na", "qui", "pa", "dor", "fi", "sel", "ba", "ry", "um"]
MONTH = dt.date(2026, 11, 1)


def speed(base: int, inc: int) -> str:
    """Lichess's speed classes, from the estimated length base + 40 * increment (in seconds)."""
    est = base + 40 * inc
    return "UltraBullet" if est < 30 else "Bullet" if est < 180 else "Blitz" if est < 480 else "Rapid" if est < 1500 else "Classical"


def player(rng: random.Random) -> str:
    return "".join(rng.choice(SYLLABLES) for _ in range(rng.randint(2, 3))).capitalize() + str(rng.randint(1, 999))


def pick_move(rng: random.Random, board: chess.Board) -> chess.Move:
    moves = list(board.legal_moves)
    checks = [m for m in moves if board.gives_check(m)]
    for m in checks:  # take a mate when there is one
        board.push(m)
        mate = board.is_checkmate()
        board.pop()
        if mate:
            return m
    caps = [m for m in moves if board.is_capture(m)]
    r = rng.random()
    if checks and r < 0.15:
        return rng.choice(checks)
    if caps and r < 0.45:
        return rng.choice(caps)
    return rng.choice(moves)


def clock_text(seconds: float) -> str:
    s = max(0, int(seconds))
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}"


def make_game(rng: random.Random, n: int, truth: dict) -> str:
    eco, name, line = rng.choice(BOOK)
    board = chess.Board()
    sans: list[str] = []
    for san in line.split():
        sans.append(san)
        board.push_san(san)
    target = rng.randint(16, 150)
    while len(sans) < target and not board.is_game_over():
        mv = pick_move(rng, board)
        sans.append(board.san(mv))
        board.push(mv)

    w_elo, b_elo = int(rng.gauss(1500, 300)), int(rng.gauss(1500, 300))
    w_elo, b_elo = max(600, min(2900, w_elo)), max(600, min(2900, b_elo))
    termination = "Normal"
    if board.is_checkmate():
        result = "0-1" if board.turn == chess.WHITE else "1-0"
    elif board.is_game_over():
        result = "1/2-1/2"
    else:  # someone resigned, ran out of time or agreed a draw: decided by the rating gap
        p_white = 1 / (1 + 10 ** ((b_elo - w_elo) / 400))
        r = rng.random()
        result = "1/2-1/2" if r < 0.06 else "1-0" if r < 0.06 + 0.94 * p_white else "0-1"
        if result != "1/2-1/2" and rng.random() < 0.18:
            termination = "Time forfeit"
        elif rng.random() < 0.004:
            termination = "Abandoned"
    base, inc = rng.choice(TIME_CONTROLS)
    sp = speed(base, inc)
    day = MONTH + dt.timedelta(days=rng.randrange(30))
    hour = int(rng.triangular(0, 24, 19)) % 24
    when = dt.datetime.combine(day, dt.time(hour, rng.randrange(60), rng.randrange(60)))
    diff = rng.randint(4, 12)
    w_diff = {"1-0": diff, "0-1": -diff, "1/2-1/2": 0}[result]

    headers = [
        ("Event", f"Rated {sp} game"), ("Site", f"sample-{n:06d}"), ("Date", when.strftime("%Y.%m.%d")), ("Round", "-"),
        ("White", player(rng)), ("Black", player(rng)), ("Result", result),
        ("UTCDate", when.strftime("%Y.%m.%d")), ("UTCTime", when.strftime("%H:%M:%S")),
        ("WhiteElo", str(w_elo)), ("BlackElo", str(b_elo)),
        ("WhiteRatingDiff", f"{w_diff:+d}"), ("BlackRatingDiff", f"{-w_diff:+d}"),
        ("ECO", eco), ("Opening", name), ("TimeControl", f"{base}+{inc}"), ("Termination", termination),
    ]
    clocks = rng.random() < 0.5
    parts, left = [], [float(base), float(base)]
    for i, san in enumerate(sans):
        side = i % 2
        if side == 0:
            parts.append(f"{i // 2 + 1}.")
        elif clocks:
            parts.append(f"{i // 2 + 1}...")
        parts.append(san)
        if clocks:
            left[side] = left[side] - rng.uniform(0.5, base / 40) + inc
            parts.append("{ [%clk " + clock_text(left[side]) + "] }")
    parts.append(result)

    # Truth, counted from the python-chess board, not from the text.
    t = truth
    t["games"] += 1
    t["plies"] += len(sans)
    t["results"][result] += 1
    t["terminations"][termination] += 1
    t["speeds"][sp] += 1
    t["openings"][name.split(":")[0]] += 1
    t["with_clocks"] += clocks
    if sans:
        t["first_moves"][sans[0]] += 1
    replay = chess.Board()
    for i, san in enumerate(sans):
        mv = replay.parse_san(san)
        if replay.is_castling(mv):
            t["castles"]["white" if i % 2 == 0 else "black", "O-O-O" if replay.is_queenside_castling(mv) else "O-O"] += 1
            # Lichess and this project count a castle as the king's move: g1, c1, g8 or c8.
            dest = chess.square_name(chess.square(6 if chess.square_file(mv.to_square) > 4 else 2, chess.square_rank(mv.from_square)))
        else:
            dest = chess.square_name(mv.to_square)
        t["squares"][dest] += 1
        moved = replay.piece_at(mv.from_square).piece_type  # a promoting pawn counts as a pawn
        replay.push(mv)
    if replay.is_checkmate():
        t["mates_by_piece"][chess.piece_name(moved)] += 1
    return "\n".join(f'[{k} "{v}"]' for k, v in headers) + "\n\n" + " ".join(parts) + "\n"


def make_sample(games: int, out: Path, seed: int = 25) -> dict:
    rng = random.Random(seed)
    truth = {"games": 0, "plies": 0, "with_clocks": 0, "results": Counter(), "terminations": Counter(), "speeds": Counter(),
             "openings": Counter(), "first_moves": Counter(), "castles": Counter(), "squares": Counter(),
             "mates_by_piece": Counter()}
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w") as f:
        for n in range(1, games + 1):
            f.write(make_game(rng, n, truth) + "\n")
    truth["castles"] = {f"{side} {kind}": v for (side, kind), v in truth["castles"].items()}
    truth = {k: dict(v) if isinstance(v, Counter) else v for k, v in truth.items()}
    truth["seed"] = seed
    out.with_suffix(".truth.json").write_text(json.dumps(truth, indent=1, sort_keys=True))
    return truth


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--games", type=int, default=20000)
    ap.add_argument("--seed", type=int, default=25)
    ap.add_argument("--out", default="work/sample.pgn")
    a = ap.parse_args()
    t = make_sample(a.games, Path(a.out), a.seed)
    print(f"wrote {t['games']:,} games, {t['plies']:,} moves to {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
