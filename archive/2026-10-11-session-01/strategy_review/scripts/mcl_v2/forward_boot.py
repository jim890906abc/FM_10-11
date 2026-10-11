"""Bootstrap: probability of forward MCL outcome (8 fills: RVMx2, ECFx2, EVLx1, VPx2, LAx1; ~-5.1R) under backtest trade-R distributions. Read-only."""
import numpy as np, pandas as pd, json
S = "/home/test/Codex/claude_quant_audit/strategy_review_20261011/scripts/"
VP = "/home/test/Codex/factor_minier_strategy_validation/runs/prompt-first-batch-20260824/prompt-mcl-5m-volume-pulse-followthrough/bundle/artifacts/baseline_trades/baseline-trades.csv"
LA = "/home/test/Codex/factor_minier_strategy_validation/runs/new-candidates-20260904-v1/validation-20260904-prompt-f-b1069-r4/bundle/artifacts/baseline_trades/baseline-trades.csv"
d = {k: pd.read_csv(S + f"{k}_adj_trades.csv").r.to_numpy() for k in ("RVM2305", "ECF7304", "EVL7205")}
d["VP"] = pd.read_csv(VP).net_r.to_numpy(); d["LA"] = pd.read_csv(LA).net_r.to_numpy()
mix = {"RVM2305": 2, "ECF7304": 2, "EVL7205": 1, "VP": 2, "LA": 1}
rng = np.random.default_rng(7); N = 200000
tot = np.zeros(N); stops = np.zeros(N)
for k, m in mix.items():
    x = rng.choice(d[k], size=(N, m)); tot += x.sum(1); stops += (x <= -0.8).sum(1)
obs = -5.1
res = dict(expected_sumR=round(float(tot.mean()), 2), sd=round(float(tot.std()), 2), p_sum_le_obs=round(float((tot <= obs).mean()), 4),
           p_ge6_fullstops=round(float((stops >= 6).mean()), 4),
           backtest_fullstop_rate={k: round(float((v <= -0.8).mean()), 3) for k, v in d.items()})
print(json.dumps(res)); json.dump(res, open(S + "mcl_v2/forward_boot_out.json", "w"), indent=1)
