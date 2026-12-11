import json,re,sys
sys.stdout.reconfigure(encoding="utf-8",errors="replace")
h=open(r"D:\Cyc Rose\Bara_re\_analysis\scene_quiz.html",encoding="utf-8").read()
pages=json.loads(re.search(r"const PAGES = (\[.*?\]);", h, re.S).group(1))
print("页数", len(pages))
print("末页:", pages[-1]["pair"], "PS", len(pages[-1]["ps"]), "PC", len(pages[-1]["pc"]), "|", pages[-1].get("note",""))
