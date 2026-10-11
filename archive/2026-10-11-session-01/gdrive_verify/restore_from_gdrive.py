#!/usr/bin/env python3
"""Re-materialize Factor Minier data from the Google Drive backup (byte-identical, sha256-verified).

  python3 restore_from_gdrive.py MNQ [MGC MCL MYM] [--only-canonical] [--zip-dir DIR] [--dry-run]

Downloads the zip segments from Drive (or uses an existing zip in --zip-dir), verifies segment and
archive sha256, then writes every file to all original local paths listed in restore_map.json,
verifying each file's sha256. Existing identical files are left untouched. Needs ~2x archive size free.
"""
import hashlib, json, os, shutil, subprocess, sys, tempfile, zipfile
HERE = os.path.dirname(os.path.abspath(__file__))
CANON = ("/home/test/Codex/factor_minier/data/", "/home/test/Codex/factor_minier/data_locks/")

def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for ch in iter(lambda: f.read(1 << 22), b""): h.update(ch)
    return h.hexdigest()

def main():
    args = sys.argv[1:]
    only_canon = "--only-canonical" in args
    dry = "--dry-run" in args
    zip_dir = args[args.index("--zip-dir") + 1] if "--zip-dir" in args else None
    zip_arg = args[args.index("--zip-dir") + 1] if "--zip-dir" in args else None
    syms = [a for i, a in enumerate(args) if a in ("MNQ", "MGC", "MCL", "MYM") and not (i > 0 and args[i - 1] == "--zip-dir")] or ["MNQ", "MGC", "MCL", "MYM"]
    rmap = json.load(open(os.path.join(HERE, "restore_map.json")))
    for s in syms:
        m = rmap["symbols"][s]
        tmp = tempfile.mkdtemp(prefix=f"fm_restore_{s}_", dir="/home/test/Codex")
        try:
            zpath = os.path.join(zip_dir, m["archive"]) if zip_dir else os.path.join(tmp, m["archive"])
            if not zip_dir:
                with open(zpath, "wb") as out:
                    for seg in m["segments"]:
                        sp = os.path.join(tmp, seg["name"])
                        url = f"https://drive.usercontent.google.com/download?id={seg['drive_id']}&export=download&confirm=t"
                        subprocess.run(["curl", "-sSL", "--retry", "3", "-o", sp, url], check=True)
                        assert sha(sp) == seg["sha256"], f"segment sha mismatch {seg['name']}"
                        with open(sp, "rb") as f: shutil.copyfileobj(f, out)
                        os.remove(sp)
            assert sha(zpath) == m["archive_sha256"], "archive sha mismatch"
            z = zipfile.ZipFile(zpath)
            n_written = n_ok = 0
            for e in m["files"]:
                targets = [p for p in e["local_paths"] if (not only_canon or p.startswith(CANON))]
                for p in targets:
                    if os.path.exists(p) and os.path.getsize(p) == e["size"] and sha(p) == e["sha256"]:
                        n_ok += 1; continue
                    if dry: print("would write", p); continue
                    os.makedirs(os.path.dirname(p), exist_ok=True)
                    with z.open(e["archive_path"]) as src, open(p + ".part", "wb") as dst: shutil.copyfileobj(src, dst)
                    assert sha(p + ".part") == e["sha256"], f"file sha mismatch {p}"
                    os.replace(p + ".part", p); n_written += 1
            print(f"{s}: written {n_written}, already-identical {n_ok}")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    main()
