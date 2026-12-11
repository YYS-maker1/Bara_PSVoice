import sys, struct, zlib, os
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
P = r"E:\bara psp ps2\PS2\baranoki\AFS01.AFS"
OUT = r"D:\Cyc Rose\Bara_re\_analysis\vmc"
RAM = open(r"D:\Cyc Rose\Bara_re\_analysis\ee_ram.bin", "rb").read()
f = open(P, "rb"); f.read(4); n = struct.unpack("<I", f.read(4))[0]
t = f.read(n * 8); ent = sorted(struct.unpack("<II", t[i*8:i*8+8]) for i in range(n))
got = []
for off, size in ent:
    f.seek(off); d = f.read(size)
    pos = 0
    while pos + 20 <= len(d):
        a = struct.unpack("<I", d[pos:pos+4])[0]
        nm = d[pos+8:pos+17].rstrip(b"\x00").decode("cp932", "replace")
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
        if dec and "vmc" in nm and ("sys" in nm or "op" in nm or "special" in nm or "evcheck" in nm or "ed" in nm):
            base = nm.replace(".zp", "")
            if not base.endswith(".vmc"):
                base += ".vmc"
            open(os.path.join(OUT, base + ".bin"), "wb").write(dec)
            hit = RAM.find(dec[:64]) if len(dec) >= 64 else -1
            hit2 = RAM.find(dec[:24])
            got.append((base, nm, len(dec), hit, hit2))
        pos += a
f.close()
print(f"{'file':<18}{'原名':<16}{'解压':>9}{'前64命中':>10}{'前24命中':>10}")
for base, nm, ln, h, h2 in got:
    print(f"{base:<18}{nm:<16}{ln:>9}{h:>10}{h2:>10}")
