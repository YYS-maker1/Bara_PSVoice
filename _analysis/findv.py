import sys, re
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
b = open(r"D:\Cyc Rose\Bara_re\Bara_re.exe","rb").read()
BASE=0x400000
for pat in (b"VOICEFLAGANDNAME", b"voiceflag", b"voiceflag.tbl", b".tbl"):
    i=b.find(pat)
    print(f"{pat!r}: ", end="")
    if i<0: print("NOT FOUND")
    else:
        # file_off -> RVA: 用段表近似（.rdata VA 0x162000 raw 0x160800）
        print(f"file_off={i:#x}")
