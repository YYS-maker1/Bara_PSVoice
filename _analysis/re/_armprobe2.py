"""_armprobe2.py — 同时盯 **CGame 通道区** 和 **正文窗口对象**，看引擎 arm 一条语音时写了什么。

为什么两个都要看：
  · CGame(+0x6ED8 起) 是通道区：实测 arm 只写 id + 0x76D4=1（+0x6DCC 一个指针），
    **不碰掩码 0x76E4**，也没有"时长"那种东西 —— 所以"等语音"的状态不在通道区。
  · 正文窗口对象（合成钩子日志里的 self，本会话 0x0AAAF318）是消息状态所在；
    引擎 arm 语音时如果顺带把"这一句有语音/语音还在播"记在它身上，这里会露出来。

用法：python _analysis\\re\\_armprobe2.py [秒数=90] [MW基址hex=0]
        MW基址传 0 就自动从日志里取最近的 `self=XXXXXXXX`。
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
SELF_RE = re.compile(r"self=([0-9A-F]{6,8})")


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


REC_RE = re.compile(r"REC2\t\d+\tchap=(\d+) rec=(\d+)")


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
        if a != last_rec():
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
    mw = int(sys.argv[2], 16) if len(sys.argv) > 2 and sys.argv[2] != "0" else 0
    h = open_proc()
    mb = mod_base(h)
    cg = int.from_bytes(rd(h, mb + CGAME_RVA, 4), "little")
    if not mw:
        try:
            txt = open(LOG, encoding="utf-8", errors="replace").read()[-400000:]
            hits = SELF_RE.findall(txt)
            if hits:
                mw = int(hits[-1], 16)
        except OSError:
            pass
    print("CGame = %08X   MW(self) = %08X" % (cg, mw), flush=True)
    if len(sys.argv) <= 1:
        print("先把自动模式打开…", flush=True)
    if not ensure_auto_on():
        print("⚠ 自动模式开不起来，可能没有事件", flush=True)

    off = 0
    try:
        for ln in open(LOG, encoding="utf-8", errors="replace").readlines()[-50:]:
            p = ln.split("\t")
            if p[0].isdigit():
                off = int(k32.GetTickCount()) - int(p[0])
    except OSError:
        pass

    # (名字, 绝对基址, 偏移起点, 长度)
    regions = [("CG", cg, 0x6D00, 0xB00)]
    if mw:
        regions.append(("MW", mw, 0, 0x2000))
    prev = {}
    for tag, base, off0, ln in regions:
        prev[tag] = np.frombuffer(rd(h, base + off0, ln), dtype=np.uint32).copy()

    pos = os.path.getsize(LOG) if os.path.exists(LOG) else 0
    changes, events = [], []
    t0 = time.time()
    while time.time() - t0 < secs:
        time.sleep(0.025)
        for tag, base, off0, ln in regions:
            cur = rd(h, base + off0, ln)
            if cur is None or len(cur) != ln:
                continue
            cur = np.frombuffer(cur, dtype=np.uint32)
            p = prev[tag]
            if len(cur) != len(p):
                prev[tag] = cur.copy()
                continue
            d = np.nonzero(cur != p)[0]
            if len(d):
                tick = k32.GetTickCount()
                for i in d:
                    changes.append((tick, tag, off0 + int(i) * 4, int(p[i]), int(cur[i])))
                prev[tag] = cur.copy()
        ev, pos = tail_events(LOG, pos)
        for (t, k, v) in ev:
            events.append((t + off, k, v))

    print("变化 %d 条，事件 %d 条" % (len(changes), len(events)), flush=True)
    with open(OUT, "w", encoding="utf-8") as f:
        for e in events:
            f.write("EV %d %s %s\n" % e)
        for c in changes:
            f.write("CH %d %s %06X %d %d\n" % c)

    for tick, kind, vid in events:
        if kind != "PC":
            continue
        print("\n=== %s %s ===" % (kind, vid), flush=True)
        seen = set()
        for ct, tag, o, a, b in changes:
            if tick - 700 <= ct <= tick + 700:
                if tag == "MW" and not (0 <= o < 0xA00):
                    pass
                print("  %+6dms %s+%04X  %d -> %d" % (ct - tick, tag, o, a, b), flush=True)
        if not seen:
            pass


main()
