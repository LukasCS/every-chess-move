Every Chess Move - Spark reader and statistics for Lichess's monthly games files | Apache Spark (PySpark), Python, python-chess, GitHub Actions

- Built a Spark reader for Lichess's PGN game files that splits the text into whole games in parallel, strips clock and engine comments, and keeps every move as standard algebraic notation; on a 20,000-game test file it read all 1,396,888 moves in 12.3 s on 4 cores.
- Checked the reader against an independent count: python-chess played every test game out, and Spark's counts of results, endings, openings, first moves, castling, mates and all 64 destination squares matched it in 8 of 8 groups.
- Wrote 13 end-to-end checks and 5 tests covering both Lichess file layouts, Zstandard unpacking and a report page built from the results.

Skills: Apache Spark (PySpark DataFrames, custom record splitting, regular expressions, aggregation), data validation, Python, python-chess, CI.
