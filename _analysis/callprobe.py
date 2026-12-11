"""callprobe.py — 找出 exe 里调用某个 VA 的位置，并打印调用点前后的字节，用来判断调用约定/参数个数。"""
import sys, struct

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
EXE = r"D:\Cyc Rose\Bara_re\Bara_re.exe"

d = open(EXE, "rb").read()
pe = struct.unpack("<I", d[0x3C:0x40])[0]
nsec = struct.unpack("<H", d[pe + 6:pe + 8])[0]
opt = pe + 24
image_base = struct.unpack("<I", d[opt + 28:opt + 32])[0]
size_of_image = struct.unpack("<I", d[opt + 56:opt + 60])[0]
sec_off = opt + struct.unpack("<H", d[opt + 20 - 4 + 2:opt + 20])[0] if False else opt + 224
secs = []
for i in range(nsec):
    o = sec_off + i * 40
    name = d[o:o + 8].rstrip(b"\0").decode("latin1")
    vsize, vaddr, rawsize, rawptr = struct.unpack("<IIII", d[o + 8:o + 24])
    secs.append((name, vaddr, vsize, rawptr, rawsize))
    print("%-8s va=0x%08X vsize=0x%X raw=0x%X size=0x%X" % (name, vaddr, vsize, rawptr, rawsize))
print("image_base=0x%08X size_of_image=0x%X" % (image_base, size_of_image))


def va2off(va):
    rva = va - image_base
    for name, vaddr, vsize, rawptr, rawsize in secs:
        if vaddr <= rva < vaddr + max(vsize, rawsize):
            return rawptr + (rva - vaddr)
    return None


def off2va(off):
    for name, vaddr, vsize, rawptr, rawsize in secs:
        if rawptr <= off < rawptr + rawsize:
            return image_base + vaddr + (off - rawptr)
    return None


def probe(va, back=32, fwd=24):
    off = va2off(va)
    print("\n=== 调用 0x%08X (file 0x%X) ===" % (va, off))
    hits = 0
    for i in range(0, len(d) - 5):
        if d[i] != 0xE8:
            continue
        rel = struct.unpack("<i", d[i + 1:i + 5])[0]
        tgt = off2va(i) + 5 + rel if off2va(i) else None
        if tgt != va:
            continue
        hits += 1
        lo = max(0, i - back)
        pre = d[lo:i]
        post = d[i + 5:i + 5 + fwd]
        print(" call at file 0x%X (va 0x%08X):" % (i, off2va(i)))
        print("   前: " + " ".join("%02x" % b for b in pre))
        print("   后: " + " ".join("%02x" % b for b in post))
        if hits >= 6:
            break
    if not hits:
        print(" 没有找到直接 call")


for a in [int(x, 0) for x in sys.argv[1:]] or [0x430AF0]:
    probe(a)

# 函数尾部：从入口往后找 ret 立即数
print("\n=== 入口后 0..400 字节里出现的 C2/C3 ===")
for a in [int(x, 0) for x in sys.argv[1:]] or [0x430AF0]:
    off = va2off(a)
    seg = d[off:off + 400]
    for i, b in enumerate(seg):
        if b in (0xC2, 0xC3):
            extra = " %02x %02x" % (seg[i + 1], seg[i + 2]) if b == 0xC2 else ""
            print("  +0x%03X: %02x%s" % (i, b, extra))
