# -*- coding: utf-8 -*-
"""_q7_hovergrid.py —— 用 hover 高亮测出「活動写真」配对矩阵每一格的确切矩形。

原理：把鼠标停到格子外的空白处取基线，再移到候选点截图；
「变了的那块」就是被高亮的格子 —— 它的 bbox 就是格子的矩形（比看截图量准）。
"""
import ctypes
import ctypes.wintypes as wt
import json
import os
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
    out = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH", "/FI",
                                   "IMAGENAME eq %s.exe" % name],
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
            cls = ctypes.create_unicode_buffer(128)
            u32.GetClassNameW(h, cls, 128)
            if "Baranokini" in cls.value:
                cr = RECT()
                u32.GetClientRect(h, ctypes.byref(cr))
                found.append((h, cr.R, cr.B))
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


def move(hwnd, x, y, steps=4):
    ox, oy = origin(hwnd)
    cur = POINT()
    u32.GetCursorPos(ctypes.byref(cur))
    sx, sy = ox + x, oy + y
    for i in range(1, steps + 1):
        u32.SetCursorPos(int(cur.X + (sx - cur.X) * i / steps),
                         int(cur.Y + (sy - cur.Y) * i / steps))
        time.sleep(0.02)
    u32.SetCursorPos(sx, sy)


def grab(hwnd):
    from ctypes import byref
    g32 = ctypes.WinDLL("gdi32", use_last_error=True)
    wr = RECT()
    u32.GetWindowRect(hwnd, byref(wr))
    w, h = wr.R - wr.L, wr.B - wr.T
    hdc = u32.GetDC(hwnd)
    mdc = g32.CreateCompatibleDC(hdc)
    bmp = g32.CreateCompatibleBitmap(hdc, w, h)
    old = g32.SelectObject(mdc, bmp)
    u32.PrintWindow(hwnd, mdc, 2)
    u32.PrintWindow(hwnd, mdc, 0)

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
    return arr


def main():
    pid = pid_of()
    hwnd, cw, ch = main_win(pid)
    bring(hwnd)
    time.sleep(0.4)
    park = (20, ch - 30)
    move(hwnd, *park)
    time.sleep(0.5)

    # 高亮格的颜色实测 ≈ (46,111,179)：R 低、G 中、B 高，和蓝色/紫色花朵(15,3,83)分得开
    def hi_mask(arr):
        r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
        return (r > 20) & (r < 95) & (g > 80) & (b > 140) & ((g - r) > 35)

    # 候选：6 列 × 7 行（客户区粗估中心）
    cols = [233, 323, 411, 499, 589, 658]
    rows = [151, 197, 245, 292, 340, 387, 435]
    out = {}
    os.makedirs(os.path.join(ROOT, "_analysis", "_q7probe"), exist_ok=True)
    for ri, y in enumerate(rows):
        for ci, x in enumerate(cols):
            move(hwnd, x, y)
            time.sleep(0.3)
            cur = grab(hwnd)
            m = hi_mask(cur)
            n = int(m.sum())
            key = "%d_%d" % (ri + 1, ci + 1)
            if n < 1500:
                out[key] = None
                print("r%d c%d  client=(%3d,%3d)  无高亮(%d)" % (ri + 1, ci + 1, x, y, n))
                continue
            # 高亮格 ≈ 88x40，用「行/列方向的密度」找那块实心矩形（背景里只有零星点）
            rows_hit = np.nonzero(m.sum(axis=1) > 40)[0]
            if len(rows_hit) < 10:
                out[key] = None
                print("r%d c%d  行方向没有实心块(%d)" % (ri + 1, ci + 1, n))
                continue
            y0, y1 = int(rows_hit.min()), int(rows_hit.max())
            cols_hit = np.nonzero(m[y0:y1 + 1].sum(axis=0) > max(6, (y1 - y0) // 4))[0]
            x0, x1 = int(cols_hit.min()), int(cols_hit.max())
            cl = [x0 - 8, y0 - 31, x1 - 8, y1 - 31]   # 图像 → 客户区
            out[key] = cl
            print("r%d c%d  client=(%3d,%3d)  高亮 rect=%s  (%dx%d, 实心%d)" %
                  (ri + 1, ci + 1, x, y, cl, cl[2] - cl[0] + 1, cl[3] - cl[1] + 1, n))
    move(hwnd, *park)
    with open(os.path.join(ROOT, "_analysis", "quiz7", "grid_rects.json"), "w",
              encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("已写 _analysis/quiz7/grid_rects.json")


main()
