import json,re,sys
sys.stdout.reconfigure(encoding="utf-8",errors="replace")
h=open(r"D:\Cyc Rose\Bara_re\_analysis\scene_quiz.html",encoding="utf-8").read()
pages=json.loads(re.search(r"const PAGES = (\[.*?\]);", h, re.S).group(1))
print("\n页数 %d：" % len(pages))
for p in pages: print("   %-12s PS %3d / PC %3d" % (p["pair"], len(p["ps"]), len(p["pc"])))
