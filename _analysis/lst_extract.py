import sys, struct, zlib, os
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
P = r"E:\bara psp ps2\PS2\baranoki\AFS01.AFS"
OUT = r"D:\Cyc Rose\Bara_re\_analysis\lst"
os.makedirs(OUT, exist_ok=True)
f = open(P, "rb"); f.read(4); n = struct.unpack("<I", f.read(4))[0]
t = f.read(n * 8); ent = [struct.unpack("<II", t[i*8:i*8+8]) for i in range(n)]

def sections(idx):
    off, size = ent[idx]; f.seek(off); d = f.read(size)
    pos = 0; out = []
    while pos + 20 <= len(d):
        a, b = struct.unpack("<II", d[pos:pos+8])
        nm = d[pos+8:pos+17]; typ = d[pos+17]
        if a < 20 or pos + a > len(d):
            break
        payload = d[pos+20:pos+a]
        dec = None
        if payload[:4] == b"ZPRS":
            try:
                dec = zlib.decompressobj().decompress(payload[8:])
            except Exception:
                dec = None
        else:
            dec = payload
        out.append((pos, a, nm, typ, dec))
        pos += a
    return out

cnt = 0
for idx in (2576,):
    for pos, a, nm, typ, dec in sections(idx):
        s = nm.rstrip(b"\x00").decode("cp932", "replace")
        if dec and s.lower().endswith(".lst"):
            open(os.path.join(OUT, s + ".bin"), "wb").write(dec); cnt += 1
print("写出 lst:", cnt, sorted(os.listdir(OUT)))
