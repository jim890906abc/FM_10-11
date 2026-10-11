"""Legacy three: cost sensitivity, EIA-window share, excluded-session (roll/holiday) effect, exit mix. Uses saved adj trade CSVs. Read-only."""
import json, math
import pandas as pd, numpy as np
D = "/home/test/Codex/factor_minier/data/official/MCL/mcl_tv_official_badj_close2close_20210712_20260630_ny1800_v3_quality_v1/"
ts = pd.to_datetime(pd.read_csv(D + "MCL_tv_official_badj_15min_bars.csv", usecols=["ts_event"]).ts_event, utc=True)
ny = ts.dt.tz_convert("America/New_York")
q = pd.read_csv(D + "mcl_calendar_quality_flags.csv", usecols=["session_date", "strict_eligible_vendor_safe", "roll_date", "roll_adjacent", "holiday_or_half_day"])
cal = set(q[q.strict_eligible_vendor_safe].session_date); roll = set(q[q.roll_date | q.roll_adjacent].session_date)
def st(t, col="r"):
    if len(t) == 0: return dict(n=0)
    x = t[col]; return dict(n=int(len(t)), avgR=round(float(x.mean()), 3), sumR=round(float(x.sum()), 1), t=round(float(x.mean() / x.std() * math.sqrt(len(x))), 2) if len(x) > 2 else None)
out = {}
for sid in ("RVM2305", "ECF7304", "EVL7205"):
    t = pd.read_csv(f"/home/test/Codex/claude_quant_audit/strategy_review_20261011/scripts/{sid}_adj_trades.csv")
    sig = ny.iloc[t.i.to_numpy()].reset_index(drop=True)
    t["dow"] = sig.dt.dayofweek.to_numpy(); t["hm"] = (sig.dt.hour * 60 + sig.dt.minute).to_numpy()
    t["eia"] = (t.dow == 2) & (t.hm >= 600) & (t.hm <= 645)  # Wed signal bars starting 10:00-10:45 ET
    t["in_cal"] = t.session.isin(cal); t["roll"] = t.session.isin(roll)
    # extra +1 tick/side ($2/contract RT) ; extra +$1/contract RT commission
    t["r_x1"] = (t.pnl - 2.0 * t.qty) / t.risk
    t["r_x2"] = (t.pnl - 4.0 * t.qty) / t.risk
    o = dict(base=st(t), plus1tick_side=st(t, "r_x1"), plus2tick_side=st(t, "r_x2"),
             qty_med=float(t.qty.median()), cost_per_trade_R_1tick=round(float((2.0 * t.qty / t.risk).mean()), 4),
             eia_window=st(t[t.eia]), non_eia=st(t[~t.eia]), in_calendar=st(t[t.in_cal]), excluded_sessions=st(t[~t.in_cal]),
             roll_or_adjacent=st(t[t.roll]), by_dow={int(k): st(g) for k, g in t.groupby("dow")},
             by_signal_hour={int(k): st(g) for k, g in t.groupby(t.hm // 60)})
    # leave-best-year-out and top-10-trade dependence
    yr = t.groupby(t.session.str[:4]).r.sum(); o["sumR_ex_best_year"] = round(float(t.r.sum() - yr.max()), 1); o["best_year"] = yr.idxmax()
    o["sumR_ex_top10_trades"] = round(float(t.r.sum() - t.r.nlargest(10).sum()), 1)
    out[sid] = o
    print(sid, json.dumps({k: v for k, v in o.items() if k not in ("by_dow", "by_signal_hour")}))
    print("  dow", o["by_dow"]); print("  hour", o["by_signal_hour"])
json.dump(out, open("/home/test/Codex/claude_quant_audit/strategy_review_20261011/scripts/mcl_v2/legacy_extra_out.json", "w"), indent=1)
