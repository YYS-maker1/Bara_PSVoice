"""_disp.py — 在 .text 里找"访问某个结构体位移"的指令（+0xNNN 这种 disp32 位移）。

用法：
    python _disp.py <位移hex>            # 例：python _disp.py 0x378
    python _disp.py <位移hex> --all      # 连 mov 到寄存器之外的也打出来

做法：把位移写成 4 字节小端，在 .text 里全找一遍，然后看前面 1~3 个字节的
modrm/opcode 是不是"带 disp32 的内存操作数"，是的话反汇编一小段。
"""
import struct
import sys

from capstone import Cs, CS_ARCH_X86, CS_MODE_32

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
EXE = r"D:\Cyc Rose\Bara_re\Bara_re.exe"
IMAGEBASE = 0x400000
SECS = [(".text", 0x1000, 0x1603B3, 0x400, 0x160400),
        (".rdata", 0x162000, 0x41B58, 0x160800, 0x41C00),
        (".data", 0x1A4000, 0x75214, 0x1A2400, 0x9C00)]
B = open(EXE, "rb").read()
TEXT_OFF, TEXT_VA, TEXT_LEN = 0x400, 0x401000, 0x1603B3
md = Cs(CS_ARCH_X86, CS_MODE_32)


def off2va(o):
    for n, va, vs, ro, rs in SECS:
        if ro <= o < ro + rs:
            return IMAGEBASE + va + (o - ro)
    return None


def va2off(v):
    v -= IMAGEBASE
    for n, va, vs, ro, rs in SECS:
        if va <= v < va + vs:
            return ro + (v - va)
    return None


def main():
    disp = int(sys.argv[1], 16)
    pat = struct.pack("<I", disp)
    hits = []
    p = TEXT_OFF
    end = TEXT_OFF + TEXT_LEN
    while True:
        p = B.find(pat, p, end)
        if p < 0:
            break
        hits.append(p)
        p += 1
    print("位移 +0x%X：.text 里出现 %d 次" % (disp, len(hits)))
    for h in hits:
        # 指令可能从 disp 前 2~7 字节开始；逐个试，取第一个能"正好覆盖到 disp 末尾"的解码
        shown = False
        for start in range(2, 8):
            s = h - start
            if s < TEXT_OFF:
                continue
            code = B[s:s + 24]
            va = off2va(s)
            got = list(md.disasm(code, va))
            if not got:
                continue
            ins = got[0]
            # 这条指令的字节必须正好包住 [h, h+4)
            if not (s < h and s + ins.size >= h + 4):
                continue
            # 操作数里要真的出现这个位移
            if ("+ 0x%x" % disp) not in ins.op_str and ("0x%x" % disp) not in ins.op_str:
                continue
            ctx = " ; ".join("%s %s" % (i.mnemonic, i.op_str) for i in got[:3])
            print("  %08X  %-28s  %s" % (ins.address, ins.mnemonic + " " + ins.op_str, ctx))
            shown = True
            break
        if not shown:
            print("  %08X  (解码失败) %s" % (off2va(h), B[h - 6:h + 8].hex()))


main()
