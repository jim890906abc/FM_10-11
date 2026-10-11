import sys, json
sys.path.insert(0, "/home/test/Codex/claude_quant_audit/strategy_review_20261011/scripts")
import replicate_legacy as r
df = r.load_bars()
for sid in ("RVM2305", "ECF7304", "EVL7205"):
    R, mh = r.SPECS[sid]
    for mode in ("ratio",):
        ev, O, H, L, C = r.gen_events(df, sid, mode)
        if mode == "ratio":  # PnL path on raw prices (adj - offset) == adj intraday; use adj arrays for path
            O, H, L, C = df.open.to_numpy(), df.high.to_numpy(), df.low.to_numpy(), df.close.to_numpy()
            off = df.offset.to_numpy()
            ev = [(i, d, s + off[i], round(float(C[i] - off[i]), 2)) for i, d, s, _ in ev]  # raw stop -> adj stop; floor ref = raw close
        for tick in (0.01, 0.02):
            r.TICK = tick
            fl = 0.0075 if mode == "adj" else 0.005
            t, rej = r.simulate(df, ev, O, H, L, C, R, mh, fl)
            print(sid, mode, "floor", fl, "slip_ticks", int(round(tick / 0.01)), json.dumps(r.stats(t)), flush=True)
        r.TICK = 0.01
