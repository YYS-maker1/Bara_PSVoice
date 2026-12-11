"""_chvolfield.py — 读「登場人物個別音声」那 8 个值所在的运行时结构。

反汇编得到的两条关键线索（2026-12-11 晚）：

  RVA 0x351A3（每帧/每次设置音量时）
      mov  eax,[esi+0x6DE8]              ; 当前通道
      push edx                           ; 百分比（已 clamp 0..100）
      mov  ecx,[esi+eax*4+0x6DD0]        ; 通道对象
      call [ecx_vtbl+0x14]               ; → 最终 (pct-100)*100 = SetVolume 值
  百分比 edx 由三部分累加：两个 "音量ID" 的取值(0x65/0x66) + 角色分量
      lea  eax,[edi+edi]                 ; 角色下标 * 2
      mov  ecx,[esi+0x3AC]               ; 角色表容器
      call 0x416D50                      ; 返回 &data[edi*2]（stride 0x80！）
      call [CGame_vtbl+0x264]            ; 该函数 → 角色音量
  RVA 0x32F60（CGame_vtbl+0x264）
      ... snd = [CGame+0x364]; call [snd_vtbl+0x48] (角色下标)
      imul eax,[CGame+0x741C]

所以：值在 **stride 0x80 的角色结构数组**里（由 CGame+0x3AC 指向），
具体字段由 snd 的虚函数 slot 18 读 —— 本工具把运行时地址、结构内容都打出来。

用法：python _analysis\\re\\_chvolfield.py
"""
import ctypes
import ctypes.wintypes as wt
import struct
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
k32 = ctypes.WinDLL("kernel32", use_last_error=True)


class ME(ctypes.Structure):
    _fields_ = [("dwSize", wt.DWORD), ("th32ModuleID", wt.DWORD), ("th32ProcessID", wt.DWORD),
                ("GlblcntUsage", wt.DWORD), ("ProccntUsage", wt.DWORD),
                ("modBaseAddr", ctypes.POINTER(ctypes.c_byte)), ("modBaseSize", wt.DWORD),
                ("hModule", wt.HMODULE), ("szModule", ctypes.c_char * 256),
                ("szExePath", ctypes.c_char * 260)]


def pid_of(name="Bara_re.exe"):
    out = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH", "/FI",
                                   "IMAGENAME eq %s" % name],
                                  text=True, encoding="mbcs", errors="replace")
    row = out.splitlines()[0]
    if "No tasks" in row or row.count('","') < 1:
        raise SystemExit("游戏没在跑")
    return int(row.split('","')[1])


def main():
    pid = pid_of()
    h = k32.OpenProcess(0x0410, False, pid)
    if not h:
        raise SystemExit("OpenProcess 失败")
    snap = k32.CreateToolhelp32Snapshot(0x18, pid)
    me = ME()
    me.dwSize = ctypes.sizeof(ME)
    ok = k32.Module32First(snap, ctypes.byref(me))
    base = None
    while ok:
        if me.szModule.lower() == b"bara_re.exe":
            base = ctypes.cast(me.modBaseAddr, ctypes.c_void_p).value
            break
        ok = k32.Module32Next(snap, ctypes.byref(me))
    k32.CloseHandle(snap)

    def rd(a, n):
        b = (ctypes.c_char * n)()
        g = ctypes.c_size_t()
        if not k32.ReadProcessMemory(h, ctypes.c_void_p(a), b, n, ctypes.byref(g)):
            return None
        return b.raw[:g.value]

    def u32(a):
        d = rd(a, 4)
        return struct.unpack("<I", d)[0] if d and len(d) == 4 else None

    cg = u32(base + 0x1AE554)
    snd = u32(cg + 0x364)
    vt_snd = u32(snd)
    slot18 = u32(vt_snd + 0x48)
    print("base=%08X  CGame=%08X  snd=%08X" % (base, cg, snd))
    print("snd vtable=%08X  slot18(getter)=%08X  RVA=%X" % (vt_snd, slot18, slot18 - base))
    print("CGame+0x741C (scale) = %d" % (u32(cg + 0x741C) or 0))

    cont = u32(cg + 0x3AC)
    print("CGame+0x3AC (chara container) = %s" % (hex(cont) if cont else None))
    if not cont:
        return
    cnt = u32(cont + 8)
    data = u32(cont + 0xC)
    print("  count=%s data=%s" % (cnt, hex(data) if data else None))
    if not data:
        return
    for i in range(min(cnt or 0, 20)):
        elem = data + i * 0x80
        blob = rd(elem, 0x80)
        if not blob:
            continue
        ints = struct.unpack_from("<32i", blob, 0)
        print("  [%2d] @%08X  %s" % (i, elem, " ".join("%d" % v for v in ints[:16])))


main()
