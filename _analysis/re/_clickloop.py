"""_clickloop.py — 在游戏客户区反复点击（单进程，省掉每次起进程的开销）。

用法：
    py _analysis\\re\\_clickloop.py <x> <y> <次数> [间隔ms] [按住ms]
"""
import ctypes
import ctypes.wintypes as wt
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
u32 = ctypes.WinDLL("user32", use_last_error=True)

WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)


class RECT(ctypes.Structure):
    _fields_ = [("L", wt.LONG), ("T", wt.LONG), ("R", wt.LONG), ("B", wt.LONG)]


class POINT(ctypes.Structure):
    _fields_ = [("X", wt.LONG), ("Y", wt.LONG)]


def pid_of(name="Bara_re"):
    out = subprocess.check_output(
        ["tasklist", "/FO", "CSV", "/NH", "/FI", "IMAGENAME eq %s.exe" % name],
        text=True, encoding="mbcs", errors="replace")
    line = out.splitlines()[0]
    if "No tasks" in line or "," not in line:
        raise SystemExit("进程没在跑")
    return int(line.split('","')[1])


def main_win(pid):
    found = []

    def cb(h, l):
        p = wt.DWORD(0)
        u32.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value == pid:
            cr = RECT()
            u32.GetClientRect(h, ctypes.byref(cr))
            cn = ctypes.create_unicode_buffer(128)
            u32.GetClassNameW(h, cn, 128)
            if "Baranokini" in cn.value:
                found.append(h)
        return True

    u32.EnumWindows(WNDENUMPROC(cb), 0)
    if not found:
        raise SystemExit("找不到游戏窗口")
    return found[0]


def bring(hwnd):
    u32.ShowWindow(hwnd, 9)
    fg = u32.GetForegroundWindow()
    t1 = ctypes.WinDLL("kernel32").GetCurrentThreadId()
    t2 = u32.GetWindowThreadProcessId(fg, None)
    u32.AttachThreadInput(t1, t2, True)
    u32.BringWindowToTop(hwnd)
    u32.SetForegroundWindow(hwnd)
    u32.AttachThreadInput(t1, t2, False)
    time.sleep(0.25)


def main():
    x, y, n = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
    gap = int(sys.argv[4]) if len(sys.argv) > 4 else 300
    hold = int(sys.argv[5]) if len(sys.argv) > 5 else 60
    hwnd = main_win(pid_of())
    bring(hwnd)
    wr = RECT()
    u32.GetWindowRect(hwnd, ctypes.byref(wr))
    ox, oy = wr.L + 8, wr.T + 31
    u32.SetCursorPos(ox + x, oy + y)
    time.sleep(0.2)
    for i in range(n):
        u32.mouse_event(0x0002, 0, 0, 0, None)
        time.sleep(hold / 1000.0)
        u32.mouse_event(0x0004, 0, 0, 0, None)
        time.sleep(gap / 1000.0)
    print("clicked %d times at client (%d,%d) gap=%dms" % (n, x, y, gap))


main()
