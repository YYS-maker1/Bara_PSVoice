import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
t=open(r"D:\Cyc Rose\Bara_re\nya\scenevoice.xtx",encoding="cp932",errors="replace").read()
u=open(r"D:\Cyc Rose\Bara_re\_analysis\scenevoice_ps2.txt",encoding="utf-8",errors="replace").read()
print("\nPS2 表首 6 行:")
for l in u.splitlines()[:6]: print("   ", l)
print("\nPC 表首 3 行:")
for l in t.splitlines()[:3]: print("   ", l)
print("\n两表是否相同:", u.strip()==t.strip())
