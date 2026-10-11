#!/usr/bin/env python3
"""Fetch the legacy Factor Minier data backup from Google Drive into ./data (git-ignored).

Every segment, archive and extracted file is verified against data_manifest/drive_backup_20260805.json.

Usage:
  python3 scripts/fetch_data.py MCL                 # one symbol (MNQ, MGC, MCL, MYM)
  python3 scripts/fetch_data.py --all               # all four symbols (~357 MB download, ~1.36 GB extracted)
  python3 scripts/fetch_data.py MNQ --only raw_databento tv_daily   # subset of top-level folders
  python3 scripts/fetch_data.py --list              # show what is available

Output layout: data/drive_backup_20260805/<SYMBOL>/{raw_databento,ny1800_badj,roll_inputs,tv_daily,locks}/...
Only the Python standard library and `curl` are required.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MANIFEST = os.path.join(ROOT, "data_manifest", "drive_backup_20260805.json")
OUT = os.path.join(ROOT, "data", "drive_backup_20260805")
DL = os.path.join(ROOT, "data", "_downloads")
URL = "https://drive.usercontent.google.com/download?id={id}&export=download&confirm=t"


def sha256(path=None, fobj=None):
    h = hashlib.sha256()
    f = fobj or open(path, "rb")
    try:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    finally:
        if fobj is None:
            f.close()
    return h.hexdigest()


def download(seg, dest):
    if os.path.exists(dest) and sha256(dest) == seg["sha256"]:
        return
    tmp = dest + ".part"
    subprocess.run(["curl", "-sSL", "--retry", "5", "--retry-delay", "5", "-o", tmp, URL.format(id=seg["drive_id"])],
                   check=True)
    got = sha256(tmp)
    if got != seg["sha256"]:
        os.remove(tmp)
        sys.exit(f"segment {seg['name']}: sha256 mismatch (got {got[:12]}…); Drive file changed or download broken")
    os.replace(tmp, dest)


def is_current(f):
    dest = os.path.join(OUT, f["path"])
    return os.path.exists(dest) and os.path.getsize(dest) == f["size"] and sha256(dest) == f["sha256"]


def fetch(symbol, entry, only, keep_zip):
    wanted = [f for f in entry["files"] if not only or f["path"].split("/")[1] in only]
    if all(is_current(f) for f in wanted):
        print(f"{symbol}: all {len(wanted)} files already present and verified -> {os.path.join(OUT, symbol)}")
        return
    os.makedirs(DL, exist_ok=True)
    zpath = os.path.join(DL, entry["archive"])
    if not (os.path.exists(zpath) and sha256(zpath) == entry["archive_sha256"]):
        parts = []
        for seg in entry["segments"]:
            p = os.path.join(DL, seg["name"])
            print(f"  downloading {seg['name']}")
            download(seg, p)
            parts.append(p)
        with open(zpath + ".part", "wb") as out:
            for p in parts:
                with open(p, "rb") as f:
                    shutil.copyfileobj(f, out)
        if sha256(zpath + ".part") != entry["archive_sha256"]:
            sys.exit(f"{symbol}: archive sha256 mismatch after reassembly")
        os.replace(zpath + ".part", zpath)
        for p in parts:
            os.remove(p)
    written = skipped = 0
    with zipfile.ZipFile(zpath) as z:
        for f in wanted:
            dest = os.path.join(OUT, f["path"])
            if is_current(f):
                skipped += 1
                continue
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with z.open(f["path"]) as src, open(dest + ".part", "wb") as dst:
                shutil.copyfileobj(src, dst)
            if sha256(dest + ".part") != f["sha256"]:
                sys.exit(f"{f['path']}: sha256 mismatch after extraction")
            os.replace(dest + ".part", dest)
            written += 1
    if not keep_zip:
        os.remove(zpath)
    print(f"{symbol}: {written} files written, {skipped} already up to date -> {os.path.join(OUT, symbol)}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("symbols", nargs="*", help="MNQ MGC MCL MYM")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--only", nargs="+", metavar="FOLDER",
                    help="subset of: raw_databento ny1800_badj roll_inputs tv_daily locks")
    ap.add_argument("--keep-zip", action="store_true", help="keep the reassembled zip in data/_downloads")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    man = json.load(open(MANIFEST))
    if a.list:
        print("Drive folder:", man["drive_folder"])
        for s, e in man["symbols"].items():
            tops = sorted({f["path"].split("/")[1] for f in e["files"]})
            mb = sum(f["size"] for f in e["files"]) / 1e6
            print(f"  {s}: {len(e['files'])} files, {mb:.0f} MB extracted, folders: {', '.join(tops)}")
        return
    syms = list(man["symbols"]) if a.all else [s.upper() for s in a.symbols]
    if not syms:
        ap.error("give one or more symbols, or --all / --list")
    for s in syms:
        if s not in man["symbols"]:
            ap.error(f"unknown symbol {s}")
        print(f"== {s}")
        fetch(s, man["symbols"][s], set(a.only or []), a.keep_zip)


if __name__ == "__main__":
    main()
