import json, os, hashlib, collections, zipfile
d=json.load(open("zip_vs_local.json"))
drive={}  # (basename,size) -> sha
shas=set()
for s,rows in d.items():
    z=zipfile.ZipFile(f"{s}/{s}-factor-minier-data-20260805.zip")
    man={e["archive_path"]:e for e in json.loads(z.read(f"{s}/MANIFEST.json"))["files"]}
    for r in rows:
        e=man[r["archive_path"]]
        if e["size"]<1_000_000: continue
        drive[(os.path.basename(r["archive_path"]),e["size"])]=e["sha256"]; shas.add(e["sha256"])
canon_prefix=("/home/test/Codex/factor_minier/data/","/home/test/Codex/factor_minier/data_locks/")
skip_dirs={"/home/test/Codex/gdrive_data_20261011","/proc"}
hits=collections.defaultdict(list)
def sha(p):
    h=hashlib.sha256()
    with open(p,"rb") as f:
        for ch in iter(lambda: f.read(1<<22), b""): h.update(ch)
    return h.hexdigest()
for dp,dn,fn in os.walk("/home/test/Codex"):
    if any(dp.startswith(s) for s in skip_dirs): dn[:]=[]; continue
    for f in fn:
        p=os.path.join(dp,f)
        try: sz=os.path.getsize(p)
        except OSError: continue
        k=(f,sz)
        if k in drive and not p.startswith(canon_prefix):
            if sha(p)==drive[k]: hits[os.path.dirname(p)].append((f,sz))
tot=0
for k,v in sorted(hits.items()):
    b=sum(x[1] for x in v); tot+=b
    print(f"{b/1e6:8.1f} MB  {len(v):3d} files  {k}")
print(f"TOTAL duplicate-of-Drive outside canonical: {tot/1e9:.2f} GB")
json.dump({k:v for k,v in hits.items()},open("dupes_outside_canonical.json","w"),indent=1)
