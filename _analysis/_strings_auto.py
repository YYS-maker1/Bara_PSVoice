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


def rva2off(r):
    for va, vs, ro, rs in secs:
        if va <= r < va + max(vs, rs):
            return ro + r - va
    return None


for va in (0x5837A0, 0x5837B0, 0x5837C4, 0x5837D8, 0x5837DC, 0x5837E8,
           0x5837FC, 0x58380C, 0x58381C, 0x583830, 0x5838C8, 0x58848C,
           0x587EC4):
    o = rva2off(va - 0x400000)
    print(hex(va), repr(b[o:o + 48].split(b"\0")[0]))
