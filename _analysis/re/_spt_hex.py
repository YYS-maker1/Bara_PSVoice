"""Show raw hex of the first records in 0106.spt's text pool."""
import struct, os

D = r"D:\Cyc Rose\Bara_re\spt"
raw = open(os.path.join(D, "0106.spt"), "rb").read()
d = bytes(x ^ 0xFF for x in raw)
END = 637324
pos = 434600
n = 0
while pos < END and n < 26:
    k = d.find(b"\x0d\x0a\x00", pos, END)
    if k < 0:
        break
    rec = d[pos:k + 3]
    body = rec[:-3]
    i = body.find(b"\x0d\x0a")
    head = body[:i] if i >= 0 else body
    text = body[i + 2:] if i >= 0 else b""
    print("%06x len=%-4d head=%-24s %-24s | %s" % (
        pos, len(rec), head.hex(" "), head.decode("cp932", "replace"),
        text.decode("cp932", "replace")[:44]))
    pos = k + 3
    n += 1
