"""Unconditional / partial-condition baselines for the ECF/EVL/RVM exit geometry (read-only)."""
import sys, json, math
import numpy as np, pandas as pd
sys.path.insert(0, "/home/test/Codex/claude_quant_audit/strategy_review_20261011/scripts")
import replicate_legacy as r

df = r.load_bars()
O, H, L, C = df.open.to_numpy(), df.high.to_numpy(), df.low.to_numpy(), df.close.to_numpy()
raw_close = C - df.offset.to_numpy()
V = df.volume.to_numpy(); S = df.session_id.to_numpy(); NM = df.ny_min.to_numpy()
n = len(df)
atr = np.full(n, np.nan); seed = []; a = None
low16 = np.full(n, np.nan); high16 = np.full(n, np.nan)
effort = np.full(n, np.nan); rthb = np.zeros(n, int); cpos = np.zeros(n)
sess = None; rv = 0.0; rab = 0.0; rb = 0
for i in range(n):
    tr = H[i] - L[i]
    if i > 0:
        tr = max(tr, abs(H[i] - C[i - 1]), abs(L[i] - C[i - 1]))
    if a is None:
        seed.append(tr)
        if len(seed) == 14: a = sum(seed) / 14
    else:
        a = a + (tr - a) / 14
    atr[i] = a if a is not None else np.nan
    if i >= 16:
        low16[i] = L[i - 16:i].min(); high16[i] = H[i - 16:i].max()
    if S[i] != sess:
        sess = S[i]; rv = 0.0; rab = 0.0; rb = 0
    br = max(H[i] - L[i], 0.01)
    sb = max(-1, min(1, (C[i] - O[i]) / br)); cpos[i] = (C[i] - L[i]) / br
    if 540 <= NM[i] < 870:
        rb += 1; rv += V[i]; rab += abs(sb) * V[i]
    rthb[i] = rb
    effort[i] = rab / rv if rv else np.nan

base = (NM >= 540) & (NM < 840) & (rthb >= 4) & ~np.isnan(atr) & ~np.isnan(low16)
atr_pct_raw = atr / raw_close
atr_pct_adj = atr / C
sets = {
    "A_all_rth_long": base,
    "B_closepos_le_0.193": base & (cpos <= 0.193),
    "C_B+effort_band": base & (cpos <= 0.193) & (effort >= 0.146) & (effort <= 0.4012),
    "D_C+atrpct_raw_band(=ECF live)": base & (cpos <= 0.193) & (effort >= 0.146) & (effort <= 0.4012) & (atr_pct_raw >= 0.002) & (atr_pct_raw <= 0.0087),
    "B2_closepos_ge_0.8": base & (cpos >= 0.8),
}
out = {}
for R in (1.5, 2.0):
    for name, m in sets.items():
        idx = np.nonzero(m)[0]
        ev = [(int(i), "long", float(low16[i] - 0.1 * atr[i]), round(float(C[i]), 2)) for i in idx]
        # risk_fraction <= 6% on adj (as builders) ignored: negligible
        t, rej = r.simulate(df, ev, O, H, L, C, R, 24, 0.0075, gate=False)
        # floor measured on raw price (live-like): emulate by re-filter on raw close
        t2 = t[t.stop_d >= 0.0075 * raw_close[t.i.to_numpy()]] if len(t) else t
        t["year"] = t.session.str[:4]
        res = dict(adjfloor=r.stats(t), rawfloor=r.stats(t2))
        res["by_year_adjfloor"] = {y: (s["n"], s["avgR"]) for y, g in t.groupby("year") for s in [r.stats(g)]}
        out[f"R{R}_{name}"] = res
        print(f"R{R}_{name}", json.dumps(res), flush=True)
# short baseline for RVM geometry
m = base & ~np.isnan(high16)
idx = np.nonzero(m)[0]
ev = [(int(i), "short", float(high16[i] + 0.1 * atr[i]), round(float(C[i]), 2)) for i in idx]
t, rej = r.simulate(df, ev, O, H, L, C, 2.0, 24, 0.0075, gate=False)
t["year"] = t.session.str[:4]
out["R2.0_A_all_rth_short"] = dict(adjfloor=r.stats(t), by_year={y: (s["n"], s["avgR"]) for y, g in t.groupby("year") for s in [r.stats(g)]})
print("R2.0_A_all_rth_short", json.dumps(out["R2.0_A_all_rth_short"]), flush=True)
json.dump(out, open("/home/test/Codex/claude_quant_audit/strategy_review_20261011/scripts/benchmark_legacy_out.json", "w"), indent=1)
