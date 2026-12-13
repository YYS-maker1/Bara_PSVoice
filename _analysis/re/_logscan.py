# -*- coding: utf-8 -*-
"""从巨大的 JPVoice.log 里找「聡い人」/「彼にあそこまでさせた」附近，看那一带的 REC2 / AV-PLAY 记录。"""
import io, os, sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
LOG = os.path.join(os.environ["TEMP"], "JPVoice.log")

NEEDLE = "聡い人が気付かず".encode("cp932", "replace")
NEEDLE2 = "彼にあそこまでさせた".encode("cp932", "replace")

hits = [(0, 0)]
buf = b""
keep = 6000      # 保留 6000 字节上下文
tail = []
with open(LOG, "rb") as f:
    off = 0
    while True:
        chunk = f.read(1 << 20)
        if not chunk:
            break
        data = buf + chunk
        base = off - len(buf)
        for nd, tag in ((NEEDLE, "A"), (NEEDLE2, "B")):
            i = data.find(nd)
            while i >= 0:
                hits.append((base + i, tag))
                i = data.find(nd, i + 1)
        tail.append((base, data[-keep:]))
        buf = data[-keep:]
        off += len(chunk)
        tail = tail[-4:]

hits = hits[1:]
print("命中次数", len(hits), " 最后几处：", hits[-6:])

# 打印最后两次命中的上下文
for pos, tag in hits[-2:]:
    print("\n\n########## %s @%d ##########" % (tag, pos))
    with open(LOG, "rb") as f:
        f.seek(max(0, pos - 2500))
        seg = f.read(6500)
    for line in seg.split(b"\r\n"):
        try:
            t = line.decode("utf-8")
        except UnicodeDecodeError:
            t = line.decode("cp932", "replace")
        if any(k in t for k in ("REC2", "AV-PLAY", "RECCONT", "RECBURST", "AV-", "LINE", "ok", "text")):
            print("   ", t[:200])
