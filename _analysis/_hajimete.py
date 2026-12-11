import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
def dump(path, enc, want):
    sec=None; out=[]
    for l in open(path, encoding=enc, errors="replace"):
        s=l.strip()
        if s.startswith("[") and s.endswith("]"):
            sec=s[1:-1]; continue
        if sec==want and s.startswith("@sc"):
            out.append(s)
    return out
ps=dump(r"D:\Cyc Rose\Bara_re\_analysis\scenevoice_ps2.txt","utf-8","あずさ＆憲実")
pc=dump(r"D:\Cyc Rose\Bara_re\nya\scenevoice.xtx","cp932","あずさ＆憲実")
print("PS2 あずさ＆憲実 %d 条，含『初めて』:" % len(ps))
for s in ps:
    if "初めて" in s: print("   ", s)
print("PC  あずさ＆憲実 %d 条，含『初めて』:" % len(pc))
for s in pc:
    if "初めて" in s: print("   ", s)
