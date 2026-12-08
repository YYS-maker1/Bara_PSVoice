import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
rows=[r for r in open(r"D:\Cyc Rose\Bara_re\_analysis\vmc_pool.tsv",encoding="utf-8").read().splitlines() if not r.startswith("#") and not r.startswith("file")]
per={}
for r in rows:
    f,k,p,v=r.split("\t")
    per.setdefault(f,[]).append((k,int(p),v))
for F in ("0106",):
    it=per[F]
    for i,(k,p,v) in enumerate(it):
        if v=="mn070040":
            print("== mn070040 在", F, "第", i, "项 ==")
            for j in range(max(0,i-8), min(len(it), i+9)):
                kk,pp,vv=it[j]
                mark=" <<<" if j==i else ""
                print(f"  [{j:4d}] {pp:#08x} {kk:<3} {vv[:70]}{mark}")
