"""_autotog6.py — 自动模式开关：**多轮翻转差分**（菜单冻结时采样）。

用法：python _autotog6.py [轮数=6] [堆块上限KB=256] [bool|all]

思路：
  · 菜单打开时引擎暂停重画正文 -> 这时采样最安静；
  · 每次「点第 7 项（自動字幕送り）-> 用 M 再开菜单 -> 采样」，连做 N 轮；
  · 真正的开关字节会在**每一对相邻采样**里都变化（且来回翻）；
    贴图/文字缓存那种噪声不会每对都变，所以取"所有相邻对变化集的交集"。

注意（踩过的坑）：
  · 开菜单要用 **M**（PostMessage 发 VK 0x4D）；O 时灵时不灵；
  · PrintWindow 拿到的 DIB 是 **BGRA**，不翻成 RGB 的话红蓝互换，颜色判定全错；
  · 窗口不在前台时 PrintWindow 只给黑帧，采样前要 bring；
  · 菜单里那颗"红玫瑰"是**动画**，单帧像素数在 45~920 之间抖，要连拍取最大值才稳。
"""
import ctypes
import ctypes.wintypes as wt
import subprocess
import sys
import time

import numpy as np

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
u32 = ctypes.WinDLL("user32", use_last_error=True)
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
g32 = ctypes.WinDLL("gdi32", use_last_error=True)
psapi = ctypes.WinDLL("psapi", use_last_error=True)

HWND = 0x01330CB6
MENU_ITEM = (642, 273)
IMG_SIZE = 0x244000
MENU_KEY = 0x4D             # M
ROSE_BOX = (295, 336, 650, 700)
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
    time.sleep(0.2)
    u32.mouse_event(0x0002, 0, 0, 0, None)
    time.sleep(hold)
    u32.mouse_event(0x0004, 0, 0, 0, None)
    time.sleep(0.12)


def bring():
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


class BIH(ctypes.Structure):
    _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
                ("biPlanes", wt.WORD), ("biBitCount", wt.WORD),
                ("biCompression", wt.DWORD), ("biSizeImage", wt.DWORD),
                ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG),
                ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD)]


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
    return np.frombuffer(buf, dtype=np.uint8).reshape(h, w, 4)[:, :, 2::-1].astype(np.int16)


def probe(a):
    y0, y1, x0, x1 = MENU_BOX
    box = a[y0:y1, x0:x1]
    r, g, b = box[..., 0], box[..., 1], box[..., 2]
    menu = int(((r > 120) & (r - g > 60) & (r - b > 20)).sum())
    y0, y1, x0, x1 = ROSE_BOX
    box = a[y0:y1, x0:x1]
    r, g, b = box[..., 0], box[..., 1], box[..., 2]
    rose = int(((r > 140) & (g < 95) & (b < 115) & (r - g > 60)).sum())
    return menu, rose


def open_menu():
    for _ in range(4):
        a = grab()
        if probe(a)[0] > 8000:
            return a
        post_key(MENU_KEY)
        time.sleep(0.85)
    a = grab()
    if probe(a)[0] > 8000:
        return a
    raise SystemExit("菜单打不开")


def main():
    rounds = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    limit = (int(sys.argv[2]) * 1024) if len(sys.argv) > 2 else 256 * 1024
    all_mode = len(sys.argv) > 3 and sys.argv[3] == "all"
    h = open_proc()
    mb = mod_base(h)
    regs = small_regions(h, limit)
    print("模块 %08X；小块区 %d 个 / %.1fMB；%d 轮"
          % (mb, len(regs), sum(s for _, s in regs) / 1e6, rounds), flush=True)

    snaps, roses = [], []
    for i in range(rounds):
        a = open_menu()
        rm = 0
        for _ in range(5):            # 玫瑰是动画，连拍取最大
            rm = max(rm, probe(grab())[1])
            time.sleep(0.12)
        roses.append(rm)
        mod = np.frombuffer(rd(h, mb, IMG_SIZE), dtype=np.uint8)
        heap = {}
        for base, size in regs:
            d = rd(h, base, size)
            if d and len(d) == size:
                heap[base] = np.frombuffer(d, dtype=np.uint8)
        snaps.append((mod, heap))
        print("snap%d  rose_max=%-4d heap=%d" % (i, rm, len(heap)), flush=True)
        if i < rounds - 1:
            click(*MENU_ITEM)
            time.sleep(0.35)
    print("rose 序列:", roses, flush=True)

    def diffset(pa, pb):
        """一对采样里所有变化的字节 -> {addr: (a,b)}"""
        out = {}
        a, b = pa[0], pb[0]
        n = min(len(a), len(b))
        idx = np.nonzero(a[:n] != b[:n])[0]
        for off in idx:
            out[int(off)] = (int(a[off]), int(b[off]))
        ka, kb = pa[1], pb[1]
        for base in set(ka) & set(kb):
            x, y = ka[base], kb[base]
            m = min(len(x), len(y))
            idx = np.nonzero(x[:m] != y[:m])[0]
            for off in idx:
                out[base + int(off)] = (int(x[off]), int(y[off]))
        return out

    pairs = [diffset(snaps[i], snaps[i + 1]) for i in range(rounds - 1)]
    for i, p in enumerate(pairs):
        print("pair %d: %d 个字节变化" % (i, len(p)), flush=True)

    inter = None
    for p in pairs:
        s = set(p)
        inter = s if inter is None else (inter & s)
    print("每对都变化的字节：%d 个" % len(inter), flush=True)
    cands = []
    for addr in sorted(inter):
        vals = [pairs[i][addr] for i in range(len(pairs))]
        if all_mode or all(v in ((0, 1), (1, 0)) for v in vals):
            cands.append((addr, vals))
    print("符合候选条件的：%d 个" % len(cands), flush=True)
    for addr, vals in cands[:200]:
        print("  %08X  " % addr + "  ".join("%d->%d" % v for v in vals))


main()
