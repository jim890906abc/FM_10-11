"""Independent audit of one symbol's B-ADJ dataset.

  1. badj 1m  vs  raw Databento DBN (per-minute: price - offset == raw contract price, volume equal, coverage)
  2. roll offsets recomputed from raw contract closes
  3. integrity checks on badj 1m (dupes, OHLC sanity, tick grid, maintenance/weekend bars, spikes, gaps)
  4. 5/15/30/60m files re-aggregated from 1m
  5. NY-18:00 session daily bars rebuilt from 1m  vs  TradingView continuous daily (B-ADJ)

Usage: python3 audit_symbol.py SYMBOL
"""
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

from dbn import read_dbn_ohlcv

ROOT = "/home/test/Codex/factor_minier/data"
OUT = os.path.dirname(os.path.abspath(__file__)) + "/out"
NY = "America/New_York"
NS_MIN = 60_000_000_000

CFG = {
    "MNQ": dict(tick=0.25, badj="official/MNQ/mnq_tv_official_badj_close2close_20190414_20260630_ny1800_v1",
                raw="raw_imports/factor_minier_raw_20260711_6e44c77f/raw/databento/MNQ/batch_downloads/GLBX-20260711-QMQG3T4TMA",
                tv="official/MNQ/CME_MINI_MNQ1!, 1D.csv"),
    "MGC": dict(tick=0.1, badj="official/MGC/mgc_tv_official_badj_close2close_20160701_20260630_ny1800_v1",
                raw="official/MGC/GLBX-20260717-K5KJLYN9CY", tv="official/MGC/COMEX_MINI_MGC1!, 1D.csv"),
    "MCL": dict(tick=0.01, badj="official/MCL/mcl_tv_official_badj_close2close_20210712_20260630_ny1800_v3",
                raw="official/MCL/GLBX-20260717-V3AFBFDQWK", tv="official/MCL/NYMEX_MCL1!, 1D.csv"),
    "MYM": dict(tick=1.0, badj="official/MYM/mym_tv_official_badj_close2close_20190506_20260630_ny1800_v1",
                raw="official/MYM/GLBX-20260805-RUC7SWQLL3", tv="official/MYM/CBOT_MINI_MYM1_1D_ohlc_only.csv"),
}


def to_ticks(x, tick):
    t = np.asarray(x, dtype=np.float64) / tick
    r = np.rint(t)
    return r.astype(np.int64), np.abs(t - r)


def trade_date_ns(ts_ns):
    """CME trade date: NY local time + 6h (18:00 session open -> next calendar day)."""
    loc = pd.to_datetime(ts_ns, utc=True).tz_convert(NY)
    return (loc + pd.Timedelta(hours=6)).normalize().tz_localize(None).values, loc


def main(sym):
    c = CFG[sym]
    tick = c["tick"]
    os.makedirs(OUT, exist_ok=True)
    res = {"symbol": sym, "tick": tick, "dataset": c["badj"]}
    bdir = os.path.join(ROOT, c["badj"])

    # ---------------- load badj 1m ----------------
    f1 = glob.glob(bdir + "/*_1min_bars.csv")[0]
    parts, grid_err = [], 0.0
    for ch in pd.read_csv(f1, usecols=["ts_event", "open", "high", "low", "close", "volume", "segment_id",
                                       "instrument_id_used", "tv_official_badj_offset"], chunksize=400_000):
        assert ch.ts_event.str.endswith("+00:00").all()
        out = pd.DataFrame({"ts": pd.to_datetime(ch.ts_event.str.slice(0, 19),
                                                 format="%Y-%m-%dT%H:%M:%S").values.astype(np.int64)})
        for col in ["open", "high", "low", "close"]:
            out[col], e = to_ticks(ch[col].values, tick)
            grid_err = max(grid_err, float(e.max()))
        out["volume"] = ch.volume.values.astype(np.int64)
        out["segment_id"] = ch.segment_id.values.astype(np.int32)
        out["iid"] = ch.instrument_id_used.values.astype(np.int64)
        out["off"], e = to_ticks(ch.tv_official_badj_offset.values, tick)
        grid_err = max(grid_err, float(e.max()))
        parts.append(out)
    b = pd.concat(parts, ignore_index=True)
    del parts
    n = len(b)
    res["badj_rows"] = n
    res["badj_first"] = str(pd.to_datetime(b.ts.iloc[0]))
    res["badj_last"] = str(pd.to_datetime(b.ts.iloc[-1]))
    res["badj_tick_grid_max_err"] = grid_err

    seg = pd.read_csv(bdir + "/segment_offsets.csv")
    seg["start_ns"] = pd.to_datetime(seg.active_start_timestamp_utc).values.astype(np.int64)
    seg["end_ns"] = pd.to_datetime(seg.active_end_timestamp_utc).values.astype(np.int64)
    seg["off_t"], _ = to_ticks(seg.tv_official_badj_offset, tick)
    seg = seg.sort_values("segment_id").reset_index(drop=True)
    res["segments"] = len(seg)

    # ---------------- 3. integrity ----------------
    integ = {}
    d = np.diff(b.ts.values)
    integ["ts_strictly_increasing"] = bool((d > 0).all())
    integ["duplicate_ts"] = int((d == 0).sum())
    integ["ts_not_on_minute"] = int((b.ts.values % NS_MIN != 0).sum())
    integ["ohlc_violations"] = int(((b.low > b[["open", "close"]].min(axis=1)) |
                                    (b.high < b[["open", "close"]].max(axis=1)) | (b.low > b.high)).sum())
    integ["nonpositive_price_rows"] = int((b.low <= 0).sum())
    integ["min_adjusted_low"] = float(b.low.min() * tick)
    integ["zero_volume_rows"] = int((b.volume <= 0).sum())
    # offset/segment consistency
    seg_idx = np.searchsorted(seg.start_ns.values, b.ts.values, side="right") - 1
    in_window = (seg_idx >= 0) & (b.ts.values < seg.end_ns.values[np.clip(seg_idx, 0, None)])
    integ["rows_outside_any_segment_window"] = int((~in_window).sum())
    integ["rows_segment_id_mismatch"] = int((seg.segment_id.values[seg_idx] != b.segment_id.values).sum())
    integ["rows_instrument_mismatch_vs_segment"] = int((seg.instrument_id.values[seg_idx] != b.iid.values).sum())
    integ["rows_offset_mismatch_vs_segment"] = int((seg.off_t.values[seg_idx] != b.off.values).sum())
    integ["last_segment_offset_ticks"] = int(seg.off_t.iloc[-1])

    tdate, loc = trade_date_ns(b.ts.values)
    b["tdate"] = tdate
    hm = loc.hour.values * 60 + loc.minute.values
    dow = loc.dayofweek.values
    integ["bars_in_17_18_maintenance"] = int(((hm >= 17 * 60) & (hm < 18 * 60)).sum())
    integ["bars_on_saturday"] = int((dow == 5).sum())
    integ["bars_friday_after_17"] = int(((dow == 4) & (hm >= 17 * 60)).sum())
    integ["bars_sunday_before_18"] = int(((dow == 6) & (hm < 18 * 60)).sum())

    # spikes: within-segment 1m close-to-close move and bar range, robust scale per year
    same_seg = np.r_[False, b.segment_id.values[1:] == b.segment_id.values[:-1]]
    dc = np.r_[0, np.diff(b.close.values)].astype(float)
    dc[~same_seg] = np.nan
    rng = (b.high - b.low).values.astype(float)
    yr = loc.year.values
    spikes = []
    for y in np.unique(yr):
        m = yr == y
        mad_dc = np.nanmedian(np.abs(dc[m])) or 1.0
        p999 = np.nanpercentile(np.abs(dc[m]), 99.9)
        thr = max(30 * mad_dc, 3 * p999)
        hit = np.where(m & (np.abs(dc) > thr))[0]
        for i in hit:
            # reversal test: a bad print jumps and immediately comes back
            nxt = b.close.values[i + 1] - b.close.values[i] if i + 1 < n else 0
            spikes.append(dict(ts=str(pd.to_datetime(b.ts.values[i])), year=int(y), move_ticks=int(dc[i]),
                               next_move_ticks=int(nxt), thr_ticks=float(thr), range_ticks=int(rng[i]),
                               volume=int(b.volume.values[i]),
                               reverts=bool(np.sign(nxt) == -np.sign(dc[i]) and abs(nxt) > 0.6 * abs(dc[i]))))
    integ["spike_candidates"] = len(spikes)
    integ["spike_candidates_reverting"] = int(sum(s["reverts"] for s in spikes))
    pd.DataFrame(spikes).to_csv(f"{OUT}/{sym}_spikes.csv", index=False)
    # intraday gaps during RTH (09:30-16:00 NY) on weekdays
    gap_min = np.r_[0, d / NS_MIN]
    rth = (hm >= 9 * 60 + 35) & (hm < 16 * 60) & (dow < 5)
    integ["rth_gaps_ge_5min"] = int((rth & (gap_min >= 5)).sum())
    integ["rth_gaps_ge_15min"] = int((rth & (gap_min >= 15)).sum())
    gl = np.where(rth & (gap_min >= 15))[0]
    pd.DataFrame({"ts": pd.to_datetime(b.ts.values[gl]), "gap_min": gap_min[gl]}).to_csv(
        f"{OUT}/{sym}_rth_gaps_ge15.csv", index=False)
    # bars per session distribution
    per = b.groupby("tdate").size()
    integ["sessions"] = int(len(per))
    integ["bars_per_session_median"] = float(per.median())
    integ["bars_per_session_p05"] = float(per.quantile(0.05))
    yr_cov = b.assign(y=yr).groupby("y").agg(bars=("ts", "size"), sessions=("tdate", "nunique"))
    yr_cov["bars_per_session"] = (yr_cov.bars / yr_cov.sessions).round(0)
    integ["coverage_by_year"] = {int(k): v for k, v in yr_cov.to_dict("index").items()}
    res["integrity"] = integ

    # ---------------- 1. raw DBN vs badj ----------------
    files = sorted(glob.glob(os.path.join(ROOT, c["raw"], "*.dbn.zst")))
    seg_iids = set(seg.instrument_id.tolist())
    active_parts, rollwin_parts, vol_parts, versions = [], [], [], set()
    roll_windows = []  # (iid, lo, hi) per segment contract around its roll boundaries
    for i in range(len(seg)):
        lo = seg.start_ns.iloc[i] - 12 * 86400 * 10**9
        hi = seg.end_ns.iloc[i] + 1 * 86400 * 10**9
        roll_windows.append((seg.instrument_id.iloc[i], lo, hi))
    for f in files:
        r, ver, rt = read_dbn_ohlcv(f)
        versions.add(int(ver))
        r = r[r.instrument_id.isin(seg_iids)]
        # daily volume by instrument for roll-choice check
        td, _ = trade_date_ns(r.ts.values)
        vol_parts.append(r.assign(tdate=td).groupby(["tdate", "instrument_id"]).volume.sum())
        si = np.searchsorted(seg.start_ns.values, r.ts.values, side="right") - 1
        ok = si >= 0
        sic = np.clip(si, 0, None)
        act = ok & (r.instrument_id.values == seg.instrument_id.values[sic]) & (r.ts.values < seg.end_ns.values[sic])
        active_parts.append(r[act])
        keep = np.zeros(len(r), bool)
        for iid, lo, hi in roll_windows:
            keep |= (r.instrument_id.values == iid) & (r.ts.values >= lo) & (r.ts.values < hi)
        rollwin_parts.append(r[keep])
        del r
    raw_act = pd.concat(active_parts, ignore_index=True).drop_duplicates(["instrument_id", "ts"])
    rollwin = pd.concat(rollwin_parts, ignore_index=True).drop_duplicates(["instrument_id", "ts"])
    dvol = pd.concat(vol_parts).groupby(level=[0, 1]).sum()
    res["raw_dbn_versions"] = sorted(versions)
    res["raw_files"] = len(files)

    scale = int(round(tick * 1e9))
    rawchk = {}
    for col in ["open", "high", "low", "close"]:
        rem = raw_act[col].values % scale
        rawchk[f"raw_{col}_off_tick_grid"] = int((rem != 0).sum())
        raw_act[col] = raw_act[col].values // scale
    # exactly one active contract per minute on both sides -> align on ts, then require same instrument
    raw_act = raw_act.sort_values("ts").reset_index(drop=True)
    rawchk["raw_active_duplicate_ts"] = int(raw_act.ts.duplicated().sum())
    _, ib, ir = np.intersect1d(b.ts.values, raw_act.ts.values, assume_unique=True, return_indices=True)
    rawchk["badj_rows_missing_in_raw"] = int(n - len(ib))
    rawchk["raw_active_rows_missing_in_badj"] = int(len(raw_act) - len(ir))
    rawchk["rows_compared"] = int(len(ib))
    rawchk["instrument_mismatch_rows"] = int((b.iid.values[ib] != raw_act.instrument_id.values[ir]).sum())
    bad_any = np.zeros(len(ib), bool)
    for col in ["open", "high", "low", "close"]:
        bad = (b[col].values[ib] - b.off.values[ib]) != raw_act[col].values[ir]
        rawchk[f"{col}_mismatch_rows"] = int(bad.sum())
        bad_any |= bad
    badv = b.volume.values[ib] != raw_act.volume.values[ir]
    rawchk["volume_mismatch_rows"] = int(badv.sum())
    bad_any |= badv
    if bad_any.any():
        k = np.where(bad_any)[0][:2000]
        pd.DataFrame({"ts": pd.to_datetime(b.ts.values[ib[k]]), "badj_close": b.close.values[ib[k]],
                      "off": b.off.values[ib[k]], "raw_close": raw_act.close.values[ir[k]],
                      "badj_vol": b.volume.values[ib[k]], "raw_vol": raw_act.volume.values[ir[k]]}
                     ).to_csv(f"{OUT}/{sym}_raw_mismatch_rows.csv", index=False)
    miss_b = np.setdiff1d(np.arange(n), ib)[:5000]
    miss_r = np.setdiff1d(np.arange(len(raw_act)), ir)[:5000]
    pd.concat([pd.DataFrame({"side": "badj_only", "ts": pd.to_datetime(b.ts.values[miss_b])}),
               pd.DataFrame({"side": "raw_only", "ts": pd.to_datetime(raw_act.ts.values[miss_r]),
                             "volume": raw_act.volume.values[miss_r]})]
              ).to_csv(f"{OUT}/{sym}_raw_coverage_diffs.csv", index=False)
    res["raw_vs_badj"] = rawchk
    del raw_act

    # ---------------- 2. roll offsets recomputed ----------------
    rtd, rloc = trade_date_ns(rollwin.ts.values)
    rollwin["tdate"] = rtd
    rollwin["hm"] = rloc.hour.values * 60 + rloc.minute.values
    last = (rollwin[rollwin.hm < 17 * 60].sort_values("ts")
            .groupby(["instrument_id", "tdate"]).close.last() // scale)
    coef_path = bdir + "/roll_close_to_close_coefficients.csv"
    coef = pd.read_csv(coef_path) if os.path.exists(coef_path) else None
    rolls = []
    for i in range(len(seg) - 1):
        old, new = seg.iloc[i], seg.iloc[i + 1]
        roll_td = pd.Timestamp(new.active_start_date)
        try:
            lo = last.loc[old.instrument_id]
            ln = last.loc[new.instrument_id]
        except KeyError:
            rolls.append(dict(roll=i + 1, roll_date=str(roll_td.date()), status="no_raw_window"))
            continue
        common = sorted(set(lo.index[lo.index < roll_td]) & set(ln.index[ln.index < roll_td]))
        if not common:
            rolls.append(dict(roll=i + 1, roll_date=str(roll_td.date()), status="no_common_session"))
            continue
        ref = common[-1]
        delta = int(ln.loc[ref] - lo.loc[ref])
        pub = int(old.off_t - new.off_t)
        # volume: did the new contract out-trade the old one on the reference session?
        vo = int(dvol.get((ref, old.instrument_id), 0))
        vn = int(dvol.get((ref, new.instrument_id), 0))
        rolls.append(dict(roll=i + 1, roll_date=str(roll_td.date()), ref_session=str(pd.Timestamp(ref).date()),
                          old=old.contract, new=new.contract, delta_lasttrade_ticks=delta,
                          delta_published_ticks=pub, diff_ticks=pub - delta, vol_old_ref=vo, vol_new_ref=vn,
                          new_gt_old_volume=vn > vo))
    rolls = pd.DataFrame(rolls)
    rolls.to_csv(f"{OUT}/{sym}_rolls.csv", index=False)
    ok = rolls[rolls.get("diff_ticks").notna()] if "diff_ticks" in rolls else rolls.iloc[0:0]
    res["rolls"] = dict(
        n=len(rolls), recomputed=len(ok),
        exact_vs_lasttrade_close=int((ok.diff_ticks == 0).sum()),
        abs_diff_ticks_max=int(ok.diff_ticks.abs().max()) if len(ok) else None,
        cum_offset_drift_ticks=int(ok.diff_ticks.sum()) if len(ok) else None,
        rolls_where_new_volume_lower=int((~ok.new_gt_old_volume.astype(bool)).sum()) if len(ok) else None,
    )
    del rollwin

    # ---------------- 4. resampled files ----------------
    rs = {}
    for tf in [5, 15, 30, 60]:
        p = glob.glob(bdir + f"/*_{tf}min_bars.csv")
        if not p:
            continue
        g = b.ts.values // (tf * NS_MIN) * (tf * NS_MIN)
        agg = b.assign(bin=g).groupby("bin").agg(open=("open", "first"), high=("high", "max"), low=("low", "min"),
                                                 close=("close", "last"), volume=("volume", "sum"))
        f = pd.read_csv(p[0], usecols=["ts_event", "open", "high", "low", "close", "volume"])
        f["bin"] = pd.to_datetime(f.ts_event.str.slice(0, 19), format="%Y-%m-%dT%H:%M:%S").values.astype(np.int64)
        for col in ["open", "high", "low", "close"]:
            f[col], _ = to_ticks(f[col], tick)
        f = f.set_index("bin").drop(columns="ts_event")
        j = agg.join(f, how="outer", rsuffix="_f", lsuffix="")
        bothm = j.open.notna() & j.open_f.notna()
        bad = bothm & ((j.open != j.open_f) | (j.high != j.high_f) | (j.low != j.low_f) |
                       (j.close != j.close_f) | (j.volume != j.volume_f))
        rs[f"{tf}m"] = dict(rows_file=int(len(f)), rows_rebuilt=int(len(agg)),
                            only_in_file=int((j.open.isna()).sum()), only_in_rebuild=int((j.open_f.isna()).sum()),
                            mismatched=int(bad.sum()))
        del agg, f, j
    res["resample_consistency"] = rs

    # ---------------- 5. TradingView daily ----------------
    dly = b.groupby("tdate").agg(o=("open", "first"), h=("high", "max"), l=("low", "min"), c=("close", "last"),
                                 n=("open", "size"), seg=("segment_id", "last"), first_ts=("ts", "first"),
                                 last_ts=("ts", "last"))
    fl = pd.to_datetime(dly.first_ts, utc=True).dt.tz_convert(NY)
    ll = pd.to_datetime(dly.last_ts, utc=True).dt.tz_convert(NY)
    dly["span_h"] = (dly.last_ts - dly.first_ts) / 3.6e12
    dly["last_hm"] = ll.dt.hour * 60 + ll.dt.minute
    tv = pd.read_csv(os.path.join(ROOT, c["tv"]))
    tvt = pd.to_datetime(tv.time, unit="s", utc=True).dt.tz_convert(NY)
    tv["tdate"] = (tvt + pd.Timedelta(hours=6)).dt.normalize().dt.tz_localize(None)
    tv["open_hm"] = tvt.dt.hour * 60 + tvt.dt.minute
    for col in ["open", "high", "low", "close"]:
        tv[col + "_t"], tv[col + "_e"] = to_ticks(tv[col], tick)
    tvres = dict(tv_rows=int(len(tv)), tv_first=str(tv.tdate.min().date()), tv_last=str(tv.tdate.max().date()),
                 tv_off_grid_max=float(tv[[k + "_e" for k in ["open", "high", "low", "close"]]].max().max()),
                 tv_session_open_hm_counts={str(k): int(v) for k, v in tv.open_hm.value_counts().items()},
                 tv_duplicate_dates=int(tv.tdate.duplicated().sum()))
    tvd = tv.set_index("tdate")
    jj = dly.join(tvd[["open_t"]], how="outer")
    in_range = (jj.index >= dly.index.min()) & (jj.index <= dly.index.max())
    tvres["sessions_badj_only"] = int((in_range & jj.open_t.isna()).sum())
    tvres["sessions_tv_only_in_range"] = int((in_range & jj.o.isna()).sum())
    pd.Series(jj.index[in_range & jj.o.isna()]).to_csv(f"{OUT}/{sym}_tv_only_dates.csv", index=False)
    pd.Series(jj.index[in_range & jj.open_t.isna()]).to_csv(f"{OUT}/{sym}_badj_only_dates.csv", index=False)
    # TradingView folds a CME holiday session into one daily bar with the next session. Reproduce that by
    # assigning every rebuilt session to the latest TV date <= it, then aggregating.
    dly["full1"] = (dly.last_hm >= 16 * 60 + 59) & (dly.span_h >= 22.0)
    dd = dly.reset_index()
    tvdates = pd.DataFrame({"tvdate": np.sort(tv.tdate.values)})
    dd = pd.merge_asof(dd.sort_values("tdate"), tvdates, left_on="tdate", right_on="tvdate", direction="backward")
    dd = dd[dd.tvdate.notna()]
    j = dd.groupby("tvdate").agg(o=("o", "first"), h=("h", "max"), l=("l", "min"), c=("c", "last"),
                                 n=("n", "sum"), nsess=("o", "size"), seg=("seg", "last"),
                                 full=("full1", "all"), span_h=("span_h", "sum"), last_hm=("last_hm", "last"))
    j = j.join(tvd[["open_t", "high_t", "low_t", "close_t"]], how="inner")
    for a, t in [("o", "open_t"), ("h", "high_t"), ("l", "low_t"), ("c", "close_t")]:
        j["d_" + a] = j[a] - j[t]
    j["maxabs"] = j[["d_o", "d_h", "d_l", "d_c"]].abs().max(axis=1)
    j["kind"] = np.where(j.nsess > 1, "merged_holiday", np.where(j.full, "regular", "short_single"))
    j["full"] = j.kind == "regular"

    def stats(x):
        out = {"sessions": int(len(x))}
        if not len(x):
            return out
        for a in ["o", "h", "l", "c"]:
            ad = x["d_" + a].abs()
            out[a] = dict(exact_pct=round(100 * float((ad == 0).mean()), 2),
                          le1_pct=round(100 * float((ad <= 1).mean()), 2),
                          le2_pct=round(100 * float((ad <= 2).mean()), 2),
                          p95=float(ad.quantile(.95)), p99=float(ad.quantile(.99)), max=int(ad.max()),
                          mean_signed=round(float(x["d_" + a].mean()), 3))
        out["all4_exact_pct"] = round(100 * float((x.maxabs == 0).mean()), 2)
        out["all4_le2_pct"] = round(100 * float((x.maxabs <= 2).mean()), 2)
        out["maxabs_median"] = float(x.maxabs.median())
        out["maxabs_p95"] = float(x.maxabs.quantile(.95))
        out["days_maxabs_gt10"] = int((x.maxabs > 10).sum())
        return out

    tvres["all_overlap"] = stats(j)
    for k in ["regular", "merged_holiday", "short_single"]:
        tvres[k] = stats(j[j.kind == k])
    # per-segment signed close bias (wrong roll offsets would show as a constant per-segment shift)
    ps = j[j.full].groupby("seg").d_c.agg(["median", "mean", "count"])
    tvres["segments_with_nonzero_median_close_bias"] = int((ps["median"] != 0).sum())
    tvres["segment_close_bias_max_abs_median"] = float(ps["median"].abs().max())
    ps.to_csv(f"{OUT}/{sym}_tv_segment_bias.csv")
    jy = j[j.full].copy()
    jy["y"] = jy.index.year
    tvres["by_year_regular"] = {int(y): dict(n=int(len(g)), all4_exact_pct=round(100 * float((g.maxabs == 0).mean()), 1),
                                             close_exact_pct=round(100 * float((g.d_c == 0).mean()), 1),
                                             close_p95=float(g.d_c.abs().quantile(.95)),
                                             maxabs_p95=float(g.maxabs.quantile(.95)),
                                             close_mean_signed=round(float(g.d_c.mean()), 2))
                                for y, g in jy.groupby("y")}
    # daily close-to-close changes (what a daily strategy actually sees)
    jr = j.sort_index()
    rb = jr.c.diff()
    rt = jr.close_t.diff()
    tvres["daily_change_corr"] = round(float(np.corrcoef(rb[1:], rt[1:])[0, 1]), 6)
    tvres["daily_change_exact_pct"] = round(100 * float((rb[1:] == rt[1:]).mean()), 2)
    tvres["daily_change_absdiff_ticks_p99"] = float((rb - rt).abs().quantile(.99))
    cols = ["o", "h", "l", "c", "open_t", "high_t", "low_t", "close_t", "d_o", "d_h", "d_l", "d_c",
            "n", "nsess", "span_h", "last_hm", "kind", "seg"]
    j.sort_values("maxabs", ascending=False).head(40)[cols].to_csv(f"{OUT}/{sym}_tv_worst.csv")
    j[cols].to_csv(f"{OUT}/{sym}_tv_daily_compare.csv")
    res["tv_daily"] = tvres

    with open(f"{OUT}/{sym}_summary.json", "w") as fh:
        json.dump(res, fh, indent=1, default=str)
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main(sys.argv[1])
