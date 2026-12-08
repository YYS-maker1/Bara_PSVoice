import sys, struct, zlib, re, os
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

IDREC = re.compile(rb'[a-z][a-z0-9][0-9]{6}\x00\x00\x00\x00')

def tokenize(B):
    """返回 (kind,pos,val) 序列；kind=ID/TXT"""
    out = []
    p = 0; n = len(B)
    while p + 4 <= n:
        if p + 12 <= n and IDREC.match(B[p:p+12]):
            out.append(("ID", p, B[p:p+8].decode())); p += 12; continue
        c = B[p]
        if c == 0:
            p += 1; continue
        j = p
        while j < n and B[j] != 0:
            c = B[j]
            if c == 0x0d and j+1 < n and B[j+1] == 0x0a:
                j += 2; continue
            if c < 0x20 or c == 0x7f:
                break
            j += 2 if (0x81 <= c <= 0x9f or 0xe0 <= c <= 0xfc) else 1
        if j - p >= 8 and b"\x0d\x0a" in B[p:j]:
            out.append(("TXT", p, B[p:j].decode("cp932", "replace")))
            p = j
        else:
            p += 1
    return out

def report(tag, B):
    tk = tokenize(B)
    nid = sum(1 for k, _, _ in tk if k == "ID")
    ntx = sum(1 for k, _, _ in tk if k == "TXT")
    if nid < 40:
        return None
    # 每个 ID 前一个 token 是否为 TXT
    prev = None; followed = 0
    for k, p, v in tk:
        if k == "ID":
            if prev and prev[0] == "TXT" and abs(p - (prev[1] + len(prev[2].encode('cp932', 'replace')))) < 12:
                followed += 1
        prev = (k, p, v)
    return (tag, nid, ntx, followed)

# PS2 AFS01
P = r"E:\bara psp ps2\PS2\baranoki\AFS01.AFS"
f = open(P, "rb"); f.read(4); n = struct.unpack("<I", f.read(4))[0]
t = f.read(n*8); ent = [struct.unpack("<II", t[i*8:i*8+8]) for i in range(n)]
res = []
for i in range(n):
    off, size = ent[i]; f.seek(off); d = f.read(size)
    j = 0
    while True:
        j = d.find(b"ZPRS", j)
        if j < 0: break
        raw = struct.unpack("<I", d[j+4:j+8])[0]
        try:
            dec = zlib.decompressobj().decompress(d[j+8:j+8+raw+65536])
        except Exception:
            dec = None
        if dec and len(dec) > 20000:
            r = report(f"PS2 afs01 e{i}", dec)
            if r: res.append(r)
        j += 4
f.close()
res.sort(key=lambda x: -x[1])
print("含 ID 的 PS2 段 (id数, txt数, ID前紧邻TXT数):")
for r in res[:15]:
    print(f"  {r[0]:<18} id={r[1]:>5} txt={r[2]:>5} adj={r[3]:>5} ratio={r[1]/max(1,r[2]):.2f}")
