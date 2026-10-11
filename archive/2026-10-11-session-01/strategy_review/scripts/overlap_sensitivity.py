"""Signal overlap among RVM2305/ECF7304/EVL7205 and coarse threshold sensitivity (read-only)."""
import sys, json, itertools
import numpy as np, pandas as pd
sys.path.insert(0, "/home/test/Codex/claude_quant_audit/strategy_review_20261011/scripts")
import replicate_legacy as r

df = r.load_bars()
S = df.session_id.to_numpy()
evs = {}
for sid in ("RVM2305", "ECF7304", "EVL7205"):
    ev, O, H, L, C = r.gen_events(df, sid, "adj")
    evs[sid] = ev
out = {}
for a, b in itertools.combinations(evs, 2):
    A = {(i, d) for i, d, _, _ in evs[a]}; B = {(i, d) for i, d, _, _ in evs[b]}
    sa = {(S[i], d) for i, d in A}; sb = {(S[i], d) for i, d in B}
    near = sum(1 for (i, d) in A if any((i + k, d) in B for k in range(-4, 5)))
    out[f"{a}~{b}"] = dict(n_a=len(A), n_b=len(B), same_bar=len(A & B), same_session_dir=len(sa & sb),
                         sessions_a=len(sa), sessions_b=len(sb), a_within_4bars_of_b=near)
# RVM by state
mod = r.load_builder("RVM2305")
print(json.dumps(out, indent=1))

# sensitivity of ECF: independent entries, adj prices, floor .75%, R1.5
O, H, L, C = df.open.to_numpy(), df.high.to_numpy(), df.low.to_numpy(), df.close.to_numpy()
V = df.volume.to_numpy(); NM = df.ny_min.to_numpy(); n = len(df)
atr = np.full(n, np.nan); seed = []; a_ = None
low16 = np.full(n, np.nan); eff = np.full(n, np.nan); rthb = np.zeros(n, int); cpos = np.zeros(n)
spos = np.full(n, np.nan); vr = np.full(n, np.nan)
sess = None; rv = rab = 0.0; rb = 0; rh = rl = None
for i in range(n):
    tr = H[i] - L[i]
    if i > 0: tr = max(tr, abs(H[i] - C[i - 1]), abs(L[i] - C[i - 1]))
    if a_ is None:
        seed.append(tr)
        if len(seed) == 14: a_ = sum(seed) / 14
    else: a_ = a_ + (tr - a_) / 14
    atr[i] = a_ if a_ is not None else np.nan
    if i >= 16: low16[i] = L[i - 16:i].min()
    if i >= 39:
        m = V[i - 39:i + 1].mean(); vr[i] = V[i] / m if m else np.nan
    if S[i] != sess: sess = S[i]; rv = rab = 0.0; rb = 0; rh = rl = None
    br = max(H[i] - L[i], 0.01); sb = max(-1, min(1, (C[i] - O[i]) / br)); cpos[i] = (C[i] - L[i]) / br
    if 540 <= NM[i] < 870:
        rb += 1; rv += V[i]; rab += abs(sb) * V[i]
        rh = H[i] if rh is None else max(rh, H[i]); rl = L[i] if rl is None else min(rl, L[i])
    rthb[i] = rb; eff[i] = rab / rv if rv else np.nan
    if rh is not None and rh != rl: spos[i] = (C[i] - rl) / (rh - rl)
base = (NM >= 540) & (NM < 840) & (rthb >= 4) & ~np.isnan(atr) & ~np.isnan(low16)
q = np.nanpercentile(eff[base], [10, 25, 50, 75, 90])
print("effort percentiles (RTH 09-14 bars):", np.round(q, 3).tolist(), "share effort<=0.4012:", round(float(np.mean(eff[base] <= 0.4012)), 3))
def run(mask, R=1.5, hold=24, stopfn=None):
    idx = np.nonzero(mask)[0]
    ev = [(int(i), "long", float(low16[i] - 0.1 * atr[i]) if stopfn is None else stopfn(i), round(float(C[i]), 2)) for i in idx]
    t, _ = r.simulate(df, ev, O, H, L, C, R, hold, 0.0075, gate=True)
    s = r.stats(t); return (s.get("n"), s.get("avgR"), s.get("t"))
grid = {}
for emax in (0.30, 0.35, 0.4012, 0.45, 0.50, 0.60):
    for cmax in (0.10, 0.193, 0.30):
        m = base & (cpos <= cmax) & (eff >= 0.146) & (eff <= emax)
        grid[f"ECF effort<= {emax} closepos<= {cmax}"] = run(m)
for emin in (0.0, 0.10, 0.146, 0.20):
    m = base & (cpos <= 0.193) & (eff >= emin) & (eff <= 0.4012)
    grid[f"ECF effort>= {emin}"] = run(m)
evl_base = (NM >= 540) & (NM < 870) & (rthb >= 4) & ~np.isnan(atr) & ~np.isnan(low16)
evl_stop = lambda i: float(min(low16[i] - 0.1 * atr[i], C[i] * (1 - 0.0075)))
for vlo, vhi in ((1.2, 2.2), (1.491, 2.1906), (1.5, 3.0), (1.8, 2.5), (1.491, 99)):
    for plo, phi in ((0.4159, 0.6512), (0.3, 0.7), (0.5, 0.85), (0.0, 1.0)):
        m = evl_base & (eff >= 0.1077) & (eff <= 0.4011) & (spos >= plo) & (spos <= phi) & (vr >= vlo) & (vr <= vhi)
        grid[f"EVL-like vol[{vlo},{vhi}] spos[{plo},{phi}] (no 1/day,cooldown)"] = run(m, 1.5, 96, evl_stop)
for k, v in grid.items(): print(k, v)
json.dump(dict(overlap=out, grid=grid, effort_pct=q.tolist()), open("/home/test/Codex/claude_quant_audit/strategy_review_20261011/scripts/overlap_sensitivity_out.json", "w"), indent=1)
