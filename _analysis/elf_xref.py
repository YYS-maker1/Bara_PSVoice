import sys, struct, re
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
P = r"E:\bara psp ps2\PS2\baranoki\SLPM_663.90"
B = open(P, "rb").read()
# ELF32 header
e_phoff = struct.unpack("<I", B[0x1C:0x20])[0]
e_phnum = struct.unpack("<H", B[0x2C:0x2E])[0]
segs = []
for i in range(e_phnum):
    o = e_phoff + i * 32
    p_type = struct.unpack("<I", B[o:o+4])[0]
    p_offset, p_vaddr, p_paddr, p_filesz, p_memsz, p_flags, p_align = struct.unpack("<7I", B[o+4:o+32])
    segs.append((p_type, p_offset, p_vaddr, p_filesz, p_memsz, p_flags))
    if p_type == 1:  # PT_LOAD
        print(f"LOAD off={p_offset:#010x} va={p_vaddr:#010x} filesz={p_filesz:#010x} memsz={p_memsz:#010x} flags={p_flags}")

def off2va(off):
    for t, po, va, fs, ms, fl in segs:
        if t == 1 and po <= off < po + fs:
            return va + (off - po)
    return None

def va2off(va):
    for t, po, va0, fs, ms, fl in segs:
        if t == 1 and va0 <= va < va0 + fs:
            return po + (va - va0)
    return None

for foff in (0x1285a0, 0x1285b0, 0x188e68, 0x12e2b0, 0x12eed0):
    print(f"file {foff:#x} -> VA {off2va(foff):#x}" if off2va(foff) else f"file {foff:#x} -> ?")

# 找 .vmc / .lst / .vtb 字符串的 VA，然后在全文件搜 LE32 引用
keys = [b"vmc\\sys.vmc", b"vmc\\op.vmc", b".lst", b".vtb", b"afs01"]
for k in keys:
    for m in re.finditer(re.escape(k), B):
        va = off2va(m.start())
        if va is None:
            continue
        pat = struct.pack("<I", va)
        refs = [x.start() for x in re.finditer(re.escape(pat), B)]
        print(f"{k!r} @file {m.start():#x} VA {va:#x}: LE32 引用 {len(refs)} 处 "
              f"{[(hex(r), hex(off2va(r)) if off2va(r) else '?') for r in refs[:6]]}")
