import json,re,sys
sys.stdout.reconfigure(encoding="utf-8",errors="replace")
h=open(r"D:\Cyc Rose\Bara_re\_analysis\scene_quiz.html",encoding="utf-8").read()
pages=json.loads(re.search(r"const PAGES = (\[.*?\]);", h, re.S).group(1))
print("页数", len(pages))
for p in pages:
    if "幹彦" in p["pair"] or "誠司" in p["pair"]:
        print("  %s  PS=%d PC=%d note=%s" % (p["pair"], len(p["ps"]), len(p["pc"]), p.get("note","")))
        print("   PS 末尾 3 条:", [x["title"] for x in p["ps"][-3:]])
print("  （共 %d 页，含 要＆誠司 独立页？%s）" % (len(pages), any("誠司" in p["pair"] for p in pages)))
