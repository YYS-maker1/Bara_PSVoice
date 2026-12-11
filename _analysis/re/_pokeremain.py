"""_pokeremain.py — 验证 CGame 之外那个对象（sceneObk）的 +0x10810 是不是"语音剩余时间"。

依据（静态 + 硬件断点都对上了）：
    mov ecx,[edi+0x10]        ; edi = 这个对象，[edi+0x10] = CGame
    mov eax,[ecx+0x7494]      ; 每帧的毫秒增量
    sub [edi+0x10810], eax    ; 剩余时间 -= 增量（每帧，断点 rva=0x8C143）
所以：把 +0x10810 加大 = 让自动翻页继续等。

用法：
    python _analysis\\re\\_pokeremain.py probe           # 只是读一下这个对象里的字段
    python _analysis\\re\\_pokeremain.py add [条数=3] [毫秒=8000]
"""
import ctypes
import ctypes.wintypes as wt
import os
import re
import struct
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
psapi = ctypes.WinDLL("psapi", use_last_error=True)

LOG = os.path.join(os.environ["TEMP"], "JPVoice.log")
CGAME_RVA = 0x1AE554
OBJ_OFF = 0x10810
OBJ_OFF2 = 0x1067C


def pid_of(name="Bara_re.exe"):
    out = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH", "/FI",
                                   "IMAGENAME eq %s" % name],
                                  text=True, encoding="mbcs", errors="replace")
    return int([p.strip('"') for p in out.splitlines()[0].split('","')][1])


def open_proc(write=False):
    h = k32.OpenProcess(0x0438 if write else 0x0418, False, pid_of())
    if not h:
        raise SystemExit("OpenProcess failed")
    return h


def mod_base(h):
    arr = (ctypes.c_void_p * 8)()
    need = wt.DWORD(0)
    psapi.EnumProcessModules(h, arr, ctypes.sizeof(arr), ctypes.byref(need))
    return arr[0]


def rd(h, a, n):
    b = (ctypes.c_char * n)()
    g = ctypes.c_size_t()
    if not k32.ReadProcessMemory(h, ctypes.c_void_p(a), b, n, ctypes.byref(g)):
        return None
    return bytes(b[:g.value])


def rd32(h, a):
    d = rd(h, a, 4)
    return int.from_bytes(d, "little") if d else None


def wr32(h, a, v):
    d = struct.pack("<I", v & 0xFFFFFFFF)
    g = ctypes.c_size_t()
    return bool(k32.WriteProcessMemory(h, ctypes.c_void_p(a), d, 4, ctypes.byref(g)))


def find_obj(h, cg):
    """从日志里拿 esi（getter 命中时打的），没有就返回 0"""
    try:
        txt = open(LOG, encoding="utf-8", errors="replace").read()[-200000:]
    except OSError:
        return 0
    m = re.findall(r"rva=1116 ecx=[0-9A-F]+ esi=([0-9A-F]+)", txt)
    if m:
        obj = int(m[-1], 16)
        if rd32(h, obj + 0x10) == cg:
            return obj
    return 0


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "probe"
    h = open_proc(write=(mode == "add"))
    mb = mod_base(h)
    cg = int.from_bytes(rd(h, mb + CGAME_RVA, 4), "little")
    obj = find_obj(h, cg)
    print("CGame=%08X  obj=%08X  [obj+0x10]=%s" %
          (cg, obj, hex(rd32(h, obj + 0x10)) if obj else "-"), flush=True)
    if not obj:
        raise SystemExit("没找到对象（先跑一段有语音的情节，让 rva=1116 那一枪打出来）")
    print("  +0x10810(剩余ms) = %d" % rd32(h, obj + OBJ_OFF))
    print("  +0x1067C(时长ms) = %d" % rd32(h, obj + OBJ_OFF2))
    if mode != "add":
        return

    n = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    ms = int(sys.argv[3]) if len(sys.argv) > 3 else 8000
    pos = os.path.getsize(LOG) if os.path.exists(LOG) else 0
    done = 0
    prev = None
    REC = re.compile(r"REC2\t\d+\tchap=(\d+) rec=(\d+)")
    while done < n:
        try:
            with open(LOG, encoding="utf-8", errors="replace") as f:
                f.seek(pos)
                chunk = f.read()
                pos = f.tell()
        except OSError:
            time.sleep(0.1)
            continue
        for ln in chunk.splitlines():
            p = ln.split("\t")
            if len(p) < 4 or not p[0].isdigit() or p[1] != "REC2":
                continue
            m = REC.search(ln)
            if not m:
                continue
            key = (m.group(1), m.group(2))
            if key == prev:
                continue
            if prev is not None:
                print("  行 %s 间隔 %.2fs" % (prev, (int(p[0]) - prevt) / 1000.0), flush=True)
            prev, prevt = key, int(p[0])
            # 每行都加
            cur = rd32(h, obj + OBJ_OFF) or 0
            wr32(h, obj + OBJ_OFF, cur + ms)
            wr32(h, obj + OBJ_OFF2, (rd32(h, obj + OBJ_OFF2) or 0) + ms)
            print("    -> +0x10810 %d -> %d" % (cur, cur + ms), flush=True)
            done += 1
            if done >= n:
                break
        time.sleep(0.04)


main()
