"""_autotog.py — 自动模式开关的"翻转差分"。

步骤：读 CGame 前 0x4000 字节 -> 点一次「自動字幕送り」-> 再读 -> 再点 -> 再读
     （要做 2 轮，只有"跟着开关一起 0/1/0/1 变"的字节才算候选）
用法：
    python _autotog.py cgame     # 只差分 CGame 前 0x4000（快）
    python _autotog.py full      # 整进程字节级（写 _snapA..D.pkl，慢）
"""
import ctypes
import ctypes.wintypes as wt
import os
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
u32 = ctypes.WinDLL("user32", use_last_error=True)
k32 = ctypes.WinDLL("kernel32", use_last_error=True)

HWND = 0x01330CB6
MENU_ITEM = (642, 273)          # 客户区：自動字幕送り
CGAME_GLOBAL = 0x1AE554
CGAME_BYTES = 0x4000


def pid_of(name="Bara_re.exe"):
    out = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH", "/FI",
                                   "IMAGENAME eq %s" % name],
                                  text=True, encoding="mbcs", errors="replace")
    return int([p.strip('"') for p in out.splitlines()[0].split('","')][1])


def open_proc():
    h = k32.OpenProcess(0x0438, False, pid_of())   # QUERY|VM_READ|VM_WRITE|VM_OPERATION
    if not h:
        raise SystemExit("OpenProcess failed")
    return h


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
    """开/关一次自動字幕送り（菜单 -> 点第 7 项，点完自动回剧情）"""
    post_key(0x4F)            # O = 系统菜单
    time.sleep(0.7)
    click(*MENU_ITEM)
    time.sleep(0.45)


def region_of(h):
    """返回 CGame 对象的运行期地址（RVA 0x1AE554 里存的是 CGame*）"""
    raw = rd(h, mod_base(h) + CGAME_GLOBAL, 4)
    if not raw:
        raise SystemExit("读不到 CGame 全局")
    return int.from_bytes(raw, "little")


def mod_base(h):
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    arr = (ctypes.c_void_p * 8)()
    need = wt.DWORD(0)
    if not psapi.EnumProcessModules(h, arr, ctypes.sizeof(arr), ctypes.byref(need)):
        raise SystemExit("EnumProcessModules failed")
    return arr[0]


class MBI(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_uint64), ("AllocationBase", ctypes.c_uint64),
                ("AllocationProtect", wt.DWORD), ("RegionSize", ctypes.c_uint64),
                ("State", wt.DWORD), ("Protect", wt.DWORD), ("Type", wt.DWORD)]


def all_regions(h):
    addr, m = 0x10000, MBI()
    while addr < 0x7FFF0000:
        if not k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(m),
                                  ctypes.sizeof(m)):
            break
        base, size = m.BaseAddress, m.RegionSize
        if size == 0:
            break
        if m.State == 0x1000 and not (m.Protect & 0x101) and m.Type != 0x40000:
            if size <= 64 * 1024 * 1024:
                yield base, size
        addr = base + size


def snap_full(h):
    d = {}
    for base, size in all_regions(h):
        b = rd(h, base, size)
        if b:
            d[base] = b
    return d


def snap_cgame(h, cg):
    return rd(h, cg, CGAME_BYTES)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "cgame"
    h = open_proc()
    cg = region_of(h)
    print("CGame = %08X" % cg)
    if mode == "cgame":
        s = []
        for i in range(4):
            b = snap_cgame(h, cg)
            s.append(b)
            print("snap%d auto=%s len=%d" % (i, "ON " if i % 2 else "OFF", len(b)))
            toggle_auto()
        a, b2, c, d2 = s
        print("--- 候选（0/1/0/1 翻转）---")
        n = 0
        for off in range(0, CGAME_BYTES):
            if a[off] == c[off] and b2[off] == d2[off] and a[off] != b2[off]:
                print("  CGame+0x%04X  %d -> %d" % (off, a[off], b2[off]))
                n += 1
        print("共 %d 个字节" % n)
        # 顺便：这次两轮之间所有变化的 dword，便于人工看
        print("--- 两次 ON 之间 CGame 里变了的 dword（前 40 个）---")
        m = 0
        for off in range(0, CGAME_BYTES, 4):
            x = int.from_bytes(a[off:off + 4], "little")
            y = int.from_bytes(c[off:off + 4], "little")
            if x != y:
                print("  CGame+0x%04X  %d -> %d" % (off, x, y))
                m += 1
                if m >= 40:
                    break
        return

    # full
    import pickle
    tags = ["A", "B", "C", "D"]
    snaps = []
    for i, tag in enumerate(tags):
        snaps.append(snap_full(h))
        tot = sum(len(v) for v in snaps[-1].values())
        print("snap%s auto=%s regions=%d %.0fMB" % (tag, "ON " if i % 2 else "OFF",
                                                   len(snaps[-1]), tot / 1e6))
        if i < 3:
            toggle_auto()
    A, B, C, D = snaps
    common = set(A) & set(B) & set(C) & set(D)
    print("公共区 %d" % len(common))
    hits = []
    for base in sorted(common):
        a, b, c, d = A[base], B[base], C[base], D[base]
        n = min(len(a), len(b), len(c), len(d))
        for off in range(n):
            if a[off] == c[off] and b[off] == d[off] and a[off] != b[off]:
                hits.append((base + off, a[off], b[off]))
    print("候选字节 %d 个：" % len(hits))
    for addr, x, y in hits[:120]:
        print("  %08X  %d -> %d" % (addr, x, y))


main()
