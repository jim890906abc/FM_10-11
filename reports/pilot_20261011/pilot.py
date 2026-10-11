#!/usr/bin/env python
"""Pre-registered pilot backtest (see PREREGISTRATION.md in this folder). DEV zone only, exactly 25 trials.

Self-contained and deterministic: reads the Drive-backup 1-minute bars of MNQ and MYM, keeps only session dates
2019-05-06 .. 2023-12-31 (reading stops at the first chunk past 2023-12-31), works in raw contract prices expressed
in integer ticks, simulates the four pre-registered families with the SPEC section 6 fill rules and writes
trials.csv, trades/<trial_id>.csv, REPORT.md and appends to pilot_ledger.jsonl.

Usage:  .venv/bin/python reports/pilot_20261011/pilot.py [--no-ledger] [--selftest]
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
DATA_DIR = REPO / "data" / "drive_backup_20260805"
NY = "America/New_York"

# ---------------------------------------------------------------------------------------------------------------
# Pre-registered constants (PREREGISTRATION.md, docs/SPEC.md sections 4-6, config/*.yaml)
# ---------------------------------------------------------------------------------------------------------------
ROOTS = {
    "MNQ": {"tick": 0.25, "tick_value": 0.50},
    "MYM": {"tick": 1.0, "tick_value": 0.50},
}
COMMISSION_RT = 1.22  # USD per contract round trip
SLIP_TICKS_PER_SIDE = 1
RISK_USD = 500.0
MAX_CONTRACTS = 50  # config/execution.yaml max_contracts (SPEC 5: "at most max_contracts")
DEV_START = dt.date(2019, 5, 6)
DEV_END = dt.date(2023, 12, 31)
EXCLUDED_SESSIONS = {
    dt.date(2020, 2, 27), dt.date(2020, 2, 28), dt.date(2020, 3, 2),
    dt.date(2020, 6, 30), dt.date(2020, 7, 1), dt.date(2020, 7, 2),
}
MIN_RTH_BARS = 370
ATR_N = 14
YEARS = [2019, 2020, 2021, 2022, 2023]
DEV_YEARS_SPAN = ((DEV_END - DEV_START).days + 1) / 365.25

# Session minutes: minutes since the 18:00 ET session open (wall clock, DST handled by tz conversion).
def sm(hhmm: str) -> int:
    h, m = map(int, hhmm.split(":"))
    return ((h * 60 + m) - 18 * 60) % 1440


M_0930, M_0959, M_1030, M_1130 = sm("09:30"), sm("09:59"), sm("10:30"), sm("11:30")
M_1530, M_1540, M_1550, M_1559, M_0925 = sm("15:30"), sm("15:40"), sm("15:50"), sm("15:59"), sm("09:25")

EPOCH = np.datetime64("1970-01-01", "D")


def d2s(d: int) -> str:
    return str(EPOCH + np.timedelta64(int(d), "D"))


def date2int(d: dt.date) -> int:
    return int((np.datetime64(d, "D") - EPOCH).astype(int))


# ---------------------------------------------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------------------------------------------
def load_root(root: str, chunksize: int = 50_000) -> dict:
    """Load DEV-window bars of one root. Prices -> raw integer ticks. Stops reading past DEV_END."""
    tick = ROOTS[root]["tick"]
    path = DATA_DIR / root / "ny1800_badj" / f"{root}_tv_official_badj_1min_bars.csv"
    usecols = ["ts_event", "open", "high", "low", "close", "volume", "instrument_id_used", "tv_official_badj_offset"]
    dtypes = {c: "float64" for c in ["open", "high", "low", "close", "volume", "tv_official_badj_offset"]}
    dtypes["instrument_id_used"] = "int64"
    lo_d, hi_d = date2int(DEV_START), date2int(DEV_END)
    parts = []
    past_end = False
    max_off_grid = 0.0
    n_discarded_after_end = 0
    for ch in pd.read_csv(path, usecols=usecols, dtype=dtypes, chunksize=chunksize):
        ts = pd.to_datetime(ch["ts_event"], utc=True, format="ISO8601")
        wall = ts.dt.tz_convert(NY).dt.tz_localize(None)  # NY wall clock (naive)
        shifted = wall + pd.Timedelta(hours=6)  # 18:00 ET -> 00:00 of the session date
        sd = shifted.values.astype("datetime64[D]")
        sdi = (sd - EPOCH).astype(np.int64)
        if sdi.max() > hi_d:
            past_end = True
            n_discarded_after_end = int((sdi > hi_d).sum())
        keep = (sdi >= lo_d) & (sdi <= hi_d)
        if keep.any():
            off = ch["tv_official_badj_offset"].to_numpy()[keep]
            px = {}
            for c, k in [("open", "o"), ("high", "h"), ("low", "l"), ("close", "c")]:
                raw_t = (ch[c].to_numpy()[keep] - off) / tick
                rt = np.rint(raw_t)
                max_off_grid = max(max_off_grid, float(np.abs(raw_t - rt).max()))
                px[k] = rt.astype(np.int64)
            minutes = (shifted.dt.hour.to_numpy() * 60 + shifted.dt.minute.to_numpy())[keep].astype(np.int64)
            parts.append({
                "ts": ts.values[keep].astype("datetime64[ns]").astype(np.int64),
                "sd": sdi[keep], "m": minutes,
                "vol": ch["volume"].to_numpy()[keep],
                "inst": ch["instrument_id_used"].to_numpy()[keep],
                **px,
            })
        if past_end:  # file is time-sorted: nothing after this chunk can be in the DEV window
            break
    bars = {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}
    assert np.all(np.diff(bars["ts"]) > 0), "bars not strictly time-sorted"
    assert np.all(np.diff(bars["sd"]) >= 0)
    assert bars["sd"].max() <= hi_d
    assert max_off_grid < 1e-6, f"raw prices off the tick grid by {max_off_grid}"
    bars["root"] = root
    bars["n_discarded_after_end"] = n_discarded_after_end
    return bars


def find_minute(m: np.ndarray, lo: int, hi: int, minute: int) -> int:
    """Index of the bar starting exactly at session minute `minute` in [lo, hi), else -1."""
    j = lo + int(np.searchsorted(m[lo:hi], minute))
    return j if j < hi and m[j] == minute else -1


def build_sessions(b: dict) -> dict:
    sd, m = b["sd"], b["m"]
    starts = np.flatnonzero(np.r_[True, sd[1:] != sd[:-1]])
    ends = np.r_[starts[1:], len(sd)]
    n = len(starts)
    S = {"sd": sd[starts], "lo": starts, "hi": ends}
    for key in ["i930", "i959", "i1319", "i1530"]:
        S[key] = np.full(n, -1, np.int64)
    S["rth_count"] = np.zeros(n, np.int64)
    S["rth_range"] = np.full(n, np.nan)
    S["w1530_range"] = np.full(n, np.nan)
    for s in range(n):
        lo, hi = starts[s], ends[s]
        S["i930"][s] = find_minute(m, lo, hi, M_0930)
        S["i959"][s] = find_minute(m, lo, hi, M_0959)
        S["i1319"][s] = find_minute(m, lo, hi, M_1559)
        S["i1530"][s] = find_minute(m, lo, hi, M_1530)
        mm = m[lo:hi]
        rth = (mm >= M_0930) & (mm <= M_1559)
        S["rth_count"][s] = int(rth.sum())
        if rth.any():
            S["rth_range"][s] = float(b["h"][lo:hi][rth].max() - b["l"][lo:hi][rth].min())
        w = (mm >= M_1530) & (mm < M_1550)
        if w.any():
            S["w1530_range"][s] = float(b["h"][lo:hi][w].max() - b["l"][lo:hi][w].min())
    excl_days = {date2int(d) for d in EXCLUDED_SESSIONS}
    S["excluded_list"] = np.array([int(d) in excl_days for d in S["sd"]])
    S["excluded_short"] = S["rth_count"] < MIN_RTH_BARS
    S["excluded"] = S["excluded_list"] | S["excluded_short"]
    S["valid"] = ~S["excluded"]
    # ATR_d and the 15:30-15:50 range average: mean over the previous ATR_N *valid* sessions (today excluded).
    S["atr"] = np.full(n, np.nan)
    S["w_avg"] = np.full(n, np.nan)
    hist_r, hist_w = [], []
    for s in range(n):
        if len(hist_r) >= ATR_N:
            S["atr"][s] = float(np.mean(hist_r[-ATR_N:]))
        if len(hist_w) >= ATR_N:
            S["w_avg"][s] = float(np.mean(hist_w[-ATR_N:]))
        if S["valid"][s]:
            hist_r.append(S["rth_range"][s])
            if not np.isnan(S["w1530_range"][s]):
                hist_w.append(S["w1530_range"][s])
    return S


# ---------------------------------------------------------------------------------------------------------------
# Engine (SPEC section 6), prices in integer ticks
# ---------------------------------------------------------------------------------------------------------------
def round_away(level: float, entry: int, side: int, kind: str) -> int:
    """Round a stop/target level to the tick grid, away from the entry (stop never tighter, target never nearer)."""
    if kind == "stop":
        return int(math.floor(level + 1e-9)) if side > 0 else int(math.ceil(level - 1e-9))
    return int(math.ceil(level - 1e-9)) if side > 0 else int(math.floor(level + 1e-9))


def size_qty(stop_ticks: int, tick_value: float) -> int:
    per_contract = stop_ticks * tick_value + COMMISSION_RT + 2 * SLIP_TICKS_PER_SIDE * tick_value
    return min(int(math.floor(RISK_USD / per_contract)), MAX_CONTRACTS)


def simulate(b: dict, lo: int, hi: int, entry_i: int, side: int, stop: int, target: int | None, exit_m: int):
    """Simulate one position already entered at the open of bar entry_i (fill = open + side tick).

    Returns (exit_index, exit_px_ticks, reason). Stop/target are checked on every bar from the entry bar (using its
    high/low after the open) up to the last bar before the exit minute; same-bar stop+target -> stop. At the exit
    minute the position is closed at that bar's open with 1 tick slippage (gap checks first); if no bar starts
    exactly at the exit minute, at the close of the last bar before it (SPEC 6.6).
    """
    o, h, lw, c, m = b["o"], b["h"], b["l"], b["c"], b["m"]
    k = lo + int(np.searchsorted(m[lo:hi], exit_m))  # first bar at/after the exit minute
    seg = slice(entry_i, k)
    if side > 0:
        hs = lw[seg] <= stop
        ht = h[seg] >= target + 1 if target is not None else np.zeros(k - entry_i, bool)
    else:
        hs = h[seg] >= stop
        ht = lw[seg] <= target - 1 if target is not None else np.zeros(k - entry_i, bool)
    js = int(np.argmax(hs)) if hs.any() else None
    jt = int(np.argmax(ht)) if ht.any() else None
    if js is not None and (jt is None or js <= jt):
        j = entry_i + js
        px = min(int(o[j]), stop) - 1 if side > 0 else max(int(o[j]), stop) + 1
        return j, px, "stop_gap" if px != stop - side else "stop"
    if jt is not None:
        return entry_i + jt, target, "target"
    if k < hi and m[k] == exit_m:
        ok = int(o[k])
        if (side > 0 and ok <= stop) or (side < 0 and ok >= stop):
            return k, ok - side, "stop_gap"
        if target is not None and ((side > 0 and ok >= target + 1) or (side < 0 and ok <= target - 1)):
            return k, target, "target"
        return k, ok - side, "time"
    return k - 1, int(c[k - 1]) - side, "time_prev_close"


# ---------------------------------------------------------------------------------------------------------------
# Families -> candidate trades
# ---------------------------------------------------------------------------------------------------------------
def next_bar(lo: int, hi: int, i: int) -> int:
    return i + 1 if i + 1 < hi else -1


def make_trade(b, S, s, sig_i, side, stop_fn, target_fn, exit_m, info, diag, trial):
    """Enter at the open of the bar after sig_i, build stop/target (functions of the entry fill), simulate."""
    root = b["root"]
    tv = ROOTS[root]["tick_value"]
    lo, hi = S["lo"][s], S["hi"][s]
    ei = next_bar(lo, hi, sig_i)
    # entry bar must exist in the same session, start before the exit minute and before the 15:40 ET entry cutoff
    if ei < 0 or b["m"][ei] >= exit_m or b["m"][ei] >= M_1540:
        diag["no_entry_bar"] += 1
        return None
    entry = int(b["o"][ei]) + side * SLIP_TICKS_PER_SIDE
    stop = stop_fn(entry)
    target = target_fn(entry) if target_fn is not None else None
    stop_ticks = side * (entry - stop)
    if stop_ticks < 1:
        diag["invalid_stop"] += 1
        return None
    if target is not None and side * (target - entry) < 1:
        diag["invalid_target"] += 1
        return None
    qty = size_qty(stop_ticks, tv)
    if qty < 1:
        diag["risk_too_large"] += 1
        return None
    xi, xpx, reason = simulate(b, lo, hi, ei, side, stop, target, exit_m)
    tick = ROOTS[root]["tick"]
    gross = side * (xpx - entry) * tv * qty
    comm = COMMISSION_RT * qty
    net = gross - comm
    risk = qty * stop_ticks * tv
    tgt_ticks = side * (target - entry) if target is not None else np.nan
    def ts_ny(i):
        return pd.Timestamp(int(b["ts"][i]), tz="UTC").tz_convert(NY).strftime("%Y-%m-%d %H:%M")
    return {
        "trial_id": trial["trial_id"], "root": root, "session_date": d2s(S["sd"][s]), "side": side,
        "signal_bar_ny": ts_ny(sig_i), "entry_bar_ny": ts_ny(ei), "entry_px": entry * tick,
        "stop_px": stop * tick, "target_px": (target * tick) if target is not None else np.nan,
        "exit_bar_ny": ts_ny(xi), "exit_px": xpx * tick, "exit_reason": reason, "qty": qty,
        "stop_ticks": stop_ticks, "target_ticks": tgt_ticks,
        "p_geo": (stop_ticks / (tgt_ticks + stop_ticks)) if target is not None else np.nan,
        "planned_risk_usd": risk, "gross_pnl_usd": round(gross, 4), "commission_usd": round(comm, 4),
        "net_pnl_usd": round(net, 4), "r_net": net / risk,
        "r_net_extra1tick": (net - 2 * tv * qty) / risk,
        **info,
        "_entry_i": ei, "_exit_i": xi, "_sig_i": sig_i,
    }


def tradable(S, s) -> bool:
    return bool(S["valid"][s]) and not np.isnan(S["atr"][s])


def prev_close_ok(b, S, s, today_i):
    """Previous session's 15:59 close usable for gap/overnight comparisons (immediately preceding session in the
    data, valid, has a 15:59 bar, same contract as today's reference bar - no raw-price roll jump)."""
    if s == 0 or not S["valid"][s - 1] or S["i1319"][s - 1] < 0:
        return None
    pi = S["i1319"][s - 1]
    if b["inst"][pi] != b["inst"][today_i]:
        return None
    return pi


def run_p1(b, S, trial, diag):
    k, tgt_kind = trial["params"]["k"], trial["params"]["target"]
    out = []
    for s in range(len(S["sd"])):
        if not tradable(S, s):
            continue
        i0, i1 = S["i930"][s], S["i959"][s]
        if i0 < 0 or i1 < 0:
            diag["missing_bar"] += 1
            continue
        atr = S["atr"][s]
        op, cl = int(b["o"][i0]), int(b["c"][i1])
        ext = (cl - op) / atr
        if abs(ext) < k:
            continue
        diag["signals"] += 1
        side = -1 if ext > 0 else 1
        seg = slice(i0, i1 + 1)
        if side < 0:
            stop_lvl = float(b["h"][seg].max()) + 0.25 * atr
        else:
            stop_lvl = float(b["l"][seg].min()) - 0.25 * atr
        if tgt_kind == "vwap":
            tp = (b["h"][seg] + b["l"][seg] + b["c"][seg]) / 3.0
            v = b["vol"][seg]
            tgt_lvl = float((tp * v).sum() / v.sum())
        else:
            tgt_lvl = (op + cl) / 2.0
        t = make_trade(b, S, s, i1, side,
                       lambda e, lv=stop_lvl, sd_=side: round_away(lv, e, sd_, "stop"),
                       lambda e, lv=tgt_lvl, sd_=side: round_away(lv, e, sd_, "target"),
                       M_1550, {"feature": round(ext, 4), "atr_used_ticks": round(atr, 4)}, diag, trial)
        if t:
            out.append(t)
    return out


def run_p2(b, S, trial, diag):
    g, f = trial["params"]["g"], trial["params"]["fill"]
    out = []
    for s in range(len(S["sd"])):
        if not tradable(S, s):
            continue
        i0 = S["i930"][s]
        if i0 < 0:
            diag["missing_bar"] += 1
            continue
        pi = prev_close_ok(b, S, s, i0)
        if pi is None:
            diag["no_prev_close"] += 1
            continue
        atr = S["atr"][s]
        op, pc = int(b["o"][i0]), int(b["c"][pi])
        gap_t = op - pc
        gap = gap_t / atr
        if abs(gap) < g:
            continue
        diag["signals"] += 1
        side = -1 if gap > 0 else 1
        tgt_lvl = op - f * gap_t
        agap = abs(gap_t)
        t = make_trade(b, S, s, i0, side,
                       lambda e, gt=agap, sd_=side: e - sd_ * gt,
                       lambda e, lv=tgt_lvl, sd_=side: round_away(lv, e, sd_, "target"),
                       M_1130, {"feature": round(gap, 4), "atr_used_ticks": round(atr, 4)}, diag, trial)
        if t:
            out.append(t)
    return out


def run_p3(b, S, trial, diag):
    z, ex = trial["params"]["z"], trial["params"]["exit"]
    out = []
    n = len(S["sd"])
    for s in range(n - 1):
        if not tradable(S, s):
            continue
        i0, i1 = S["i930"][s], S["i1319"][s]
        if i0 < 0 or i1 < 0:
            diag["missing_bar"] += 1
            continue
        atr = S["atr"][s]
        ret = (int(b["c"][i1]) - int(b["o"][i0])) / atr
        if ret > -z:
            continue
        diag["signals"] += 1
        nx = s + 1
        # "當晚 18:00 新 session": the next session must open the same evening (first bar before midnight ET);
        # Fridays / pre-holiday evenings without a session that evening are skipped.
        if S["sd"][nx] != S["sd"][s] + 1 or b["m"][S["lo"][nx]] >= sm("00:00"):
            diag["no_same_evening_session"] += 1
            continue
        if not S["valid"][nx]:
            diag["next_session_excluded"] += 1
            continue
        sig_i = S["lo"][nx]  # first bar of the new 18:00 ET session
        stop_mult = 1.0 if ex == "a" else 0.8

        def stop_fn(e, a=atr, sm_=stop_mult):
            return round_away(e - sm_ * a, e, 1, "stop")

        def tgt_b(e, a=atr):
            return round_away(e + 0.4 * a, e, 1, "target")

        tgt_fn = None if ex == "a" else tgt_b
        # ATR_d of the signal day (previous 14 valid sessions, signal day excluded) is used for the exits too.
        info = {"feature": round(ret, 4), "atr_used_ticks": round(atr, 4), "signal_session": d2s(S["sd"][s])}
        t = make_trade(b, S, nx, sig_i, 1, stop_fn, tgt_fn, M_0925, info, diag, trial)
        if t:
            out.append(t)
    return out


def run_p4(b, S, trial, diag):
    out = []
    for s in range(len(S["sd"])):
        if not tradable(S, s) or np.isnan(S["w_avg"][s]):
            continue
        i0 = S["i1530"][s]
        if i0 < 0:
            diag["missing_bar"] += 1
            continue
        pi = prev_close_ok(b, S, s, i0)
        if pi is None:
            diag["no_prev_close"] += 1
            continue
        d = int(b["c"][i0]) - int(b["c"][pi])
        if d == 0:
            continue
        side = 1 if d > 0 else -1
        diag["signals"] += 1
        w = S["w_avg"][s]
        t = make_trade(b, S, s, i0, side,
                       lambda e, ww=w, sd_=side: round_away(e - sd_ * ww, e, sd_, "stop"),
                       None, M_1550, {"feature": d, "atr_used_ticks": round(w, 4)}, diag, trial)
        if t:
            out.append(t)
    return out


FAMILY_RUNNERS = {"P1": run_p1, "P2": run_p2, "P3": run_p3, "P4": run_p4}


def trial_list() -> list[dict]:
    trials = []
    for root in ["MNQ", "MYM"]:
        for k in [0.5, 0.8]:
            for tg in ["vwap", "mid"]:
                trials.append({"family": "P1", "root": root, "params": {"k": k, "target": tg}})
    for root in ["MNQ", "MYM"]:
        for g in [0.3, 0.6]:
            for f in [0.5, 1.0]:
                trials.append({"family": "P2", "root": root, "params": {"g": g, "fill": f}})
    for root in ["MNQ", "MYM"]:
        for z in [1.0, 1.5]:
            for ex in ["a", "b"]:
                trials.append({"family": "P3", "root": root, "params": {"z": z, "exit": ex}})
    trials.append({"family": "P4", "root": "MNQ", "params": {}})
    for t in trials:
        p = t["params"]
        if t["family"] == "P1":
            vid = f"k{p['k']}_{p['target']}"
        elif t["family"] == "P2":
            vid = f"g{p['g']}_fill{int(p['fill'] * 100)}"
        elif t["family"] == "P3":
            vid = f"z{p['z']}_exit{p['exit']}"
        else:
            vid = "base"
        t["variant_id"] = vid
        t["trial_id"] = f"{t['family']}_{t['root']}_{vid}"
    assert len(trials) == 25
    return trials


# ---------------------------------------------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------------------------------------------
def day_t(df: pd.DataFrame, col: str = "r_net") -> float:
    if len(df) == 0:
        return float("nan")
    daily = df.groupby("session_date")[col].sum()
    if len(daily) < 2 or daily.std(ddof=1) == 0:
        return float("nan")
    return float(daily.mean() / (daily.std(ddof=1) / math.sqrt(len(daily))))


def max_dd_r(r: np.ndarray) -> float:
    if len(r) == 0:
        return float("nan")
    eq = np.r_[0.0, np.cumsum(r)]
    return float((np.maximum.accumulate(eq) - eq).max())


def metrics(df: pd.DataFrame) -> dict:
    n = len(df)
    out = {"n_trades": n, "trades_per_year": round(n / DEV_YEARS_SPAN, 2)}
    if n == 0:
        return out
    df = df.sort_values(["session_date", "entry_bar_ny"])
    r = df["r_net"].to_numpy()
    net = df["net_pnl_usd"].to_numpy()
    pos, neg = net[net > 0].sum(), -net[net < 0].sum()
    yrs = df["session_date"].str[:4].astype(int)
    out.update({
        "win_rate": float((net > 0).mean()),
        "p_geo": float(df["p_geo"].mean()) if df["p_geo"].notna().any() else float("nan"),
        "mean_r": float(r.mean()),
        "mean_net_usd": float(net.mean()),
        "t_day": day_t(df),
        "n_days": int(df["session_date"].nunique()),
        "profit_factor": float(pos / neg) if neg > 0 else float("inf"),
        "max_dd_r": max_dd_r(r),
        "mean_r_extra1tick": float(df["r_net_extra1tick"].mean()),
    })
    pos_years = 0
    for y in YEARS:
        ry = r[(yrs == y).to_numpy()]
        out[f"mean_r_{y}"] = float(ry.mean()) if len(ry) else float("nan")
        out[f"n_{y}"] = int(len(ry))
        pos_years += int(len(ry) > 0 and ry.mean() > 0)
    out["n_pos_years"] = pos_years
    out["frac_pos_years"] = pos_years / len(YEARS)
    for reason in ["stop", "stop_gap", "target", "time", "time_prev_close"]:
        out[f"exit_{reason}"] = int((df["exit_reason"] == reason).sum())
    return out


def life_sign(mt: dict) -> bool:
    return (mt.get("n_trades", 0) > 0 and mt["win_rate"] >= 0.60 and mt["mean_r"] >= 0.10
            and mt["t_day"] >= 2.0 and mt["n_pos_years"] >= 3)


def user_candidate(mt: dict) -> bool:
    return mt.get("n_trades", 0) > 0 and mt["win_rate"] >= 0.65 and mt["mean_r"] >= 0.20 and mt["t_day"] >= 2.0


def no_life(mt: dict) -> bool:
    return mt.get("n_trades", 0) == 0 or mt["mean_r"] <= 0 or not (mt["t_day"] >= 1.0)


# ---------------------------------------------------------------------------------------------------------------
# Self-test of the fill engine on synthetic bars
# ---------------------------------------------------------------------------------------------------------------
def selftest() -> None:
    def mk(rows, start_m=M_0930):
        o, h, lw, c = (np.array(x, np.int64) for x in zip(*rows, strict=True))
        n = len(rows)
        return {"o": o, "h": h, "l": lw, "c": c, "m": np.arange(start_m, start_m + n, dtype=np.int64)}

    # long, entry at bar0 open 100 -> fill 101; stop 95, target 110
    b = mk([(100, 102, 99, 101), (101, 111, 100, 110), (110, 112, 109, 111)])
    assert simulate(b, 0, 3, 0, 1, 95, 110, M_0930 + 10) == (1, 110, "target")  # 111 >= 110+1
    b = mk([(100, 102, 99, 101), (101, 110, 100, 110), (110, 110, 109, 110)])
    assert simulate(b, 0, 3, 0, 1, 95, 110, M_0930 + 3)[2] == "time_prev_close"  # never traded through 110
    b = mk([(100, 102, 99, 101), (101, 111, 95, 110)])
    assert simulate(b, 0, 2, 0, 1, 95, 110, M_0930 + 10) == (1, 94, "stop")  # both touched -> stop, stop-1
    b = mk([(100, 102, 99, 101), (90, 92, 88, 91)])
    assert simulate(b, 0, 2, 0, 1, 95, 110, M_0930 + 10) == (1, 89, "stop_gap")  # gap through -> open-1
    b = mk([(100, 102, 95, 101)])
    assert simulate(b, 0, 1, 0, 1, 95, 110, M_0930 + 10) == (0, 94, "stop")  # stop inside the entry bar
    b = mk([(100, 102, 99, 101), (101, 103, 100, 102), (104, 105, 103, 104)])
    assert simulate(b, 0, 3, 0, 1, 95, 110, M_0930 + 2) == (2, 103, "time")  # time exit at open-1
    b = mk([(100, 102, 99, 101), (101, 103, 100, 102), (104, 105, 103, 104)])
    assert simulate(b, 0, 3, 0, -1, 105, 90, M_0930 + 2) == (2, 105, "time")  # short: open+1
    b = mk([(100, 101, 98, 99), (99, 100, 89, 90)])
    assert simulate(b, 0, 2, 0, -1, 105, 90, M_0930 + 10) == (1, 90, "target")  # short: low 89 <= 90-1
    b = mk([(100, 101, 98, 99), (99, 100, 90, 90)])
    assert simulate(b, 0, 2, 0, -1, 105, 90, M_0930 + 10)[2] == "time_prev_close"
    b = mk([(100, 101, 98, 99), (107, 108, 106, 107)])
    assert simulate(b, 0, 2, 0, -1, 105, 90, M_0930 + 10) == (1, 108, "stop_gap")  # short gap: open+1
    assert size_qty(100, 0.5) == math.floor(500 / (50 + 1.22 + 1.0))
    assert size_qty(1, 0.5) == MAX_CONTRACTS
    assert round_away(10.2, 0, 1, "stop") == 10 and round_away(10.2, 0, -1, "stop") == 11
    assert round_away(10.2, 0, 1, "target") == 11 and round_away(10.2, 0, -1, "target") == 10
    assert sm("18:00") == 0 and sm("09:30") == 930 and sm("15:50") == 1310 and sm("09:25") == 925
    print("selftest OK")




# ---------------------------------------------------------------------------------------------------------------
# Driver, outputs and report
# ---------------------------------------------------------------------------------------------------------------
DIAG_KEYS = ["signals", "missing_bar", "no_prev_close", "no_same_evening_session", "next_session_excluded",
             "no_entry_bar", "invalid_stop", "invalid_target", "risk_too_large"]
INTERNAL_COLS = ["_entry_i", "_exit_i", "_sig_i"]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


def dataset_info(root: str) -> dict:
    man = json.loads((DATA_DIR / root / "ny1800_badj" / "manifest.json").read_text())
    f = f"{root}_tv_official_badj_1min_bars.csv"
    return {"dataset_id": man.get("dataset_id"), "file": f, "manifest_sha256": man["files"][f]["sha256"]}


def session_table(b: dict, S: dict) -> list[dict]:
    yrs = np.array([int(d2s(d)[:4]) for d in S["sd"]])
    rows = []
    for y in YEARS:
        msk = yrs == y
        rows.append({
            "root": b["root"], "year": y, "sessions_loaded": int(msk.sum()),
            "excluded_listed": int((S["excluded_list"] & msk).sum()),
            "excluded_rth_lt_370": int((S["excluded_short"] & ~S["excluded_list"] & msk).sum()),
            "tradable": int((S["valid"] & ~np.isnan(S["atr"]) & msk).sum()),
        })
    return rows


def run_all(check_only: bool = False):
    data, sess, stab = {}, {}, []
    for root in ROOTS:
        b = load_root(root)
        S = build_sessions(b)
        data[root], sess[root] = b, S
        stab += session_table(b, S)
        print(f"{root}: {len(b['o'])} bars, sessions {len(S['sd'])}, first {d2s(S['sd'][0])}, "
              f"last {d2s(S['sd'][-1])}, discarded-after-end rows in last chunk {b['n_discarded_after_end']}")
    trials = trial_list()
    results = []
    for tr in trials:
        diag = {k: 0 for k in DIAG_KEYS}
        b, S = data[tr["root"]], sess[tr["root"]]
        trades = FAMILY_RUNNERS[tr["family"]](b, S, tr, diag)
        df = pd.DataFrame(trades)
        results.append((tr, df, diag))
        if check_only:
            print(tr["trial_id"], diag)
    return data, sess, stab, results


def fmt(x, nd=3):
    if x is None or (isinstance(x, float) and (math.isnan(x))):
        return "–"
    if isinstance(x, float) and math.isinf(x):
        return "∞"
    if isinstance(x, float):
        return f"{x:.{nd}f}"
    return str(x)


def bars_window(b: dict, lo: int, hi: int, i0: int, i1: int) -> list[str]:
    tick = ROOTS[b["root"]]["tick"]
    lines = []
    for i in range(max(lo, i0), min(hi, i1 + 1)):
        t = pd.Timestamp(int(b["ts"][i]), tz="UTC").tz_convert(NY).strftime("%Y-%m-%d %H:%M")
        lines.append(f"{t}  O {b['o'][i] * tick:.2f}  H {b['h'][i] * tick:.2f}  L {b['l'][i] * tick:.2f}  "
                     f"C {b['c'][i] * tick:.2f}")
    return lines


def pick_examples(results) -> list[tuple[dict, pd.Series]]:
    """Deterministic picks: first gap-through stop (else first stop) in P1/P2, first target in P2/P3, first time
    exit in P3/P1."""
    wanted = [(("P1", "P2"), ("stop_gap", "stop")), (("P2", "P3"), ("target",)), (("P3", "P1"), ("time",))]
    picks = []
    for fams, reasons in wanted:
        found = None
        for reason in reasons:
            for fam in fams:
                for tr, df, _ in results:
                    if tr["family"] != fam or len(df) == 0:
                        continue
                    hit = df[df["exit_reason"] == reason]
                    if len(hit):
                        found = (tr, hit.iloc[0])
                        break
                if found:
                    break
            if found:
                break
        if found:
            picks.append(found)
    return picks


def family_verdict(fam: str, rows: dict) -> dict:
    """Apply the pre-registered interpretation criteria literally. rows: trial_id -> metrics."""
    ids = [k for k in rows if k.startswith(fam + "_")]
    variants = sorted({k.split("_", 2)[2] for k in ids})
    strict, strong = [], []
    for v in variants:
        a, c = rows.get(f"{fam}_MNQ_{v}"), rows.get(f"{fam}_MYM_{v}")
        if a and c and life_sign(a) and life_sign(c):
            strict.append(v)
            if a["t_day"] >= 3.0 and c["t_day"] >= 3.0:
                strong.append(v)
    loose_mnq = [k for k in ids if "_MNQ_" in k and life_sign(rows[k])]
    loose_mym = [k for k in ids if "_MYM_" in k and life_sign(rows[k])]
    cand = [k for k in ids if user_candidate(rows[k])]
    all_no_life = all(no_life(rows[k]) for k in ids)
    if strong:
        verdict = "強訊號"
    elif strict:
        verdict = "有生命跡象"
    elif all_no_life:
        verdict = "沒有生命跡象"
    else:
        verdict = "未達「有生命跡象」，也不符合「沒有生命跡象」的字面定義（灰色地帶）"
    return {"family": fam, "verdict": verdict, "strict_variants": strict, "strong_variants": strong,
            "loose_life_MNQ": loose_mnq, "loose_life_MYM": loose_mym, "user_candidates": cand,
            "all_no_life": all_no_life}


def precost_r(df: pd.DataFrame) -> float:
    """Mean R with commission and nominal slippage (entry 1 tick, non-target exit 1 tick) added back."""
    tv = df["root"].map(lambda r: ROOTS[r]["tick_value"])
    slip_ticks = 1 + (df["exit_reason"] != "target").astype(int)
    pre = df["net_pnl_usd"] + df["commission_usd"] + slip_ticks * SLIP_TICKS_PER_SIDE * tv * df["qty"]
    return float((pre / df["planned_risk_usd"]).mean())


EXIT_MIN = {"P1": M_1550, "P2": M_1130, "P3": M_0925, "P4": M_1550}


def crosscheck_engine(data, results) -> dict:
    """Re-simulate every trade with a plain bar-by-bar loop (independent of simulate()) and compare."""
    n = mism = 0
    for tr, df, _ in results:
        if not len(df):
            continue
        b = data[tr["root"]]
        tv = ROOTS[tr["root"]]["tick_value"]
        tick = ROOTS[tr["root"]]["tick"]
        exit_m = EXIT_MIN[tr["family"]]
        cols = ["_entry_i", "side", "stop_px", "target_px", "exit_px", "exit_reason", "qty", "net_pnl_usd", "r_net"]
        for ei, side, stop_px, target_px, exit_px, exit_reason, qty, net_usd, r_net in df[cols].itertuples(
                index=False, name=None):
            ei, side = int(ei), int(side)
            entry = int(b["o"][ei]) + side
            stop = int(round(stop_px / tick))
            tgt = None if pd.isna(target_px) else int(round(target_px / tick))
            i, res = ei, None
            while res is None:
                same = i < len(b["sd"]) and b["sd"][i] == b["sd"][ei]
                if not same or b["m"][i] >= exit_m:
                    if same and b["m"][i] == exit_m:
                        o = int(b["o"][i])
                        if side * (o - stop) <= 0:
                            res = (o - side, "stop_gap")
                        elif tgt is not None and side * (o - tgt) >= 1:
                            res = (tgt, "target")
                        else:
                            res = (o - side, "time")
                    else:
                        res = (int(b["c"][i - 1]) - side, "time_prev_close")
                    break
                o, hi_, lo_ = int(b["o"][i]), int(b["h"][i]), int(b["l"][i])
                touch_stop = lo_ <= stop if side > 0 else hi_ >= stop
                touch_tgt = tgt is not None and (hi_ >= tgt + 1 if side > 0 else lo_ <= tgt - 1)
                if touch_stop:
                    gap = i != ei and side * (o - stop) < 0
                    res = (o - side, "stop_gap") if gap else (stop - side, "stop")
                elif touch_tgt:
                    res = (tgt, "target")
                i += 1
            st = side * (entry - stop)
            q = min(int(RISK_USD // (st * tv + COMMISSION_RT + 2 * tv)), MAX_CONTRACTS)
            net = side * (res[0] - entry) * tv * q - COMMISSION_RT * q
            ok = (abs(res[0] * tick - exit_px) < 1e-9 and res[1] == exit_reason and q == qty
                  and abs(net - net_usd) < 1e-6 and abs(net / (q * st * tv) - r_net) < 1e-9)
            n += 1
            mism += int(not ok)
    return {"n": n, "mismatch": mism}


def crosscheck_signals(data, results) -> dict:
    """Rebuild P1/P2 signal days with pandas (NY wall-clock strings) and compare with the engine's trades."""
    by_id = {tr["trial_id"]: (tr, df, dg) for tr, df, dg in results}
    n_trials = mism = 0
    excl = {str(d) for d in EXCLUDED_SESSIONS}
    for root, b in data.items():
        ny = pd.to_datetime(b["ts"], utc=True).tz_convert(NY)
        df = pd.DataFrame({"o": b["o"], "h": b["h"], "l": b["l"], "c": b["c"], "inst": b["inst"],
                           "hm": ny.strftime("%H:%M"),
                           "sdate": (ny.tz_localize(None) + pd.Timedelta(hours=6)).strftime("%Y-%m-%d")})
        order = list(dict.fromkeys(df["sdate"]))
        rth = df[(df["hm"] >= "09:30") & (df["hm"] <= "15:59")].groupby("sdate")
        se = pd.DataFrame({"n": rth.size(), "rng": rth["h"].max() - rth["l"].min()}).reindex(order)
        se["valid"] = (se["n"].fillna(0) >= MIN_RTH_BARS) & ~se.index.isin(excl)
        vr = se.loc[se["valid"], "rng"].to_numpy()
        cum = np.r_[0.0, np.cumsum(vr)]
        nprev = np.cumsum(np.r_[0, se["valid"].to_numpy()[:-1].astype(int)])
        se["atr"] = [(cum[p] - cum[p - ATR_N]) / ATR_N if p >= ATR_N else np.nan for p in nprev]
        at = df.set_index(["sdate", "hm"])
        se["o930"] = at.xs("09:30", level="hm")["o"]
        se["inst930"] = at.xs("09:30", level="hm")["inst"]
        se["c959"] = at.xs("09:59", level="hm")["c"]
        se["pc"] = at.xs("15:59", level="hm")["c"].reindex(order).shift(1)
        se["pinst"] = at.xs("15:59", level="hm")["inst"].reindex(order).shift(1)
        se["pvalid"] = se["valid"].shift(1, fill_value=False)
        base = se["valid"] & se["atr"].notna()
        ext = (se["c959"] - se["o930"]) / se["atr"]
        gap = (se["o930"] - se["pc"]) / se["atr"]
        okp2 = base & se["pvalid"] & se["pc"].notna() & (se["pinst"] == se["inst930"])
        for tr, tdf, dg in by_id.values():
            if tr["root"] != root or tr["family"] not in ("P1", "P2"):
                continue
            p = tr["params"]
            if tr["family"] == "P1":
                sig = set(se.index[base & (ext.abs() >= p["k"])])
            else:
                sig = set(se.index[okp2 & (gap.abs() >= p["g"])])
            traded = set(tdf["session_date"]) if len(tdf) else set()
            untraded = len(sig - traded)
            skipped = dg["risk_too_large"] + dg["invalid_target"] + dg["invalid_stop"] + dg["no_entry_bar"]
            bad = bool(traded - sig) or untraded != skipped
            n_trials += 1
            mism += int(bad)
    return {"n_trials": n_trials, "mismatch": mism}



def write_outputs(data, sess, stab, results, write_ledger: bool):
    (HERE / "trades").mkdir(exist_ok=True)
    rows, metric_by_id = [], {}
    for tr, df, diag in results:
        mt = metrics(df)
        metric_by_id[tr["trial_id"]] = mt
        row = {"trial_id": tr["trial_id"], "family": tr["family"], "root": tr["root"],
               "variant_id": tr["variant_id"], "params": json.dumps(tr["params"], sort_keys=True), **mt,
               **{f"diag_{k}": v for k, v in diag.items()}}
        rows.append(row)
        out = df.drop(columns=[c for c in INTERNAL_COLS if c in df.columns]) if len(df) else df
        out.to_csv(HERE / "trades" / f"{tr['trial_id']}.csv", index=False, float_format="%.6f")
    tdf = pd.DataFrame(rows)
    tdf.to_csv(HERE / "trials.csv", index=False, float_format="%.6f")

    # pooled family summaries (descriptive; variants overlap in days and are correlated)
    pooled = {}
    for fam in ["P1", "P2", "P3", "P4"]:
        dfs = [df for tr, df, _ in results if tr["family"] == fam and len(df)]
        pooled[fam] = metrics(pd.concat(dfs)) if dfs else {"n_trades": 0}
        for root in ROOTS:
            dfr = [df for tr, df, _ in results if tr["family"] == fam and tr["root"] == root and len(df)]
            pooled[f"{fam}_{root}"] = metrics(pd.concat(dfr)) if dfr else {"n_trades": 0}
            if dfr:
                pooled[f"{fam}_{root}"]["mean_r_precost"] = precost_r(pd.concat(dfr))
        if dfs:
            pooled[fam]["mean_r_precost"] = precost_r(pd.concat(dfs))
    verdicts = {fam: family_verdict(fam, metric_by_id) for fam in ["P1", "P2", "P3"]}
    non_p4 = [k for k in metric_by_id if not k.startswith("P4_")]
    global_no_life = all(no_life(metric_by_id[k]) for k in non_p4)
    checks = {"engine": crosscheck_engine(data, results), "signals": crosscheck_signals(data, results)}
    print("cross-checks:", checks)

    if write_ledger:
        append_ledger(results, metric_by_id)
    write_report(data, sess, stab, results, metric_by_id, pooled, verdicts, global_no_life, checks)
    return tdf, pooled, verdicts


def _clean(o):
    if isinstance(o, float) and (math.isnan(o) or math.isinf(o)):
        return None if math.isnan(o) else ("inf" if o > 0 else "-inf")
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return _clean(float(o))
    return o


def append_ledger(results, metric_by_id):
    path = HERE / "pilot_ledger.jsonl"
    existing = []
    if path.exists():
        existing = [json.loads(x) for x in path.read_text().splitlines() if x.strip()]
    seen = {(e["trial_id"], e.get("metrics_sha256")) for e in existing}
    seen_ids = {e["trial_id"] for e in existing}
    code_sha = sha256_file(Path(__file__))
    prereg_sha = sha256_file(HERE / "PREREGISTRATION.md")
    created = dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    n_new = 0
    with open(path, "a") as fh:
        for tr, df, diag in results:
            mt = {k: _clean(v) for k, v in metric_by_id[tr["trial_id"]].items()}
            msha = hashlib.sha256(json.dumps(mt, sort_keys=True).encode()).hexdigest()
            if (tr["trial_id"], msha) in seen:
                continue
            rec = {"trial_id": tr["trial_id"], "family": tr["family"], "root": tr["root"],
                   "variant_id": tr["variant_id"], "params": tr["params"], "n_trades": int(len(df)),
                   "metrics": mt, "metrics_sha256": msha, "diagnostics": diag,
                   "data_window": [str(DEV_START), str(DEV_END)], "dataset": dataset_info(tr["root"]),
                   "code_sha256": code_sha, "prereg_sha256": prereg_sha, "purpose": "pilot_exploratory_dev_only",
                   "rerun_of_existing_trial_id": tr["trial_id"] in seen_ids, "created_utc": created}
            fh.write(json.dumps(rec, sort_keys=True, ensure_ascii=False) + "\n")
            n_new += 1
    print(f"ledger: appended {n_new} lines -> {path}")


REASON_ZH = {"stop": "停損", "stop_gap": "停損（跳空越過，開盤價再差 1 tick）", "target": "停利",
             "time": "時間出場／強制平倉（該 bar 開盤，滑價 1 tick）",
             "time_prev_close": "時間出場（該分鐘無 bar，用前一根收盤，滑價 1 tick）"}


def explain_fill(tr: dict, t: pd.Series, b: dict) -> list[str]:
    tick = ROOTS[b["root"]]["tick"]
    ei, xi = int(t["_entry_i"]), int(t["_exit_i"])
    side = int(t["side"])
    lines = [f"- 進場：訊號 bar {t['signal_bar_ny']} 收盤 → 下一根 {t['entry_bar_ny']} 開盤 "
             f"{b['o'][ei] * tick:.2f} {'+' if side > 0 else '−'} 1 tick = **{t['entry_px']:.2f}**"
             f"（{'做多' if side > 0 else '做空'}，{int(t['qty'])} 口）"]
    tgt = "無" if pd.isna(t["target_px"]) else f"{t['target_px']:.2f}"
    lines.append(f"- 停損 {t['stop_px']:.2f}（{int(t['stop_ticks'])} ticks）、停利 {tgt}")
    r = t["exit_reason"]
    if r in ("stop", "stop_gap"):
        ref = "low" if side > 0 else "high"
        val = (b["l"][xi] if side > 0 else b["h"][xi]) * tick
        lines.append(f"- 出場：{t['exit_bar_ny']} 的 {ref} {val:.2f} 觸及停損 → 成交 **{t['exit_px']:.2f}**"
                     f"（{REASON_ZH[r]}；開盤 {b['o'][xi] * tick:.2f}）")
    elif r == "target":
        ref = "high" if side > 0 else "low"
        val = (b["h"][xi] if side > 0 else b["l"][xi]) * tick
        lines.append(f"- 出場：{t['exit_bar_ny']} 的 {ref} {val:.2f} 超過停利 1 tick 以上 → 成交於停利價 "
                     f"**{t['exit_px']:.2f}**")
    else:
        lines.append(f"- 出場：{t['exit_bar_ny']} 開盤 {b['o'][xi] * tick:.2f} {'−' if side > 0 else '+'} 1 tick "
                     f"= **{t['exit_px']:.2f}**（{REASON_ZH[r]}）")
    lines.append(f"- 損益：毛 ${t['gross_pnl_usd']:.2f}、手續費 ${t['commission_usd']:.2f}、淨 "
                 f"${t['net_pnl_usd']:.2f}、計畫風險 ${t['planned_risk_usd']:.2f} → R = {t['r_net']:.3f}")
    return lines


def write_report(data, sess, stab, results, mby, pooled, verdicts, global_no_life, checks):
    L = []
    A = L.append
    A("# 先導測試（Pilot）結果報告 — 2026-10-11")
    A("")
    A("- 規格：[`PREREGISTRATION.md`](PREREGISTRATION.md)（事先登記，commit `6e48b3e`）＋ `docs/SPEC.md` 第 4–6 節。"
      "程式：[`pilot.py`](pilot.py)（決定性，重跑結果位元相同；`created_utc` 除外）。")
    A("- 性質：**探索性、只用 DEV 區**（session_date 2019-05-06～2023-12-31）；不是驗證。共 **25 個試驗**，"
      "全部記入 [`pilot_ledger.jsonl`](pilot_ledger.jsonl)。")
    for root in ROOTS:
        di = dataset_info(root)
        A(f"- 數據 {root}：`{di['dataset_id']}`，`{di['file']}`（manifest sha256 `{di['manifest_sha256'][:16]}…`）；"
          "原始價＝價格 − `tv_official_badj_offset`，全部以整數 tick 計算。")
    A("- 重現：`.venv/bin/python reports/pilot_20261011/pilot.py`"
      "（`--no-ledger` 不寫帳本、`--selftest` 只跑成交引擎自測）。")
    A("")

    # verdicts first (conclusion first)
    A("## 1. 結論（照事先訂的判讀標準字面套用）")
    A("")
    A("| 家族 | 判讀 | 兩標的同一變體都符合「有生命跡象」 | 寬鬆解讀（各標的任一變體）MNQ / MYM "
      "| 達到使用者標準的試驗 |")
    A("|---|---|---|---|---|")
    for fam, v in verdicts.items():
        A(f"| {fam} | **{v['verdict']}** | {', '.join(v['strict_variants']) or '無'} | "
          f"{', '.join(v['loose_life_MNQ']) or '無'} / {', '.join(v['loose_life_MYM']) or '無'} | "
          f"{', '.join(v['user_candidates']) or '無'} |")
    p4 = mby.get("P4_MNQ_base", {})
    A("| P4 | 引擎校準錨點，不列入判讀 | – | – | – |")
    A("")
    A(f"- 全域「沒有生命跡象」條件（P1–P3 全部 24 個試驗都是平均淨 R ≤ 0 或 t < 1）："
      f"**{'成立' if global_no_life else '不成立'}**。")
    A(f"- P4（MNQ）：{p4.get('n_trades', 0)} 筆，勝率 {fmt(p4.get('win_rate'))}，平均淨 R {fmt(p4.get('mean_r'))}，"
      f"t {fmt(p4.get('t_day'), 2)}（只用來看引擎與數據是否合理）。")
    core = {k: v for k, v in mby.items() if not k.startswith("P4_") and v.get("n_trades", 0) > 0}
    n_pos = sum(1 for v in core.values() if v["mean_r"] > 0)
    best = max(core, key=lambda k: core[k]["t_day"])
    A(f"- P1–P3 的 24 個試驗中，平均淨 R > 0 的有 {n_pos} 個；最大 t＝{fmt(core[best]['t_day'], 2)}"
      f"（{best}，平均淨 R {fmt(core[best]['mean_r'])}、勝率 {fmt(core[best]['win_rate'])}）；"
      f"勝率 ≥ 60% 的試驗：{', '.join(k for k, v in core.items() if v['win_rate'] >= 0.60) or '無'}。")
    neg = [k for k, v in core.items() if v["t_day"] <= -2.0]
    if neg:
        neg_txt = ", ".join(f"{k}（t {fmt(core[k]['t_day'], 2)}）" for k in neg)
        A(f"- t ≤ −2 的試驗：{neg_txt}。"
          "這是看到結果後的觀察；把方向翻過來是**新的假說**，必須另外事先登記並計入試驗數，"
          "不能把這裡的負 t 直接當成反向策略的證據。")
    A("")

    # trials table
    A("## 2. 各試驗指標")
    A("")
    A("勝＝淨損益 > 0；R＝淨損益 ÷（口數 × 停損距離 $）；t＝以交易日加總 R 後的 t 值；PF 以淨美元計；"
      "DD＝累積 R 最大回撤；+1tick＝每邊再加 1 tick 成本後的平均淨 R；p_geo＝停損 ÷（停利＋停損）。")
    A("")
    A("| 試驗 | 筆數 | 每年 | 勝率 | p_geo | 平均淨R | 平均淨$ | t | PF | DD(R) | 正年數 | +1tick R |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for tr, _df, _diag in results:
        m = mby[tr["trial_id"]]
        if m["n_trades"] == 0:
            A(f"| {tr['trial_id']} | 0 | 0 | – | – | – | – | – | – | – | – | – |")
            continue
        A(f"| {tr['trial_id']} | {m['n_trades']} | {m['trades_per_year']:.1f} | {fmt(m['win_rate'])} | "
          f"{fmt(m['p_geo'])} | {fmt(m['mean_r'])} | {fmt(m['mean_net_usd'], 1)} | {fmt(m['t_day'], 2)} | "
          f"{fmt(m['profit_factor'], 2)} | {fmt(m['max_dd_r'], 1)} | {m['n_pos_years']}/5 | "
          f"{fmt(m['mean_r_extra1tick'])} |")
    A("")
    A("### 2.1 逐年平均淨 R（括號內為筆數）")
    A("")
    A("| 試驗 | " + " | ".join(str(y) for y in YEARS) + " |")
    A("|---|" + "---:|" * len(YEARS))
    for tr, _df, _diag in results:
        m = mby[tr["trial_id"]]
        cells = []
        for y in YEARS:
            cells.append(f"{fmt(m.get(f'mean_r_{y}'))} ({m.get(f'n_{y}', 0)})" if m["n_trades"] else "–")
        A(f"| {tr['trial_id']} | " + " | ".join(cells) + " |")
    A("")
    A("### 2.2 出場原因與訊號診斷")
    A("")
    A("| 試驗 | 停損 | 跳空停損 | 停利 | 時間 | 時間(前收) | 訊號 | 缺 bar | 無前收/換月 | 非當晚 session | "
      "次 session 排除 | 無進場 bar | 停損無效 | 停利無效 | 風險過大 |")
    A("|---|" + "---:|" * 14)
    for tr, _df, diag in results:
        m = mby[tr["trial_id"]]
        ex = [m.get(f"exit_{r}", 0) for r in ["stop", "stop_gap", "target", "time", "time_prev_close"]]
        dg = [diag[k] for k in DIAG_KEYS]
        A(f"| {tr['trial_id']} | " + " | ".join(str(x) for x in ex + dg) + " |")
    A("")
    A("「缺 bar」「無前收/換月」＝因資料不足（缺 09:30／09:59／15:30／15:59 bar、前一 session 被排除或換月）"
      "而無法判斷訊號的 session 數；「訊號」＝通過門檻的 session 數；其後各欄＝訊號成立但未成交的數量"
      "（定義見第 5 節）。")
    A("")

    # pooled
    A("## 3. 家族彙總（變體與標的合併；同一天會重複計入，只供描述，不作檢定）")
    A("")
    A("成本前 R＝把手續費與名目滑價（進場 1 tick、非停利出場 1 tick）加回後的平均 R，"
      "只用來區分「沒有毛優勢」與「被成本吃掉」。")
    A("")
    A("| 範圍 | 筆數 | 勝率 | p_geo | 平均淨R | 成本前R | 平均淨$ | t（日加總） | PF | 正年數 | +1tick R |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for key in ["P1", "P1_MNQ", "P1_MYM", "P2", "P2_MNQ", "P2_MYM", "P3", "P3_MNQ", "P3_MYM", "P4"]:
        m = pooled[key]
        if m.get("n_trades", 0) == 0:
            A(f"| {key} | 0 | – | – | – | – | – | – | – | – | – |")
            continue
        A(f"| {key} | {m['n_trades']} | {fmt(m['win_rate'])} | {fmt(m['p_geo'])} | {fmt(m['mean_r'])} | "
          f"{fmt(m.get('mean_r_precost'))} | {fmt(m['mean_net_usd'], 1)} | {fmt(m['t_day'], 2)} | "
          f"{fmt(m['profit_factor'], 2)} | {m['n_pos_years']}/5 | {fmt(m['mean_r_extra1tick'])} |")
    A("")

    # sanity
    A("## 4. 合理性檢查")
    A("")
    A("### 4.1 每個標的、每年使用的 session 數")
    A("")
    A("| 標的 | 年 | 載入 session | 排除（清單） | 排除（RTH bar < 370） | 可交易（有效且有 ATR_d） |")
    A("|---|---:|---:|---:|---:|---:|")
    for r in stab:
        A(f"| {r['root']} | {r['year']} | {r['sessions_loaded']} | {r['excluded_listed']} | "
          f"{r['excluded_rth_lt_370']} | {r['tradable']} |")
    A("")
    max_sd = max(int(sess[r]["sd"].max()) for r in ROOTS)
    max_tr = max((df["session_date"].max() for _, df, _ in results if len(df)), default="–")
    A(f"- 載入數據的最大 session_date：**{d2s(max_sd)}**；所有交易的最大 session_date：**{max_tr}**"
      f"（皆 ≤ 2023-12-31）。程式內有 `assert` 保證。")
    for root in ROOTS:
        b, S = data[root], sess[root]
        A(f"- {root}：{len(b['o']):,} 根 1 分鐘 bar，session {d2s(S['sd'][0])}～{d2s(S['sd'][-1])}。"
          f"分塊讀取（每塊 5 萬列），讀到第一個含 2023-12-31 之後資料的分塊即停止；該分塊中 "
          f"{b['n_discarded_after_end']:,} 列在解析時間後立即丟棄、未進入任何計算。")
    A("- 引擎自測（`--selftest`，合成 bar）：停利需超過 1 tick、同 bar 雙觸算停損、跳空停損用開盤再差 1 tick、"
      "進場 bar 內檢查停損、時間出場開盤加滑價、口數公式與上限，全部通過。")
    ce, cs = checks["engine"], checks["signals"]
    A(f"- 獨立重算（`crosscheck_engine`，與主引擎不同寫法的逐 bar 迴圈）：{ce['n']:,} 筆交易的出場價、出場原因、口數、"
      f"淨損益與 R，不一致 **{ce['mismatch']}** 筆。")
    A(f"- 獨立重算訊號（`crosscheck_signals`，以 pandas 依紐約時間字串重建 session、ATR_d、缺口與 10:00 延伸）："
      f"P1／P2 共 {cs['n_trials']} 個試驗，訊號日集合（含未成交訊號數＝停損／停利無效＋風險過大＋無進場 bar）"
      f"不一致 **{cs['mismatch']}** 個。")
    p4m = pooled["P4"]
    near0 = abs(p4m.get("mean_r_precost", float("nan"))) < 0.05
    A(f"- P4 錨點：平均淨 R {fmt(p4m.get('mean_r'))}、成本前 R {fmt(p4m.get('mean_r_precost'))}"
      + ("——成本前接近 0、淨值約等於負的成本，數量級合理（但也表示文獻中的收盤動能在 2019–2023 MNQ 上沒有出現）。"
         if near0 else "——成本前 R 明顯偏離 0，需另外檢查。"))
    A("")
    A("### 4.2 抽查 3 筆交易（bar 為原始價，時間為紐約時間，bar 時間＝開始時間）")
    A("")
    for n_ex, (tr, t) in enumerate(pick_examples(results), 1):
        b, S = data[tr["root"]], sess[tr["root"]]
        si = int(np.searchsorted(S["sd"], date2int(dt.date.fromisoformat(t["session_date"]))))
        lo, hi = S["lo"][si], S["hi"][si]
        A(f"**例 {n_ex}：{tr['trial_id']}，session {t['session_date']}，出場原因 {t['exit_reason']}**")
        A("")
        A("```")
        A("進場附近：")
        L.extend(bars_window(b, lo, hi, int(t["_sig_i"]) - 1, int(t["_entry_i"]) + 2))
        A("出場附近：")
        L.extend(bars_window(b, lo, hi, int(t["_exit_i"]) - 2, int(t["_exit_i"]) + 1))
        A("```")
        L.extend(explain_fill(tr, t, b))
        A("")

    A("## 5. 偏差／詮釋（規格有歧義處，一律採較保守的合理解讀；看到結果前決定，未依結果調整）")
    A("")
    for line in DEVIATIONS:
        A(f"- {line}")
    A("")
    A("## 6. 注意事項")
    A("")
    for line in CAVEATS:
        A(f"- {line}")
    A("")
    (HERE / "REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"wrote {HERE / 'REPORT.md'}")


DEVIATIONS = [
    "**口數**：照任務說明，分母＝停損 tick × tick_value＋手續費 $1.22＋2 tick 預期滑價"
    "（＝SPEC 5 成本 v1 的「來回成本／口」）；"
    "另套用 `config/execution.yaml` 的 `max_contracts: 50` 上限（SPEC 5）。qty < 1 不交易（「風險過大」欄）。",
    "**ATR_d**：前 14 個**有效** session（未被排除）的 RTH（09:30–15:59 開始的 bar）高低差平均，不含當天；"
    "資料前 14 個 session 沒有 ATR_d，不交易。被排除的 session 不進 ATR 歷史。",
    "**排除**：清單日與 RTH bar < 370 的 session 不交易。P2／P4 的「前一日 15:59 收盤」取資料中緊鄰的前一個 session，"
    "若它被排除或沒有 15:59 bar 就跳過；P3 要求訊號日與隔夜 session 都有效。",
    "**換月**：若前一日 15:59 bar 與今天參考 bar（09:30／15:30）是不同合約（季度換月在 session 開盤切換），"
    "P2／P4 跳過該日——原始價的跳空會混入價差；任務要求一律用原始價，所以不用調整價補正（「無前收/換月」欄）。",
    "**價位取整**：停損／停利價取到 tick 格，一律**遠離進場價**（停損不會變緊、停利不會變近）。",
    "**停利在錯邊**：若停利價沒有比進場成交價有利至少 1 tick"
    "（例如 P1 的 VWAP 在進場價另一側、P2 在第一分鐘已回補過目標），"
    "該筆不交易（「停利無效」欄）。停損同理（「停損無效」欄）。",
    "**P1**：訊號 bar＝09:59 開始的 bar；RTH 開盤價＝09:30 bar 開盤"
    "（無此 bar 則跳過）；極值與 VWAP 用 09:30–09:59 的 bar；"
    "VWAP＝Σ(HLC3 × 成交量)／Σ成交量；中點＝(09:30 開盤＋09:59 收盤)/2。",
    "**P2**：缺口以點數計＝09:30 開盤 − 前一日 15:59 收盤；停損＝進場成交價往缺口方向 1.0 × |缺口|；"
    "停利 50%＝09:30 開盤 − 0.5 × 缺口，100%＝前一日收盤。時間出場 11:30 ET。",
    "**P3**：「當晚 18:00 新 session」解讀為**同一晚開盤**的下一個 session（第一根 bar 在午夜前）；"
    "週五與假日前沒有當晚 session 的訊號不交易（不跨週末）。訊號 bar＝新 session 第一根存在的 bar，下一根開盤進場。"
    "出場用的 ATR_d 與訊號判斷相同（訊號日之前 14 個有效 session，不含訊號日）。出場 (a) 沒有停利，p_geo 不適用。",
    "**P4**：訊號 bar＝15:30 開始的 bar（與規格「15:31 開盤進場」一致）；s = 0 不交易；"
    "災難停損距離＝前 14 個有效 session 中 15:30–15:49 開始的 bar 的高低差平均。",
    "**時間出場（09:25／11:30／15:50）**：照任務說明在該分鐘開始的 bar **開盤**出場並加 1 tick 滑價"
    "（SPEC 6.5 的「收盤」"
    "是針對持有分鐘數；這裡都是鐘點出場）。該開盤若已越過停損＝以開盤再差 1 tick 出場（同價），若已越過停利 1 tick 以上"
    "＝成交於停利價（不給價格改善，較保守）。若該分鐘沒有 bar，用之前最後一根的收盤再差 1 tick（SPEC 6.6）。",
    "**停損觸及**＝low ≤ 停損（做多）／high ≥ 停損（做空）；"
    "停利需 high ≥ 停利＋1 tick（做多）；跳空越過停利也只成交於停利價。",
    "**+1 tick 成本**：每筆再扣 2 tick × tick_value × 口數，口數與交易集合不變。",
    "**t 值**：每個 session_date（進場所屬 session）的 R 加總，對有交易的日子算 mean ÷ (sd/√n)；沒有交易的日子不補 0。",
    "**每年筆數**＝筆數 ÷ 4.66 年（2019-05-06～2023-12-31）；"
    "**正年數**＝2019–2023 中平均 R > 0 的年數（無交易的年份算非正）。",
    "**判讀**：「兩個標的都」嚴格解讀為**同一變體**在 MNQ 與 MYM 都達標；寬鬆解讀（各標的任一變體）另列。"
    "「沒有生命跡象」逐家族套用（家族內全部試驗都是平均淨 R ≤ 0 或 t < 1），另報全域版本。"
    "「達到使用者標準的候選」逐試驗套用（勝率 ≥ 65%、平均淨 R ≥ 0.20、t ≥ 2）。",
    "**session_date**：紐約時間"
    "（tz 轉換處理夏令時間）＋6 小時後的日期。15:40 ET 起不新進場；進場 bar 必須早於出場時刻。",
    "**資料讀取揭露**：寫程式前檢查檔案格式時，有一個 `grep|awk` 抽樣指令把 MNQ 檔案中 2 根 2025-01-09、2026-02-26 的"
    "原始 bar（只有價格）印到終端機。沒有任何策略或績效資訊，也未用於本測試；為透明起見記錄於此。",
    "**帳本與程式版本**：`pilot_ledger.jsonl` 的 25 行是第一次正式執行寫入的（`code_sha256` 為當時版本）。"
    "之後只在 `pilot.py` 增加報告用的獨立交叉檢查、成本前 R 與說明文字，重跑後 `trials.csv` 與 `trades/` 位元相同，"
    "帳本以「試驗＋指標雜湊」去重，未重複寫入。",
    "**狀態文件**：`docs/STATUS.md` 目前寫「T-103／T-107／T-108 完成前不跑策略回測」；"
    "本先導測試是主 session 依使用者指示"
    "另行事先登記的例外，結果不得當作正式評估。",
]

CAVEATS = [
    "**樣本小**：每個試驗只有 4.66 年 DEV 數據，多數試驗數十到數百筆；逐年估計雜訊很大。",
    "**只是 DEV 探索**：沒有樣本外（V／H 未讀），也沒有 T-107 的 K0 引擎校準；結果只能決定「值不值得做大」。",
    "**多重檢定**：25 個試驗（含 2 個標的 × 多個變體，彼此高度相關）；單一試驗 t ≈ 2 在 25 次嘗試下很可能是偶然，"
    "Bonferroni 約需 t ≈ 3.0。全部試驗已記入帳本，之後的檢定必須計入。",
    "**成本是近似值**：手續費用 $1.22／口來回、每邊 1 tick 滑價的固定假設；沒有用 TBBO 校準（T-104），"
    "開盤、收盤、夜盤與大波動時的實際滑價可能更大（+1 tick 欄位只是粗略敏感度）。",
    "**成交模型**：1 分鐘 bar 無法知道 bar 內順序；同 bar 雙觸算停損、停利需超過 1 tick，已偏保守，但跳空與流動性"
    "（特別是 2019 年的 MNQ／MYM 夜盤）仍可能與實際不同。",
    "**數據**：使用 Drive 備份的 TradingView 官方換月 B-ADJ 檔還原成原始價；換月日的 P2／P4 跳過；"
    "沒有處理 Databento 品質旗標以外的其他缺陷。",
]


def main(args) -> None:
    data, sess, stab, results = run_all(check_only=args.check)
    if args.check:
        return
    write_outputs(data, sess, stab, results, write_ledger=not args.no_ledger)
    tdf = pd.read_csv(HERE / "trials.csv")
    cols = ["trial_id", "n_trades", "trades_per_year", "win_rate", "mean_r", "t_day"]
    print(tdf[cols].to_string(index=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-ledger", action="store_true", help="do not append to pilot_ledger.jsonl")
    ap.add_argument("--selftest", action="store_true", help="only run the synthetic fill-engine self-test")
    ap.add_argument("--check", action="store_true", help="load data and print signal diagnostics only")
    cli = ap.parse_args()
    selftest()
    if not cli.selftest:
        main(cli)
