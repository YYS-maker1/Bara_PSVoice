"""_runseq.py — 一键跑到"序章自动播放"状态（重启后导航用）。

流程：等窗口 -> 连点过警告页 -> 标题点「続きから始める」-> 读档页点序章存档
      -> 若出现选项就点「はい」-> 把自动模式调到 ON（双窗口确认）-> 等 rec >= 目标
每次关键步骤都会截图到 _analysis\\_run_*.png，出岔子能直接看。

用法：python _analysis\\re\\_runseq.py [目标 rec=22] [超时秒=200]
"""
import ctypes
import ctypes.wintypes as wt
import os
import re
import subprocess
import sys
import time

u32 = ctypes.WinDLL("user32", use_last_error=True)
g32 = ctypes.WinDLL("gdi32", use_last_error=True)
ROOT = r"D:\Cyc Rose\Bara_re"
LOG = os.path.join(os.environ["TEMP"], "JPVoice.log")
REC_RE = re.compile(r"REC2\t\d+\tchap=(\d+) rec=(\d+)")

ITEM_AUTO = (642, 273)


def hwnd(wait=40):
    t0 = time.time()
    while time.time() - t0 < wait:
        h = u32.FindWindowW("Baranokinibaranohanasaku_reclass", None)
        if h and u32.IsWindowVisible(h):
            return h
        time.sleep(0.5)
    raise SystemExit("等不到游戏窗口")


H = None


def click(cx, cy, hold=0.30):
    p = wt.POINT(0, 0)
    u32.ClientToScreen(H, ctypes.byref(p))
    u32.SetCursorPos(p.x + cx, p.y + cy)
    time.sleep(0.15)
    u32.mouse_event(0x0002, 0, 0, 0, None)
    time.sleep(hold)
    u32.mouse_event(0x0004, 0, 0, 0, None)
    time.sleep(0.12)


def post_key(vk):
    scan = u32.MapVirtualKeyW(vk, 0)
    lp = 1 | (scan << 16)
    u32.PostMessageW(H, 0x0100, vk, lp)
    time.sleep(0.04)
    u32.PostMessageW(H, 0x0101, vk, lp | 0xC0000000)
    time.sleep(0.05)


def last_rec():
    try:
        d = open(LOG, encoding="utf-8", errors="replace").readlines()[-400:]
    except OSError:
        return None
    for ln in reversed(d):
        m = REC_RE.search(ln)
        if m:
            return (int(m.group(1)), int(m.group(2)))
    return None


def chap():
    try:
        for ln in reversed(open(LOG, encoding="utf-8", errors="replace").readlines()[-2000:]):
            if "\tCHAP\t" in ln:
                p = ln.split("\t")
                return int(p[2])
    except OSError:
        pass
    return None


class BIH(ctypes.Structure):
    _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
                ("biPlanes", wt.WORD), ("biBitCount", wt.WORD),
                ("biCompression", wt.DWORD), ("biSizeImage", wt.DWORD),
                ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG),
                ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD)]


def shot(name):
    from PIL import Image
    cr = wt.RECT()
    u32.GetClientRect(H, ctypes.byref(cr))
    w, h = cr.right - cr.left, cr.bottom - cr.top
    hdc = u32.GetDC(H)
    mdc = g32.CreateCompatibleDC(hdc)
    bmp = g32.CreateCompatibleBitmap(hdc, w, h)
    old = g32.SelectObject(mdc, bmp)
    u32.PrintWindow(H, mdc, 2)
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
    u32.ReleaseDC(H, hdc)
    Image.frombuffer("RGBA", (w, h), buf, "raw", "BGRA", 0, 1).convert("RGB").save(name)


def advancing(win=3.2):
    a = last_rec()
    time.sleep(win)
    return a != last_rec()


def ensure_auto(tries=6):
    for i in range(tries):
        if advancing() and advancing():
            return True
        post_key(0x4D)
        time.sleep(0.85)
        click(*ITEM_AUTO)
        time.sleep(0.6)
    return False


def main():
    global H
    target = int(sys.argv[1]) if len(sys.argv) > 1 else 22
    timeout = int(sys.argv[2]) if len(sys.argv) > 2 else 200
    H = hwnd()
    print("窗口 %08X" % H, flush=True)

    # 过警告页（每页点一下，直到出现章节号）
    for i in range(5):
        if chap() is not None:
            break
        click(400, 300, 0.25)
        time.sleep(1.0)
    shot(os.path.join(ROOT, "_analysis", "_run_1.png"))
    print("警告页之后 CHAP =", chap(), flush=True)

    # 注意：标题画面也会设 CHAP 1001，所以"进没进正文"要看是不是 1000（序章）
    if chap() != 1000:
        click(172, 199)          # 「続きから始める」-> 读档页
        time.sleep(1.8)
        shot(os.path.join(ROOT, "_analysis", "_run_2.png"))
        click(332, 379)          # 第 1 页最下一行第 2 格 = 序章
        time.sleep(2.5)
        shot(os.path.join(ROOT, "_analysis", "_run_3.png"))
        print("读档之后 CHAP =", chap(), flush=True)

    # 序章开头有个 はい／いいえ
    click(112, 466)
    time.sleep(2.0)
    shot(os.path.join(ROOT, "_analysis", "_run_4.png"))
    print("选项之后 rec =", last_rec(), flush=True)

    ok = ensure_auto()
    print("自动模式 =", "ON" if ok else "开不起来", flush=True)

    t0 = time.time()
    while time.time() - t0 < timeout:
        r = last_rec()
        if r and r[1] >= target:
            break
        time.sleep(2)
    shot(os.path.join(ROOT, "_analysis", "_run_5.png"))
    print("结束于", last_rec(), flush=True)


main()
