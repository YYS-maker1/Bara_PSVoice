"""_autotog3.py — 自动模式开关：只差分"exe 映像里的全局变量"（.data/.rdata 等）。

映像只有 2.4MB，堆里的贴图/文字缓存全都不在里面，所以差分结果非常干净。
4 次采样：点一次「自動字幕送り」→ 采样 → 点回来 → 采样 → ...，
候选 = 0==2、1==3、0!=1 的字节（默认还会显示所有变过的 dword 供人工判断）。

用法：python _autotog3.py [mode]
    mode=bool（默认）只打印 0<->1 翻转；mode=all 打印所有翻转字节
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
psapi = ctypes.WinDLL("psapi", use_last_error=True)

HWND = 0x01330CB6
MENU_ITEM = (642, 273)
IMG_SIZE = 0x244000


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
    time.sleep(0.2)
    u32.mouse_event(0x0002, 0, 0, 0, None)
    time.sleep(hold)
    u32.mouse_event(0x0004, 0, 0, 0, None)


def toggle_auto():
    post_key(0x4F)
    time.sleep(0.7)
    click(*MENU_ITEM)
    time.sleep(0.4)


def main():
    all_mode = len(sys.argv) > 1 and sys.argv[1] == "all"
    h = open_proc()
    mb = mod_base(h)
    print("模块基址 %08X" % mb)
    snaps = []
    for i in range(4):
        d = rd(h, mb, IMG_SIZE)
        if d is None:
            raise SystemExit("读映像失败 @snap%d" % i)
        snaps.append(np.frombuffer(d, dtype=np.uint8))
        print("snap%d ok (%d bytes)" % (i, len(d)), flush=True)
        if i < 3:
            toggle_auto()
            print("  toggled", flush=True)
    A, B, C, D = snaps
    m = (A == C) & (B == D) & (A != B)
    if not all_mode:
        m = m & (((A == 0) & (B == 1)) | ((A == 1) & (B == 0)))
    idx = np.nonzero(m)[0]
    print("候选 %d 个：" % len(idx))
    for off in idx:
        print("  RVA %06X  %d -> %d" % (int(off), int(A[off]), int(B[off])))
    if not all_mode:
        # 顺便列出"只变过一次"的字节，人工看有没有开关类
        m2 = (A != B) | (B != C) | (C != D)
        print("--- 期间有变化的字节共 %d 个（前 80）---" % int(m2.sum()))
        for off in np.nonzero(m2)[0][:80]:
            print("  RVA %06X  %d %d %d %d" % (int(off), int(A[off]), int(B[off]),
                                               int(C[off]), int(D[off])))


main()
