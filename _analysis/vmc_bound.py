import sys, struct, os, re
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
D = r"D:\Cyc Rose\Bara_re\_analysis\vmc"
rows = []
for f in sorted(os.listdir(D)):
    B = open(os.path.join(D, f), "rb").read()
    if len(B) < 4000:
        continue
    hdr = struct.unpack("<I", B[:4])[0]
    # 找第一个 "文本块起点"：cp932 双字节序列 >=3 后续出现 0d 0a，且前 4 字节对齐处为 00
    idx = None
    for i in range(0, len(B) - 8):
        if B[i] == 0 and B[i+1] == 0 and B[i+2] == 0 and B[i+3] == 0:
            continue
        # 尝试从 i 处起解析一条 cp932 文本，需含 0d 0a 且长度>=8
        j = i; ok = 0; n = 0
        while j < len(B) and n < 200:
            if B[j] == 0x0d and j+1 < len(B) and B[j+1] == 0x0a:
                ok += 1
                if ok >= 1 and n >= 8:
                    idx = i; break
                j += 2; n = 0; continue
            c = B[j]
            if c < 0x20 or c == 0x7f:
                break
            if 0x81 <= c <= 0x9f or 0xe0 <= c <= 0xfc:
                j += 2
            else:
                j += 1
            n += 1
        if idx is not None:
            break
    rows.append((f, len(B), hdr, idx or 0))
print(f"{'file':<16}{'size':>9}{'header':>9}{'text_start':>11}{'hdr*4+4':>10}{'diff':>10}{'size-ts':>10}")
for f, sz, hdr, ts in rows:
    print(f"{f:<16}{sz:>9}{hdr:>9}{ts:>11}{hdr*4+4:>10}{ts-(hdr*4+4):>10}{sz-ts:>10}")
