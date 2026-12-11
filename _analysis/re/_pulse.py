"""_pulse.py — 实验：在**补丁语音播放期间**不停把 [CGame+0x76D4+ch*4] 打回 1。

依据：ini `arm=1`（含这一笔）时 `rec 18` 的间隔 3.64s → 8.86s；
`arm=2`（只写 +0x6DCC）时完全没变（还是 3.64s）。所以起作用的是这个计数。
这个脚本不改 DLL，直接当"外部看门狗"：
    盯日志 -> 新出现 `NATIVE-PLAY <ch> pzNNNNNN` -> 从 pz.vtb 查时长
    -> 在这条语音播放期间每 40ms 把 [CGame+0x76D4+ch*4] 写回 1
然后看这一行的间隔是不是变成 ≈ 语音时长。

用法：python _analysis\\re\\_pulse.py [观察秒数=120]
"""
import ctypes
import ctypes.wintypes as wt
import os
import re
import struct
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
psapi = ctypes.WinDLL("psapi", use_last_error=True)

ROOT = r"D:\Cyc Rose\Bara_re"
LOG = os.path.join(os.environ["TEMP"], "JPVoice.log")
CGAME_RVA = 0x1AE554
OFF_COUNTER = 0x76D4
_DUR = {}


def pid_of(name="Bara_re.exe"):
    out = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH", "/FI",
                                   "IMAGENAME eq %s" % name],
                                  text=True, encoding="mbcs", errors="replace")
    return int([p.strip('"') for p in out.splitlines()[0].split('","')][1])


def open_proc():
    h = k32.OpenProcess(0x0438, False, pid_of())
    if not h:
        raise SystemExit("OpenProcess failed")
    return h


def mod_base(h):
    arr = (ctypes.c_void_p * 8)()
    need = wt.DWORD(0)
    psapi.EnumProcessModules(h, arr, ctypes.sizeof(arr), ctypes.byref(need))
    return arr[0]


def rd(h, addr, n):
    buf = (ctypes.c_char * n)()
    got = ctypes.c_size_t()
    if not k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, n, ctypes.byref(got)):
        return None
    return bytes(buf[:got.value])


def wr(h, addr, n, val):
    v = struct.pack("<I", val)
    got = ctypes.c_size_t()
    return bool(k32.WriteProcessMemory(h, ctypes.c_void_p(addr), v, n, ctypes.byref(got)))


def pz_dur(vid):
    if not vid.startswith("pz"):
        return None
    if "t" not in _DUR:
        vt = open(os.path.join(ROOT, "cdvaw", "pz.vtb"), "rb").read()
        vp = open(os.path.join(ROOT, "cdvaw", "pz.vpk"), "rb").read()
        d = {}
        for k in range(len(vt) // 12):
            rid = vt[k * 12:k * 12 + 8].rstrip(b"\0").decode("latin1")
            off = struct.unpack_from("<I", vt, k * 12 + 8)[0]
            try:
                dsz = struct.unpack_from("<I", vp, 0x40 + off + 40)[0]
                rate = struct.unpack_from("<I", vp, 0x40 + off + 24)[0]
                if rate:
                    d[rid] = dsz / 2.0 / rate
            except Exception:
                pass
        _DUR["t"] = d
    return _DUR["t"].get(vid)


def tail(path, pos):
    out = []
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            f.seek(pos)
            chunk = f.read()
            pos = f.tell()
    except OSError:
        return out, pos
    for ln in chunk.splitlines():
        p = ln.split("\t")
        if len(p) >= 4 and p[0].isdigit() and p[1] == "NATIVE-PLAY":
            out.append((int(p[0]), int(p[2]), p[3].strip()))
    return out, pos


def main():
    secs = int(sys.argv[1]) if len(sys.argv) > 1 else 120
    h = open_proc()
    mb = mod_base(h)
    cg = int.from_bytes(rd(h, mb + CGAME_RVA, 4), "little")
    print("CGame=%08X 观察 %d 秒（脉冲 [CGame+0x76D4+ch*4]=1）" % (cg, secs), flush=True)
    pos = os.path.getsize(LOG) if os.path.exists(LOG) else 0
    active = []          # (end_tick, ch, pz, dur)
    t0 = time.time()
    n_pulse = 0
    while time.time() - t0 < secs:
        now = k32.GetTickCount()
        ev, pos = tail(LOG, pos)
        for tick, ch, pz in ev:
            d = pz_dur(pz)
            if not d:
                continue
            # 日志的 tick 是 DLL 相对时间，这里只用"从现在起 d 秒"这个相对量
            active.append([now + int(d * 1000) + 300, ch, pz, d])
            print("  voice %s ch=%d %.2fs -> 脉冲到 +%.1fs" % (pz, ch, d, d + 0.3), flush=True)
        active = [a for a in active if a[0] > now]
        for a in active:
            if wr(h, cg + OFF_COUNTER + a[1] * 4, 4, 1):
                n_pulse += 1
        time.sleep(0.04)
    print("脉冲写入 %d 次" % n_pulse)


main()
