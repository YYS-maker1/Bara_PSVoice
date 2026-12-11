"""_xref_vol.py — 找"设置音量"那几个函数的调用者，并反汇编看它怎么算音量。

用到的事实（来自 DLL 的 DSVOLRA 日志）：
    RVA 0xF99D7  call [ecx+3C]   v=(pct-100)*100   ← 带角色分量的那条
    RVA 0x2F100  call [ecx+3C]   v=-1100           ← 另一条（只有音声滑条）
所以先看 0xF99C0 这个"百分比 setter"是谁在调、传的百分比怎么算出来的 ——
角色音量就藏在那个算式里。

用法：py _analysis\\re\\_xref_vol.py [目标RVA(hex)] [往回字节数]
"""
import struct
import sys

sys.path.insert(0, r"D:\Cyc Rose\Bara_re\_analysis\re")
from capstone import Cs, CS_ARCH_X86, CS_MODE_32          # noqa: E402
from _vt_imports import parse, va2off                      # noqa: E402

EXE = r"D:\Cyc Rose\Bara_re\Bara_re.exe"


def main():
    target_rva = int(sys.argv[1], 16) if len(sys.argv) > 1 else 0xF99C0
    back = int(sys.argv[2], 16) if len(sys.argv) > 2 else 0x140
    data, imagebase, secs, imports = parse(EXE)
    md = Cs(CS_ARCH_X86, CS_MODE_32)
    md.detail = False

    def va_of_off(off):
        for name, vaddr, vsize, rptr, rsize in secs:
            if rptr <= off < rptr + rsize:
                return imagebase + vaddr + (off - rptr)
        return None

    target = imagebase + target_rva
    hits = []
    for i in range(len(data) - 5):
        if data[i] != 0xE8:
            continue
        rel = struct.unpack_from("<i", data, i + 1)[0]
        va = va_of_off(i)
        if va is None:
            continue
        if ((va + 5 + rel) & 0xFFFFFFFF) == target:
            hits.append(va)
    print("目标 %08X 的 call 有 %d 处：%s" % (target, len(hits), [hex(h) for h in hits]))

    for h in hits[:6]:
        start = h - back
        off = va2off(secs, imagebase, start)
        if off is None:
            continue
        blob = data[off:off + back]
        cand = None
        for i in range(len(blob) - 2):
            if blob[i] == 0x55 and blob[i + 1] == 0x8B and blob[i + 2] == 0xEC:
                cand = i
        s = start + (cand if cand is not None else 0)
        o2 = va2off(secs, imagebase, s)
        ins = list(md.disasm(data[o2:o2 + (h - s) + 8], s))
        print("=== call@RVA %06X  函数从 %08X 起 ===" % (h - imagebase, s))
        for k in ins[-26:]:
            mark = "  <<<< CALL" if k.address == h else ""
            print("  %08X  %-7s %s%s" % (k.address, k.mnemonic, k.op_str, mark))


main()
