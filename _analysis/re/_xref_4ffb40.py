import struct
b = open(r"D:\Cyc Rose\Bara_re\Bara_re.exe","rb").read()
IB=0x400000
TEXT_VA, TEXT_RAW, TEXT_SIZE = 0x1000, 0x400, 0x1603b3

def off2va(o):
    if TEXT_RAW <= o < TEXT_RAW+TEXT_SIZE:
        return IB + TEXT_VA + (o - TEXT_RAW)
    return None

# 找所有 "call 0x4ffb40" 和 "call 0x4ff880" 的 xref
for target, name in ((0x4ffb40, "0x4ffb40(读条目+解码)"), (0x4ff880, "0x4ff880(LoadVoicePack)")):
    # call rel32: E8 xx xx xx xx -> 目标 = ins_addr + 5 + rel32
    refs = []
    i = 0
    while True:
        i = b.find(b"\xE8", i)
        if i < 0: break
        if TEXT_RAW <= i < TEXT_RAW+TEXT_SIZE:
            rel = struct.unpack_from("<i", b, i+1)[0]
            ins_va = off2va(i)
            tgt = ins_va + 5 + rel
            if tgt == target:
                refs.append(ins_va)
        i += 1
    print("%s (%s) 的 call 调用点:" % (name, hex(target)))
    for r in refs:
        print("   %08X" % r)
    if not refs:
        print("   (无)")
