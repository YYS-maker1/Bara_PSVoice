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


start = 0x583700
off = rva2off(start - 0x400000)
end = off + 0x120
pos = off
while pos < end:
    z = b.find(b"\0", pos)
    s = b[pos:z]
    if len(s) >= 1 and all(32 <= c < 127 for c in s):
        print(hex(0x400000 + start + (pos - off)), s.decode("latin1"))
    pos = z + 1 if z >= 0 else end
