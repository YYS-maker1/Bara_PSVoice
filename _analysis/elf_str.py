import sys, re
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
B = open(r"E:\bara psp ps2\PS2\baranoki\SLPM_663.90","rb").read()
print("ELF size", len(B))
for pat in (b".vmc", b".lst", b"vmc", b"afs01", b"PACKTYPE", b"voiceflag", b".vtb"):
    idx = [m.start() for m in re.finditer(re.escape(pat), B)]
    print(f"{pat!r}: {len(idx)} 处 {[hex(i) for i in idx[:6]]}")
i = B.find(b".vmc")
if i > 0:
    print("ctx:", B[i-48:i+32])
