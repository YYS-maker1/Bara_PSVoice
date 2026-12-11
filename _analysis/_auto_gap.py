"""_auto_gap.py — 判定测试：引擎的"自动翻页"到底等不等语音。

读 %TEMP%\\JPVoice.log，按时间顺序取出正文里每条新记录（REC2 的首次出现），
算它到下一条的间隔，并标出这一条有没有我们的补丁语音（AV-PLAY）以及语音时长。

判据：
  · 间隔随语音时长变化（有语音的明显更长）→ 引擎**在等通道/语音** → 我们已经是"合法公民"；
  · 间隔恒定（有语音/没语音差不多）→ 引擎**按固定延时/脚本记账** → 需要动第 ④ 层。

用法：python _auto_gap.py [起始行号]
"""
import re
import sys
import struct
import os

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
LOG = os.path.join(os.environ["TEMP"], "JPVoice.log")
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
    start = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    dur = {}
    lines = open(LOG, encoding="utf-8", errors="replace").read().splitlines()
    ev = []          # (t, kind, payload)
    for i, ln in enumerate(lines):
        if i < start:
            continue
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
        elif kind == "AV-PLAY":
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

    # 合并：把 PLAY 归到时间最近的上一行
    print("%-7s %-24s %-9s %-8s %s" % ("t", "行(chap/rec)", "vid", "间隔s", "播放的pz / 时长"))
    prev_t = None
    for t, chap, rec, vid, play in rows:
        if prev_t is None:
            gap = "-"
        else:
            gap = "%.2f" % ((t - prev_t) / 1000.0)
        prev_t = t
        d = dur.get(play, None) if play else None
        print("%-7d chap=%-4d rec=%-5d %-9s %-8s %s" % (t, chap, rec, vid, gap,
                                                        (play or "-") + ("  %.2fs" % d if d else "")))


main()
