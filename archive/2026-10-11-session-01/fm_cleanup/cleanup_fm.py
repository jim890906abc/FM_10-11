#!/usr/bin/env python3
"""Delete Factor Minier material except the forward-test strategies and their records.
usage: cleanup_fm.py [--execute]   (default: dry run)"""
import os, sys, shutil, json, hashlib
ROOT = "/home/test/Codex"
EXEC = "--execute" in sys.argv
NONFM = {".claude", "agent-hub-bridge.mjs", "appscan-control-center", "appscan-release-setup", "azmgb_auth",
         "claude_quant_audit", "codex_usage_telegram.py", "diagnostics", "disk-cleanup.sh", "gdrive_data_20261011",
         "quant_knowledge_handoff", "factor_minier_topstepx_paper", "codex_workflow_kit", "codex_workflow_kit_m1_reset",
         "codex_workflow_kit_m1a_r1", "codex_workflow_kit_m1a_r2", "codex_workflow_kit_m1a_successor",
         "codex_workflow_kit_m1c_clean_successor", "codex_workflow_kit_runtime", "workflow_kit_0_1_0_stable"}
# ---- keep set: everything the forward-test strategies need or document ----
cfg = json.load(open(f"{ROOT}/factor_minier_topstepx_paper/config/strategies.v1.json"))
auth = json.load(open(f"{ROOT}/factor_minier_topstepx_paper/evidence/mcl-practice-forward-v1/authorization.json"))
keep = set()
keep |= {f"{ROOT}/exports/factor-minier-practice-portable-20260904-v3.zip",
         f"{ROOT}/exports/factor-minier-practice-portable-20260904-v3.sha256",
         f"{ROOT}/exports/factor-minier-practice-portable-20260904-v3.acceptance.json",
         f"{ROOT}/factor_minier/api_key"}
for s in cfg["strategies"]:
    bp = s["builder_path"]
    if "/factor_minier_strategy_validation/runs/" in bp:
        # whole candidate dir (bundle + validation reports) = the strategy's record
        keep.add(bp.split("/bundle/")[0])
    else:
        keep.add(os.path.dirname(bp))                       # legacy builder dir (small)
    if s.get("registration_path"): keep.add(os.path.dirname(s["registration_path"]))
    if s.get("baseline_trades_path"): keep.add(s["baseline_trades_path"])
for f in auth["data"]["files"].values(): keep.add(f["path"])
keep.add(auth["data"]["cross_source_authority_receipt"]["path"])
keep.add(auth["data"]["daily_parity"]["path"])
keep.add(os.path.dirname(list(auth["data"]["files"].values())[0]["path"]))  # whole MCL quality_v1 dataset dir (manifest etc.)
keep.add(f"{ROOT}/factor_minier/data/official/MCL/mcl_tv_official_badj_close2close_20210712_20260630_ny1800_v3/manifest.json")
# legacy strategies' research evidence (results dirs mentioning the strategy ids)
for sym, tf in (("MNQ", "15m"), ("MCL", "15m")):
    rd = f"{ROOT}/factor_minier/research/results/{sym}/{tf}"
    if os.path.isdir(rd):
        for d in os.listdir(rd):
            if "legacy_revalidation" in d: keep.add(f"{rd}/{d}")
# any extra absolute path referenced by the kept project
for line in open("/tmp/fm_keep_refs.txt"):
    p = line.split()[0].rstrip("/")
    if os.path.exists(p) and p != f"{ROOT}/factor_minier_strategy_validation/runs": keep.add(p)
keep = {os.path.normpath(k) for k in keep}
missing = [k for k in keep if not os.path.exists(k)]

def is_kept(p):
    return any(p == k or p.startswith(k + "/") for k in keep)
def has_kept_below(p):
    return any(k.startswith(p + "/") for k in keep)

def size(p):
    if os.path.islink(p) or os.path.isfile(p): return os.lstat(p).st_size
    t = 0
    for dp, dn, fn in os.walk(p):
        for f in fn:
            try: t += os.lstat(os.path.join(dp, f)).st_blocks * 512
            except OSError: pass
    return t

plan = []
def prune(p):
    if is_kept(p): return
    if os.path.isdir(p) and not os.path.islink(p) and has_kept_below(p):
        for c in os.listdir(p): prune(os.path.join(p, c))
    else:
        plan.append(p)

for name in sorted(os.listdir(ROOT)):
    if name in NONFM: continue
    prune(os.path.join(ROOT, name))
tot = 0
with open("delete_plan_fm_dirs.txt", "w") as fh:
    for p in plan:
        s = size(p); tot += s; fh.write(f"{s}\t{p}\n")
kept_size = sum(size(k) for k in keep if os.path.exists(k))
print(f"keep entries {len(keep)} ({kept_size/1e6:.0f} MB), missing keep paths: {missing}")
print(f"delete entries {len(plan)}  total {tot/1e9:.2f} GB")
json.dump(sorted(keep), open("keep_list.json", "w"), indent=1)
if EXEC:
    for p in plan:
        if os.path.isdir(p) and not os.path.islink(p): shutil.rmtree(p, ignore_errors=True)
        else:
            try: os.remove(p)
            except FileNotFoundError: pass
    print("executed")
