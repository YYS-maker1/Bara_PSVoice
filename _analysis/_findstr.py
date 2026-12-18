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


for kw in [b"initAutoSpeed", b"autoSpeedSeNumber", b"autoSpeedIsVoice",
           b"autoMessageLastWait", b"autoMessageWaitVoiceFlag",
           b"autoSpeed", b"messageSpeed"]:
    hits = []
    st = 0
    while True:
        i = b.find(kw, st)
        if i < 0:
            break
        hits.append((i, off_to_va(i)))
        st = i + 1
    print(kw.decode(), [(hex(o), hex(v) if v else None) for o, v in hits[:8]])
