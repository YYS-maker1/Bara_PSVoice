"""_auto_gap2.py — 自动模式间隔 + **原生引擎配音**对照（归属修正版）。

归属（这一轮实测出来的，别再搞错）：
  · `REC2` 是**消息合成时**打的；引擎自己的语音（`PC` 钩子）比它**早约 47ms** 开始，
    所以要归到"第一个 t >= 事件 t"的那一行；
  · 我们自己的补丁语音（`AV-PLAY`）是在识别出记录之后才播的，比 `REC2` 晚，
    所以要归到"最后一个 t <= 事件 t"的那一行。

判据（对每一行）：
  语音结束时刻 end = max(该行每条语音的 开始时刻 + 时长)
  间隔 gap  >=  end - 行开始时刻  ->  引擎**等住了**；否则"被切了"。

用法：python _analysis\\_auto_gap2.py [只看最后N行]
"""
import bisect
import os
import re
import struct
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
LOG = os.path.join(os.environ["TEMP"], "JPVoice.log")
ROOT = r"D:\Cyc Rose\Bara_re"
_DUR = {}


def vtb_dur(prefix):
    if prefix in _DUR:
        return _DUR[prefix]
    vtb = os.path.join(ROOT, "cdvaw", prefix + ".vtb")
    vpk = os.path.join(ROOT, "cdvaw", prefix + ".vpk")
    out = {}
    if os.path.exists(vtb) and os.path.exists(vpk):
        vt = open(vtb, "rb").read()
        vp = open(vpk, "rb").read()
        for k in range(len(vt) // 12):
            rid = vt[k * 12:k * 12 + 8].rstrip(b"\0").decode("latin1")
            off = struct.unpack_from("<I", vt, k * 12 + 8)[0]
            try:
                dsz = struct.unpack_from("<I", vp, 0x40 + off + 40)[0]
                rate = struct.unpack_from("<I", vp, 0x40 + off + 24)[0]
                if rate:
                    out[rid] = dsz / 2.0 / rate
            except Exception:
                pass
    _DUR[prefix] = out
    return out


def dur_of(vid):
    if not vid or vid == "-":
        return None
    for n in (2, 4):
        tbl = vtb_dur(vid[:n])
        if vid in tbl:
            return tbl[vid]
    return None


def main():
    tail = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    lines = open(LOG, encoding="utf-8", errors="replace").read().splitlines()
    line_ev, voice_ev = [], []
    for ln in lines:
        p = ln.split("\t")
        if len(p) < 3 or not p[0].isdigit():
            continue
        t, kind = int(p[0]), p[1]
        if kind in ("REC2", "REC2B"):
            m = re.search(r"chap=(\d+) rec=(\d+)", p[3])
            if m:
                line_ev.append((t, int(m.group(1)), int(m.group(2))))
        elif kind == "AV-PLAY":
            voice_ev.append((t, "patch", p[3].strip()))
        elif kind == "PC":
            voice_ev.append((t, "native", p[3].strip()))

    rows, last = [], None
    for t, chap, rec in line_ev:
        if (chap, rec) == last:
            continue
        last = (chap, rec)
        rows.append(dict(t=t, chap=chap, rec=rec, voices=[]))
    ts = [r["t"] for r in rows]

    for t, kind, vid in voice_ev:
        if kind == "native":
            i = bisect.bisect_left(ts, t)
        else:
            i = bisect.bisect_right(ts, t) - 1
        if 0 <= i < len(rows):
            rows[i]["voices"].append((kind, vid, t))

    for i in range(len(rows) - 1):
        rows[i]["gap"] = (rows[i + 1]["t"] - rows[i]["t"]) / 1000.0

    print("%-6s %-6s %-8s %-8s %s" % ("chap", "rec", "间隔s", "语音", "判定"))
    prev = None
    for r in rows[-tail:]:
        if r["chap"] != prev:
            print("--- chap=%d ---" % r["chap"])
            prev = r["chap"]
        gap = r.get("gap")
        gs = "%.2f" % gap if gap is not None else "-"
        if not r["voices"]:
            print("%-6d %-6d %-8s %-8s %s" % (r["chap"], r["rec"], gs, "-", ""))
            continue
        desc, end = [], -10 ** 9
        for kind, vid, t in r["voices"]:
            d = dur_of(vid)
            desc.append("%s%s(%s)" % ("*" if kind == "patch" else "", vid,
                                      "%.1f" % d if d else "?"))
            if d:
                end = max(end, t + d * 1000.0)
        if gap is None or end < 0:
            verdict = ""
        else:
            need = (end - r["t"]) / 1000.0
            verdict = "等住了(需%.1f)" % need if gap >= need - 0.15 else \
                      "被切了(需%.1f 差%.1f)" % (need, need - gap)
        print("%-6d %-6d %-8s %-8s %s" % (r["chap"], r["rec"], gs,
                                           " ".join(desc), verdict))


main()
