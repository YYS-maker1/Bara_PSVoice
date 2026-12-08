"""Search Bara_re.exe for engine data-file name strings."""
import struct, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
b = open(r"D:\Cyc Rose\Bara_re\Bara_re.exe", "rb").read()
for t in [b"voiceflag", b"cdvaw", b".vpk", b".vtb", b"spt", b"SPT", b"voice", b"VOICE"]:
    pos = 0
    out = []
    while True:
        p = b.find(t, pos)
        if p < 0:
            break
        out.append(p)
        pos = p + 1
    print("%-12s %d hits %s" % (t.decode(), len(out), [hex(x) for x in out[:12]]))
print()
# show ascii strings near the .spt hits
for p in (0x17dbfb, 0x17e9ae, 0x17dbfb - 40, 0x17e9ae - 40):
    seg = b[p:p + 60]
    print("%x %r" % (p, seg))
