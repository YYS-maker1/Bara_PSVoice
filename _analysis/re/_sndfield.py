"""_sndfield.py — 读引擎声音配置对象（snd = *(CGame+0x364)）里的几个已知字段。

已知：
    +0xF8   音声%（0..100）
    +0x108  音声静音
    +0x114  bit0 = 「音声を続ける」的 ×（1 = 每句停 / 0 = ○ 继续）
（来源：_analysis/交接_2026-12-10.md §4.2，以及 _jp/jpvoice.c 的 ReadVoicePct/SndCfgRaw114）

用法:
    python _analysis/re/_sndfield.py            # 读 0xF8 / 0x108 / 0x114（含逐位）
    python _analysis/re/_sndfield.py 0x114 0xF8 # 只读指定偏移
    python _analysis/re/_sndfield.py 0x114=0x4A # 写（实验用；只改那一个 dword）
"""
import ctypes
import sys

sys.path.insert(0, __file__.rsplit("\\", 1)[0])
_argv = sys.argv
sys.argv = ["_chvol"]
import _chvol as C                                          # noqa: E402  复用 OpenProcess/读内存
sys.argv = _argv

KNOWN = {
    0xF8: "音声%",
    0x108: "音声静音",
    0x114: "音声を続ける(bit0: 1=× 每句停 / 0=○ 继续)",
}


def main():
    pid = C.find_pid()
    if not pid:
        print("找不到 Bara_re.exe")
        return 1
    h = C.k32.OpenProcess(C.PROCESS_QUERY_INFORMATION | C.PROCESS_VM_READ |
                          C.PROCESS_VM_WRITE | C.PROCESS_VM_OPERATION, False, pid)
    if not h:
        print("OpenProcess 失败")
        return 1
    base = C.module_base(h)
    cg = C.rd(h, base + 0x1AE554)
    snd = C.rd(h, cg + 0x364)
    print("pid=%d base=%08X cg=%08X snd=%08X" % (pid, base, cg, snd))

    args = sys.argv[1:]
    offs = []
    for a in args:
        if "=" in a:                       # 写入
            o, v = a.split("=", 1)
            off, val = int(o, 0), int(v, 0)
            old = C.rd(h, snd + off)
            C.wr(h, snd + off, val & 0xFFFFFFFF)
            print("  write +0x%03X : %d -> %d" % (off, old, val & 0xFFFFFFFF))
            offs.append(off)
        else:
            offs.append(int(a, 0))
    if not offs:
        offs = [0xF8, 0x108, 0x114]
    for off in offs:
        v = C.rd(h, snd + off)
        note = KNOWN.get(off, "")
        print("  +0x%03X = %d (0x%08X) %s" % (off, v, v, note))
        if off == 0x114:
            print("        bit0 = %d  -> %s"
                  % (v & 1, "× 每句停" if (v & 1) else "○ 继续"))
    C.k32.CloseHandle(h)
    return 0


if __name__ == "__main__":
    sys.exit(main())
