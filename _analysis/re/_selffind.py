"""_selffind.py — 在正文窗口对象（合成钩子的 self）里找"这一行有语音/语音多长"。

思路：硬件断点只能盯 4 个 4 字节，覆盖不了整个对象，所以改成**拍快照分组比**：
  · 每出现一条新行（REC2 的 chap/rec 变化），马上读一遍 self 的 0x2000 字节；
  · 用日志判断这一行有没有**引擎自己播的语音**（PC 事件落在 [行-120ms, 行+400ms]）；
  · 对每个偏移比较两组：有语音的行 值都落在 [200, 40000]，没语音的行 值都 < 200
    —— 这就是"语音时长(ms)"的签名；
  · 顺便把有语音那组的值和该语音的**真实时长**对照（差值小就更可信）。

用法：python _analysis\\re\\_selffind.py [观察秒数=150] [对象字节=0x2000]
"""
import ctypes
import ctypes.wintypes as wt
import os
import re
import struct
import subprocess
import sys
import time

import numpy as np

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
psapi = ctypes.WinDLL("psapi", use_last_error=True)

ROOT = r"D:\Cyc Rose\Bara_re"
LOG = os.path.join(os.environ["TEMP"], "JPVoice.log")
_DUR = {}


def pid_of(name="Bara_re.exe"):
    out = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH", "/FI",
                                   "IMAGENAME eq %s" % name],
                                  text=True, encoding="mbcs", errors="replace")
    return int([p.strip('"') for p in out.splitlines()[0].split('","')][1])


def open_proc():
    h = k32.OpenProcess(0x0418, False, pid_of())
    if not h:
        raise SystemExit("OpenProcess failed")
    return h


def rd(h, addr, n):
    buf = (ctypes.c_char * n)()
    got = ctypes.c_size_t()
    if not k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, n, ctypes.byref(got)):
        return None
    return bytes(buf[:got.value])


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
            return int(t[vid] * 1000)
    return 0


def self_addr():
    try:
        txt = open(LOG, encoding="utf-8", errors="replace").read()[-400000:]
    except OSError:
        return 0
    m = re.findall(r"self=([0-9A-F]{6,8})", txt)
    return int(m[-1], 16) if m else 0


def tail(path, pos):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            f.seek(pos)
            chunk = f.read()
            pos = f.tell()
    except OSError:
        return [], [], pos
    lines, pcs = [], []
    for ln in chunk.splitlines():
        p = ln.split("\t")
        if len(p) < 4 or not p[0].isdigit():
            continue
        t = int(p[0])
        if p[1] == "REC2":
            m = re.search(r"chap=(\d+) rec=(\d+)", p[3])
            if m:
                lines.append((t, int(m.group(1)), int(m.group(2))))
        elif p[1] == "PC":
            pcs.append((t, p[3].strip()))
    return lines, pcs, pos


def main():
    secs = int(sys.argv[1]) if len(sys.argv) > 1 else 150
    size = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0x2000
    h = open_proc()
    mw = self_addr()
    print("self = %08X  采 %d 字节 / %d 秒" % (mw, size, secs), flush=True)
    if not mw:
        raise SystemExit("日志里没有 self=，先跑一段游戏")

    pos = os.path.getsize(LOG) if os.path.exists(LOG) else 0
    last = None
    samples = []            # (t, chap, rec, bytes)
    pcs = []
    t0 = time.time()
    while time.time() - t0 < secs:
        ls, ev, pos = tail(LOG, pos)
        for t, c, r in ls:
            if (c, r) == last:
                continue
            last = (c, r)
            d = rd(h, mw, size)
            if d and len(d) == size:
                samples.append((t, c, r, d))
                print("  line %8d chap=%d rec=%-4d sn=%d" % (t, c, r, len(samples)),
                      flush=True)
        pcs += ev
        time.sleep(0.05)

    print("采到 %d 行，PC 事件 %d 条" % (len(samples), len(pcs)), flush=True)
    if len(samples) < 8:
        print("样本太少")
        return

    # 给每行标"有没有引擎语音"，并记下时长
    out = []
    for i, (t, c, r, d) in enumerate(samples):
        vs = [dur_ms(v) for (pt, v) in pcs if t - 120 <= pt <= t + 400]
        out.append(dict(t=t, chap=c, rec=r, arr=np.frombuffer(d, dtype=np.uint32),
                        voice=sum(vs), nv=len(vs)))
    nv = [o for o in out if o["voice"] == 0]
    yv = [o for o in out if o["voice"] > 0]
    print("有语音 %d 行 / 无语音 %d 行" % (len(yv), len(nv)))
    if len(yv) < 3 or len(nv) < 3:
        print("两组样本太少，再多跑一会儿")
        return

    hits = []
    for off in range(0, size // 4):
        a = [int(o["arr"][off]) for o in yv]
        b = [int(o["arr"][off]) for o in nv]
        if not (all(200 <= x <= 40000 for x in a) and all(x < 200 for x in b)):
            continue
        match = sum(1 for x, o in zip(a, yv) if abs(x - o["voice"]) <= 400)
        hits.append((match, off * 4, a, b, [o["voice"] for o in yv]))
    hits.sort(reverse=True)
    print("\n=== 候选（值像「语音毫秒数」）===")
    for match, off, a, b, vs in hits[:12]:
        print("  self+0x%04X  与真实时长吻合 %d/%d" % (off, match, len(a)))
        print("      有语音: %s" % a[:8])
        print("      真时长: %s" % vs[:8])
        print("      无语音: %s" % b[:6])


main()
