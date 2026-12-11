"""_armend.py — 在 _arm.txt 里找"语音**播完**那一刻"变化的字段。

为什么找"播完"而不是"开播"：开播那一刻要写的东西太多（id、计数、缓冲），噪声大；
而"播完"那一刻只需要清一个状态。引擎等语音时，**清这个状态就是放行翻页的信号**，
所以它几乎肯定是一个单独的、干净的变化。

语音结束时刻 = PC 事件的 tick + 该 id 在 cdvaw\\<前缀>.vtb+.vpk 里的时长。

用法：python _analysis\\re\\_armend.py [容差ms=350]
"""
import collections
import os
import struct
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
ARM = os.path.join(ROOT, "_analysis", "_arm.txt")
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


def dur_ms(vid):
    for n in (2, 4):
        t = vtb_dur(vid[:n])
        if vid in t:
            return t[vid] * 1000.0
    return None


def main():
    tol = int(sys.argv[1]) if len(sys.argv) > 1 else 350
    evs, chs = [], []
    for ln in open(ARM, encoding="utf-8"):
        p = ln.split()
        if p[0] == "EV":
            evs.append((int(p[1]), p[2], p[3]))
        else:
            chs.append((int(p[1]), p[2], int(p[3], 16), int(p[4]), int(p[5])))
    pc = []
    for t, k, v in evs:
        if k == "PC":
            d = dur_ms(v)
            if d:
                pc.append((t, v, d))
    print("有已知时长的原生语音事件：%d 条" % len(pc))
    for t, v, d in pc:
        print("  %8d %s  %.1fs -> 结束于 %d" % (t, v, d / 1000, t + d))

    score = collections.Counter()
    detail = {}
    for t, v, d in pc:
        end = t + d
        seen = set()
        for ct, tag, o, a, b in chs:
            if end - tol <= ct <= end + tol:
                seen.add((tag, o))
        for k in seen:
            score[k] += 1
    print("\n=== 在「语音播完」窗口里变化的字段（按命中次数）===")
    for (tag, off), n in score.most_common(30):
        print("  %s+%04X  命中 %d/%d" % (tag, off, n, len(pc)))
        for t, v, d in pc[:3]:
            end = t + d
            for ct, tg, o, a, b in chs:
                if tg == tag and o == off and end - tol <= ct <= end + tol:
                    print("       %+5dms  %d -> %d" % (ct - end, a, b))
                    break


main()
