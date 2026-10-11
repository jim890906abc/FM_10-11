"""Shared data contracts - the single source of truth for column names and meanings.

Every module imports its column specs from here. Changing this file is a *contract change*: open a PR with
the label/title prefix ``[contract]``, update docs/SPEC.md section 3 in the same PR, and get a review from a
session that owns a dependent module (see docs/COLLABORATION.md).
"""

from __future__ import annotations

from enum import IntFlag, StrEnum

import pandas as pd

# --- 1-minute bars ---------------------------------------------------------------------------------------
# One row per (root, ts). Prices are RAW contract prices of the front contract chosen by the data layer.
BAR_COLUMNS: dict[str, str] = {
    "ts": "datetime64[ns, UTC]",  # bar START time (Databento ts_event). The bar's close is known at ts + 1 min.
    "root": "string",  # trading root, e.g. "MNQ"; research-only full-size roots, e.g. "NQ"
    "contract": "string",  # e.g. "MNQZ2025"
    "open": "float64",
    "high": "float64",
    "low": "float64",
    "close": "float64",
    "volume": "int64",
    "session_date": "datetime64[ns]",  # CME trade date: NY 18:00 open -> next calendar date (naive date)
    "adj_offset": "float64",  # additive back-adjustment; adjusted price = raw + adj_offset
    "flags": "int32",  # BarFlag bits
}


class BarFlag(IntFlag):
    DEGRADED = 1  # Databento condition != available
    HOLIDAY = 2  # CME holiday session (shortened / merged)
    EARLY_CLOSE = 4  # early-close session
    ROLL_DAY = 8  # first session on a new front contract
    EXCLUDED = 16  # excluded by config/zones.yaml (gap day or the session after it, launch weeks)


# --- signals (output of a family implementation) ---------------------------------------------------------
# ts = START time of the bar whose CLOSE produced the signal; the engine enters at the NEXT bar's open.
SIGNAL_COLUMNS: dict[str, str] = {
    "ts": "datetime64[ns, UTC]",
    "root": "string",
    "side": "int8",  # +1 long, -1 short
    "stop_px": "float64",  # protective stop (raw price); required
    "target_px": "float64",  # take-profit (raw price); NaN = none
    "max_hold_min": "float64",  # time exit in minutes after entry; NaN = none (force-flat still applies)
    "tag": "string",  # free label (variant/template id)
}

# --- trades (output of the engine) -----------------------------------------------------------------------
TRADE_COLUMNS: dict[str, str] = {
    "trial_id": "string",
    "family_id": "string",
    "variant_id": "string",
    "root": "string",
    "contract": "string",
    "session_date": "datetime64[ns]",
    "side": "int8",
    "signal_ts": "datetime64[ns, UTC]",
    "entry_ts": "datetime64[ns, UTC]",
    "entry_px": "float64",
    "stop_px": "float64",
    "target_px": "float64",
    "exit_ts": "datetime64[ns, UTC]",
    "exit_px": "float64",
    "exit_reason": "string",  # ExitReason value
    "qty": "int32",
    "planned_risk_usd": "float64",  # qty * |entry - stop| / tick * tick_value
    "gross_pnl_usd": "float64",
    "cost_usd": "float64",  # commission + slippage, all legs
    "net_pnl_usd": "float64",
    "r_net": "float64",  # net_pnl_usd / planned_risk_usd
}


class ExitReason(StrEnum):
    TARGET = "target"
    STOP = "stop"
    TIME = "time"
    FORCE_FLAT = "force_flat"
    AVOID_WINDOW = "avoid_window"


class Zone(StrEnum):
    DEV = "dev"
    V = "v"
    H = "h"
    F = "f"


# --- trial ledger record (append-only JSONL, hash-chained; see docs/SPEC.md section 3.4) -----------------
LEDGER_FIELDS: tuple[str, ...] = (
    "trial_id",  # uuid4 hex
    "created_utc",  # ISO-8601
    "family_id",
    "variant_id",
    "spec_hash",  # sha256 of the registered spec (YAML) content
    "code_hash",  # git commit sha of the code that ran
    "data_version",  # dataset identifier from data_manifest/
    "zone",  # Zone value
    "purpose",  # "dev_eval" | "calibration" | "gate_v" | "gate_h" | "f_check" | "debug"
    "metrics",  # dict, see docs/SPEC.md section 7
    "prev_hash",  # hash of the previous record ("" for the first)
    "hash",  # sha256 of this record without "hash"
)


def validate_columns(df: pd.DataFrame, spec: dict[str, str], *, strict: bool = True) -> None:
    """Raise ValueError if ``df`` does not match ``spec`` (missing columns, extra columns if strict, dtypes)."""
    missing = [c for c in spec if c not in df.columns]
    if missing:
        raise ValueError(f"missing columns: {missing}")
    if strict:
        extra = [c for c in df.columns if c not in spec]
        if extra:
            raise ValueError(f"unexpected columns: {extra}")
    bad = {c: str(df[c].dtype) for c, want in spec.items() if str(df[c].dtype) != want}
    if bad:
        raise ValueError(f"dtype mismatch (got): {bad}; expected {[spec[c] for c in bad]}")


def empty_frame(spec: dict[str, str]) -> pd.DataFrame:
    """An empty DataFrame with the exact columns and dtypes of ``spec``."""
    return pd.DataFrame({c: pd.Series(dtype=t) for c, t in spec.items()})
