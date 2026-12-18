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


for va in (0x588304, 0x58831C, 0x588330, 0x58833C, 0x58834C, 0x588368,
           0x588378, 0x588388, 0x58839C, 0x5883B0, 0x5883C0, 0x5883D0,
           0x5883E0, 0x5883F0, 0x588400, 0x588410, 0x588420, 0x588430):
    o = rva2off(va - 0x400000)
    print(hex(va), repr(b[o:o + 64].split(b"\0")[0]))
