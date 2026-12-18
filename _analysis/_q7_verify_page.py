# -*- coding: utf-8 -*-
import json
import re

s = open(r"D:\Cyc Rose\Bara_re\_analysis\quiz7\0102.html", encoding="utf-8").read()
print("input.unk css:", "input.unk" in s)
print("cls unk:", '(p.state === "unknown") ? "unk"' in s)
i = s.find("const DATA =")
d, end = json.JSONDecoder().raw_decode(s[i + len("const DATA = "):])
u = [p for p in d["pc"] if p["state"] == "unknown"]
print("unknown 行", len(u), "mapped=True", sum(1 for p in u if p["mapped"]))
print("unknown 样例", u[0] if u else None)
i = s.find("<script>")
j = s.find("</script>", i)
open(r"D:\Cyc Rose\Bara_re\_analysis\quiz7\_check.js", "w", encoding="utf-8").write(s[i + 8:j])
