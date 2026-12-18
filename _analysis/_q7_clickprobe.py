# -*- coding: utf-8 -*-
"""_q7_clickprobe.py —— 在 付録 画面上逐点试点击，自动判断"画面有没有换掉"。

用法：
    python _analysis\_q7_clickprobe.py 404:170,404:200,...      # 显式点列表（客户区 x:y）
    python _analysis\_q7_clickprobe.py --grid 200:620:40 170:500:25   # 网格

判定「换屏」：先把「变化很小」的基线拿到（同一屏连拍两张），
再比较点击后的整图差异；蝴蝶有扇翅动画，所以用「差异像素占比 > 6%」当阈值。

命中就打印 ★ 并存图，**然后继续**（用 --stop 让它命中即停）。
"""
import ctypes
import ctypes.wintypes as wt
import os
import sys
import time

import numpy as np
from PIL import Image

u32 = ctypes.WinDLL("user32", use_last_error=True)

ROOT = r"D:\Cyc Rose\Bara_re"
WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)


class RECT(ctypes.Structure):
    _fields_ = [("L", wt.LONG), ("T", wt.LONG), ("R", wt.LONG), ("B", wt.LONG)]


class POINT(ctypes.Structure):
    _fields_ = [("X", wt.LONG), ("Y", wt.LONG)]


def pid_of(name="Bara_re"):
    import subprocess
    out = subprocess.check_output(
        ["tasklist", "/FO", "CSV", "/NH", "/FI", "IMAGENAME eq %s.exe" % name],
        text=True, encoding="mbcs", errors="replace")
    line = out.splitlines()[0]
    if "," not in line:
        raise SystemExit("Bara_re.exe 没在跑")
    return int(line.split('","')[1])


def main_win(pid):
    found = []

    def cb(h, l):
        p = wt.DWORD(0)
        u32.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value == pid:
            cr = RECT()
            u32.GetClientRect(h, ctypes.byref(cr))
            n = u32.GetWindowTextLengthW(h)
            buf = ctypes.create_unicode_buffer(n + 2)
            u32.GetWindowTextW(h, buf, n + 2)
            cls = ctypes.create_unicode_buffer(128)
            u32.GetClassNameW(h, cls, 128)
            if "Baranokini" in cls.value:
                found.append((h, cr.R - cr.L, cr.B - cr.T))
        return True

    u32.EnumWindows(WNDENUMPROC(cb), 0)
    return found[0]


def bring(hwnd):
    u32.ShowWindow(hwnd, 9)
    u32.SetWindowPos(hwnd, wt.HWND(-1), 0, 0, 0, 0, 0x0001 | 0x0002)
    fg = u32.GetForegroundWindow()
    t1 = u32.GetWindowThreadProcessId(fg, None)
    t2 = ctypes.windll.kernel32.GetCurrentThreadId()
    u32.AttachThreadInput(t2, t1, True)
    u32.BringWindowToTop(hwnd)
    u32.SetForegroundWindow(hwnd)
    u32.SetActiveWindow(hwnd)
    u32.AttachThreadInput(t2, t1, False)


def origin(hwnd):
    p = POINT(0, 0)
    u32.ClientToScreen(hwnd, ctypes.byref(p))
    return p.X, p.Y


def click(hwnd, x, y, hold=450):
    """多步移动（产生多次 WM_MOUSEMOVE，有的引擎靠这个更新 hover）再按住。"""
    ox, oy = origin(hwnd)
    cx = u32.GetCursorPos
    cur = POINT()
    cx(ctypes.byref(cur))
    sx, sy = ox + x, oy + y
    for i in range(1, 6):
        u32.SetCursorPos(int(cur.X + (sx - cur.X) * i / 5.0),
                         int(cur.Y + (sy - cur.Y) * i / 5.0))
        time.sleep(0.03)
    u32.SetCursorPos(sx, sy)
    time.sleep(0.15)
    u32.mouse_event(0x0002, 0, 0, 0, None)
    time.sleep(hold / 1000.0)
    u32.mouse_event(0x0004, 0, 0, 0, None)


def grab(hwnd):
    """PrintWindow 截图（只取图像数组）"""
    from ctypes import byref
    g32 = ctypes.WinDLL("gdi32", use_last_error=True)
    wr = RECT()
    u32.GetWindowRect(hwnd, byref(wr))
    w, h = wr.R - wr.L, wr.B - wr.T
    hdc = u32.GetDC(hwnd)
    mdc = g32.CreateCompatibleDC(hdc)
    bmp = g32.CreateCompatibleBitmap(hdc, w, h)
    old = g32.SelectObject(mdc, bmp)
    ok = u32.PrintWindow(hwnd, mdc, 2) or u32.PrintWindow(hwnd, mdc, 0)

    class BIH(ctypes.Structure):
        _fields_ = [("s", wt.DWORD), ("w", wt.LONG), ("h", wt.LONG), ("p", wt.WORD),
                    ("b", wt.WORD), ("c", wt.DWORD), ("si", wt.DWORD), ("x", wt.LONG),
                    ("y", wt.LONG), ("cu", wt.DWORD), ("ci", wt.DWORD)]

    bi = BIH()
    bi.s = ctypes.sizeof(BIH)
    bi.w, bi.h, bi.p, bi.b = w, -h, 1, 32
    buf = ctypes.create_string_buffer(w * h * 4)
    g32.GetDIBits(mdc, bmp, 0, h, buf, byref(bi), 0)
    arr = np.frombuffer(buf.raw, np.uint8).reshape(h, w, 4)[:, :, :3].astype(np.int16)
    g32.SelectObject(mdc, old)
    g32.DeleteObject(bmp)
    g32.DeleteDC(mdc)
    u32.ReleaseDC(hwnd, hdc)
    return arr, ok


def diff(a, b):
    d = np.abs(a - b).max(axis=2)
    return float((d > 24).mean())


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    stop = "--stop" in sys.argv
    pts = []
    if args and args[0] == "--grid":
        pass
    if args and ":" in args[0] and "," in args[0] and len(args[0].split(",")[0].split(":")) == 3:
        pass
    # 显式列表
    if args and ":" in args[0]:
        for tok in args[0].split(","):
            x, y = tok.split(":")
            pts.append((int(x), int(y)))

    pid = pid_of()
    hwnd, cw, ch = main_win(pid)
    bring(hwnd)
    time.sleep(0.4)
    base, ok = grab(hwnd)
    time.sleep(0.5)
    base2, _ = grab(hwnd)
    noise = diff(base, base2)
    print("窗口 %dx%d printwindow=%s  动画噪声=%.3f%%" % (cw, ch, ok, noise * 100))

    outdir = os.path.join(ROOT, "_analysis", "_q7probe")
    os.makedirs(outdir, exist_ok=True)
    for i, (x, y) in enumerate(pts):
        click(hwnd, x, y)
        time.sleep(1.0)
        cur, _ = grab(hwnd)
        d = diff(base, cur)
        hit = d > max(0.06, noise * 3)
        Image.fromarray(cur.astype(np.uint8)).save(
            os.path.join(outdir, "%02d_%d_%d%s.png" % (i, x, y, "_HIT" if hit else "")))
        print("%2d  client=(%3d,%3d)  diff=%.2f%%  %s" % (i, x, y, d * 100, "★HIT" if hit else ""))
        if hit:
            if stop:
                print("★ 停在 (%d,%d)；图在 %s" % (x, y, outdir))
                return
            # 右键退回，等画面恢复
            ox, oy = origin(hwnd)
            u32.SetCursorPos(ox + 400, oy + 300)
            time.sleep(0.15)
            u32.mouse_event(0x0008, 0, 0, 0, None)
            time.sleep(0.15)
            u32.mouse_event(0x0010, 0, 0, 0, None)
            time.sleep(1.2)
            base, _ = grab(hwnd)
            print("      (已右键退回，重取基线)")
    print("done")


main()
