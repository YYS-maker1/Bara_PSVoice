import sys, re
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
b = open(r"D:\Cyc Rose\Bara_re\Bara_re.exe","rb").read()
print("file size", hex(len(b)))
# 找所有 cdvaw / vaw 字面量
for pat in (b"cdvaw", b"vaw\x00"):
    i = 0
    print(f"--- {pat!r} ---")
    while True:
        i = b.find(pat, i)
        if i < 0: break
        ctx = b[max(0,i-8):i+24]
        print(f"  file_off={i:#09x}  ctx={ctx!r}")
        i += 1
print()
print("bytes at file 0x1AA610..0x1AA650:", b[0x1AA610:0x1AA650])
