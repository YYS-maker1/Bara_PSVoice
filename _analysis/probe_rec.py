import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import vmc_pairs as P

recs, exact, info = P.extract("0106")
print("minptr(word) =", info[1])
lo = int(sys.argv[1]) if len(sys.argv) > 1 else 3344
hi = int(sys.argv[2]) if len(sys.argv) > 2 else 3356
for r in recs[lo:hi]:
    t = (r["txt"] or "")[:44].replace("\r\n", "|")
    print(f"--- rec pos={r['pos']} no={r['no']} id={r['id']} txt={t!r}")
    print(f"    others: {r['others'][:6]}")
    print(f"    flags : {r['flags'][:6]}")
