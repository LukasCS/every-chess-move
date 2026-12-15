# Every Chess Move

Spark reads one monthly games file from the Lichess open database, every game and every move in it, and counts
what happens: which squares the pieces go to, how often the higher-rated player wins compared with what the Elo
formula expects, which openings are played and how they score, how games end, which piece gives mate.

> **Real data: one month.** The report page shows every standard rated game played on lichess.org in January
> 2013: 121,332 games and 8,155,187 moves, from the Lichess open database (CC0). Larger months have not been run.
> The tests and `tools/see_it_run.py` still use made-up games from `chessmoves/sample.py`, because their true
> counts are known in advance; the "Measured on made-up games" section below is about those.

**See it:** https://lukascs.github.io/every-chess-move/ is the report page. It reads `site/report.json`, written
by `python -m chessmoves.stats` from the January 2013 file. The pictures in `shots/` are screenshots of that page
in headless Chrome.

![Destination square of all 8,155,187 moves played in rated Lichess games in January 2013](shots/2-squares.png)

## What it does

1. `chessmoves/fetch.py` downloads one monthly file (released by Lichess under CC0) and unpacks it from
   Zstandard to plain PGN once, because Spark cannot split a Zstandard file.
2. `chessmoves/games.py` reads the PGN with Spark, splitting the text at `\n\n[Event `, so each record is one
   whole game and the file is still read in parallel pieces. It takes out the tags, removes clock and engine
   comments (`{ [%clk 0:02:55] }`), move numbers, annotation marks and the result, and keeps the moves as an
   array in standard algebraic notation (SAN). A second table has one row per move: side, piece, destination
   square (castling counts as the king's move), capture, mate.
3. `chessmoves/stats.py` counts, all in Spark: games, moves and players; speed class from the time control
   (Lichess's rule: base + 40 × increment); results and endings; white's real score against the Elo expected
   score by rating gap; the 15 most played opening families and their score; first moves; game length; mates by
   the piece that moved; castling by side; destination square of every move; the 20 most played moves; games by
   hour. It writes everything to `report.json` for the page.

Both file layouts Lichess has used are read: plain moves (the oldest files) and moves with clock and evaluation
comments (since 2017). The sample has half of each.

## Measured on real games: January 2013

All on one laptop: Intel Core Ultra 9 275HX (24 cores), 64 GB of memory, Windows 11. Spark ran in a Linux
container under Docker Desktop, built from `tools/Dockerfile` (Python 3.12.16, OpenJDK 21.0.13, Spark 3.5.4),
with `SPARK_MASTER=local[16]` and `--cpus 16`, because Spark does not run cleanly on native Windows.

```
python -m chessmoves.fetch --month 2013-01        # native Windows, Python 3.13.15
python -m chessmoves.stats --pgn data/lichess_db_standard_rated_2013-01.pgn --out site/report.json   # in the container
python tools/check_real.py --pgn data/lichess_db_standard_rated_2013-01.pgn --report site/report.json   # native Windows
```

| | |
|---|---:|
| Downloaded `lichess_db_standard_rated_2013-01.pgn.zst` (SHA-256 equal to Lichess's `sha256sums.txt`) | 17,761,302 bytes |
| Unpacked PGN | 92,811,021 bytes |
| Games / moves (half-moves) Spark read | 121,332 / 8,155,187 |
| Players | 4,922 |
| Spark time for every count on the report page | 11.7 s |
| Groups equal to an independent python-chess count (games, moves, results, endings, opening families, first moves, castling, mates by piece, all 64 squares) | 9 of 9 |
| python-chess check, 8 processes, games with parse errors | 24.0 s, 0 |

`tools/check_real.py` reads the same file with python-chess, plays every move out on a board and counts again
without Spark; its output is in `shots/check_real.txt`. Some of what the month shows: 1.e4 opens 72,488 of the
games, the Sicilian is the most played opening family (11,685 games), 37,883 games end on time, and white scores
0.523 when the ratings are within 50 points, against 0.500 expected by the Elo formula.

## Measured on made-up games

`python tools/prove.py`, 2026-12-15, in the same container. Saved in `tools/prove-result.json`.

| | |
|---|---:|
| Sample games / moves (10,034 games with clock comments) | 20,000 / 1,396,888 |
| Sample file size | 31.0 MB |
| Games and moves Spark read | 20,000 / 1,396,888 |
| Counts equal to the ones python-chess made while playing the games (results, endings, speed classes, opening families, first moves, castling, mates by piece, all 64 squares) | 8 of 8 |
| Spark time for every count | 9.1 s |
| Games per second / moves per second | 2,198 / 153,504 |

The check that matters is the third row: python-chess counted while it played each game out, separately from
the text, and Spark's counts from the text are equal on every one. Making the sample took 184.7 s.

## Run it

Needs Python 3.12 and Java 17 or 21 on Linux or macOS. On Windows, run the Spark steps in the container:

```
docker build -t every-chess-move -f tools/Dockerfile .
docker run --rm --cpus 16 -e SPARK_MASTER="local[16]" -v "$PWD:/src:ro" every-chess-move \
  sh -c "cp -r /src /p && cd /p && python tools/see_it_run.py && python -m pytest -q && python tools/prove.py"
```

```
pip install -r requirements.txt
python tools/see_it_run.py      # 2,000 sample games: pack, unpack, read, 13 checks against python-chess, about 30 s
python tools/prove.py           # the 20,000-game measurement above, about 3 minutes
python -m pytest -q             # 5 tests
```

`tools/see_it_run.py` exits 0 only when all 13 checks pass: the `.pgn.zst` unpacker returns the same bytes,
game and move counts are equal, the 8 groups of counts are equal to python-chess's, the most played move tokens
are plain SAN, and the report page script fills every part of the page from the report data (run in Node). Its
last output is in `shots/see_it_run.txt` (13 of 13 in 27 s in the container).

The screenshots are taken with `python tools/browser_shots.py --channel chrome` (needs `requirements-shots.txt`):
it serves `site/` on localhost, opens it in headless Chrome at 1280x800 and fails if the page logs an error.

## Run it on real data

```
python -m chessmoves.fetch --month 2013-01        # the smallest monthly file
python -m chessmoves.stats --pgn data/lichess_db_standard_rated_2013-01.pgn --out site/report.json \
  --label "Real games: every standard rated game played on lichess.org in January 2013 (Lichess open database, CC0)."
python tools/check_real.py --pgn data/lichess_db_standard_rated_2013-01.pgn --report site/report.json
```

Then open the page with `python -m http.server -d site`. A larger month works the same way; give Spark more
memory with `DRIVER_MEMORY=8g`. Only January 2013 has been run.

## Tested versions

Container: Python 3.12.16, OpenJDK 21.0.13, PySpark 3.5.4, python-chess 2.0.0 (package `chess`), zstandard
0.26.0, pytest 9.2.0 (5 passed), Node 20.19.2 (page script check). Native Windows: Python 3.13.15 for the
download and `tools/check_real.py`; Playwright 1.66.0 with Google Chrome and matplotlib 3.11.2 for the pictures.
CI is set to Java 17 on Ubuntu 24.04.

## Not run yet

- **Any month after January 2013.** Later monthly files reach tens of gigabytes unpacked; only the 92.8 MB
  January 2013 file has been read.
- **Spark on native Windows.** The laptop runs were in a Linux container, not on Windows itself.

## Files

- `chessmoves/fetch.py`: download and unpack one monthly file.
- `chessmoves/games.py`: the Spark PGN reader and the per-move table.
- `chessmoves/stats.py`: every count, written to `report.json`.
- `chessmoves/sample.py`: the made-up sample and its true counts.
- `tools/see_it_run.py`, `tools/prove.py`, `tools/browser_shots.py`: checks, measurement, pictures.
- `tools/check_real.py`: recounts a real file with python-chess and compares it with the report.
- `tools/Dockerfile`: the Linux container the laptop numbers were measured in.
- `tests/`: both file layouts, castling and mates, every token a legal move, unpacking, repeatable sample.

MIT licence. Lichess game data, when you download it, is CC0.
