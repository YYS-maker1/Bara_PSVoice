import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
for fn in ("_seed2.txt", "_seed1.txt", "_seed_bl.txt"):
    raw = open(fn, "rb").read()
    txt = [l.strip() for l in open(fn, encoding="utf-8") if l.strip()]
    print(fn, "raw=", raw[:12].hex(), "lines=", [t for t in txt])
    for t in txt:
        print("   cp932:", t.encode("cp932").hex())
