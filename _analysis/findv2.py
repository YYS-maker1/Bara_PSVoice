import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
b = open(r"D:\Cyc Rose\Bara_re\Bara_re.exe","rb").read()
i = b.find(b"voiceflag.tbl")
print("file_off", hex(i), "ctx:", b[i-24:i+24])
rva = i - 0x160800 + 0x162000
print("RVA", hex(rva), "abs", hex(0x400000 + rva))
