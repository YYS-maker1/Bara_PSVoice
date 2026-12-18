import struct

b = open(r"D:\Cyc Rose\Bara_re\Bara_re.exe", "rb").read()
pe = struct.unpack_from("<I", b, 0x3C)[0]
n = struct.unpack_from("<H", b, pe + 6)[0]
opt = struct.unpack_from("<H", b, pe + 20)[0]
base = pe + 24 + opt
secs = []
for i in range(n):
    o = base + i * 40
    vs, va, rs, ro = struct.unpack_from("<IIII", b, o + 8)
    secs.append((va, vs, ro, rs))


def rd(va, n):
    r = va - 0x400000
    for sva, vs, ro, rs in secs:
        if sva <= r < sva + max(vs, rs):
            off = ro + r - sva
            return b[off:off + n]
    return None


for cid in (0x69, 0x6B, 0x67, 0x6D):
    eax = cid - 2
    idx = rd(0x42970C + eax, 1)[0]
    tgt = struct.unpack("<I", rd(0x4296A4 + idx * 4, 4))[0]
    print("id=0x%02X idx=%d target=%08X" % (cid, idx, tgt))
