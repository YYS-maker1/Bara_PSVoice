# -*- coding: utf-8 -*-
"""按偏移读日志：跑一次 Rectest，只看这次新增的日志。

用法： py _analysis\\re\\_one_line2.py 0105 371 378
"""
import io
import json
import os
import re
import subprocess
import sys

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

off0 = os.path.getsize(LOG) if os.path.exists(LOG) else 0
src = os.path.join(os.environ["TEMP"], "_one_line2.txt")
with open(src, "wb") as f:
    for no in NOS:
        f.write(d["pc"][no - 1]["text"].replace("\n", "").encode("cp932", "replace") + b"\r\n")
r = subprocess.run([EXE, src], capture_output=True, text=True, errors="replace")
print((r.stdout or "").strip())

with open(LOG, "rb") as f:
    f.seek(off0)
    new = f.read().decode("utf-8", "replace")
for line in new.splitlines():
    c = line.split("\t")
    if len(c) >= 4 and c[1] in ("REC2", "REC2B", "RECTEST", "RECS", "RECVOICE"):
        print("  %-7s %s" % (c[1], c[3][:110]))
print("\n喂进去的：")
for no in NOS:
    print("  行%-5d %r (cp932 %d 字节)" % (no, d["pc"][no - 1]["text"],
                                         len(d["pc"][no - 1]["text"].replace("\n", "").encode("cp932"))))
