# -*- coding: utf-8 -*-
import io, os, sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
LOG = os.path.join(os.environ["TEMP"], "JPVoice.log")

for enc in ("utf-8", "cp932"):
    nd = "聡い人が気付かず".encode(enc, "replace")
    cnt, last = 0, -1
    with open(LOG, "rb") as f:
        while True:
            c = f.read(1 << 22)
            if not c:
                break
            i = c.find(nd)
            while i >= 0:
                cnt += 1
                last = i
                i = c.find(nd, i + 1)
    print(enc, "命中", cnt)

# 末尾 30 行
print("\n=== 日志末 30 行 ===")
with open(LOG, "rb") as f:
    f.seek(max(0, os.path.getsize(LOG) - 40000))
    seg = f.read()
for line in seg.split(b"\r\n")[-30:]:
    try:
        t = line.decode("utf-8")
    except UnicodeDecodeError:
        t = line.decode("cp932", "replace")
    print("   ", t[:180])
