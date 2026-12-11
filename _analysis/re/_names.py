import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")
t = open(r"D:\Cyc Rose\Bara_re\spt\namecol.xtx", "rb").read().decode("cp932", "replace")
lines = [l for l in t.replace("\r", "\n").split("\n") if l.strip()]
print("count", len(lines))
for i, l in enumerate(lines):
    print("%2d %s" % (i, l))
print()
t2 = open(r"D:\Cyc Rose\Bara_re\spt\charaname.xtx", "rb").read().decode("cp932", "replace")
print(t2.replace("\r", "\n"))
print("=== selist")
t3 = open(r"D:\Cyc Rose\Bara_re\spt\selist.xtx", "rb").read().decode("cp932", "replace")
print(t3.replace("\r", "\n")[:1500])
