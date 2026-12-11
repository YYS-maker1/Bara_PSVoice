"""_vfind.py — 在 _vfield.txt 里找"= 当前 tick + 语音时长"的那种记账字段。

思路：如果引擎是靠"记一个结束时刻"来等语音，那么语音开播那一刻，
某个 dword 会变成 tick + 时长(ms) 附近的值。这个签名很硬，几乎不会误命中。

用法：python _analysis\\re\\_vfind.py [容差ms=300]
"""
import os
import re
import struct
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
LOG = os.path.join(os.environ["TEMP"], "JPVoice.log")
VF = os.path.join(ROOT, "_analysis", "_vfield.txt")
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
    tol = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    events, changes = [], []
    for ln in open(VF, encoding="utf-8"):
        p = ln.split()
        if p[0] == "EV":
            events.append((int(p[1]), p[2], p[3]))
        else:
            changes.append((int(p[1]), p[2].strip(), int(p[3]), int(p[4]), int(p[5])))
    print("事件 %d，变化 %d" % (len(events), len(changes)))
    changes.sort()
    ticks = [c[0] for c in changes]
    import bisect

    print("\n=== 签名：变成 tick+时长 附近 ===")
    for tick, kind, vid in events:
        d = dur_ms(vid)
        if not d:
            print("  %d %s %s  时长未知" % (tick, kind, vid))
            continue
        lo, hi = tick + d - tol, tick + d + tol
        i = bisect.bisect_left(ticks, tick - 300)
        found = []
        while i < len(changes) and changes[i][0] <= tick + 800:
            ct, reg, off, o, n = changes[i]
            if lo <= n <= hi or lo <= o <= hi:
                found.append((reg, off, o, n))
            i += 1
        print("  %d %s %s  时长%.0fms  期望值≈%d" % (tick, kind, vid, d, tick + d))
        for reg, off, o, n in found:
            print("      %s+0x%04X  %d -> %d" % (reg, off, o, n))
        if not found:
            print("      （没有匹配到）")


main()
