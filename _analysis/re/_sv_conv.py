import io, os
src = r"D:\Cyc Rose\Bara_re\nya\scenevoice.xtx"
dst = r"D:\Cyc Rose\Bara_re\_analysis\out\scenevoice_utf8.txt"
os.makedirs(os.path.dirname(dst), exist_ok=True)
raw = open(src, "rb").read()
txt = raw.decode("cp932", "replace")
txt = txt.replace("\r\n", "\n").replace("\r", "\n")
lines = [l.rstrip() for l in txt.split("\n")]
clean = []
for l in lines:
    clean.append("".join(ch if (ch == "\t" or 32 <= ord(ch) < 0xD800) else "." for ch in l))
io.open(dst, "w", encoding="utf-8", newline="\n").write("\n".join(clean))
print("lines", len(clean))
