"""Inspect a cdvaw pack: vpk header and vtb records."""
import struct, os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
D = r"D:\Cyc Rose\Bara_re\cdvaw"
for f in sorted(os.listdir(D)):
    print("%-12s %d" % (f, os.path.getsize(os.path.join(D, f))))
print()
for pre in ("mi", "ka"):
    p = os.path.join(D, pre + ".vpk")
    v = os.path.join(D, pre + ".vtb")
    d = open(p, "rb").read(0x100)
    t = open(v, "rb").read()
    print("== %s.vpk head" % pre)
    for i in range(0, 0x80, 16):
        print("  %04x %-47s %s" % (i, " ".join("%02x" % c for c in d[i:i + 16]),
                                   "".join(chr(c) if 32 <= c < 127 else "." for c in d[i:i + 16])))
    print("  vtb size", len(t), "records", len(t) // 12)
    for k in range(4):
        rid = t[k * 12:k * 12 + 8]
        off = struct.unpack_from("<I", t, k * 12 + 8)[0]
        print("   rec %d id=%r off=0x%x" % (k, rid, off))
        if off == 0x40:
            print("     data@0x40:", open(p, "rb").read(0x40 + 16)[0x40:].hex(" "))
