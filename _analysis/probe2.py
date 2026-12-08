import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
rows=[r for r in open(r"D:\Cyc Rose\Bara_re\_analysis\vmc_pool.tsv",encoding="utf-8").read().splitlines() if not r.startswith("#") and not r.startswith("file")]
it=[(k,int(p),v) for f,k,p,v in (r.split("\t") for r in rows) if f=="0106"]
for j in range(2848, 2902):
    k,p,v=it[j]
    print(f"[{j}] {k:<3} {v[:64]}")
