import zipfile, hashlib, os, json, collections
ROOTS=["/home/test/Codex/factor_minier/data","/home/test/Codex/factor_minier/data_locks","/home/test/Codex/factor_minier/config"]
def sha(path=None, fobj=None):
    h=hashlib.sha256()
    f=fobj or open(path,"rb")
    for ch in iter(lambda: f.read(1<<22), b""): h.update(ch)
    if not fobj: f.close()
    return h.hexdigest()
# index local files by (basename,size)
idx=collections.defaultdict(list)
for r in ROOTS:
    for dp,dn,fn in os.walk(r):
        for f in fn:
            p=os.path.join(dp,f)
            if p.endswith(".zip"): continue
            idx[(f,os.path.getsize(p))].append(p)
cache={}
out={}
for s in ["MNQ","MGC","MCL","MYM"]:
    z=zipfile.ZipFile(f"{s}/{s}-factor-minier-data-20260805.zip")
    man={e["archive_path"]:e for e in json.loads(z.read(f"{s}/MANIFEST.json"))["files"]}
    rows=[]
    for i in z.infolist():
        if i.is_dir(): continue
        n=i.filename
        if n.endswith(("MANIFEST.json","README.md")): continue
        with z.open(i) as f: hz=sha(fobj=f)
        man_ok = (n in man and man[n]["sha256"]==hz)
        matches=[]
        for p in idx.get((os.path.basename(n),i.file_size),[]):
            if p not in cache: cache[p]=sha(p)
            if cache[p]==hz: matches.append(p)
        rows.append(dict(archive_path=n,size=i.file_size,manifest_sha_ok=man_ok,local_matches=matches))
    out[s]=rows
    nm=sum(1 for r in rows if r["local_matches"])
    print(f"== {s}: {len(rows)} files, manifest sha ok {sum(r['manifest_sha_ok'] for r in rows)}, identical local copy found {nm}, NOT found {len(rows)-nm}")
    for r in rows:
        if not r["local_matches"]: print("   NO LOCAL MATCH:", r["archive_path"], r["size"])
json.dump(out,open("zip_vs_local.json","w"),indent=1)
