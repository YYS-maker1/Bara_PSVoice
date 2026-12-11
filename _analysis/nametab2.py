"""名字表 48 字节记录结构：查尾部 4 字节是否为条目下标"""
import struct, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
P = r"E:\bara psp ps2\PS2\baranoki\AFS02.AFS"
f = open(P, "rb"); f.seek(0, 2); total = f.tell()
f.seek(0); f.read(4); n = struct.unpack("<I", f.read(4))[0]
t = f.read(n*8)
ent = [struct.unpack("<II", t[i*8:i*8+8]) for i in range(n)]
last_end = max(o+s for o, s in ent)
f.seek(last_end); tail = f.read(total-last_end); f.close()
print(f"条目={n} 尾部={len(tail)}")

start = 1068
print("尾部前 1072 字节里的 u32（前 40 个）:", struct.unpack("<40I", tail[0:160]))
print("\n--- 记录网格（起点 1068，48 字节） ---")
for r in range(0, 12):
    rec = tail[start+48*r: start+48*r+48]
    name = rec[0:44].split(b"\x00")[0]
    tail4 = struct.unpack("<I", rec[44:48])[0]
    print(f"  r={r:<5} name={name.decode('latin1')!r:<16} tail4={tail4} (0x{tail4:08X})")
print("  ...")
for r in range(7060, 7075):
    rec = tail[start+48*r: start+48*r+48]
    name = rec[0:44].split(b"\x00")[0]
    tail4 = struct.unpack("<I", rec[44:48])[0]
    print(f"  r={r:<5} name={name.decode('latin1')!r:<16} tail4={tail4} (0x{tail4:08X})")

# 全部记录名的统计
names = []
for r in range((len(tail)-start)//48):
    rec = tail[start+48*r: start+48*r+48]
    nm = rec[0:44].split(b"\x00")[0].decode("latin1")
    names.append(nm)
print(f"\n记录总数={len(names)} 其中空名={sum(1 for x in names if not x)}")
bad = [x for x in names if x and not re.fullmatch(r'[a-z0-9]{8}', x)]
print(f"非 8 字符名的记录 {len(bad)} 条: {bad[:10]}")
# tail4 是否单调
t4 = [struct.unpack("<I", tail[start+48*r+44:start+48*r+48])[0] for r in range(len(names))]
print(f"tail4 前 20: {t4[:20]}")
print(f"tail4 是否单调递增: {all(t4[i] <= t4[i+1] for i in range(len(t4)-1))}")
print(f"tail4 范围: {min(t4)} .. {max(t4)}")
