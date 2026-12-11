import os, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
d=r"D:\Cyc Rose\Bara_re\_analysis\scene_text\pc"
for ch in ("0307","0703","070301","0304"):
    p=os.path.join(d,ch+".txt")
    print("%s 存在=%s" % (ch, os.path.exists(p)))
# 在 PC 全部章里搜 "初めての…" 相关台词
for f in sorted(os.listdir(d)):
    if not f.endswith(".txt"): continue
    t=open(os.path.join(d,f),encoding="utf-8",errors="replace").read()
    if "初めて" in t:
        idx=t.find("初めて")
        print("   %-10s 命中，附近: %s" % (f, t[max(0,idx-30):idx+50].replace("\n","⏎")))
