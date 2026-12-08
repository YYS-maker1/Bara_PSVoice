import sys, struct
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
B = open(r"D:\Cyc Rose\Bara_re\_analysis\vmc\0106.vmc.bin", "rb").read()
N = len(B)
print("size", N, " first u32", struct.unpack("<I", B[:4])[0])

def walk(hdr, inclusive, limit=12):
    pos = 0; out = []
    for _ in range(limit):
        if pos + hdr > N:
            return out, False, pos
        a = struct.unpack("<I", B[pos:pos+4])[0]
        nm = B[pos+8:pos+17]
        typ = B[pos+17] if hdr >= 20 else None
        step = a if inclusive else a + hdr
        out.append((pos, a, step, nm, typ))
        if step <= 0:
            return out, False, pos
        pos += step
    return out, pos == N, pos

for hdr, inc, label in ((20, True, "20字节头, len含头"), (20, False, "20字节头, len不含头"),
                        (8, True, "8字节头, len含头"), (8, False, "8字节头, len不含头"),
                        (4, False, "4字节头, len不含头")):
    secs, ok, endpos = walk(hdr, inc)
    print("=" * 60)
    print(f"{label}: 段数(前12)={len(secs)} 结束={endpos} 到EOF={ok}")
    for pos, a, step, nm, typ in secs[:6]:
        print(f"   pos={pos:>8} len={a:>10} step={step:>10} name={nm!r} type={typ}")
