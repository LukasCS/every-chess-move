# Every Chess Move

Spark reads one monthly games file from the Lichess open database, every game and every move in it, and counts
what happens: which squares the pieces go to, how often the higher-rated player wins compared with what the Elo
formula expects, which openings are played and how they score, how games end, which piece gives mate.

> **Tested only on made-up sample data.** The Lichess database site (database.lichess.org) could not be reached
> where this was built, so no real Lichess file has been read yet. `chessmoves/sample.py` makes games in the same
> file format, with invented players and random legal moves after a short opening line. Every number in this
> README is about those made-up games: it shows the code reads the format correctly, and says nothing about how
> people play. The real-data run is one command on a machine that can reach Lichess (see "Run it on real data").

**See it:** `site/` is the report page. It reads `site/report.json`; the one in the repository is from the
20,000-game sample and says so at the top of the page.

![Destination square of all moves in the 20,000 sample games](shots/2-squares.png)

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

## Measured (made-up sample only)

`python tools/prove.py`, 2026-12-15, 4-core cloud workspace, Spark 3.5.4 `local[*]`. Saved in
`tools/prove-result.json`.

| | |
|---|---:|
| Sample games / moves (10,034 games with clock comments) | 20,000 / 1,396,888 |
| Sample file size | 31.0 MB |
| Games and moves Spark read | 20,000 / 1,396,888 |
| Counts equal to the ones python-chess made while playing the games (results, endings, speed classes, opening families, first moves, castling, mates by piece, all 64 squares) | 8 of 8 |
| Spark time for every count on the report page | 12.3 s |
| Games per second / moves per second | 1,626 / 113,568 |

The check that matters is the third row: python-chess counted while it played each game out, separately from
the text, and Spark's counts from the text are equal on every one. The speed here is for a 31 MB file; a real
monthly file is far larger, and its speed has not been measured.

## Run it

Needs Python 3.12 and Java 17 or 21.

```
pip install -r requirements.txt
python tools/see_it_run.py      # 2,000 sample games: pack, unpack, read, 13 checks against python-chess, about 40 s
python tools/prove.py           # the 20,000-game measurement above, about 5 minutes
python -m pytest -q             # 5 tests
```

`tools/see_it_run.py` exits 0 only when all 13 checks pass: the `.pgn.zst` unpacker returns the same bytes,
game and move counts are equal, the 8 groups of counts are equal to python-chess's, the most played move tokens
are plain SAN, and the report page script fills every part of the page from the report data (run in Node). Its
last output is in `shots/see_it_run.txt`.

## Run it on real data

On a machine that can reach database.lichess.org (not run yet):

```
python -m chessmoves.fetch --month 2013-01        # the smallest monthly file
python -m chessmoves.stats --pgn data/lichess_db_standard_rated_2013-01.pgn --out site/report.json
```

Then open the page with `python -m http.server -d site`. A larger month works the same way; give Spark more
memory with `DRIVER_MEMORY=8g`.

## Tested versions

Python 3.12.3, OpenJDK 21.0.13, PySpark 3.5.4, python-chess 2.0.0 (package `chess`), zstandard 0.26.0,
pytest 9.2.0, matplotlib 3.11.2 (pictures only), Node 22.23.5 (page script check), Linux. CI is set to Java 17.

## Not run yet

- **Any real Lichess file.** The site was refused where this was built, and so was a copy on Hugging Face.
  No number about real games exists yet.
- **A file larger than 31 MB.** Real monthly files reach tens of gigabytes unpacked.
- **The CI workflow and GitHub Pages.** The repository is not published.
- **Java 17.** It ran on Java 21; CI is set to 17.
- **The page in a browser.** No browser could be started where this was built. The page script was run in Node
  against the report data, and the pictures in `shots/` are drawn by `tools/shots.py` from the same
  `site/report.json`.

## Files

- `chessmoves/fetch.py`: download and unpack one monthly file.
- `chessmoves/games.py`: the Spark PGN reader and the per-move table.
- `chessmoves/stats.py`: every count, written to `report.json`.
- `chessmoves/sample.py`: the made-up sample and its true counts.
- `tools/see_it_run.py`, `tools/prove.py`, `tools/shots.py`: checks, measurement, pictures.
- `tests/`: both file layouts, castling and mates, every token a legal move, unpacking, repeatable sample.

MIT licence. Lichess game data, when you download it, is CC0.
