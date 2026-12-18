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


def off_to_va(off):
    for va, vs, ro, rs in secs:
        if ro <= off < ro + rs:
            return 0x400000 + va + (off - ro)
    return None


for kw in [b"messageSeNumber", b"autoSeNumber", b"autoSpeedSeNumber",
           b"voiceSeNumber", b"soundSeNumber", b"soundVoiceSeNumber",
           b"movieSeNumber"]:
    i = b.find(kw)
    print(kw.decode(), hex(i), hex(off_to_va(i)) if i >= 0 else None)
