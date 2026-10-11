"""Read-only replication of mcl.volume_pulse_followthrough.v2 on 5m MCL (adjusted) with backtest vs live-like floors."""
import sys, math, json
import numpy as np, pandas as pd
sys.path.insert(0, "/home/test/Codex/claude_quant_audit/strategy_review_20261011/scripts")
import replicate_legacy as r

DATA = r.DATA
df = pd.read_csv(DATA + "MCL_tv_official_badj_5min_bars.csv", usecols=["ts_event", "open", "high", "low", "close", "volume"])
ts = pd.to_datetime(df.ts_event, utc=True); ny = ts.dt.tz_convert("America/New_York")
sess = ny.dt.normalize(); sess = sess.where(ny.dt.hour < 18, sess + pd.Timedelta(days=1))
df["session_id"] = sess.dt.strftime("%Y-%m-%d"); df["ny_min"] = ny.dt.hour * 60 + ny.dt.minute; df["ts"] = ts
seg = pd.read_csv(DATA + "segment_offsets.csv"); seg["start"] = pd.to_datetime(seg.active_start_timestamp_utc, utc=True)
m = pd.merge_asof(df[["ts"]].reset_index(), seg.sort_values("start")[["start", "tv_official_badj_offset"]], left_on="ts", right_on="start")
df["offset"] = m.sort_values("index")["tv_official_badj_offset"].to_numpy()
O, H, L, C, V = (df[c].to_numpy() for c in ("open", "high", "low", "close", "volume"))
S = df.session_id.to_numpy(); TS = df.ts.to_numpy(); NM = df.ny_min.to_numpy(); RAW = C - df.offset.to_numpy()
n = len(df); step5 = np.timedelta64(5, "m")


def signals(floor_ref):
    hist = []; ev = []
    for i in range(n):
        if i == 0 or TS[i] - TS[i - 1] != step5 or S[i] != S[i - 1]:
            hist = []
        res = None
        if len(hist) >= 8:
            h = hist[-8:]; pulse = h[-1]
            base = sum(V[k] for k in h[:-1]) / 7.0
            scale = sum(H[k] - L[k] for k in h) / 8.0
            mv = C[pulse] - O[pulse]
            body_ok = abs(C[i] - O[i]) >= (H[i] - L[i]) * 0.4 - 1e-12
            if scale > 0 and base > 0 and body_ok and V[pulse] >= base * 4.0:
                stp = scale * 0.3
                ref = C[i] if floor_ref == "adj" else RAW[i]
                if mv > 0 and C[i] > H[pulse] + stp + 1e-12:
                    if C[i] - L[i] >= ref * 0.0045 - 1e-12: res = (i, "long", float(L[i]), round(float(C[i]), 2))
                elif mv < 0 and C[i] < L[pulse] - stp - 1e-12:
                    if H[i] - C[i] >= ref * 0.0045 - 1e-12: res = (i, "short", float(H[i]), round(float(C[i]), 2))
        if res is None:
            hist.append(i); hist = hist[-8:]
        else:
            ev.append(res)
    return ev


def simulate(ev, R, hold, comm, slip_ticks, live_floor, rth_only=False, cap=None):
    trades = []; last_exit = -1
    for (i, d, stop_raw, sc) in ev:
        if rth_only and not (540 <= NM[i] < 870): continue
        j = i + 1
        if j <= last_exit: continue
        if j >= n or S[j] != S[i] or TS[j] - TS[i] != step5: continue
        if 945 <= NM[j] < 1080: continue
        sl = slip_ticks * 0.01
        if d == "long":
            entry = r.tick_round(round(O[j], 2) + sl, "ceil"); stop = r.tick_round(stop_raw, "floor")
            if stop >= entry: continue
        else:
            entry = r.tick_round(round(O[j], 2) - sl, "floor"); stop = r.tick_round(stop_raw, "ceil")
            if stop <= entry: continue
        if live_floor and abs(entry - stop) < 0.005 * RAW[i]: continue
        worst = stop - sl if d == "long" else stop + sl
        rpc = abs(entry - worst) * 100 + 2 * comm
        qty = math.floor(500 / rpc)
        if cap: qty = min(qty, cap)
        if qty < 1: continue
        need = (R * rpc + 2 * comm) / 100
        tgt = r.tick_round(entry + need + sl, "ceil") if d == "long" else r.tick_round(entry - need - sl, "floor")
        held = 0; reason = None; k = j
        while k < n and S[k] == S[j]:
            held += 1
            o, h, l, c = round(O[k], 2), round(H[k], 2), round(L[k], 2), round(C[k], 2)
            hs = l <= stop if d == "long" else h >= stop
            ht = h >= tgt if d == "long" else l <= tgt
            ff = NM[k] < 945 <= NM[k] + 5
            fx = (lambda p: r.tick_round(p - sl, "floor")) if d == "long" else (lambda p: r.tick_round(p + sl, "ceil"))
            if hs: px = fx(min(stop, o) if d == "long" else max(stop, o)); reason = "stop"
            elif ht: px = fx(tgt); reason = "target"
            elif ff: px = fx(c); reason = "force_flat"
            elif held >= hold: px = fx(c); reason = "max_hold"
            elif k + 1 >= n or S[k + 1] != S[j]: px = fx(c); reason = "session_end"
            elif TS[k + 1] - TS[k] != step5: reason = "gap"; break
            if reason: break
            k += 1
        if reason in (None, "gap"): continue
        pts = px - entry if d == "long" else entry - px
        pnl = pts * qty * 100 - 2 * qty * comm
        trades.append(dict(session=S[i], hour=int(NM[i] // 60), dir=d, qty=qty, pnl=pnl, r=pnl / (rpc * qty), reason=reason))
        last_exit = k
    return pd.DataFrame(trades)


out = {}
ev_bt = signals("adj"); ev_live = signals("raw")
print("raw signals: bt-floor", len(ev_bt), "live-floor(0.45% raw)", len(ev_live))
cases = {
    "bt_replica(adj floor, $0.5/side, 1tick)": (ev_bt, 1.5, 12, 0.5, 1, False, False, None),
    "bt + 2tick slip/side": (ev_bt, 1.5, 12, 0.5, 2, False, False, None),
    "bt RTH-only(09:00-14:30 signal)": (ev_bt, 1.5, 12, 0.5, 1, False, True, None),
    "live-like (0.45% raw adapter + 0.5% raw exec floor, cap15)": (ev_live, 1.5, 12, 0.5, 1, True, False, 15),
    "live-like + 2tick slip/side": (ev_live, 1.5, 12, 0.5, 2, True, False, 15),
}
for k, a in cases.items():
    t = simulate(*a)
    t["year"] = t.session.str[:4]
    s = r.stats(t); s["by_year"] = {y: (g.shape[0], round(g.r.mean(), 3)) for y, g in t.groupby("year")}
    s["rth_share"] = round(float(((t.hour >= 9) & (t.hour < 15)).mean()), 2)
    out[k] = s
    print(k, json.dumps(s, default=str), flush=True)
json.dump(out, open("/home/test/Codex/claude_quant_audit/strategy_review_20261011/scripts/replicate_volume_pulse_out.json", "w"), indent=1, default=str)

if len(sys.argv) > 1 and sys.argv[1] == "diff":
    bt = pd.read_csv("/home/test/Codex/factor_minier_strategy_validation/runs/prompt-first-batch-20260824/prompt-mcl-5m-volume-pulse-followthrough/bundle/artifacts/baseline_trades/baseline-trades.csv")
    btset = set(pd.to_datetime(bt.signal_ts, utc=True).dt.tz_convert("UTC").astype(str))
    # signal_ts in baseline = signal bar close?  compare both conventions
    sig_start = {str(pd.Timestamp(TS[i]).tz_localize("UTC") if pd.Timestamp(TS[i]).tzinfo is None else pd.Timestamp(TS[i])): (i, d, sp, sc) for i, d, sp, sc in ev_bt}
    sig_end = {str((pd.Timestamp(TS[i]).tz_localize("UTC") if pd.Timestamp(TS[i]).tzinfo is None else pd.Timestamp(TS[i])) + pd.Timedelta(minutes=5)): (i, d, sp, sc) for i, d, sp, sc in ev_bt}
    print("baseline signal_ts matched as bar-start:", len(btset & set(sig_start)), "as bar-end:", len(btset & set(sig_end)))
    # examine entry-based floor hypothesis
    keyset = sig_start if len(btset & set(sig_start)) > len(btset & set(sig_end)) else sig_end
    rows = []
    for k, (i, d, sp, sc) in keyset.items():
        j = i + 1
        if j >= n: continue
        entry = round(O[j], 2) + (0.01 if d == "long" else -0.01)
        dist_entry = (entry - sp) if d == "long" else (sp - entry)
        rows.append(dict(k=k, in_bt=k in btset, dist_close=abs(sc - sp), dist_entry=dist_entry, ratio_entry=dist_entry / sc, nm=NM[i]))
    x = pd.DataFrame(rows)
    x["entry_floor_ok"] = x.ratio_entry >= 0.0045
    print(pd.crosstab(x.in_bt, x.entry_floor_ok))

if len(sys.argv) > 1 and sys.argv[1] == "diff2":
    bt = pd.read_csv("/home/test/Codex/factor_minier_strategy_validation/runs/prompt-first-batch-20260824/prompt-mcl-5m-volume-pulse-followthrough/bundle/artifacts/baseline_trades/baseline-trades.csv")
    btset = set(pd.to_datetime(bt.signal_ts, utc=True).astype(str))
    t = simulate(ev_bt, 1.5, 12, 0.5, 1, False, False, None)
    # rebuild index mapping
    took = []
    last_exit = -1
    for (i, d, sp, sc) in ev_bt:
        k = str(pd.Timestamp(TS[i]).tz_localize("UTC") if pd.Timestamp(TS[i]).tzinfo is None else pd.Timestamp(TS[i]))
        took.append(dict(k=k, i=i, in_bt=k in btset, nm=NM[i], sess=S[i], d=d, dist=abs(sc - sp), close=sc, raw=RAW[i]))
    x = pd.DataFrame(took)
    x["hour"] = x.nm // 60
    print(x.groupby("in_bt").agg(n=("i", "size"), med_dist=("dist", "median"), med_close=("close", "median")).to_string())
    print(pd.crosstab(x.hour, x.in_bt).T.to_string())
    print(x[~x.in_bt].head(15).to_string())

if len(sys.argv) > 1 and sys.argv[1] == "cal":
    cal = set(pd.read_csv("/home/test/Codex/factor_minier_strategy_validation/runs/prompt-first-batch-20260824/prompt-mcl-5m-volume-pulse-followthrough/bundle/artifacts/session_calendar/session-calendar.csv").session_date)
    ev_in = [e for e in ev_bt if S[e[0]] in cal]; ev_out = [e for e in ev_bt if S[e[0]] not in cal]
    for name, evs in (("calendar_only", ev_in), ("excluded_sessions_only", ev_out)):
        t = simulate(evs, 1.5, 12, 0.5, 1, False, False, None)
        print(name, "signals", len(evs), json.dumps(r.stats(t)))
    evl_in = [e for e in ev_live if S[e[0]] in cal]
    t = simulate(evl_in, 1.5, 12, 0.5, 1, True, False, 15)
    print("live-like floors, calendar_only", json.dumps(r.stats(t)))
