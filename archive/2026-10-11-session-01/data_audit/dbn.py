"""Minimal, dependency-free reader for Databento DBN (v1/v2/v3) OHLCV files (.dbn.zst).

Only what the audit needs: skip the metadata block, decode fixed-size OHLCV records.
Prices are fixed-point int64 with 1e-9 scale; UNDEF_PRICE = INT64_MAX.
"""
import glob
import os
import struct
import subprocess

import numpy as np
import pandas as pd

OHLCV_DTYPE = np.dtype([
    ("length", "u1"), ("rtype", "u1"), ("publisher_id", "<u2"), ("instrument_id", "<u4"),
    ("ts_event", "<u8"), ("open", "<i8"), ("high", "<i8"), ("low", "<i8"), ("close", "<i8"),
    ("volume", "<u8"),
])
assert OHLCV_DTYPE.itemsize == 56


def read_dbn_ohlcv(path):
    raw = subprocess.run(["zstd", "-dc", path], check=True, capture_output=True).stdout
    if raw[:3] != b"DBN":
        raise ValueError(f"{path}: not a DBN stream")
    version = raw[3]
    (meta_len,) = struct.unpack_from("<I", raw, 4)
    body = memoryview(raw)[8 + meta_len:]
    if len(body) % OHLCV_DTYPE.itemsize:
        raise ValueError(f"{path}: body length {len(body)} not a multiple of 56 (mixed record types?)")
    rec = np.frombuffer(body, dtype=OHLCV_DTYPE)
    if not np.all(rec["length"] == 14):
        raise ValueError(f"{path}: unexpected record lengths {np.unique(rec['length'])}")
    rtypes = np.unique(rec["rtype"])
    df = pd.DataFrame({
        "instrument_id": rec["instrument_id"].astype(np.int64),
        "ts": rec["ts_event"].astype(np.int64),
        "open": rec["open"], "high": rec["high"], "low": rec["low"], "close": rec["close"],
        "volume": rec["volume"].astype(np.int64),
    })
    return df, version, rtypes


def read_job(job_dir):
    frames, info = [], []
    for f in sorted(glob.glob(os.path.join(job_dir, "*.dbn.zst"))):
        df, ver, rt = read_dbn_ohlcv(f)
        frames.append(df)
        info.append((os.path.basename(f), ver, list(rt), len(df)))
    return pd.concat(frames, ignore_index=True), info
