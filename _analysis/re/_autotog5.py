"""_autotog5.py — 自动模式开关：**屏幕校验 + 菜单冻结**的翻转差分。

关键点（这一轮实测出来的）：
  · 「自動字幕送り」开着时，MENU 第 7 项右边会多一颗**红玫瑰**；
    菜单打开时那颗玫瑰像素数 ~900（关着 ~45）→ 可以据此**读状态**，
    不再靠"正文有没有推进"（那个在选项画面会误判）。
  · 菜单开着的时候引擎**暂停重画正文**，所以这时候采内存最安静。

流程：
    开菜单 -> 采样(带状态) -> 点第7项 -> 开菜单 -> 采样 -> ... 共 4 次
候选 = s0==s2 且 s1==s3 且 s0!=s1 的字节（只看 exe 映像 + 小块堆）

用法：python _autotog5.py [bool|all] [最大堆块 KB，默认 64]
"""
import ctypes
import ctypes.wintypes as wt
import subprocess
import sys
import time

import numpy as np
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
u32 = ctypes.WinDLL("user32", use_last_error=True)
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
g32 = ctypes.WinDLL("gdi32", use_last_error=True)
psapi = ctypes.WinDLL("psapi", use_last_error=True)

HWND = 0x01330CB6
MENU_ITEM = (642, 273)
BACK_ITEM = (612, 310)      # ゲエムに戻る
IMG_SIZE = 0x244000
ROSE_BOX = (295, 336, 650, 700)     # (y0,y1,x0,x1) 图像坐标
MENU_BOX = (55, 390, 540, 780)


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


class MBI(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_uint64), ("AllocationBase", ctypes.c_uint64),
                ("AllocationProtect", wt.DWORD), ("RegionSize", ctypes.c_uint64),
                ("State", wt.DWORD), ("Protect", wt.DWORD), ("Type", wt.DWORD)]


def small_regions(h, limit):
    addr, m = 0x10000, MBI()
    out = []
    while addr < 0x7FFF0000:
        if not k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(m),
                                  ctypes.sizeof(m)):
            break
        base, size = m.BaseAddress, m.RegionSize
        if size == 0:
            break
        if (m.State == 0x1000 and not (m.Protect & 0x101)
                and m.Type != 0x40000 and size <= limit):
            out.append((base, size))
        addr = base + size
    return out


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
    time.sleep(0.18)
    u32.mouse_event(0x0002, 0, 0, 0, None)
    time.sleep(hold)
    u32.mouse_event(0x0004, 0, 0, 0, None)
    time.sleep(0.12)


class BIH(ctypes.Structure):
    _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
                ("biPlanes", wt.WORD), ("biBitCount", wt.WORD),
                ("biCompression", wt.DWORD), ("biSizeImage", wt.DWORD),
                ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG),
                ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD)]


def bring():
    """PrintWindow 拿不到画面时（窗口不在前台，DirectDraw 那条路会返回黑帧）必须先把窗口推到前台。"""
    u32.ShowWindow(HWND, 9)
    u32.SetWindowPos(HWND, wt.HWND(-1), 0, 0, 0, 0, 0x0001 | 0x0002)
    fg = u32.GetForegroundWindow()
    t1 = u32.GetWindowThreadProcessId(fg, None)
    t2 = k32.GetCurrentThreadId()
    u32.AttachThreadInput(t2, t1, True)
    u32.BringWindowToTop(HWND)
    u32.SetForegroundWindow(HWND)
    u32.SetActiveWindow(HWND)
    u32.AttachThreadInput(t2, t1, False)
    time.sleep(0.35)


def grab():
    if u32.GetForegroundWindow() != HWND:
        bring()
    cr = wt.RECT()
    u32.GetClientRect(HWND, ctypes.byref(cr))
    w, h = cr.right - cr.left, cr.bottom - cr.top
    hdc = u32.GetDC(HWND)
    mdc = g32.CreateCompatibleDC(hdc)
    bmp = g32.CreateCompatibleBitmap(hdc, w, h)
    old = g32.SelectObject(mdc, bmp)
    u32.PrintWindow(HWND, mdc, 2)
    bi = BIH()
    bi.biSize = ctypes.sizeof(BIH)
    bi.biWidth = w
    bi.biHeight = -h
    bi.biPlanes = 1
    bi.biBitCount = 32
    buf = ctypes.create_string_buffer(w * h * 4)
    g32.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bi), 0)
    g32.SelectObject(mdc, old)
    g32.DeleteObject(bmp)
    g32.DeleteDC(mdc)
    u32.ReleaseDC(HWND, hdc)
    # GetDIBits 出来的是 BGRA，必须翻成 RGB，否则红/蓝互换（玫瑰、菜单底色判定全会错）
    a = np.frombuffer(buf, dtype=np.uint8).reshape(h, w, 4)[:, :, 2::-1].astype(np.int16)
    return a


def rose_px(a):
    y0, y1, x0, x1 = ROSE_BOX
    box = a[y0:y1, x0:x1]
    r, g, b = box[..., 0], box[..., 1], box[..., 2]
    return int(((r > 140) & (g < 95) & (b < 115) & (r - g > 60)).sum())


def menu_px(a):
    y0, y1, x0, x1 = MENU_BOX
    box = a[y0:y1, x0:x1]
    r, g, b = box[..., 0], box[..., 1], box[..., 2]
    return int(((r > 120) & (r - g > 60) & (r - b > 20)).sum())


def open_menu():
    a = grab()
    if menu_px(a) > 8000:
        return a                      # 已经是开着的（O 是开关，别再按一次关掉）
    for _ in range(4):
        post_key(0x4F)
        time.sleep(0.85)
        a = grab()
        if menu_px(a) > 8000:
            return a
        time.sleep(0.3)
    raise SystemExit("菜单打不开")


def main():
    all_mode = len(sys.argv) > 1 and sys.argv[1] == "all"
    limit = (int(sys.argv[2]) * 1024) if len(sys.argv) > 2 else 64 * 1024
    h = open_proc()
    mb = mod_base(h)
    regs = small_regions(h, limit)
    tot = sum(s for _, s in regs)
    print("模块 %08X；小块区 %d 个 / %.1fMB" % (mb, len(regs), tot / 1e6), flush=True)

    snaps, states = [], []
    a = open_menu()
    for i in range(4):
        if i:
            click(*MENU_ITEM)          # 切换自动模式（同时关掉菜单）
            time.sleep(0.45)
            a = open_menu()
        time.sleep(0.15)
        st = rose_px(a) > 300
        mod = np.frombuffer(rd(h, mb, IMG_SIZE), dtype=np.uint8)
        heap = {}
        for base, size in regs:
            d = rd(h, base, size)
            if d and len(d) == size:
                heap[base] = np.frombuffer(d, dtype=np.uint8)
        snaps.append((mod, heap))
        states.append(st)
        print("snap%d auto=%s  rose=%d  heap %d" % (i, "ON " if st else "OFF",
                                                    rose_px(a), len(heap)), flush=True)
    print("状态序列:", states, flush=True)
    if not (states[0] == states[2] and states[1] == states[3] and states[0] != states[1]):
        print("⚠ 状态没有按预期交替，下面的差分不可信", flush=True)

    A, B, C, D = snaps
    hits = []

    def cmp(tag, base, a, b, c, d):
        n = min(len(a), len(b), len(c), len(d))
        a, b, c, d = a[:n], b[:n], c[:n], d[:n]
        m = (a == c) & (b == d) & (a != b)
        if not all_mode:
            m = m & (((a == 0) & (b == 1)) | ((a == 1) & (b == 0)))
        for off in np.nonzero(m)[0]:
            hits.append((tag, base + int(off), int(a[off]), int(b[off])))

    cmp("IMG", 0, A[0], B[0], C[0], D[0])
    common = set(A[1]) & set(B[1]) & set(C[1]) & set(D[1])
    for base in sorted(common):
        cmp("HEAP", base, A[1][base], B[1][base], C[1][base], D[1][base])
    print("候选 %d 个：" % len(hits))
    for tag, addr, x, y in hits[:200]:
        print("  %-4s %08X  %d -> %d" % (tag, addr, x, y))


main()
