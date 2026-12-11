import sys, struct, zlib
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
P = r"E:\bara psp ps2\PS2\baranoki\AFS01.AFS"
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

secs = sections(2576)
print("entry 2576 段数:", len(secs))
for pos, a, nm, typ, dec in secs:
    s = nm.rstrip(b"\x00").decode("cp932", "replace")
    d = len(dec) if dec else 0
    head = dec[:8].hex(" ") if dec else ""
    print(f"  pos={pos:>8} a={a:>8} type={typ:#04x} dec={d:>8} name={s!r:<18} head={head}")
