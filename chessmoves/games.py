"""Read a Lichess PGN file into a Spark table of games, one row per game, with its moves as an array.

A games file is plain text: tag lines like [White "name"], an empty line, the moves, an empty line, the next game.
Spark is told to split the text at "\\n\\n[Event ", so each record is one whole game, and the file can still be
read in parallel pieces. Clock comments ({ [%clk 0:02:55] }), engine comments and move numbers are removed, leaving
the moves in standard algebraic notation (SAN).
"""
from __future__ import annotations

import os

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

TAGS = ["Event", "Site", "White", "Black", "Result", "UTCDate", "UTCTime", "WhiteElo", "BlackElo", "ECO", "Opening",
        "TimeControl", "Termination"]


def spark_session(app: str = "every-chess-move") -> SparkSession:
    spark = (SparkSession.builder.appName(app)
             .master(os.environ.get("SPARK_MASTER", "local[*]"))
             .config("spark.sql.shuffle.partitions", os.environ.get("SHUFFLE_PARTITIONS", "8"))
             .config("spark.driver.memory", os.environ.get("DRIVER_MEMORY", "4g"))
             .config("spark.sql.session.timeZone", "UTC")
             .config("spark.ui.enabled", "false")
             .config("spark.ui.showConsoleProgress", "false")
             .getOrCreate())
    spark.sparkContext.setLogLevel("ERROR")
    return spark


def tag(name: str):
    return F.regexp_extract("value", r'\[' + name + r' "([^"]*)"\]', 1)


def speed_of(tc):
    base = F.split(tc, r"\+").getItem(0).cast("int")
    inc = F.split(tc, r"\+").getItem(1).cast("int")
    est = base + 40 * inc
    return (F.when(tc == "-", F.lit("Correspondence"))
            .when(est < 30, F.lit("UltraBullet")).when(est < 180, F.lit("Bullet"))
            .when(est < 480, F.lit("Blitz")).when(est < 1500, F.lit("Rapid")).otherwise(F.lit("Classical")))


def read_games(spark: SparkSession, path: str) -> DataFrame:
    raw = spark.read.option("lineSep", "\n\n[Event ").text(path)
    raw = raw.where(F.length(F.trim("value")) > 0).withColumn(
        "value", F.when(F.col("value").startswith("[Event "), F.col("value")).otherwise(F.concat(F.lit("[Event "), "value")))
    g = raw.select(*[tag(t).alias(t) for t in TAGS],
                   F.trim(F.regexp_replace("value", r"(?s)^(\[[^\n]*\]\s*\n)+", "")).alias("movetext"))
    clean = F.regexp_replace("movetext", r"\{[^}]*\}", " ")          # comments: clocks, evaluations
    clean = F.regexp_replace(clean, r"\d+\.(\.\.)?", " ")             # move numbers: "12." and "12..."
    clean = F.regexp_replace(clean, r"(1-0|0-1|1/2-1/2|\*)\s*$", " ")  # the result at the end
    clean = F.regexp_replace(clean, r"[?!]+", "")                     # annotation marks like "?!"
    moves = F.filter(F.split(F.trim(clean), r"\s+"), lambda m: m != "")
    return (g.withColumn("moves", moves)
            .withColumn("plies", F.size("moves"))
            .withColumn("white_elo", F.col("WhiteElo").cast("int"))
            .withColumn("black_elo", F.col("BlackElo").cast("int"))
            .withColumn("speed", speed_of(F.col("TimeControl")))
            .withColumn("played_at", F.to_timestamp(F.concat_ws(" ", "UTCDate", "UTCTime"), "yyyy.MM.dd HH:mm:ss"))
            .withColumn("family", F.trim(F.split("Opening", ":").getItem(0)))
            .withColumn("white_score", F.when(F.col("Result") == "1-0", 1.0).when(F.col("Result") == "0-1", 0.0)
                        .when(F.col("Result") == "1/2-1/2", 0.5))
            .drop("movetext"))


def moves_table(games: DataFrame) -> DataFrame:
    """One row per move: who played it, the piece, and the square it went to (castling counts as the king's)."""
    m = games.select("Site", F.posexplode("moves").alias("ply", "san"))
    side = F.when(F.col("ply") % 2 == 0, F.lit("white")).otherwise(F.lit("black"))
    rank = F.when(F.col("ply") % 2 == 0, F.lit("1")).otherwise(F.lit("8"))
    square = (F.when(F.col("san").startswith("O-O-O"), F.concat(F.lit("c"), rank))
              .when(F.col("san").startswith("O-O"), F.concat(F.lit("g"), rank))
              .otherwise(F.regexp_extract("san", r"([a-h][1-8])(?!.*[a-h][1-8])", 1)))
    first = F.substring("san", 1, 1)
    piece = (F.when(F.col("san").startswith("O-O"), F.lit("king"))
             .when(first == "K", "king").when(first == "Q", "queen").when(first == "R", "rook")
             .when(first == "B", "bishop").when(first == "N", "knight").otherwise(F.lit("pawn")))
    return m.select("Site", "ply", "san", side.alias("side"), piece.alias("piece"), square.alias("square"),
                    F.col("san").contains("x").alias("capture"), F.col("san").contains("#").alias("mate"))
