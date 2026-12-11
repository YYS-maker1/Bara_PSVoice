"""_win.py — 游戏窗口工具（Python + ctypes，绕开 PowerShell 回调/坐标坑）。

子命令：
    list                      列进程 Bara_re 的所有顶层窗口（可见性/窗口矩形/客户区）
    show                      把最大的那个窗口恢复、置顶、前台
    shot [输出路径]            截图（PrintWindow，失败自动回退 BitBlt/GDI），默认 _analysis\\_game.png
    click X Y [hold_ms]       客户区坐标点击（左键，默认按住 450ms）
    rclick X Y [hold_ms]      客户区右键
    move X Y                  仅移动鼠标
    wheel X Y N               在客户区 (X,Y) 上滚轮 N 格（正=上）

坐标一律是**客户区**坐标。
"""
import ctypes
import ctypes.wintypes as wt
import os
import sys
import time

u32 = ctypes.WinDLL("user32", use_last_error=True)
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
g32 = ctypes.WinDLL("gdi32", use_last_error=True)

PROC = "Bara_re"
ROOT = r"D:\Cyc Rose\Bara_re"

WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)


class RECT(ctypes.Structure):
    _fields_ = [("L", wt.LONG), ("T", wt.LONG), ("R", wt.LONG), ("B", wt.LONG)]


class POINT(ctypes.Structure):
    _fields_ = [("X", wt.LONG), ("Y", wt.LONG)]


def pid_of(name=PROC):
    import subprocess
    out = subprocess.check_output(
        ["tasklist", "/FO", "CSV", "/NH", "/FI", "IMAGENAME eq %s.exe" % name],
        text=True, encoding="mbcs", errors="replace")
    line = out.splitlines()[0]
    if "No tasks" in line or "," not in line:
        raise SystemExit("进程 %s.exe 没在跑" % name)
    return int(line.split('","')[1])


def all_windows(pid):
    found = []

    def cb(h, l):
        p = wt.DWORD(0)
        u32.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value == pid:
            wr = RECT()
            cr = RECT()
            u32.GetWindowRect(h, ctypes.byref(wr))
            u32.GetClientRect(h, ctypes.byref(cr))
            n = u32.GetWindowTextLengthW(h)
            buf = ctypes.create_unicode_buffer(n + 2)
            u32.GetWindowTextW(h, buf, n + 2)
            cn = ctypes.create_unicode_buffer(128)
            u32.GetClassNameW(h, cn, 128)
            found.append(dict(hwnd=h, vis=bool(u32.IsWindowVisible(h)),
                              mini=bool(u32.IsIconic(h)),
                              wrect=(wr.L, wr.T, wr.R, wr.B),
                              client=(cr.R - cr.L, cr.B - cr.T),
                              cls=cn.value, title=buf.value))
        return True

    u32.EnumWindows(WNDENUMPROC(cb), 0)
    return found


def main_win(pid=None):
    """优先按窗口类名找（最小化时客户区是 0x0，不能靠尺寸筛）。"""
    pid = pid or pid_of()
    ws = all_windows(pid)
    hit = [w for w in ws if "Baranokini" in w["cls"]]
    if not hit:
        hit = [w for w in ws if w["client"][0] > 200 and w["client"][1] > 200]
    if not hit:
        hit = [w for w in ws if "IME" not in w["cls"] and "SoPY" not in w["cls"]
               and "Sogou" not in w["cls"] and "MSCTF" not in w["cls"]]
    if not hit:
        raise SystemExit("没有找到游戏窗口")
    return hit[0]


def bring(hwnd):
    u32.ShowWindow(hwnd, 9)          # SW_RESTORE
    u32.SetWindowPos(hwnd, wt.HWND(-1), 0, 0, 0, 0, 0x0001 | 0x0002)
    fg = u32.GetForegroundWindow()
    t1 = u32.GetWindowThreadProcessId(fg, None)
    t2 = k32.GetCurrentThreadId()
    u32.AttachThreadInput(t2, t1, True)
    u32.BringWindowToTop(hwnd)
    u32.SetForegroundWindow(hwnd)
    u32.SetActiveWindow(hwnd)
    u32.AttachThreadInput(t2, t1, False)
    time.sleep(0.4)


def client_origin(hwnd):
    p = POINT(0, 0)
    u32.ClientToScreen(hwnd, ctypes.byref(p))
    return p.X, p.Y


def shot(hwnd, out):
    from PIL import Image
    w, h = None, None
    cr = RECT()
    u32.GetClientRect(hwnd, ctypes.byref(cr))
    w, h = cr.R - cr.L, cr.B - cr.T
    hdc = u32.GetDC(hwnd)
    mdc = g32.CreateCompatibleDC(hdc)
    bmp = g32.CreateCompatibleBitmap(hdc, w, h)
    old = g32.SelectObject(mdc, bmp)
    ok = u32.PrintWindow(hwnd, mdc, 2)
    if not ok:
        u32.PrintWindow(hwnd, mdc, 0)
    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
                    ("biPlanes", wt.WORD), ("biBitCount", wt.WORD),
                    ("biCompression", wt.DWORD), ("biSizeImage", wt.DWORD),
                    ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG),
                    ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD)]
    bi = BITMAPINFOHEADER()
    bi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    bi.biWidth = w
    bi.biHeight = -h
    bi.biPlanes = 1
    bi.biBitCount = 32
    buf = ctypes.create_string_buffer(w * h * 4)
    lines = g32.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bi), 0)
    img = Image.frombuffer("RGBA", (w, h), buf, "raw", "BGRA", 0, 1).convert("RGB")
    g32.SelectObject(mdc, old)
    g32.DeleteObject(bmp)
    g32.DeleteDC(mdc)
    u32.ReleaseDC(hwnd, hdc)
    img.save(out)
    print("shot %s  %dx%d  printwindow=%s lines=%d" % (out, w, h, bool(ok), lines))


def shot_full(hwnd, out):
    """截**整个窗口**（含标题栏/边框）。

    原来的 shot() 用 GetClientRect 定尺寸（800x600）却按 PW_RENDERFULLCONTENT
    渲染整个窗口，于是图 = 窗口图左上 800x600 的一块：右边少 16px、下边少 39px
    被切掉（客户区底部的内容看不见，曾经因此找不到「戻る」这类按钮）。
    这里用 GetWindowRect 定尺寸，客户区坐标 = 图像坐标 - (8,31)。
    """
    from PIL import Image
    wr = RECT()
    u32.GetWindowRect(hwnd, ctypes.byref(wr))
    w, h = wr.R - wr.L, wr.B - wr.T
    hdc = u32.GetDC(hwnd)
    mdc = g32.CreateCompatibleDC(hdc)
    bmp = g32.CreateCompatibleBitmap(hdc, w, h)
    old = g32.SelectObject(mdc, bmp)
    ok = u32.PrintWindow(hwnd, mdc, 2)
    if not ok:
        u32.PrintWindow(hwnd, mdc, 0)
    class BIH(ctypes.Structure):
        _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
                    ("biPlanes", wt.WORD), ("biBitCount", wt.WORD),
                    ("biCompression", wt.DWORD), ("biSizeImage", wt.DWORD),
                    ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG),
                    ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD)]
    bi = BIH()
    bi.biSize = ctypes.sizeof(BIH)
    bi.biWidth = w
    bi.biHeight = -h
    bi.biPlanes = 1
    bi.biBitCount = 32
    buf = ctypes.create_string_buffer(w * h * 4)
    lines = g32.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bi), 0)
    img = Image.frombuffer("RGBA", (w, h), buf, "raw", "BGRA", 0, 1).convert("RGB")
    g32.SelectObject(mdc, old)
    g32.DeleteObject(bmp)
    g32.DeleteDC(mdc)
    u32.ReleaseDC(hwnd, hdc)
    img.save(out)
    print("shotfull %s  %dx%d  printwindow=%s lines=%d" % (out, w, h, bool(ok), lines))


def _click(hwnd, x, y, hold, right=False):
    bring(hwnd)
    ox, oy = client_origin(hwnd)
    u32.SetCursorPos(ox + x, oy + y)
    time.sleep(0.25)
    got = POINT()
    u32.GetCursorPos(ctypes.byref(got))
    down, up = (0x0008, 0x0010) if right else (0x0002, 0x0004)
    u32.mouse_event(down, 0, 0, 0, None)
    time.sleep(hold / 1000.0)
    u32.mouse_event(up, 0, 0, 0, None)
    print("click client=(%d,%d) origin=(%d,%d) cursor=(%d,%d) hold=%dms %s"
          % (x, y, ox, oy, got.X, got.Y, hold, "right" if right else "left"))


def send_key(vk, times=1, hold=120, gap=350):
    """按 VK 码发键（带扫描码，DirectInput 游戏才认）。"""
    bring(main_win()["hwnd"])
    scan = u32.MapVirtualKeyW(vk, 0)
    for _ in range(times):
        u32.keybd_event(vk, scan, 0, 0)
        time.sleep(hold / 1000.0)
        u32.keybd_event(vk, scan, 2, 0)
        time.sleep(gap / 1000.0)
    print("key vk=%d scan=%d times=%d" % (vk, scan, times))


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    pid = pid_of()
    if cmd == "list":
        for w in all_windows(pid):
            print("hwnd=%08X vis=%d mini=%d wrect=%s client=%dx%d cls=%s title=%s"
                  % (w["hwnd"], w["vis"], w["mini"], w["wrect"], w["client"][0],
                     w["client"][1], w["cls"], w["title"]))
        return
    w = main_win(pid)
    if cmd == "show":
        bring(w["hwnd"])
        print("hwnd=%08X client=%dx%d wrect=%s" % (w["hwnd"], w["client"][0], w["client"][1], w["wrect"]))
    elif cmd == "shot":
        out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "_analysis", "_game.png")
        bring(w["hwnd"])
        shot(w["hwnd"], out)
    elif cmd in ("shotfull", "shotf"):
        out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "_analysis", "_game_full.png")
        bring(w["hwnd"])
        shot_full(w["hwnd"], out)
    elif cmd in ("click", "rclick"):
        x, y = int(sys.argv[2]), int(sys.argv[3])
        hold = int(sys.argv[4]) if len(sys.argv) > 4 else 450
        _click(w["hwnd"], x, y, hold, right=(cmd == "rclick"))
    elif cmd == "move":
        bring(w["hwnd"])
        ox, oy = client_origin(w["hwnd"])
        u32.SetCursorPos(ox + int(sys.argv[2]), oy + int(sys.argv[3]))
        print("move ok")
    elif cmd == "key":
        vk = int(sys.argv[2], 0)
        times = int(sys.argv[3]) if len(sys.argv) > 3 else 1
        hold = int(sys.argv[4]) if len(sys.argv) > 4 else 120
        send_key(vk, times, hold)
    elif cmd == "wheelmsg":
        # 这个引擎忽略 SendInput 的滚轮，必须 PostMessage（履历/选档翻页都走这条）
        hwnd = w["hwnd"]
        bring(hwnd)
        cx, cy = int(sys.argv[2]), int(sys.argv[3])
        n = int(sys.argv[4])
        ox, oy = client_origin(hwnd)
        lp = ((oy + cy) & 0xFFFF) << 16 | ((ox + cx) & 0xFFFF)
        for _ in range(abs(n)):
            wp = ((120 if n > 0 else -120) & 0xFFFF) << 16
            u32.PostMessageW(hwnd, 0x020A, wp, lp)
            time.sleep(0.5)
        print("wheelmsg %d at client (%d,%d)" % (n, cx, cy))
    elif cmd == "wheel":
        bring(w["hwnd"])
        ox, oy = client_origin(w["hwnd"])
        u32.SetCursorPos(ox + int(sys.argv[2]), oy + int(sys.argv[3]))
        time.sleep(0.2)
        n = int(sys.argv[4])
        for _ in range(abs(n)):
            u32.mouse_event(0x0800, 0, 0, 120 if n > 0 else -120, None)
            time.sleep(0.06)
        print("wheel %d at client (%s,%s)" % (n, sys.argv[2], sys.argv[3]))
    else:
        raise SystemExit("未知子命令 %s" % cmd)


main()
