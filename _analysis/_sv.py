import sys, io
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
p=r"D:\Cyc Rose\Bara_re\nya\scenevoice.xtx"
d=open(p,"rb").read()
print("bytes", len(d), "首 4 字节", d[:4].hex())
try:
    t=d.decode("cp932")
except Exception as e:
    t=d.decode("cp932","replace")
lines=t.splitlines()
print("行数", len(lines))
for l in lines[:20]: print("   ", l)
