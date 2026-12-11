"""_auto_gap.py — 判定测试：引擎的"自动翻页"到底等不等语音。

读 %TEMP%\\JPVoice.log（verbose=1），按时间顺序取出正文里每条新记录（REC2 的首次出现），
算**这一行被显示了多久**（= 到下一行的间隔），并标出这一条播的语音 id 与时长。

⚠ 2026-12-11 修正：旧版把"到上一行的间隔"打在了本行上，整体错一行
   （所以"rec 18 = 3.64s"其实是 rec 17 的停留时间）。现在 gap 就是本行的停留时间。

判据：
  · 补丁语音行的停留时间 ≈ 语音时长（+ 引擎自己的 ~1.7s 收尾）→ 引擎在等我们播完；
  · 明显小于语音时长 → 语音被下一句顶掉。

用法：python _analysis\\_auto_gap.py [日志路径] [只看最后N行]
"""
import re
import sys
import struct
import os

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
LOG = sys.argv[1] if len(sys.argv) > 1 and os.path.exists(sys.argv[1]) else \
    os.path.join(os.environ["TEMP"], "JPVoice.log")
TAIL = int(sys.argv[2]) if len(sys.argv) > 2 else 10000
ROOT = r"D:\Cyc Rose\Bara_re"


def load_dur():
    """pz 条目 -> 秒（从 pz.vtb + vpk 的 WAV 头读）"""
    vtb = os.path.join(ROOT, "cdvaw", "pz.vtb")
    vpk = os.path.join(ROOT, "cdvaw", "pz.vpk")
    if not (os.path.exists(vtb) and os.path.exists(vpk)):
        return {}
    vt = open(vtb, "rb").read()
    vp = open(vpk, "rb").read()
    recs = {}
    for k in range(len(vt) // 12):
        rid = vt[k * 12:k * 12 + 8].rstrip(b"\0").decode("latin1")
        recs[rid] = struct.unpack_from("<I", vt, k * 12 + 8)[0]
    out = {}
    for rid, off in recs.items():
        try:
            dsz = struct.unpack_from("<I", vp, 0x40 + off + 40)[0]
            rate = struct.unpack_from("<I", vp, 0x40 + off + 24)[0]
            out[rid] = dsz / 2.0 / rate
        except Exception:
            pass
    return out


def main():
    dur = load_dur()
    print("log: %s" % LOG)
    lines = open(LOG, encoding="utf-8", errors="replace").read().splitlines()
    ev = []          # (t, kind, payload)
    for i, ln in enumerate(lines):
        p = ln.split("\t")
        if len(p) < 3:
            continue
        t = int(p[0]) if p[0].isdigit() else None
        if t is None:
            continue
        kind = p[1]
        if kind in ("REC2", "REC2B"):
            m = re.search(r"chap=(\d+) rec=(\d+) vid=(\S+)", p[3])
            if m:
                ev.append((t, "LINE", (int(m.group(1)), int(m.group(2)), m.group(3))))
        elif kind in ("AV-PLAY", "NATIVE-PLAY"):
            ev.append((t, "PLAY", p[3].strip()))

    # 每章只认"新记录"（同一 rec 连续出现算同一条）
    rows = []
    last = None
    for t, k, v in ev:
        if k == "LINE":
            if v == last:
                continue
            last = v
            rows.append([t, v[0], v[1], v[2], None])
        elif k == "PLAY" and rows:
            rows[-1][4] = v

    # gap = 本行的停留时间（到下一行）
    print("%-9s %-7s %-6s %-9s %-6s %s" % ("t", "chap", "rec", "rec停留s", "vid", "播放的语音 / 时长"))
    for i, (t, chap, rec, vid, play) in enumerate(rows):
        if i < len(rows) - 1:
            gap = "%.2f" % ((rows[i + 1][0] - t) / 1000.0)
        else:
            gap = "-"
        d = dur.get(play, None) if play else None
        print("%-9d chap=%-4d rec=%-5d %-9s %-6s %s" % (
            t, chap, rec, gap, vid, (play or "-") + ("  %.2fs" % d if d else "")))


main()
