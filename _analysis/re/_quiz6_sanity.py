# -*- coding: utf-8 -*-
"""16 章 HTML 的 DATA 都能 JSON 解析、行数/编号自洽 —— 改完数据后的快速体检。"""
import glob, io, json, os, re, sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.path.join(HERE, "..", "quiz6"))
bad = 0
for p in sorted(glob.glob(os.path.join(OUT, "[0-9]*.html"))):
    html = open(p, encoding="utf-8").read()
    m = re.search(r"const DATA = (\{.*?\});\s*\n", html, re.S)
    try:
        d = json.loads(m.group(1))
    except Exception as e:
        print("  ✗ %s 解析失败 %s" % (os.path.basename(p), e))
        bad += 1
        continue
    pc = d["pc"]
    nums_ok = all(r["no"] == i for i, r in enumerate(pc))
    pre_ok = all(int(k) < len(pc) for k in d["pre"])
    dup = len(pc) != len({id(r) for r in pc})
    print("  %s 行 %-5d pre %-4d 编号连续=%s 预填下标合法=%s"
          % (os.path.basename(p), len(pc), len(d["pre"]), nums_ok, pre_ok))
    if not (nums_ok and pre_ok):
        bad += 1
print("问题文件 %d 个" % bad)
