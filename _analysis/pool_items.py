import sys, re, struct
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
B = open(r"D:\Cyc Rose\Bara_re\_analysis\vmc\0106.vmc.bin", "rb").read()
IDRE = re.compile(rb'^[a-z][a-z0-9][0-9]{6}\x00\x00\x00\x00$')
START = 686000
pos = START
items = []
def text_end(p):
    # 解析 cp932 文本，直到 0d 0a 或 00；返回结束位置
    j = p
    seen_crlf = False
    while j < len(B):
        c = B[j]
        if c == 0x0d and j + 1 < len(B) and B[j+1] == 0x0a:
            seen_crlf = True
            j += 2
            continue
        if c == 0:
            break
        if c < 0x20 or c == 0x7f:
            break
        if 0x81 <= c <= 0x9f or 0xe0 <= c <= 0xfc:
            j += 2
        else:
            j += 1
    return j, seen_crlf

while pos + 12 <= len(B):
    # 对齐到 4
    chunk = B[pos:pos+12]
    if IDRE.match(chunk):
        items.append(("ID", pos, chunk[:8].decode(), 12))
        pos += 12
        continue
    if B[pos] == 0:
        # 跳过零填充（但记录跳过量）
        n = 0
        while pos + n < len(B) and B[pos+n] == 0:
            n += 1
        items.append(("PAD", pos, n, n))
        pos += n
        continue
    e, crlf = text_end(pos)
    if e > pos:
        s = B[pos:e].decode("cp932", "replace")
        items.append(("TXT", pos, s, e - pos))
        pos = e
        continue
    pos += 4
print("条目数:", len(items))
kinds = {}
for k, p, v, l in items:
    kinds[k] = kinds.get(k, 0) + 1
print("类型分布:", kinds)
print()
for i, (k, p, v, l) in enumerate(items[:160]):
    disp = v.replace("\r\n", "⏎") if k == "TXT" else str(v)
    print(f"[{i:4d}] {p:#08x} {k:<3} len={l:<4} {disp[:110]}")
