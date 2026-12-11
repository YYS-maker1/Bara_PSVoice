"""_verify_native.py — 用实机日志交叉验证"判成原生"的那些行：引擎当时到底有没有播原生语音。

日志里：
  AV-PC  <id>            = 引擎自己播了这一句的 PC 原生语音（说明真有原生语音）
  AV-PLAY <afs> <id>     = 补丁播的（说明这段没有原生语音）
  后面紧跟 REC2/RECV 能看出是哪一句。

做法：拿 native_dropped.txt 里的每一行台词，在日志的 LINE 记录里找同一句，
看它前后有没有 AV-PC / AV-PLAY。
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
LOG = os.path.join(os.environ.get("TEMP", r"C:\Users\Cecil\AppData\Local\Temp"), "JPVoice.log")
DROP = os.path.join(ROOT, "_analysis", "quiz6", "native_dropped.txt")
PUNCT = set("「」『』（）()…―—－-〜〜~!！?？、。,.・:：♪☆★")


def norm(s):
    s = s.replace("\r\n", "").replace("\n", "").replace("\u3000", "").replace(" ", "")
    return "".join(c for c in s if c not in PUNCT)


def body_of(t):
    for ch in "「『（(":
        k = t.find(ch)
        if k >= 0 and k <= 12:
            return t[k:]
    return t


def main():
    want = sys.argv[1] if len(sys.argv) > 1 else None
    rows = []
    for line in io.open(DROP, encoding="utf-8", errors="replace"):
        if line.startswith("#"):
            continue
        c = line.rstrip("\n").split("\t")
        if len(c) < 6:
            continue
        if want and c[0] != want:
            continue
        rows.append(c)

    ev = []
    for line in io.open(LOG, encoding="utf-8", errors="replace"):
        p = line.rstrip("\n").split("\t")
        if len(p) < 3 or p[0].startswith("#"):
            continue
        ev.append(p)

    # 逐行找：日志里出现过这句（LINE/CMPTXT），且之后 6 条事件内有 AV-PC 还是 AV-PLAY
    stat = {"pc": 0, "play": 0, "unknown": 0}
    samples = []
    for ch, no, spk, text, num, nvid in rows:
        k = norm(body_of(text))[:24]
        if len(k) < 4:
            stat["unknown"] += 1
            continue
        verdict = None
        for i, p in enumerate(ev):
            if p[1] not in ("LINE", "CMPTXT") or len(p) < 4:
                continue
            if k not in norm(p[3]):
                continue
            for q in ev[i + 1:i + 8]:
                if q[1] == "AV-PC":
                    verdict = "pc"
                    break
                if q[1] == "AV-PLAY":
                    verdict = "play"
                    break
            if verdict:
                break
        if verdict is None:
            stat["unknown"] += 1
        else:
            stat[verdict] += 1
            if len(samples) < 8:
                samples.append((ch, no, verdict, spk, text[:30], nvid))
    for s in samples:
        print("  %s 行%-5s %-4s %-5s %-32s 判原生=%s" % s)
    n = sum(stat.values())
    print("核对了 %d 条：日志显示真有原生语音 %d、其实是补丁播的 %d、日志里没遇到 %d"
          % (n, stat["pc"], stat["play"], stat["unknown"]))


main()
