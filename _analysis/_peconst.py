import struct

b = open(r"D:\Cyc Rose\Bara_re\Bara_re.exe", "rb").read()
pe = struct.unpack_from("<I", b, 0x3C)[0]
n = struct.unpack_from("<H", b, pe + 6)[0]
opt = struct.unpack_from("<H", b, pe + 20)[0]
base = pe + 24 + opt
secs = []
for i in range(n):
    o = base + i * 40
    name = b[o:o + 8].rstrip(b"\0")
    vs, va, rs, ro = struct.unpack_from("<IIII", b, o + 8)
    secs.append((name, va, vs, ro, rs))
for name, va, vs, ro, rs in secs:
    print(name, hex(va), vs, rs)
for rva in (0x591070, 0x591380, 0x591388, 0x591390):
    for name, va, vs, ro, rs in secs:
        if va <= rva < va + max(vs, rs):
            off = ro + (rva - va)
            print(hex(rva), name, hex(off), b[off:off + 16].hex(),
                  struct.unpack_from("<d", b, off)[0])
            break
