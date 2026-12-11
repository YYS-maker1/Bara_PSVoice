"""Locate references to engine format strings inside Bara_re.exe (PE32)."""
import struct, sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
EXE = r"D:\Cyc Rose\Bara_re\Bara_re.exe"
b = open(EXE, "rb").read()
print("size", len(b))

pe = struct.unpack_from("<I", b, 0x3C)[0]
assert b[pe:pe + 4] == b"PE\0\0", "not PE"
nsec = struct.unpack_from("<H", b, pe + 6)[0]
optsz = struct.unpack_from("<H", b, pe + 20)[0]
opt = pe + 24
magic = struct.unpack_from("<H", b, opt)[0]
print("magic %04x sections %d" % (magic, nsec))
imagebase = struct.unpack_from("<I", b, opt + 28)[0]
print("imagebase %08x" % imagebase)
secs = []
s = opt + optsz
for i in range(nsec):
    name = b[s:s + 8].rstrip(b"\0").decode("latin1")
    vsz, va, rsz, ro = struct.unpack_from("<IIII", b, s + 8)
    secs.append((name, va, vsz, ro, rsz))
    print("  %-8s va=%08x vsz=%06x raw=%08x rsz=%06x" % (name, va, vsz, ro, rsz))
    s += 40


def off2va(off):
    for name, va, vsz, ro, rsz in secs:
        if ro <= off < ro + rsz:
            return imagebase + va + (off - ro)
    return None


def va2off(v):
    v -= imagebase
    for name, va, vsz, ro, rsz in secs:
        if va <= v < va + vsz:
            return ro + (v - va)
    return None


targets = [b"SPTHEADER", b"VOICEFLAGANDNAME", b".spt", b"SPTHEADER0"]
for t in targets:
    pos = 0
    found = []
    while True:
        p = b.find(t, pos)
        if p < 0:
            break
        found.append(p)
        pos = p + 1
    print("%-20s %r -> %s" % (t.decode(), t, [(hex(p), hex(off2va(p) or 0)) for p in found[:6]]))
