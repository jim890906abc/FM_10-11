"""Read-only replication of RVM2305 / ECF7304 / EVL7205 on adjusted vs raw (adj - offset) 15m MCL bars.

Execution mirrors factor_minier/tools/research_core/execution.py::_execute_one
(next-bar-open, 1 tick slip/side, $1/side commission, stop-first, 15:45 ET force-flat
at bar end, max-hold, integer-floor qty on $500, stop-floor reject vs signal close).
One position at a time per strategy.
"""
import importlib.util, math, sys, json
from datetime import timedelta
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
import pandas as pd
import numpy as np

DATA = "/home/test/Codex/factor_minier/data/official/MCL/mcl_tv_official_badj_close2close_20210712_20260630_ny1800_v3_quality_v1/"
BUILDERS = "/home/test/Codex/factor_minier/tools/research_scans/MCL/15m/legacy_revalidation_v1/builders/"
SPECS = {"RVM2305": (2.0, 24), "ECF7304": (1.5, 24), "EVL7205": (1.5, 96)}
TICK = 0.01
COMM = 1.0


def tick_round(p, mode):
    u = Decimal(str(float(p))) / Decimal("0.01")
    u = u.to_integral_value(rounding=ROUND_CEILING if mode == "ceil" else ROUND_FLOOR)
    return float(u * Decimal("0.01"))


def load_bars():
    df = pd.read_csv(DATA + "MCL_tv_official_badj_15min_bars.csv",
                     usecols=["ts_event", "open", "high", "low", "close", "volume"])
    ts = pd.to_datetime(df.ts_event, utc=True)
    ny = ts.dt.tz_convert("America/New_York")
    sess = ny.dt.normalize()
    sess = sess.where(ny.dt.hour < 18, sess + pd.Timedelta(days=1))
    df["session_id"] = sess.dt.strftime("%Y-%m-%d")
    df["ny_min"] = ny.dt.hour * 60 + ny.dt.minute
    df["ts"] = ts
    seg = pd.read_csv(DATA + "segment_offsets.csv")
    seg["start"] = pd.to_datetime(seg.active_start_timestamp_utc, utc=True)
    seg = seg.sort_values("start")
    m = pd.merge_asof(df[["ts"]].reset_index(), seg[["start", "tv_official_badj_offset"]],
                      left_on="ts", right_on="start", direction="backward")
    df["offset"] = m.sort_values("index")["tv_official_badj_offset"].to_numpy()
    # proportional (ratio) back-adjustment factor reconstructed from additive offsets
    off = df.offset.to_numpy(); raw = df.close.to_numpy() - off
    fac = np.ones(len(df)); cum = 1.0
    chg = np.nonzero(np.diff(off) != 0)[0]  # last bar index of each old segment
    seg_fac = {}
    for b in chg[::-1]:
        old_close = raw[b]; new_close = old_close - (off[b + 1] - off[b])
        cum *= new_close / old_close
        seg_fac[b] = cum
    # assign: bars up to and including b (back to previous change) get cumulative factor
    cur = 1.0; nxt = sorted(chg)
    fac_arr = np.ones(len(df)); start = 0
    for b in nxt:
        fac_arr[start:b + 1] = seg_fac[b]; start = b + 1
    df["ratio_fac"] = fac_arr
    return df


def load_builder(sid):
    spec = importlib.util.spec_from_file_location("b_" + sid, BUILDERS + sid + ".py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def gen_events(df, sid, mode):
    mod = load_builder(sid)
    ctx = {"instrument": {"symbol": "MCL", "tick_size": 0.01, "point_value": 100.0}}
    st = mod.initialize_state({}, ctx)
    sh = df.offset.to_numpy() if mode in ("raw", "ratio") else np.zeros(len(df))
    O = (df.open.to_numpy() - sh); H = (df.high.to_numpy() - sh)
    L = (df.low.to_numpy() - sh); C = (df.close.to_numpy() - sh)
    fac = df.ratio_fac.to_numpy() if mode == "ratio" else np.ones(len(df))
    fO, fH, fL, fC = O * fac, H * fac, L * fac, C * fac
    V = df.volume.to_numpy(); S = df.session_id.to_numpy()
    T = [t.isoformat() for t in df.ts]
    ev = []
    for i in range(len(df)):
        if mode == "ratio":
            bar = {"timestamp": T[i], "session_id": S[i], "open": float(fO[i]), "high": float(fH[i]),
                   "low": float(fL[i]), "close": float(fC[i]), "volume": float(V[i])}
        else:
            bar = {"timestamp": T[i], "session_id": S[i], "open": round(O[i], 2), "high": round(H[i], 2),
                   "low": round(L[i], 2), "close": round(C[i], 2), "volume": float(V[i])}
        st, e = mod.on_bar(st, bar, {}, ctx)
        if e is not None:
            ev.append((i, e["direction"], float(e["stop_price"]) / fac[i], round(C[i], 2)))
    return ev, O, H, L, C


def simulate(df, ev, O, H, L, C, target_r, max_hold, floor_pct, gate=True):
    S = df.session_id.to_numpy(); NM = df.ny_min.to_numpy(); TS = df.ts.to_numpy()
    n = len(df); step = np.timedelta64(15, "m")
    trades = []; rej = {}
    last_exit = -1
    for (i, d, stop_raw, sig_close) in ev:
        j = i + 1
        if gate and j <= last_exit:
            rej["slot"] = rej.get("slot", 0) + 1; continue
        if j >= n or S[j] != S[i] or TS[j] - TS[i] != step:
            rej["no_next"] = rej.get("no_next", 0) + 1; continue
        if 945 <= NM[j] < 1080:
            rej["cutoff"] = rej.get("cutoff", 0) + 1; continue
        if d == "long":
            entry = tick_round(round(O[j], 2) + TICK, "ceil"); stop = tick_round(stop_raw, "floor")
            if stop >= entry: rej["side"] = rej.get("side", 0) + 1; continue
        else:
            entry = tick_round(round(O[j], 2) - TICK, "floor"); stop = tick_round(stop_raw, "ceil")
            if stop <= entry: rej["side"] = rej.get("side", 0) + 1; continue
        if abs(entry - stop) + 1e-11 < abs(sig_close) * floor_pct:
            rej["floor"] = rej.get("floor", 0) + 1; continue
        worst = stop - TICK if d == "long" else stop + TICK
        rpc = abs(entry - worst) * 100 + 2 * COMM
        qty = math.floor(500 / rpc)
        if qty < 1: rej["qty"] = rej.get("qty", 0) + 1; continue
        need = (target_r * rpc + 2 * COMM) / 100
        tgt = tick_round(entry + need + TICK, "ceil") if d == "long" else tick_round(entry - need - TICK, "floor")
        held = 0; reason = None; k = j
        while k < n and S[k] == S[j]:
            held += 1
            o, h, l, c = round(O[k], 2), round(H[k], 2), round(L[k], 2), round(C[k], 2)
            hs = l <= stop if d == "long" else h >= stop
            ht = h >= tgt if d == "long" else l <= tgt
            ff = NM[k] < 945 <= NM[k] + 15
            if hs:
                trig = min(stop, o) if d == "long" else max(stop, o)
                px = tick_round(trig - TICK, "floor") if d == "long" else tick_round(trig + TICK, "ceil"); reason = "stop"
            elif ht:
                px = tick_round(tgt - TICK, "floor") if d == "long" else tick_round(tgt + TICK, "ceil"); reason = "target"
            elif ff:
                px = tick_round(c - TICK, "floor") if d == "long" else tick_round(c + TICK, "ceil"); reason = "force_flat"
            elif held >= max_hold:
                px = tick_round(c - TICK, "floor") if d == "long" else tick_round(c + TICK, "ceil"); reason = "max_hold"
            elif k + 1 >= n or S[k + 1] != S[j]:
                px = tick_round(c - TICK, "floor") if d == "long" else tick_round(c + TICK, "ceil"); reason = "session_end"
            elif TS[k + 1] - TS[k] != step:
                reason = "gap"; break
            if reason: break
            k += 1
        if reason in (None, "gap"):
            rej["gap"] = rej.get("gap", 0) + 1; continue
        pts = px - entry if d == "long" else entry - px
        pnl = pts * qty * 100 - 2 * qty * COMM
        trades.append(dict(i=i, session=S[i], dir=d, entry=entry, stop=stop, qty=qty, risk=rpc * qty,
                           pnl=pnl, r=pnl / (rpc * qty), reason=reason, held=held, stop_d=abs(entry - stop)))
        last_exit = k
    return pd.DataFrame(trades), rej


def stats(t):
    if len(t) == 0: return dict(n=0)
    w = t[t.pnl > 0].pnl.sum(); l = -t[t.pnl <= 0].pnl.sum()
    sd = t.r.std()
    return dict(n=len(t), avgR=round(t.r.mean(), 3), sumR=round(t.r.sum(), 1), win=round((t.r > 0).mean() * 100, 1),
                pf=round(w / l, 2) if l > 0 else None, t=round(t.r.mean() / sd * math.sqrt(len(t)), 2) if len(t) > 2 and sd > 0 else None,
                pnl=round(t.pnl.sum()))


def window(s):
    return "a<2021-09" if s < "2021-09-01" else "b_disc<2024" if s < "2024-01-01" else "c_val<2025-04" if s < "2025-04-01" else "d_conf"


if __name__ == "__main__":
    df = load_bars()
    out = {}
    for sid in sys.argv[1:]:
        R, mh = SPECS[sid]
        res = {}
        evsets = {}
        for mode in ("adj", "raw", "ratio"):
            ev, O, H, L, C = gen_events(df, sid, mode)
            evsets[mode] = set((i, d) for i, d, _, _ in ev)
            for fl in (0.0075, 0.005):
                t, rej = simulate(df, ev, O, H, L, C, R, mh, fl)
                key = f"{mode}_floor{fl}"
                if len(t):
                    t["year"] = t.session.str[:4]; t["win"] = t.session.map(window)
                res[key] = dict(raw_events=len(ev), all=stats(t), rej=rej,
                                by_year={y: stats(g) for y, g in t.groupby("year")} if len(t) else {},
                                by_window={y: stats(g) for y, g in t.groupby("win")} if len(t) else {},
                                by_dir={y: stats(g) for y, g in t.groupby("dir")} if len(t) else {},
                                by_reason={y: stats(g) for y, g in t.groupby("reason")} if len(t) else {},
                                stop_d_med=round(float(t.stop_d.median()), 3) if len(t) else None,
                                qty_med=float(t.qty.median()) if len(t) else None)
                if mode == "adj" and fl == 0.0075:
                    t.to_csv(f"/home/test/Codex/claude_quant_audit/strategy_review_20261011/scripts/{sid}_adj_trades.csv", index=False)
        a, b, c = evsets["adj"], evsets["raw"], evsets["ratio"]
        res["overlap"] = dict(adj=len(a), raw=len(b), common=len(a & b), jaccard=round(len(a & b) / max(1, len(a | b)), 3),
                              ratio=len(c), common_adj_ratio=len(a & c), jaccard_adj_ratio=round(len(a & c) / max(1, len(a | c)), 3))
        out[sid] = res
        print(sid, json.dumps({k: (v["all"] if isinstance(v, dict) and "all" in v else v) for k, v in res.items()}), flush=True)
    json.dump(out, open("/home/test/Codex/claude_quant_audit/strategy_review_20261011/scripts/replicate_legacy_out.json", "w"), indent=1, default=str)
