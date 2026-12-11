import json,re,sys
sys.stdout.reconfigure(encoding="utf-8",errors="replace")
h=open(r"D:\Cyc Rose\Bara_re\_analysis\scene_quiz.html",encoding="utf-8").read()
m=re.search(r"const PAGES = (\[.*?\]);", h, re.S)
pages=json.loads(m.group(1))
print("\n前 6 页内容量：")
for p in pages[:6]:
    print("   %-12s PS %3d / PSP %3d / PC %3d" % (p["pair"], len(p["ps"]), len(p["psp"]), len(p["pc"])))
