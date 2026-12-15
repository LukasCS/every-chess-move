Every Chess Move - Spark reader and statistics for Lichess's monthly games files | Apache Spark (PySpark), Python, python-chess, GitHub Actions

- Built a Spark reader for Lichess's PGN game files that splits the text into whole games in parallel, strips clock and engine comments, and keeps every move as standard algebraic notation; on the real Lichess file for January 2013 it read all 121,332 games and 8,155,187 moves in 11.7 s on 16 Spark cores.
- Checked the reader against an independent count: python-chess played every game of the real month out, and Spark's counts of games, moves, results, endings, openings, first moves, castling, mates and all 64 destination squares matched it in 9 of 9 groups.
- Wrote 13 end-to-end checks and 5 tests covering both Lichess file layouts, Zstandard unpacking and a report page built from the results.

Skills: Apache Spark (PySpark DataFrames, custom record splitting, regular expressions, aggregation), data validation, Python, python-chess, CI.
