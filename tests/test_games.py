"""The reader on hand-written games in both Lichess layouts: plain moves (old files) and moves with comments."""
import chess
import zstandard

from chessmoves.fetch import unpack
from chessmoves.games import moves_table, read_games
from chessmoves.sample import make_sample

OLD = """[Event "Rated Blitz game"]
[Site "test-1"]
[White "Alpha1"]
[Black "Beta2"]
[Result "1-0"]
[UTCDate "2026.11.03"]
[UTCTime "21:05:09"]
[WhiteElo "1600"]
[BlackElo "1450"]
[ECO "C20"]
[Opening "King's Pawn Game: Napoleon Attack"]
[TimeControl "300+0"]
[Termination "Normal"]

1. e4 e5 2. Qf3 Nc6 3. Bc4 Nd4 4. Qxf7# 1-0
"""
NEW = """[Event "Rated Bullet game"]
[Site "test-2"]
[White "Gamma3"]
[Black "Delta4"]
[Result "0-1"]
[UTCDate "2026.11.04"]
[UTCTime "02:00:00"]
[WhiteElo "1500"]
[BlackElo "1500"]
[ECO "C42"]
[Opening "Petrov's Defense"]
[TimeControl "60+0"]
[Termination "Time forfeit"]

1. e4 { [%eval 0.2] [%clk 0:01:00] } 1... e5 { [%eval 0.25] [%clk 0:01:00] } 2. Nf3 { [%clk 0:00:59] } 2... Nf6 { [%clk 0:00:59] } 3. Bc4?! { [%clk 0:00:58] } 3... Bc5 { [%clk 0:00:58] } 4. O-O { [%clk 0:00:57] } 4... O-O { [%clk 0:00:57] } 0-1
"""
EMPTY = """[Event "Rated Classical game"]
[Site "test-3"]
[White "Eps5"]
[Black "Zeta6"]
[Result "1-0"]
[UTCDate "2026.11.05"]
[UTCTime "10:00:00"]
[WhiteElo "1700"]
[BlackElo "1650"]
[ECO "?"]
[Opening "?"]
[TimeControl "1800+20"]
[Termination "Abandoned"]

1-0
"""


def write(tmp_path, text):
    p = tmp_path / "g.pgn"
    p.write_text(text)
    return str(p)


def test_both_layouts(spark, tmp_path):
    g = {r["Site"]: r for r in read_games(spark, write(tmp_path, OLD + "\n" + NEW + "\n" + EMPTY)).collect()}
    assert set(g) == {"test-1", "test-2", "test-3"}
    assert g["test-1"]["moves"] == ["e4", "e5", "Qf3", "Nc6", "Bc4", "Nd4", "Qxf7#"]
    assert g["test-2"]["moves"] == ["e4", "e5", "Nf3", "Nf6", "Bc4", "Bc5", "O-O", "O-O"]
    assert g["test-3"]["plies"] == 0
    assert (g["test-1"]["speed"], g["test-2"]["speed"], g["test-3"]["speed"]) == ("Blitz", "Bullet", "Classical")
    assert g["test-1"]["family"] == "King's Pawn Game"
    assert (g["test-1"]["white_score"], g["test-2"]["white_score"]) == (1.0, 0.0)
    assert str(g["test-1"]["played_at"]) == "2026-11-03 21:05:09"


def test_moves_table(spark, tmp_path):
    m = moves_table(read_games(spark, write(tmp_path, OLD + "\n" + NEW))).collect()
    by = {(r["Site"], r["ply"]): r for r in m}
    assert (by["test-1", 6]["square"], by["test-1", 6]["piece"], by["test-1", 6]["mate"], by["test-1", 6]["capture"]) == ("f7", "queen", True, True)
    assert (by["test-2", 6]["square"], by["test-2", 6]["side"], by["test-2", 6]["piece"]) == ("g1", "white", "king")
    assert (by["test-2", 7]["square"], by["test-2", 7]["side"]) == ("g8", "black")


def test_every_token_is_a_legal_move(spark, tmp_path):
    p = tmp_path / "s.pgn"
    make_sample(60, p, seed=3)
    for row in read_games(spark, str(p)).collect():
        board = chess.Board()
        for san in row["moves"]:
            board.push_san(san)  # raises if the token is not a legal move in that position


def test_unpack_round_trip(tmp_path):
    src = tmp_path / "a.pgn"
    src.write_text(OLD * 50)
    packed = tmp_path / "a.pgn.zst"
    packed.write_bytes(zstandard.ZstdCompressor(level=10).compress(src.read_bytes()))
    assert unpack(packed, tmp_path / "out" / "a.pgn") == src.stat().st_size
    assert (tmp_path / "out" / "a.pgn").read_bytes() == src.read_bytes()


def test_sample_is_repeatable(tmp_path):
    a = make_sample(30, tmp_path / "a.pgn", seed=9)
    b = make_sample(30, tmp_path / "b.pgn", seed=9)
    assert a == b and (tmp_path / "a.pgn").read_text() == (tmp_path / "b.pgn").read_text()
