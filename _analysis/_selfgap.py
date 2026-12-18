"""_selfgap.py — 自播（native=0）验收：自动模式下"引擎有没有等我们这一句"。

读 %TEMP%\\JPVoice.log，按 REC2 的首次出现切行，把每行的
  · SELFWAIT dur（我们写进引擎的倒计时 = n/rate*1000 + 950）
  · 实际停留时间（到下一行的间隔）
摆在一起比。判据：
  停留 >= 语音本身时长(n/rate)            -> 语音没被下一句顶掉
  停留 ≈ dur                              -> 自动翻页真的按我们的 dur 走

用法: python _analysis\\_selfgap.py [日志路径] [只看最后N行]
"""
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
LOG = sys.argv[1] if len(sys.argv) > 1 and os.path.exists(sys.argv[1]) else \
    os.path.join(os.environ["TEMP"], "JPVoice.log")
TAIL = int(sys.argv[2]) if len(sys.argv) > 2 else 40


def main():
    print("log: %s" % LOG)
    rows = []        # [t, chap, rec, vid, play_t, pz, n, dur]
    pend = {}
    for ln in open(LOG, encoding="utf-8", errors="replace"):
        p = ln.rstrip("\n").split("\t")
        if len(p) < 3 or not p[0].isdigit():
            continue
        t, kind = int(p[0]), p[1]
        if kind in ("REC2", "REC2B"):
            m = re.search(r"chap=(\d+) rec=(\d+) vid=(\S+)", p[3])
            if not m:
                continue
            key = (int(m.group(1)), int(m.group(2)))
            if rows and (rows[-1][1], rows[-1][2]) == key:
                continue
            rows.append([t, key[0], key[1], m.group(3), None, None, 0, 0])
        elif kind in ("AV-PLAY", "NATIVE-PLAY"):
            if rows:
                q = p[3].split()
                rows[-1][4] = t
                rows[-1][5] = q[-1]
        elif kind == "SELFWAIT":
            mm = re.search(r"dur1=(-?\d+) dur2=(-?\d+) old=(-?\d+) n=(\d+) rate=(\d+)", p[3])
            if mm and rows:
                rows[-1][6] = int(mm.group(4))
                rows[-1][7] = int(mm.group(1))
            else:
                mm = re.search(r"dur=(-?\d+) old=(-?\d+) n=(\d+) rate=(\d+)", p[3])
                if mm and rows:
                    rows[-1][6] = int(mm.group(3))
                    rows[-1][7] = int(mm.group(1))

    print("%-9s %-6s %-6s %-8s %-10s %-9s %-8s %s"
          % ("t", "chap", "rec", "停留s", "语音", "语音s", "dur s", "判定"))
    bad = 0
    shown = rows[-TAIL:]
    for i, r in enumerate(shown):
        t, chap, rec, vid, pt, pz, n, dur = r
        idx = rows.index(r)
        if idx + 1 < len(rows):
            gap = (rows[idx + 1][0] - t) / 1000.0
        else:
            continue
        if not n:
            print("%-9d %-6d %-6d %-8.2f %-10s %-9s %-8s %s"
                  % (t, chap, rec, gap, (pz or "-"), "", "", "（无补丁语音）"))
            continue
        sec = n / 48000.0
        d = dur / 1000.0
        if gap + 0.05 >= sec:
            v = "OK 放完"
        else:
            v = "!! 被切"
            bad += 1
        print("%-9d %-6d %-6d %-8.2f %-10s %-9.2f %-8.2f %s"
              % (t, chap, rec, gap, pz, sec, d, v))
    if bad:
        print("\n有 %d 行语音没放完（停留 < 语音时长）" % bad)
    else:
        print("\n所有带语音的行都放完了")


main()
