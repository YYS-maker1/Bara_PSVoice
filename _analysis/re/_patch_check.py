import struct
b = open(r"D:\Cyc Rose\Bara_re\Bara_re.exe","rb").read()
IB=0x400000
SECT=[(".text",0x1000,0x1603b3,0x400,0x160400),(".rdata",0x162000,0x41b58,0x160800,0x41c00),(".data",0x1a4000,0x75214,0x1a2400,0x9c00)]
def va2off(v):
    v-=IB
    for n,va,vsz,ro,rsz in SECT:
        if va<=v<va+rsz: return ro+(v-va)
    return None

# 检查 0x4ffd2e 附近的两条指令
for va in (0x4ffd2e, 0x4ffd30):
    off = va2off(va)
    print("VA %08X -> file offset %X: bytes %s" % (va, off, b[off:off+6].hex(' ')))

# 验证 sub edi, 0x5c 的 imm8 位置
off = va2off(0x4ffd30)
print("\n0x4ffd30 bytes:", b[off:off+3].hex(' '), "(应为 83 ef 5c)")
print("imm8 在 file offset %X, 当前值 0x%02x" % (off+2, b[off+2]))

# 检查这个 83 ef 5c 序列在整个 .text 里是否唯一
import re
pat = b"\x83\xef\x5c"
count = b.count(pat)
print("\n'83 ef 5c' (sub edi,0x5c) 出现次数: %d" % count)
# 列出所有出现位置
i = 0
while True:
    i = b.find(pat, i)
    if i < 0: break
    # 转 VA
    va = None
    for n,v,vsz,ro,rsz in SECT:
        if ro <= i < ro+rsz:
            va = IB + v + (i - ro)
    print("  file %X -> VA %08X" % (i, va))
    i += 1
