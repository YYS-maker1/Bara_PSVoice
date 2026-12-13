"""_vstop_gap.py — 把一段日志里"每句语音到底放了多久"摆出来，用于「音声を続ける」A/B。

对每个 WAVPLAY：
  · 应播毫秒 = len/2/rate*1000
  · 实播毫秒 = 后面紧跟的 WAVSTOP played=（没有 WAVSTOP 就是放到下一次 WAVPLAY 或到现在）
  · 谁把它停的 = WAVSTOP/VSTOP（我们掐的）/ 下一个 WAVPLAY（被新语音顶掉）/ 没停（放完了）

用法: python _analysis/_vstop_gap.py [日志路径] [起始字节偏移] [只看最后N行]
"""
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
LOG = sys.argv[1] if len(sys.argv) > 1 and os.path.exists(sys.argv[1]) else \
    os.path.join(os.environ["TEMP"], "JPVoice.log")
OFF = int(sys.argv[2]) if len(sys.argv) > 2 else 0
TAIL = int(sys.argv[3]) if len(sys.argv) > 3 else 40

EV = ("WAVPLAY", "WAVSTOP", "VSTOP", "REC2", "AV-PLAY", "PV-SELF")


def main():
    with open(LOG, "rb") as f:
        f.seek(OFF)
        txt = f.read().decode("utf-8", "replace")
    ev = []
    for ln in txt.splitlines():
        p = ln.split("\t")
        if len(p) < 2 or not p[0].isdigit():
            continue
        if p[1] in EV:
            ev.append((int(p[0]), p[1], p[2] if len(p) > 2 else "",
                       p[3] if len(p) > 3 else ""))

    rows = []
    cur = None
    for (t, k, v, m) in ev:
        if k == "WAVPLAY":
            mm = re.search(r"(\d+)b", m)
            n = int(mm.group(1)) if mm else 0
            cur = dict(t=t, bytes=n, expect=n / 2.0 / 48000.0 * 1000.0,
                       stop_t=None, stop_done=None, vstop=0, nextvoice=None,
                       nextrec=None)
            rows.append(cur)
        elif k == "WAVSTOP" and cur is not None and cur["stop_t"] is None:
            ms = re.search(r"played=(\d+)ms", m)
            dn = re.search(r"done=(\d)", m)
            cur["stop_t"] = int(ms.group(1)) if ms else -1
            cur["stop_done"] = int(dn.group(1)) if dn else -1
        elif k == "VSTOP" and cur is not None and cur["vstop"] == 0:
            cur["vstop"] = t
        elif k == "REC2" and cur is not None:
            mm = re.search(r"vid=(\S+)", m)
            if mm and cur["nextrec"] is None and t > cur["t"]:
                cur["nextrec"] = mm.group(1)

    print("%-9s %-6s %-7s %-8s %-7s %s" % ("开播t", "应播s", "实播s", "谁停的", "VSTOP", "下一句 vid"))
    for r in rows[-TAIL:]:
        exp = r["expect"] / 1000.0
        if r["stop_t"] is not None and r["stop_t"] >= 0:
            act = r["stop_t"] / 1000.0
            who = "WAVSTOP(%s)" % ("播完" if r["stop_done"] == 1 else "被掐")
        else:
            act = float("nan")
            who = "无（还在放/断开时已结束）"
        print("%-9d %-6.2f %-7.2f %-8s %-7s %s"
              % (r["t"], exp, act, who, "Y" if r["vstop"] else "-",
                 r["nextrec"] or ""))


main()
