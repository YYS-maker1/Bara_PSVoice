# -*- coding: utf-8 -*-
"""_rectest_small.py — 用 Rectest 跑**少量行**（避开 DLL 的"突发"判定），
验证真正的 REC2 游标路径：给定 (章, 行号...) 按顺序喂，看识别结果。

用法：py _analysis\\re\\_rectest_small.py 0102 531 532 533
"""
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
AN = os.path.abspath(os.path.join(HERE, ".."))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
QUIZ = os.path.join(AN, "quiz6")
ANS = os.path.join(ROOT, "_answer", "quiz6")
LOG = os.path.join(os.environ["TEMP"], "JPVoice.log")
EXE = os.path.join(ROOT, "_Rectest.exe")
if not os.path.exists(EXE):
    EXE = os.path.join(ROOT, "_jp", "out", "Rectest.exe")

ch = sys.argv[1]
nos = [int(x) for x in sys.argv[2:]]
h = io.open(os.path.join(QUIZ, ch + ".html"), encoding="utf-8").read()
d = json.loads(re.search(r"const DATA = (\{.*?\});\s*\n", h, re.S).group(1))
want = []
for line in io.open(os.path.join(ANS, "scene6_%s.tsv" % ch), encoding="utf-8"):
    c = line.rstrip("\n").split("\t")
    if len(c) >= 11 and c[3].isdigit() and int(c[3]) in nos:
        want.append((int(c[3]), c[5].strip(), c[7].strip()))

src = os.path.join(os.environ["TEMP"], "_rectest_small.txt")
with open(src, "wb") as f:
    for no in nos:
        t = d["pc"][no - 1]["text"].replace("\n", "")
        f.write(t.encode("cp932", "replace") + b"\r\n")
if os.path.exists(LOG):
    shutil.move(LOG, LOG + ".bak-small-" + time.strftime("%H%M%S"))
r = subprocess.run([EXE, src], capture_output=True, text=True, errors="replace")
print((r.stdout or "").strip())
got = []
for line in io.open(LOG, encoding="utf-8", errors="replace"):
    c = line.rstrip("\n").split("\t")
    if len(c) >= 4 and c[1] in ("REC2", "REC2B"):
        m = re.search(r"chap=(\d+) rec=(\d+) vid=(\S+)", c[3])
        if m:
            got.append((c[1], int(m.group(1)), int(m.group(2)), m.group(3)))
for (typ, gc, gr, gv), no in zip(got, nos):
    print("  行%-5d %-5s → 章%d 条%-5d %-10s  %s"
          % (no, typ, gc, gr, gv, d["pc"][no - 1]["text"][:34].replace("\n", "⏎")))
if len(got) != len(nos):
    print("  !! 只记到 %d 条 REC2" % len(got))
