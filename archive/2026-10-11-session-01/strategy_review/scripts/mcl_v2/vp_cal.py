"""Volume-pulse: reconcile with bundle baseline (calendar-only), excluded-session effect, hour split, qty/costs. Read-only."""
import sys, json
sys.path.insert(0, "/home/test/Codex/claude_quant_audit/strategy_review_20261011/scripts")
import pandas as pd, numpy as np
import replicate_volume_pulse as vp
import replicate_legacy as r
B = "/home/test/Codex/factor_minier_strategy_validation/runs/prompt-first-batch-20260824/prompt-mcl-5m-volume-pulse-followthrough/bundle/artifacts/"
cal = set(pd.read_csv(B + "session_calendar/session-calendar.csv").session_date)
out = {"raw_signals_bt": len(vp.ev_bt), "raw_signals_livefloor": len(vp.ev_live)}
def st(t):
    s = r.stats(t)
    if len(t):
        s["by_year"] = {y: (int(g.shape[0]), round(float(g.r.mean()), 3)) for y, g in t.groupby(t.session.str[:4])}
    return s
ev_in = [e for e in vp.ev_bt if vp.S[e[0]] in cal]; ev_out = [e for e in vp.ev_bt if vp.S[e[0]] not in cal]
t_in = vp.simulate(ev_in, 1.5, 12, 0.5, 1, False, False, None)
t_out = vp.simulate(ev_out, 1.5, 12, 0.5, 1, False, False, None)
out["bt_calendar_only"] = st(t_in); out["bt_excluded_sessions_only"] = st(t_out)
out["bt_calendar_qty"] = dict(med=float(t_in.qty.median()), p90=float(t_in.qty.quantile(.9)), share_gt15=round(float((t_in.qty > 15).mean()), 3))
t_in["rth"] = (t_in.hour >= 9) & (t_in.hour < 15)
out["bt_calendar_by_rth"] = {str(k): r.stats(g) for k, g in t_in.groupby("rth")}
t_cap = vp.simulate(ev_in, 1.5, 12, 0.5, 1, False, False, 15)
out["bt_calendar_cap15"] = r.stats(t_cap)
t_c2 = vp.simulate(ev_in, 1.5, 12, 0.5, 2, False, False, None)
out["bt_calendar_2tick"] = r.stats(t_c2)
t_c3 = vp.simulate(ev_in, 1.5, 12, 1.0, 2, False, False, None)
out["bt_calendar_2tick_comm1"] = r.stats(t_c3)
evl_in = [e for e in vp.ev_live if vp.S[e[0]] in cal]
out["live_like_calendar_only"] = st(vp.simulate(evl_in, 1.5, 12, 0.5, 1, True, False, 15))
out["live_like_all_sessions"] = st(vp.simulate(vp.ev_live, 1.5, 12, 0.5, 1, True, False, 15))
# compare to bundle baseline
bt = pd.read_csv(B + "baseline_trades/baseline-trades.csv")
out["bundle_baseline"] = dict(n=len(bt), pnl=float(bt.pnl_usd.sum()), avgR=round(float(bt.net_r.mean()), 3), qty_med=float(bt.quantity.median()), qty_max=int(bt.quantity.max()), share_qty_gt15=round(float((bt.quantity > 15).mean()), 3))
h = pd.to_datetime(bt.signal_ts, utc=True).dt.tz_convert("America/New_York").dt.hour
bt["rth"] = (h >= 9) & (h < 15)
out["bundle_baseline_by_rth"] = {str(k): dict(n=int(len(g)), avgR=round(float(g.net_r.mean()), 3), sumR=round(float(g.net_r.sum()), 1)) for k, g in bt.groupby("rth")}
# extra cost: +1 tick/side and +0.5/side commission => per contract $3 per RT
bt["r_x"] = (bt.pnl_usd - 3.0 * bt.quantity) / bt.initial_risk_usd
out["bundle_baseline_extra_cost_1tick_0.5comm"] = dict(avgR=round(float(bt.r_x.mean()), 3), sumR=round(float(bt.r_x.sum()), 1))
print(json.dumps(out, indent=1, default=str))
json.dump(out, open("/home/test/Codex/claude_quant_audit/strategy_review_20261011/scripts/mcl_v2/vp_cal_out.json", "w"), indent=1, default=str)
