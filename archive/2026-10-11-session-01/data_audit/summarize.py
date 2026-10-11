import json
for s in ["MNQ","MGC","MCL","MYM"]:
    r=json.load(open(f"out/{s}_summary.json")); t=r["tv_daily"]; i=r["integrity"]
    print(f"===== {s}  rows={r['badj_rows']}  {r['badj_first']} .. {r['badj_last']}  segs={r['segments']}  grid_err={r['badj_tick_grid_max_err']:.1e}")
    print(" raw_vs_badj:", {k:v for k,v in r["raw_vs_badj"].items() if v or k=='rows_compared'})
    print(" rolls:", r["rolls"])
    print(" resample:", {k:(v['mismatched'],v['only_in_file'],v['only_in_rebuild']) for k,v in r["resample_consistency"].items()})
    print(" integ:", {k:v for k,v in i.items() if k!='coverage_by_year'})
    print(" tv:", {k:t[k] for k in ['tv_rows','tv_first','tv_last','tv_duplicate_dates','sessions_badj_only','sessions_tv_only_in_range','tv_session_open_hm_counts']})
    for k in ['all_overlap','regular','merged_holiday','short_single']:
        x=t[k]
        if x['sessions']==0: print("  ",k,0); continue
        print(f"   {k:15s} n={x['sessions']:5d} all4exact={x['all4_exact_pct']:6.2f}% all4<=2t={x['all4_le2_pct']:6.2f}% maxabs_p95={x['maxabs_p95']} days>10t={x['days_maxabs_gt10']}")
        for a in 'ohlc': print(f"      {a}: exact={x[a]['exact_pct']}% <=1t={x[a]['le1_pct']}% <=2t={x[a]['le2_pct']}% p95={x[a]['p95']} p99={x[a]['p99']:.1f} max={x[a]['max']} mean_signed={x[a]['mean_signed']}")
    print("  daily change corr", t['daily_change_corr'], "exact%", t['daily_change_exact_pct'], "p99 absdiff", t['daily_change_absdiff_ticks_p99'], " seg bias nonzero:", t['segments_with_nonzero_median_close_bias'], "max", t['segment_close_bias_max_abs_median'])
    print("  by year:", {y:(v['n'],v['all4_exact_pct'],v['close_exact_pct'],v['maxabs_p95']) for y,v in t['by_year_regular'].items()})
