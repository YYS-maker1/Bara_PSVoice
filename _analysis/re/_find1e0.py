"""_find1e0.py — 在 .text 里搜位移 0x1E0（E0 01 00 00），找出"谁读/写 [obj+0x1E0]"。

背景（见 _analysis/履历原生通道.md）：
    0x498E12  shl  edx,4
    0x498E15  add  edx,[esi+0x1E0]   ← 已知的"读表"（画 ♪ / 点 ♪ 回放）
    [CCommonBackLog+0x1E0] = 每视觉行 16 字节的 voice id 表。
要找的是"写表"的那段，从而知道基址怎么算、行号从哪来。

用法：
    python _find1e0.py <exe> [hexdisp]
"""
import struct
import sys
from pathlib import Path

from capstone import Cs, CS_ARCH_X86, CS_MODE_32

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, str(Path(__file__).parent))
from _vt_imports import parse, va2off  # noqa: E402

DISP = 0x1E0


def cover(md, data, imagebase, secs, disp_off, disp=0x1E0, span=16):
    """从 disp_off-span .. disp_off 里试每个起点，看哪条指令正好盖住这 4 字节位移。"""
    out = []
    want = "0x%x" % disp
    for start in range(disp_off - span, disp_off + 1):
        va = None
        for name, vaddr, vsize, rptr, rsize in secs:
            if rptr <= start < rptr + max(vsize, rsize):
                va = imagebase + vaddr + (start - rptr)
        if va is None:
            continue
        cur_off, cur_va = start, va
        seq = []
        ok = False
        for _ in range(6):
            got = None
            for ins in md.disasm(data[cur_off:cur_off + 16], cur_va):
                got = ins
                break
            if got is None:
                break
            seq.append(got)
            cur_off += got.size
            cur_va += got.size
            if cur_off == disp_off + 4:
                ok = True
                break
            if cur_off > disp_off + 4:
                break
        if ok and want in seq[-1].op_str:
            out.append(seq)
    return out


def main():
    exe = sys.argv[1]
    disp = int(sys.argv[2], 16) if len(sys.argv) > 2 else DISP
    data, imagebase, secs, imports = parse(exe)
    needle = struct.pack("<I", disp)
    md = Cs(CS_ARCH_X86, CS_MODE_32)

    hits = 0
    for name, vaddr, vsize, rptr, rsize in secs:
        if name != ".text":
            continue
        blob = data[rptr:rptr + rsize]
        i = blob.find(needle)
        while i != -1:
            hits += 1
            va = imagebase + vaddr + i
            print("\n=== %s  位移 %X @ 文件VA %08X ===" % (name, disp, va))
            for seq in cover(md, data, imagebase, secs, rptr + i, disp)[:1]:
                for ins in seq:
                    print("   %08X  %-8s %s" % (ins.address, ins.mnemonic, ins.op_str))
            # 附近 ±48 字节里有没有 shl reg,4 / 或同族位移
            lo = max(rptr, rptr + i - 64)
            hi = min(rptr + rsize, rptr + i + 64)
            ctx = data[lo:hi]
            for pat, tag in ((b"\xc1\xe0\x04", "shl eax,4"), (b"\xc1\xe1\x04", "shl ecx,4"),
                             (b"\xc1\xe2\x04", "shl edx,4"), (b"\xc1\xe3\x04", "shl ebx,4"),
                             (b"\xc1\xe6\x04", "shl esi,4"), (b"\xc1\xe7\x04", "shl edi,4"),
                             (b"\xc1\xe5\x04", "shl ebp,4")):
                j = ctx.find(pat)
                while j != -1:
                    fac = lo + j
                    for nm, v, vs, rp, rs in secs:
                        if rp <= fac < rp + max(vs, rs):
                            print("   >> %s @ %08X  (相对 %+d)" % (tag, imagebase + v + (fac - rp), fac - (rptr + i)))
                    j = ctx.find(pat, j + 1)
            i = blob.find(needle, i + 1)
    print("\nhits = %d" % hits)


if __name__ == "__main__":
    main()
