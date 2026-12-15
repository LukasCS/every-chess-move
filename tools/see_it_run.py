"""Make a sample games file, pack and unpack it the way Lichess ships it, read it with Spark, and compare
every count with the counts python-chess made while playing the games out.

    python tools/see_it_run.py          # about a minute; exit 0 means every check passed

This runs on made-up games only. It shows the code reads the Lichess format correctly, not what real players do.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import zstandard

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from chessmoves.fetch import unpack  # noqa: E402
from chessmoves.sample import make_sample  # noqa: E402
from chessmoves.stats import analyse  # noqa: E402

SAN = re.compile(r"^(O-O(-O)?|[KQRBN][a-h]?[1-8]?x?[a-h][1-8]|([a-h]x)?[a-h][1-8](=[QRBN])?)[+#]?$")
results: list[tuple[bool, str]] = []


def check(ok, text):
    results.append((bool(ok), text))
    print(f"{'PASS' if ok else 'FAIL'}  {text}", flush=True)


def main() -> int:
    work = Path(tempfile.mkdtemp(prefix="chess-check-"))
    t0 = time.perf_counter()
    try:
        truth = make_sample(2000, work / "made" / "sample.pgn", seed=25)
        print(f"made {truth['games']:,} sample games with {truth['plies']:,} moves "
              f"({truth['with_clocks']:,} with clock comments, the rest without)", flush=True)
        packed = work / "sample.pgn.zst"
        packed.write_bytes(zstandard.ZstdCompressor(level=19).compress((work / "made" / "sample.pgn").read_bytes()))
        size = unpack(packed, work / "data" / "sample.pgn")
        check((work / "data" / "sample.pgn").read_bytes() == (work / "made" / "sample.pgn").read_bytes(),
              f"the .pgn.zst unpacker gives back the same {size:,} bytes")

        rep = analyse(str(work / "data" / "sample.pgn"))
        t = rep["totals"]
        check(t["games"] == truth["games"], f"Spark read {t['games']:,} games (made {truth['games']:,})")
        check(t["moves"] == truth["plies"], f"Spark counted {t['moves']:,} moves (made {truth['plies']:,})")
        for key, label in [("results", "results"), ("terminations", "endings"), ("speeds_all", "speed classes"),
                           ("openings_all", "opening families"), ("first_moves_all", "first moves"),
                           ("castles", "castling by side and kind"), ("mates_by_piece", "mates by the piece that moved")]:
            tk = {"speeds_all": "speeds", "openings_all": "openings", "first_moves_all": "first_moves"}.get(key, key)
            check(rep[key] == truth[tk], f"{label}: all {len(truth[tk])} counts equal the python-chess counts")
        check(rep["squares"] == truth["squares"] and len(rep["squares"]) == 64,
              f"destination squares: all 64 counts equal the python-chess counts")
        bad = [m["san"] for m in rep["top_moves"] if not SAN.match(m["san"])]
        check(not bad and sum(rep["pieces_moved"].values()) == truth["plies"],
              "the 20 most played move tokens are plain SAN, and moves counted by piece add up to all moves")
        out = work / "report.json"
        out.write_text(json.dumps(rep, default=str))
        node = shutil.which("node")
        if node:
            js = f"""const fs=require('fs');const els={{}};global.document={{getElementById:(i)=>els[i]||(els[i]={{innerHTML:'',textContent:'',hidden:true}}),querySelector:()=>({{}})}};
const d=JSON.parse(fs.readFileSync({json.dumps(str(out))}));global.fetch=()=>Promise.resolve({{json:()=>Promise.resolve(d)}});
require({json.dumps(str(ROOT / 'site' / 'app.js'))});setTimeout(()=>{{const empty=Object.entries(els).filter(([k,v])=>!(v.innerHTML||v.textContent));console.log(Object.keys(els).length, empty.length)}},200);"""
            res = subprocess.run([node, "-e", js], capture_output=True, text=True, timeout=60)
            n, empty = (res.stdout.split() + ["0", "1"])[:2]
            check(res.returncode == 0 and int(n) >= 12 and empty == "0",
                  f"the report page script fills all {n} parts of the page from report.json (Node, no browser)")
        else:
            print("SKIP  report page script: node not found")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    passed = sum(ok for ok, _ in results)
    print(f"\n{passed} of {len(results)} checks passed in {time.perf_counter() - t0:.0f} s")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
