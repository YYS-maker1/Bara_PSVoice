"""Dump the record structure of 0106.spt's text pool to a file."""
import struct, os, io

D = r"D:\Cyc Rose\Bara_re\spt"
OUT = r"D:\Cyc Rose\Bara_re\_analysis\out\spt_records.txt"
os.makedirs(os.path.dirname(OUT), exist_ok=True)
raw = open(os.path.join(D, "0106.spt"), "rb").read()
d = bytes(x ^ 0xFF for x in raw)
END = 637324
f = io.open(OUT, "w", encoding="utf-8")

# locate first record: scan for the first position p in text zone such that
# d[p-1]==0 and a \r\n appears soon
pos = None
for p in range(420000, 460000):
    if d[p - 1] == 0 and d.find(b"\x0d\x0a", p, p + 40) > 0:
        pos = p
        break
print("first record candidate:", pos, file=f)

n = 0
while pos < END and n < 60:
    k = d.find(b"\x0d\x0a\x00", pos, END)
    if k < 0:
        break
    rec = d[pos:k + 3]
    body = rec[:-3]
    i = body.find(b"\x0d\x0a")
    head = body[:i] if i >= 0 else body
    text = body[i + 2:] if i >= 0 else b""
    f.write("%06x len=%-4d head=%-28s %-22s | %s\n" % (
        pos, len(rec), head.hex(" "), head.decode("cp932", "replace"),
        text.decode("cp932", "replace")[:50]))
    pos = k + 3
    n += 1
f.close()
print("written", OUT)
