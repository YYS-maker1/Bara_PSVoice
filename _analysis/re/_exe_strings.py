import io, os, re
b = open(r"D:\Cyc Rose\Bara_re\Bara_re.exe", "rb").read()
dst = r"D:\Cyc Rose\Bara_re\_analysis\out\exe_strings.txt"
os.makedirs(os.path.dirname(dst), exist_ok=True)
f = io.open(dst, "w", encoding="utf-8", newline="\n")
for start, end in ((0x17c800, 0x17f200), (0x180000, 0x181200), (0x184e00, 0x186000), (0x18c800, 0x18ca00)):
    f.write("=== %x-%x\n" % (start, end))
    for m in re.finditer(rb"[\x20-\x7e\x81-\x9f\xe0-\xfc]{4,}", b[start:end]):
        s = m.group()
        try:
            t = s.decode("cp932")
        except Exception:
            t = s.decode("latin1")
        f.write("%08x  %s\n" % (start + m.start(), t))
    f.write("\n")
f.close()
print("ok")
