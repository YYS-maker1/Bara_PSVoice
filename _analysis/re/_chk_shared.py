# -*- coding: utf-8 -*-
"""检查 0102 补回的共享字面量「先生……？」是否落在正确位置（2335/2336 之间）。"""
import json, re, sys, io, os

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
Q = os.path.join(HERE, "..", "quiz6", "0102.html")

html = open(Q, encoding="utf-8").read()
m = re.search(r"const DATA = (\{.*?\});\s*\n", html, re.S)
data = json.loads(m.group(1))

pc = data["pc"]
target = "先生"
hits = [i for i, r in enumerate(pc) if target in r["text"]]
print("总行数", len(pc))
for i in hits:
    print("--- 下标", i, "no", pc[i]["no"], pc[i]["kind"], pc[i].get("speaker"), "|", pc[i]["text"])
    for j in range(max(0, i - 3), min(len(pc), i + 4)):
        r = pc[j]
        pre = data["pre"].get(str(j))
        print("   %5d n=%-6s %-5s %-8s nt=%-6s | %s   pre=%s"
              % (j, r["no"], r["kind"], r.get("speaker") or "", r.get("nvid") or "", r["text"][:34], pre))
