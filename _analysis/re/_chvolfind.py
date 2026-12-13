"""_chvolfind.py — 在运行中的游戏里找到「登場人物個別音声」的 8 个值。

已知链路（见 jpvoice.c 的 ReadVoicePct 注释）：
    CGame = *(Bara_re.exe + 0x1AE554)
    snd   = *(CGame + 0x364)        ← 声音设置对象
    snd + 0xF8 = 音声(%)            ← 现有代码用这个
人物別音量大概率也在同一个对象里，所以这里：

    dump                     把 snd 对象 0x0..0x400 的 dword 打出来
    scan                     dump 里顺便标出"连续 8 个值都相同/都合理"的候选
    save <文件>              做快照（numpy .npy，便于 A/B diff）
    diff <文件>              跟快照比，列出变化了的 dword（±0x400 内）

用法：
    python _analysis\\re\\_chvolfind.py dump
    python _analysis\\re\\_chvolfind.py save _analysis\\re\\_snap_chvol_a.pkl
    （在设置里动一下滑块）
    python _analysis\\re\\_chvolfind.py diff _analysis\\re\\_snap_chvol_a.pkl
"""
import ctypes
import ctypes.wintypes as wt
import os
import pickle
import struct
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
k32 = ctypes.WinDLL("kernel32", use_last_error=True)

BASE_RVA = 0x1AE554
OFF_SNDCFG = 0x364
OFF_VOICEVOL = 0xF8
DUMP = 0x400


def pid_of(name="Bara_re.exe"):
    out = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH", "/FI",
                                   "IMAGENAME eq %s" % name],
                                  text=True, encoding="mbcs", errors="replace")
    row = out.splitlines()[0]
    if "No tasks" in row or row.count('","') < 1:
        raise SystemExit("游戏没在跑")
    return int(row.split('","')[1])


def open_proc():
    h = k32.OpenProcess(0x0410, False, pid_of())   # QUERY_INFORMATION | VM_READ
    if not h:
        raise SystemExit("OpenProcess 失败（权限？）")
    return h


class MODULEENTRY32(ctypes.Structure):
    _fields_ = [("dwSize", wt.DWORD), ("th32ModuleID", wt.DWORD),
                ("th32ProcessID", wt.DWORD), ("GlblcntUsage", wt.DWORD),
                ("ProccntUsage", wt.DWORD), ("modBaseAddr", ctypes.POINTER(ctypes.c_byte)),
                ("modBaseSize", wt.DWORD), ("hModule", wt.HMODULE),
                ("szModule", ctypes.c_char * 256), ("szExePath", ctypes.c_char * 260)]


def module_base(pid, want=b"Bara_re.exe"):
    TH32CS_SNAPMODULE = 0x8
    TH32CS_SNAPMODULE32 = 0x10
    snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPMODULE | TH32CS_SNAPMODULE32, pid)
    if snap == -1:
        raise SystemExit("CreateToolhelp32Snapshot 失败")
    me = MODULEENTRY32()
    me.dwSize = ctypes.sizeof(MODULEENTRY32)
    ok = k32.Module32First(snap, ctypes.byref(me))
    found = None
    while ok:
        if me.szModule.lower() == want.lower():
            found = ctypes.cast(me.modBaseAddr, ctypes.c_void_p).value
            break
        ok = k32.Module32Next(snap, ctypes.byref(me))
    k32.CloseHandle(snap)
    if not found:
        raise SystemExit("找不到模块 %r" % want)
    return found


def read(h, addr, size):
    buf = (ctypes.c_char * size)()
    got = ctypes.c_size_t()
    if k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, size, ctypes.byref(got)):
        return bytes(buf[:got.value])
    return None


def read_u32(h, addr):
    d = read(h, addr, 4)
    if not d or len(d) < 4:
        return None
    return struct.unpack("<I", d)[0]


def get_snd(h, base):
    cg = read_u32(h, base + BASE_RVA)
    if not cg:
        raise SystemExit("读不到 CGame")
    snd = read_u32(h, cg + OFF_SNDCFG)
    if not snd:
        raise SystemExit("读不到 snd 对象")
    return cg, snd


def cmd_dump(h, base):
    cg, snd = get_snd(h, base)
    print("exe=%08X CGame=%08X snd=%08X" % (base, cg, snd))
    data = read(h, snd, DUMP)
    if not data:
        raise SystemExit("读 snd 失败")
    print("snd+0xF8 (音声%%) = %d" % struct.unpack_from("<i", data, OFF_VOICEVOL)[0])
    for off in range(0, len(data), 16):
        dw = struct.unpack_from("<4i", data, off)
        print("  +%03X  %12d %12d %12d %12d" % (off, *dw))
    # 找"连续 8 个值都相同"的候选（8 个角色的音量常常同值）
    for off in range(0, len(data) - 32, 4):
        vals = struct.unpack_from("<8i", data, off)
        if len(set(vals)) == 1 and 0 <= abs(vals[0]) <= 1000:
            print("  [候选8连] +%03X all=%d" % (off, vals[0]))


def cmd_save(h, base, path):
    cg, snd = get_snd(h, base)
    data = read(h, snd, DUMP)
    with open(path, "wb") as f:
        pickle.dump({"snd": snd, "data": data}, f)
    print("snapshot snd=%08X -> %s (%d bytes)" % (snd, path, len(data)))


def cmd_diff(h, base, path):
    with open(path, "rb") as f:
        old = pickle.load(f)
    cg, snd = get_snd(h, base)
    if snd != old["snd"]:
        print("⚠ snd 对象地址变了（%08X → %08X），重新拍快照" % (old["snd"], snd))
        return
    new = read(h, snd, DUMP)
    diffs = []
    for off in range(0, DUMP - 4, 4):
        a = struct.unpack_from("<i", old["data"], off)[0]
        b = struct.unpack_from("<i", new, off)[0]
        if a != b:
            diffs.append((off, a, b))
    print("变化的 dword：%d 个" % len(diffs))
    for off, a, b in diffs:
        tag = ""
        if off == OFF_VOICEVOL:
            tag = "  ← 音声滑条"
        print("  +%03X  %d -> %d%s" % (off, a, b, tag))


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "dump"
    h = open_proc()
    base = module_base(pid_of())
    if cmd == "dump":
        cmd_dump(h, base)
    elif cmd == "save":
        cmd_save(h, base, sys.argv[2])
    elif cmd == "diff":
        cmd_diff(h, base, sys.argv[2])
    else:
        raise SystemExit(__doc__)


main()
