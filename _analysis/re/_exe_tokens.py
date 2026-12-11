import io, os, re, collections
b = open(r"D:\Cyc Rose\Bara_re\Bara_re.exe", "rb").read()
dst = r"D:\Cyc Rose\Bara_re\_analysis\out\exe_tokens.txt"
os.makedirs(os.path.dirname(dst), exist_ok=True)
# .rdata raw range
lo, hi = 0x160800, 0x1a2400
toks = []
for m in re.finditer(rb"[\x20-\x7e]{2,40}\x00", b[lo:hi]):
    s = m.group()[:-1].decode("ascii")
    toks.append((lo + m.start(), s))
f = io.open(dst, "w", encoding="utf-8", newline="\n")
low = [(o, s) for o, s in toks if re.fullmatch(r"[a-z][a-z0-9_]{1,24}", s)]
f.write("lowercase tokens: %d\n" % len(low))
for o, s in low:
    f.write("%08x %s\n" % (o, s))
f.write("\n=== mixed ascii strings with 'oice'\n")
for o, s in toks:
    if "oice" in s.lower():
        f.write("%08x %s\n" % (o, s))
f.close()
print("done", len(toks), len(low))
