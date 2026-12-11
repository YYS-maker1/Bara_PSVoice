"""_armprobe.py — 看引擎"自己 arm 一条语音"时到底往 CGame 里写了什么。

盯住 CGame + 0x6D00 .. 0x7800（通道 id 数组 / 每通道计数 / 通道位掩码 / 模式），
每 25ms 采一次，变化全记下来；同时抓日志里新出现的 `PC <id>`（引擎开播那一刻）。
最后按事件打印时间线：事件前 800ms ~ 后 1200ms 内 CGame 的每一次变化。

用法：
    python _analysis\\re\\_armprobe.py [秒数=90] [自动开自动模式=1]
输出：屏幕时间线 + _analysis\\_arm.txt
"""
import ctypes
import ctypes.wintypes as wt
import os
import re
import subprocess
import sys
import time

import numpy as np

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
u32 = ctypes.WinDLL("user32", use_last_error=True)
psapi = ctypes.WinDLL("psapi", use_last_error=True)

LOG = os.path.join(os.environ["TEMP"], "JPVoice.log")
ROOT = r"D:\Cyc Rose\Bara_re"
OUT = os.path.join(ROOT, "_analysis", "_arm.txt")
HWND = 0x01330CB6
MENU_ITEM = (642, 273)
MENU_KEY = 0x4D
CGAME_RVA = 0x1AE554
REG_OFF = 0x6D00
REG_LEN = 0x0B00
REC_RE = re.compile(r"REC2\t\d+\tchap=(\d+) rec=(\d+)")

# 关心的偏移（相对 CGame）
WATCH = {
    0x270: "mode",
    0x76E4: "mask",
}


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


def post_key(vk):
    scan = u32.MapVirtualKeyW(vk, 0)
    lp = 1 | (scan << 16)
    u32.PostMessageW(HWND, 0x0100, vk, lp)
    time.sleep(0.04)
    u32.PostMessageW(HWND, 0x0101, vk, lp | 0xC0000000)


def click(cx, cy, hold=0.35):
    p = wt.POINT(0, 0)
    u32.ClientToScreen(HWND, ctypes.byref(p))
    u32.SetCursorPos(p.x + cx, p.y + cy)
    time.sleep(0.2)
    u32.mouse_event(0x0002, 0, 0, 0, None)
    time.sleep(hold)
    u32.mouse_event(0x0004, 0, 0, 0, None)
    time.sleep(0.12)


def last_rec():
    try:
        d = open(LOG, encoding="utf-8", errors="replace").readlines()[-200:]
    except OSError:
        return None
    for ln in reversed(d):
        m = REC_RE.search(ln)
        if m:
            return (int(m.group(1)), int(m.group(2)))
    return None


def ensure_auto_on():
    for _ in range(4):
        a = last_rec()
        time.sleep(3.0)
        b = last_rec()
        if a != b:
            return True
        post_key(MENU_KEY)
        time.sleep(0.75)
        click(*MENU_ITEM)
        time.sleep(0.4)
    return False


def tail_events(path, pos):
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
        if len(p) >= 4 and p[0].isdigit() and p[1] in ("PC", "AV-PLAY"):
            out.append((int(p[0]), p[1], p[3].strip()))
    return out, pos


def main():
    secs = int(sys.argv[1]) if len(sys.argv) > 1 else 90
    h = open_proc()
    mb = mod_base(h)
    cg = int.from_bytes(rd(h, mb + CGAME_RVA, 4), "little")
    print("CGame = %08X  采 [%04X, %04X)" % (cg, REG_OFF, REG_OFF + REG_LEN), flush=True)

    if len(sys.argv) <= 2 or sys.argv[2] != "0":
        print("先把自动模式打开…", flush=True)
        ok = ensure_auto_on()
        print("自动模式 =", "开" if ok else "开不起来（下面可能没有事件）", flush=True)

    off = 0
    try:
        for ln in open(LOG, encoding="utf-8", errors="replace").readlines()[-50:]:
            p = ln.split("\t")
            if p[0].isdigit():
                off = int(k32.GetTickCount()) - int(p[0])
    except OSError:
        pass
    print("日志 tick 偏移 = %d" % off, flush=True)

    prev = rd(h, cg + REG_OFF, REG_LEN)
    prev = np.frombuffer(prev, dtype=np.uint32).copy()
    pos = os.path.getsize(LOG) if os.path.exists(LOG) else 0
    changes, events = [], []
    t0 = time.time()
    while time.time() - t0 < secs:
        time.sleep(0.025)
        cur = rd(h, cg + REG_OFF, REG_LEN)
        if cur is None or len(cur) != REG_LEN:
            continue
        cur = np.frombuffer(cur, dtype=np.uint32)
        d = np.nonzero(cur != prev)[0]
        if len(d):
            tick = k32.GetTickCount()
            for i in d:
                changes.append((tick, REG_OFF + int(i) * 4, int(prev[i]), int(cur[i])))
            prev = cur.copy()
        ev, pos = tail_events(LOG, pos)
        for (t, k, v) in ev:
            events.append((t + off, k, v))

    print("变化 %d 条，事件 %d 条" % (len(changes), len(events)), flush=True)
    with open(OUT, "w", encoding="utf-8") as f:
        for e in events:
            f.write("EV %d %s %s\n" % e)
        for c in changes:
            f.write("CH %d %06X %d %d\n" % c)

    def name(off_):
        return WATCH.get(off_, "")

    for tick, kind, vid in events:
        if kind != "PC":
            continue
        print("\n=== %s  %d  %s ===" % (kind, tick, vid), flush=True)
        for ct, o, a, b in changes:
            if tick - 800 <= ct <= tick + 1200:
                tag = ""
                if o == 0x76E4:
                    tag = " ← 掩码"
                elif 0x76D4 <= o < 0x76E4:
                    tag = " ← 计数[%d]" % ((o - 0x76D4) // 4)
                elif 0x6ED8 <= o < 0x76D4:
                    tag = " ← id[%d]+%X" % ((o - 0x6ED8) // 0x40, (o - 0x6ED8) % 0x40)
                print("  %+6dms  +%06X  %d -> %d%s" % (ct - tick, o, a, b, tag), flush=True)


main()
