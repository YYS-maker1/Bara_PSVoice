# 从 AFS01 的 entry 2576 里抽出所有 .vmc / .tbl 段并保存
import sys, struct, zlib, os
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
P = r"E:\bara psp ps2\PS2\baranoki\AFS01.AFS"
OUT = r"D:\Cyc Rose\Bara_re\_analysis\vmc"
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
        if payload[:4] == b"ZPRS":
            raw = struct.unpack("<I", payload[4:8])[0]
            try:
                dec = zlib.decompressobj().decompress(payload[8:])
            except Exception:
                dec = None
        else:
            dec = payload
        out.append((pos, a, nm, typ, dec))
        pos += a
    return out

names = []
for idx in (2576,):
    secs = sections(idx)
    print(f"entry {idx}: {len(secs)} 段")
    for pos, a, nm, typ, dec in secs:
        s = nm.rstrip(b"\x00").decode("cp932", "replace")
        names.append((s, len(dec) if dec else 0))
        if dec and s.lower().endswith((".vmc", ".vmc.")):
            base = s.rstrip(".")
            open(os.path.join(OUT, base + ".bin"), "wb").write(dec)
print("段名:", [x for x in names if x[0].lower().endswith((".vmc", ".vmc.", ".tbl"))][:40])
print("非 vmc 段数:", sum(1 for s, l in names if not s.lower().endswith((".vmc", ".vmc."))))
print("已写出:", len([x for x in os.listdir(OUT) if x.endswith(".bin")]), "个 ->", OUT)
for f2 in sorted(os.listdir(OUT))[:60]:
    print("   ", f2, os.path.getsize(os.path.join(OUT, f2)))
f.close()
