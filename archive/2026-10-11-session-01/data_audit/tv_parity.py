"""Independent check: rebuild NY-18:00 session daily bars from badj 1-min data, compare to TradingView continuous daily."""
import sys, pandas as pd, numpy as np
sym, bars_path, tv_path, tick = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4])
b = pd.read_csv(bars_path, usecols=["ts_event","open","high","low","close","volume","contract"])
b["ts"] = pd.to_datetime(b.ts_event, utc=True).dt.tz_convert("America/New_York")
# session date = calendar date of 18:00 open (TV daily stamps the bar at session open)
b["sess_open_day"] = (b.ts - pd.Timedelta(hours=18)).dt.normalize().dt.date
d = b.groupby("sess_open_day").agg(o=("open","first"),h=("high","max"),l=("low","min"),c=("close","last"),n=("open","size"),contract=("contract","last"))
tv = pd.read_csv(tv_path)
tv["sess_open_day"] = pd.to_datetime(tv.time, unit="s", utc=True).dt.tz_convert("America/New_York").dt.date
tv = tv.set_index("sess_open_day")[["open","high","low","close"]]
j = d.join(tv, how="inner")
j = j[j.n > 600]  # skip holiday/short sessions
for a,bcol in [("c","close"),("o","open"),("h","high"),("l","low")]:
    diff = (j[a]-j[bcol]).abs()/tick
    j["d_"+a] = diff
    print(f"{sym} {bcol:5s} |diff| ticks: median={diff.median():.2f} p90={diff.quantile(.9):.1f} p99={diff.quantile(.99):.1f} max={diff.max():.0f}  exact={np.mean(diff<0.5)*100:.1f}%  <=2ticks={np.mean(diff<=2)*100:.1f}%")
print(f"{sym} sessions compared: {len(j)}  range {j.index.min()}..{j.index.max()}")
# systematic offset by year (close-to-close level difference reveals bad roll offsets)
j["yr"] = [x.year for x in j.index]
j["signed_c"] = (j.c - j.close)
print(j.groupby("yr").signed_c.agg(["median","mean","std","count"]).round(3).to_string())
print("worst close mismatches:")
print(j.sort_values("d_c", ascending=False).head(8)[["contract","c","close","d_c","n"]].to_string())
