# -*- coding: utf-8 -*-
"""干净地测一行：只喂一条，日志先清空，跑完打印该日志里所有 REC2/REC2B 行。

用法： py _analysis\\re\\_one_line.py 0105 378 [更多行号...]
"""
import io
import json
import os
import re
import subprocess
import sys
import time

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
AN = os.path.abspath(os.path.join(HERE, ".."))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
CH = sys.argv[1]
NOS = [int(x) for x in sys.argv[2:]]
LOG = os.path.join(os.environ["TEMP"], "JPVoice.log")
EXE = os.path.join(ROOT, "_Rectest.exe")
if not os.path.exists(EXE):
    EXE = os.path.join(ROOT, "_jp", "out", "Rectest.exe")

h = io.open(os.path.join(AN, "quiz6", CH + ".html"), encoding="utf-8").read()
d = json.loads(re.search(r"const DATA = (\{.*?\});\s*\n", h, re.S).group(1))

for no in NOS:
    src = os.path.join(os.environ["TEMP"], "_one_line.txt")
    with open(src, "wb") as f:
        f.write(d["pc"][no - 1]["text"].replace("\n", "").encode("cp932", "replace") + b"\r\n")
    if os.path.exists(LOG):
        os.remove(LOG)
    r = subprocess.run([EXE, src], capture_output=True, text=True, errors="replace")
    txt = d["pc"][no - 1]["text"].replace("\n", "⏎")[:44]
    print("\n行%-5d %s" % (no, txt))
    print("   " + (r.stdout or "").strip())
    if not os.path.exists(LOG):
        print("   （没有日志）")
        continue
    got = 0
    for line in io.open(LOG, encoding="utf-8", errors="replace"):
        c = line.rstrip("\n").split("\t")
        if len(c) >= 4 and c[1] in ("REC2", "REC2B", "RECTEST"):
            print("   %-7s %s" % (c[1], c[3][:110]))
            got += 1
    if not got:
        print("   （没有任何 REC2/REC2B —— 没认出来）")
