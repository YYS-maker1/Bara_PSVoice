import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
for name,path,enc in (("PS2","D:\\Cyc Rose\\Bara_re\\_analysis\\scenevoice_ps2.txt","utf-8"),
                      ("PC","D:\\Cyc Rose\\Bara_re\\nya\\scenevoice.xtx","cp932")):
    sec=None; hits=[]
    for l in open(path,encoding=enc,errors="replace"):
        s=l.strip()
        if s.startswith("[") and s.endswith("]"): sec=s[1:-1]; continue
        if s.startswith("@sc") and ("初めての…" in s or "nr120105" in s or "070301a" in s):
            hits.append((sec,s))
    print("== %s 全表里『初めての…』/nr120105/070301a ==" % name)
    for sec,s in hits: print("   [%s] %s" % (sec,s))
