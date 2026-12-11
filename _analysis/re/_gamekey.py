"""_gamekey.py — 给游戏发键 / 点菜单项的小工具（**每次动态取窗口句柄**）。

之前的脚本把 hwnd 写死了（0x01330CB6），游戏一重启就失效：
点击还能用（_win.py 是动态找窗口的），发键却全打空 —— 表现是"菜单打不开、
点一下菜单项反而把正文推进了一行"，很容易误判成"自动模式坏了"。

用法：
    python _analysis\\re\\_gamekey.py key 0x4D          # 发一个键（PostMessage）
    python _analysis\\re\\_gamekey.py menu auto         # 打开菜单并点「自動字幕送り」
    python _analysis\\re\\_gamekey.py menu back         # 打开菜单并点「ゲエムに戻る」
    python _analysis\\re\\_gamekey.py auto              # 只点一次「自動字幕送り」(先开菜单)
    python _analysis\\re\\_gamekey.py state             # 读"3 秒内正文有没有推进"
    python _analysis\\re\\_gamekey.py ensure on|off     # 反复切到目标状态（双窗口确认）
"""
import ctypes
import ctypes.wintypes as wt
import os
import re
import sys
import time

u32 = ctypes.WinDLL("user32", use_last_error=True)
LOG = os.path.join(os.environ["TEMP"], "JPVoice.log")
REC_RE = re.compile(r"REC2\t\d+\tchap=(\d+) rec=(\d+)")

ITEM_AUTO = (642, 273)
ITEM_BACK = (612, 310)


def hwnd():
    h = u32.FindWindowW("Baranokinibaranohanasaku_reclass", None)
    if not h:
        raise SystemExit("找不到游戏窗口")
    return h


def bring(h=None):
    """发键之前必须把窗口推到前台：实测不在前台时 PostMessage 的按键引擎不收
    （点击却照收，因为点击是 mouse_event 走真实输入）——这个不对称极容易误判成"按键坏了"。"""
    h = h or hwnd()
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    u32.ShowWindow(h, 9)
    u32.SetWindowPos(h, wt.HWND(-1), 0, 0, 0, 0, 0x0001 | 0x0002)
    fg = u32.GetForegroundWindow()
    t1 = u32.GetWindowThreadProcessId(fg, None)
    t2 = k32.GetCurrentThreadId()
    u32.AttachThreadInput(t2, t1, True)
    u32.BringWindowToTop(h)
    u32.SetForegroundWindow(h)
    u32.SetActiveWindow(h)
    u32.AttachThreadInput(t2, t1, False)
    time.sleep(0.25)


def post_key(vk, h=None):
    h = h or hwnd()
    if u32.GetForegroundWindow() != h:
        bring(h)
    scan = u32.MapVirtualKeyW(vk, 0)
    lp = 1 | (scan << 16)
    u32.PostMessageW(h, 0x0100, vk, lp)
    time.sleep(0.04)
    u32.PostMessageW(h, 0x0101, vk, lp | 0xC0000000)
    time.sleep(0.05)


def click(cx, cy, hold=0.30, h=None):
    h = h or hwnd()
    p = wt.POINT(0, 0)
    u32.ClientToScreen(h, ctypes.byref(p))
    u32.SetCursorPos(p.x + cx, p.y + cy)
    time.sleep(0.15)
    u32.mouse_event(0x0002, 0, 0, 0, None)
    time.sleep(hold)
    u32.mouse_event(0x0004, 0, 0, 0, None)
    time.sleep(0.12)


def last_rec():
    try:
        d = open(LOG, encoding="utf-8", errors="replace").readlines()[-300:]
    except OSError:
        return None
    for ln in reversed(d):
        m = REC_RE.search(ln)
        if m:
            return (int(m.group(1)), int(m.group(2)))
    return None


def advancing(win=3.2):
    a = last_rec()
    time.sleep(win)
    return a != last_rec(), a, last_rec()


def open_menu():
    post_key(0x4D)
    time.sleep(0.85)


def toggle_auto():
    open_menu()
    click(*ITEM_AUTO)
    time.sleep(0.5)


def ensure(want_on, tries=6):
    for i in range(tries):
        s1 = advancing()
        s2 = advancing() if s1[0] else (False, None, None)
        if s1[0] and s2[0]:
            if want_on:
                return True, i
        elif not s1[0] and not s2[0]:
            if not want_on:
                return True, i
        toggle_auto()
    return False, tries


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "state"
    if cmd == "key":
        post_key(int(sys.argv[2], 0))
        print("key sent")
    elif cmd == "menu":
        which = sys.argv[2] if len(sys.argv) > 2 else "auto"
        open_menu()
        click(*(ITEM_AUTO if which == "auto" else ITEM_BACK))
        print("menu", which, "clicked")
    elif cmd == "auto":
        toggle_auto()
        print("auto toggled")
    elif cmd == "state":
        print("advancing:", advancing())
    elif cmd == "ensure":
        want = sys.argv[2] == "on" if len(sys.argv) > 2 else True
        ok, n = ensure(want)
        print("ensure %s -> %s (%d toggles)" % ("on" if want else "off", ok, n))
    else:
        raise SystemExit("未知子命令")


main()
