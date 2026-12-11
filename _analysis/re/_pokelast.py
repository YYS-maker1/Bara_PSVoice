"""_pokelast.py — 验证 CGame+0x2D4（语音时长 ms）是不是自动翻页的判据。

做法：开着自动模式，**这一行没有语音**（日志里没有 PC 事件）时，
在行刚出现后把 CGame+0x2D4 / +0x2D8 蛮设成 12000（12 秒），并持续刷新 3 秒，
然后看这一行的间隔是不是变成 ≈12 秒。
若变长 -> 这就是路 C 要设的字段；若不变 -> 它只是"记录"，判据在别处（或只在合成时读一次）。

用法：python _analysis\\re\\_pokelast.py [测试行数=3] [毫秒=12000]
输出：屏幕 + 每行间隔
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

LOG = os.path.join(os.environ["TEMP"], "JPVoice.log")
CGAME_RVA = 0x1AE554
OFF_LEN = 0x2D4


def pid_of(name="Bara_re.exe"):
    out = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH", "/FI",
                                   "IMAGENAME eq %s" % name],
                                  text=True, encoding="mbcs", errors="replace")
    return int([p.strip('"') for p in out.splitlines()[0].split('","')][1])


def open_proc(write=True):
    h = k32.OpenProcess(0x0438 if write else 0x0418, False, pid_of())
    if not h:
        raise SystemExit("OpenProcess failed")
    return h


def mod_base(h):
    arr = (ctypes.c_void_p * 8)()
    need = wt.DWORD(0)
    psapi.EnumProcessModules(h, arr, ctypes.sizeof(arr), ctypes.byref(need))
    return arr[0]


def rd(h, a, n):
    b = (ctypes.c_char * n)()
    g = ctypes.c_size_t()
    if not k32.ReadProcessMemory(h, ctypes.c_void_p(a), b, n, ctypes.byref(g)):
        return None
    return bytes(b[:g.value])


def wr(h, a, v):
    d = struct.pack("<I", v & 0xFFFFFFFF)
    g = ctypes.c_size_t()
    return bool(k32.WriteProcessMemory(h, ctypes.c_void_p(a), d, 4, ctypes.byref(g)))


REC_RE = re.compile(r"REC2\t\d+\tchap=(\d+) rec=(\d+)")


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
            m = REC_RE.search(ln)
            if m:
                lines.append((t, int(m.group(1)), int(m.group(2))))
        elif p[1] == "PC":
            pcs.append((t, p[3].strip()))
    return lines, pcs, pos


def main():
    want = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    ms = int(sys.argv[2]) if len(sys.argv) > 2 else 12000
    h = open_proc()
    mb = mod_base(h)
    cg = int.from_bytes(rd(h, mb + CGAME_RVA, 4), "little")
    print("CGame=%08X  CGame+0x%X=%08X" % (cg, OFF_LEN, cg + OFF_LEN), flush=True)
    print("当前值: +2D4=%d +2D8=%d" % (
        int.from_bytes(rd(h, cg + 0x2D4, 4), "little"),
        int.from_bytes(rd(h, cg + 0x2D8, 4), "little")), flush=True)

    pos = os.path.getsize(LOG) if os.path.exists(LOG) else 0
    last = None
    done = 0
    prev_t = None
    while done < want:
        lines, pcs, pos = tail(LOG, pos)
        if not lines:
            time.sleep(0.05)
            continue
        for t, c, r in lines:
            if (c, r) == last:
                continue
            # 上一行到这里 = 上一行的间隔
            if prev_t is not None:
                print("  行 chap=%d rec=%d 间隔 %.2fs" % (c, r, (t - prev_t) / 1000.0),
                      flush=True)
            prev_t = t
            last = (c, r)
            has_voice = any(t - 150 <= pt <= t + 250 for pt, _ in pcs)
            if has_voice:
                print("    （有引擎语音，跳过）", flush=True)
                continue
            if done >= want:
                continue
            print("    -> 蛮设 +2D4/+2D8 = %d ms（持续 3 秒）" % ms, flush=True)
            t_end = time.time() + 3.0
            while time.time() < t_end:
                wr(h, cg + 0x2D4, ms)
                wr(h, cg + 0x2D8, ms)
                time.sleep(0.05)
            done += 1
        time.sleep(0.05)
    print("完成 %d 次" % done, flush=True)


main()
