"""_autotog4.py — 自动模式开关：**带状态校验**的翻转差分（只差 exe 映像里的全局）。

为什么要校验：点「自動字幕送り」有时点不中（菜单没开、或落在别的项上），
盲点四次的差分全是噪声。这里每次都用"3.5 秒内正文有没有换行"来判定自动模式状态。

步骤：
    先把自动模式校正到 OFF -> snapA
    点成 ON  -> snapB
    点成 OFF -> snapC
    点成 ON  -> snapD
候选 = A==C 且 B==D 且 A!=B（只看 exe 映像，所以基本没有贴图噪声）

用法：python _autotog4.py [bool|all]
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
u32 = ctypes.WinDLL("user32", use_last_error=True)
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
psapi = ctypes.WinDLL("psapi", use_last_error=True)

HWND = 0x01330CB6
MENU_ITEM = (642, 273)
IMG_SIZE = 0x244000
LOG = os.path.join(os.environ["TEMP"], "JPVoice.log")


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
    time.sleep(0.05)


def click(cx, cy, hold=0.35):
    p = wt.POINT(0, 0)
    u32.ClientToScreen(HWND, ctypes.byref(p))
    u32.SetCursorPos(p.x + cx, p.y + cy)
    time.sleep(0.18)
    u32.mouse_event(0x0002, 0, 0, 0, None)
    time.sleep(hold)
    u32.mouse_event(0x0004, 0, 0, 0, None)
    time.sleep(0.15)


def toggle_auto():
    post_key(0x4F)
    time.sleep(0.65)
    click(*MENU_ITEM)
    time.sleep(0.3)


REC_RE = re.compile(r"REC2\t\d+\tchap=(\d+) rec=(\d+)")


def last_rec():
    """日志里最后一条 REC2 的 (chap, rec)"""
    try:
        with open(LOG, "r", encoding="utf-8", errors="replace") as f:
            data = f.readlines()[-400:]
    except OSError:
        return None
    for ln in reversed(data):
        m = REC_RE.search(ln)
        if m:
            return (int(m.group(1)), int(m.group(2)))
    return None


def advancing(win=3.5):
    """win 秒内正文有没有换行 -> True 表示自动模式在推进"""
    a = last_rec()
    time.sleep(win)
    b = last_rec()
    return a is not None and b is not None and a != b


def ensure_auto(want_on):
    """把自动模式校正到指定状态，返回需要的点击次数"""
    for i in range(5):
        on = advancing()
        if on == want_on:
            return i
        toggle_auto()
    raise SystemExit("调不到目标状态")


def snap(h, mb):
    d = rd(h, mb, IMG_SIZE)
    if d is None:
        raise SystemExit("读映像失败")
    return np.frombuffer(d, dtype=np.uint8)


def main():
    all_mode = len(sys.argv) > 1 and sys.argv[1] == "all"
    h = open_proc()
    mb = mod_base(h)
    print("模块基址 %08X；先把自动模式校正到 OFF" % mb, flush=True)
    n = ensure_auto(False)
    print("  校正用了 %d 次点击" % n, flush=True)
    A = snap(h, mb); print("snapA(OFF) ok", flush=True)
    toggle_auto(); B = snap(h, mb); print("snapB(ON?) ok", flush=True)
    if not advancing():
        print("  B 没变 ON，重点一次", flush=True)
        toggle_auto(); B = snap(h, mb)
        if not advancing():
            raise SystemExit("切不到 ON")
    m1 = ensure_auto(False)
    C = snap(h, mb); print("snapC(OFF) ok（校正 %d 次）" % m1, flush=True)
    toggle_auto(); D = snap(h, mb); print("snapD(ON?) ok", flush=True)
    if not advancing():
        print("  D 没变 ON，重点一次", flush=True)
        toggle_auto(); D = snap(h, mb)
    m = (A == C) & (B == D) & (A != B)
    if not all_mode:
        m = m & (((A == 0) & (B == 1)) | ((A == 1) & (B == 0)))
    idx = np.nonzero(m)[0]
    print("候选 %d 个：" % len(idx))
    for off in idx:
        print("  RVA %06X  %d -> %d" % (int(off), int(A[off]), int(B[off])))
    m2 = (A != B) | (B != C) | (C != D)
    print("--- 期间变化的字节 %d 个（前 120）---" % int(m2.sum()))
    for off in np.nonzero(m2)[0][:120]:
        print("  RVA %06X  %d %d %d %d" % (int(off), int(A[off]), int(B[off]),
                                           int(C[off]), int(D[off])))


main()
