import sys, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
def secs(p, enc="cp932"):
    out=[]
    for l in open(p, encoding=enc, errors="replace"):
        s=l.strip()
        if s.startswith("[") and s.endswith("]"): out.append(s[1:-1])
    return out
a=secs(r"D:\Cyc Rose\Bara_re\nya\scenevoice.xtx")
b=secs(r"D:\Cyc Rose\Bara_re\_analysis\scenevoice_ps2.txt", "utf-8")
print("PC %d 组:" % len(a)); print("   " + " | ".join(a))
print("PS2 %d 组:" % len(b)); print("   " + " | ".join(b))
print("\n交集:", sorted(set(a)&set(b)))
