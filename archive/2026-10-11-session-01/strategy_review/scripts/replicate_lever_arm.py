"""Read-only replication of mechanics.lever_arm_release.v1 (vendored code) on adjusted 15m MCL."""
import sys, json, math, importlib.util
from decimal import Decimal
import numpy as np, pandas as pd
sys.path.insert(0, "/home/test/Codex/factor_minier_topstepx_paper/vendor/factor_product")
sys.path.insert(0, "/home/test/Codex/claude_quant_audit/strategy_review_20261011/scripts")
import factor_minier.types as ft
import replicate_legacy as r

BUILDER = "/home/test/Codex/factor_minier_strategy_validation/runs/new-candidates-20260904-v1/validation-20260904-prompt-f-b1069-r4/bundle/artifacts/builder/builder.py"
spec = importlib.util.spec_from_file_location("lever", BUILDER); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
P = dict(lookback_bars=8, lever_arm_v1_min=Decimal("0.11"), cooldown_bars=6, trigger_fraction=Decimal("0.016"),
         release_fraction=Decimal("0.45"), active_start_minute=570, active_end_minute=945)

df = r.load_bars()
O, H, L, C = df.open.to_numpy(), df.high.to_numpy(), df.low.to_numpy(), df.close.to_numpy()
cal = set(pd.read_csv("/home/test/Codex/factor_minier_strategy_validation/runs/new-candidates-20260904-v1/validation-20260904-prompt-f-b1069-r4/bundle/artifacts/session_calendar/session-calendar.csv").session_date)


def run(params, scale=None):
    f = mod.PureAiBatch1069Slot04Factor(**params)
    ev = []
    for i, row in enumerate(df.itertuples(index=False)):
        k = 1.0 if scale is None else scale
        b = ft._FifteenMinuteBar(ts_event=row.ts.to_pydatetime(), open=Decimal(str(round(row.open * k, 4))), high=Decimal(str(round(row.high * k, 4))),
                                 low=Decimal(str(round(row.low * k, 4))), close=Decimal(str(round(row.close * k, 4))), volume=Decimal(str(int(row.volume))))
        s = f.on_bar(b)
        if s is not None:
            ev.append((i, str(s.direction.value if hasattr(s.direction, "value") else s.direction), float(s.raw_stop) / k, round(float(C[i]), 2)))
    return ev


def sim(ev, only_cal):
    evs = [e for e in ev if (S[e[0]] in cal) == only_cal] if only_cal is not None else ev
    # v2 contract: R2.0, hold 12, $0.5/side, slip 1, floor .45% (builder already applies on close)
    r.COMM = 0.5
    t, rej = r.simulate(df, evs, O, H, L, C, 2.0, 12, 0.0, gate=True)
    r.COMM = 1.0
    return t


S = df.session_id.to_numpy()
out = {}
ev = run(P)
print("raw signals", len(ev))
for name, oc in (("calendar", True), ("excluded_sessions", False), ("all_sessions", None)):
    t = sim(ev, oc); t["year"] = t.session.str[:4] if len(t) else []
    s = r.stats(t); s["by_year"] = {y: (g.shape[0], round(g.r.mean(), 3)) for y, g in t.groupby("year")} if len(t) else {}
    out[name] = s; print(name, json.dumps(s), flush=True)
# scale test: multiply all prices by 2 (a pure unit change). A dimensionless rule should be unchanged.
ev2 = run(P, scale=2.0)
print("signals with prices x2 (unit change):", len(ev2), "common:", len({(i, d) for i, d, _, _ in ev} & {(i, d) for i, d, _, _ in ev2}))
ev05 = run(P, scale=0.5)
print("signals with prices x0.5:", len(ev05), "common:", len({(i, d) for i, d, _, _ in ev} & {(i, d) for i, d, _, _ in ev05}))
# release_fraction sensitivity (binding constraint = absolute $ body)
for rf in ("0.30", "0.40", "0.45", "0.50", "0.60"):
    p = dict(P); p["release_fraction"] = Decimal(rf)
    e = run(p); t = sim(e, True)
    out[f"release_fraction_{rf}"] = r.stats(t); print("release_fraction", rf, len(e), json.dumps(r.stats(t)), flush=True)
for lm in ("0.05", "0.11", "0.20", "0.30"):
    p = dict(P); p["lever_arm_v1_min"] = Decimal(lm)
    e = run(p); t = sim(e, True)
    out[f"lever_min_{lm}"] = r.stats(t); print("lever_arm_v1_min", lm, len(e), json.dumps(r.stats(t)), flush=True)
out["scale_test"] = dict(base=len(ev), x2=len(ev2), x05=len(ev05))
json.dump(out, open("/home/test/Codex/claude_quant_audit/strategy_review_20261011/scripts/replicate_lever_arm_out.json", "w"), indent=1)
