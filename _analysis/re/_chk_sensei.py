# -*- coding: utf-8 -*-
"""列出 quiz 里正文恰好是「先生……？」的行，以及答案里 ps_vid=kn030144 的那条。"""
import io, json, os, re, sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
AN = os.path.abspath(os.path.join(HERE, ".."))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
html = open(os.path.join(AN, "quiz6", "0102.html"), encoding="utf-8").read()
data = json.loads(re.search(r"const DATA = (\{.*?\});\s*\n", html, re.S).group(1))

target = "「先生……？」"
print("=== quiz6 里正文 == %s 的行 ===" % target)
for i, r in enumerate(data["pc"]):
    if r["text"].strip() == target:
        print("  下标 %4d  no=%-5s kind=%-5s sp=%-6s nvid=%-9s pre=%s"
              % (i, r["no"], r["kind"], r.get("speaker") or "-", r.get("nvid") or "-", data["pre"].get(str(i))))

print("\n=== 答案文件里 ps_vid=kn030144 的行 ===")
ans = os.path.join(ROOT, "_answer", "scene_0102.tsv")
for line in open(ans, encoding="utf-8"):
    p = line.rstrip("\n").split("\t")
    if len(p) > 9 and p[8].startswith("kn030144"):
        print("   ", " | ".join(p[:11]))

print("\n=== 答案文件里 pc_text 含 先生……？ 的行 ===")
for line in open(ans, encoding="utf-8"):
    p = line.rstrip("\n").split("\t")
    if len(p) > 4 and "先生……？" in p[4]:
        print("   ", " | ".join(p[:11]))
