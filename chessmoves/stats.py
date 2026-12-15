"""Count what happens in every game and every move of one Lichess games file, and write the report data.

    python -m chessmoves.stats --pgn data/lichess_db_standard_rated_2013-01.pgn --out site/report.json
"""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

from pyspark.sql import functions as F

from .games import moves_table, read_games, spark_session


def rows(df, *cols):
    return [{c: r[c] for c in cols} for r in df.collect()]


def analyse(pgn: str) -> dict:
    spark = spark_session()
    t0 = time.perf_counter()
    games = read_games(spark, pgn).cache()
    moves = moves_table(games).cache()
    out: dict = {"source": os.path.basename(pgn), "spark": spark.version}

    tot = games.agg(F.count("*").alias("games"), F.sum("plies").alias("moves"),
                    F.min("played_at").alias("first"), F.max("played_at").alias("last"),
                    F.sum(F.when(F.col("plies") == 0, 1).otherwise(0)).alias("no_moves")).first()
    players = games.select(F.explode(F.array("White", "Black")).alias("p")).distinct().count()
    out["totals"] = {"games": tot["games"], "moves": tot["moves"], "players": players, "games_without_moves": tot["no_moves"],
                     "first_game": str(tot["first"]), "last_game": str(tot["last"])}

    out["speeds"] = rows(games.groupBy("speed").agg(F.count("*").alias("games"), F.avg("white_score").alias("white_score"),
                                                     F.avg("plies").alias("avg_plies")).orderBy(F.desc("games")),
                         "speed", "games", "white_score", "avg_plies")
    out["results"] = {r["Result"]: r["count"] for r in games.groupBy("Result").count().collect()}
    out["terminations"] = {r["Termination"]: r["count"] for r in games.groupBy("Termination").count().collect()}

    # White's real score against the score the Elo formula expects, by rating gap (white minus black).
    gap = F.col("white_elo") - F.col("black_elo")
    bucket = F.greatest(F.lit(-400), F.least(F.lit(400), F.round(gap / 100) * 100)).cast("int")
    elo = (games.where(F.col("white_score").isNotNull() & gap.isNotNull())
           .withColumn("gap_bucket", bucket)
           .withColumn("expected", 1 / (1 + F.pow(F.lit(10.0), -gap / 400)))
           .groupBy("gap_bucket").agg(F.count("*").alias("games"), F.avg("white_score").alias("white_score"),
                                      F.avg("expected").alias("expected")).orderBy("gap_bucket"))
    out["elo_gap"] = rows(elo, "gap_bucket", "games", "white_score", "expected")

    fam = (games.where(F.col("family") != "").groupBy("family")
           .agg(F.count("*").alias("games"), F.avg("white_score").alias("white_score"))
           .orderBy(F.desc("games"), "family").limit(15))
    out["openings"] = rows(fam, "family", "games", "white_score")
    first = (games.where(F.col("plies") > 0).groupBy(F.col("moves")[0].alias("move"))
             .agg(F.count("*").alias("games"), F.avg("white_score").alias("white_score"))
             .orderBy(F.desc("games"), "move").limit(10))
    out["first_moves"] = rows(first, "move", "games", "white_score")

    length = (games.withColumn("bin", (F.floor(F.col("plies") / 10) * 10).cast("int"))
              .groupBy("bin").count().orderBy("bin"))
    out["length_histogram"] = [{"plies_from": r["bin"], "games": r["count"]} for r in length.collect()]

    out["mates_by_piece"] = {r["piece"]: r["count"] for r in moves.where("mate").groupBy("piece").count().collect()}
    castles = moves.where(F.col("san").startswith("O-O")).withColumn(
        "kind", F.when(F.col("san").startswith("O-O-O"), "O-O-O").otherwise("O-O"))
    out["castles"] = {f"{r['side']} {r['kind']}": r["count"] for r in castles.groupBy("side", "kind").count().collect()}
    out["squares"] = {r["square"]: r["count"] for r in moves.groupBy("square").count().collect()}
    out["pieces_moved"] = {r["piece"]: r["count"] for r in moves.groupBy("piece").count().collect()}
    out["top_moves"] = rows(moves.groupBy("san").count().orderBy(F.desc("count"), "san").limit(20), "san", "count")
    out["capture_share"] = moves.agg(F.avg(F.col("capture").cast("double"))).first()[0]
    out["by_hour"] = {r["h"]: r["count"] for r in games.groupBy(F.hour("played_at").alias("h")).count().collect()}
    out["first_moves_all"] = {r["m"]: r["count"] for r in games.where(F.col("plies") > 0)
                              .groupBy(F.col("moves")[0].alias("m")).count().collect()}
    out["openings_all"] = {r["family"]: r["count"] for r in games.where(F.col("family") != "").groupBy("family").count().collect()}
    out["speeds_all"] = {r["speed"]: r["count"] for r in games.groupBy("speed").count().collect()}
    out["seconds"] = round(time.perf_counter() - t0, 1)
    out["bytes"] = os.path.getsize(pgn)
    spark.stop()
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pgn", required=True)
    ap.add_argument("--out", default="site/report.json")
    ap.add_argument("--label", default="", help="shown on the report page, for example 'made-up sample'")
    a = ap.parse_args()
    rep = analyse(a.pgn)
    rep["label"] = a.label
    Path(a.out).write_text(json.dumps(rep, indent=1, default=str))
    t = rep["totals"]
    print(f"{t['games']:,} games, {t['moves']:,} moves, {t['players']:,} players in {rep['seconds']} s -> {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
