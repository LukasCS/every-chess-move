"""Download one monthly Lichess games file and unpack it to plain PGN for Spark.

    python -m chessmoves.fetch --month 2013-01            # about 17 MB packed, 121 thousand games
    python -m chessmoves.fetch --unpack some-file.pgn.zst # only unpack a file you already have

The monthly files at database.lichess.org are released under CC0 (no rights reserved). They are packed with
Zstandard, which Spark cannot split, so the file is unpacked once to plain text first.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import time
import urllib.request
from pathlib import Path

import zstandard

URL = "https://database.lichess.org/standard/lichess_db_standard_rated_{month}.pgn.zst"


def unpack(src: Path, dest: Path) -> int:
    """Stream-unpack a .zst file; returns the number of bytes written."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    with src.open("rb") as fin, dest.open("wb") as fout:
        reader = zstandard.ZstdDecompressor(max_window_size=2 ** 31).stream_reader(fin)
        shutil.copyfileobj(reader, fout, length=1 << 20)
    return dest.stat().st_size


def download(month: str, out_dir: Path) -> Path:
    url = URL.format(month=month)
    dest = out_dir / Path(url).name
    out_dir.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        with urllib.request.urlopen(url, timeout=60) as r, dest.open("wb") as f:
            shutil.copyfileobj(r, f, length=1 << 20)
    return dest


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--month", help="YYYY-MM, for example 2013-01")
    ap.add_argument("--unpack", help="an existing .pgn.zst file")
    ap.add_argument("--out-dir", default="data")
    a = ap.parse_args()
    t0 = time.perf_counter()
    src = Path(a.unpack) if a.unpack else download(a.month, Path(a.out_dir))
    dest = Path(a.out_dir) / src.name.removesuffix(".zst")
    n = unpack(src, dest)
    sha = hashlib.sha256(src.read_bytes()).hexdigest()
    info = {"source": a.unpack or URL.format(month=a.month), "packed_bytes": src.stat().st_size, "packed_sha256": sha,
            "pgn": str(dest), "pgn_bytes": n, "seconds": round(time.perf_counter() - t0, 1), "license": "CC0 1.0"}
    dest.with_suffix(".source.json").write_text(json.dumps(info, indent=1))
    print(json.dumps(info))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
