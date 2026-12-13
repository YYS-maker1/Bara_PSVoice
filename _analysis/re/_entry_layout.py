import struct
vp = open(r"D:\Cyc Rose\Bara_re\cdvaw\pz.vpk","rb").read()
vt = open(r"D:\Cyc Rose\Bara_re\cdvaw\pz.vtb","rb").read()
recs = {}
for k in range(len(vt)//12):
    rid = vt[k*12:k*12+8].rstrip(b"\0").decode("ascii")
    recs[rid] = struct.unpack_from("<I", vt, k*12+8)[0]

# vtb 里按 offset 排序，找每个条目的 next offset
offsets = sorted((off, rid) for rid, off in recs.items())

def entry_size(rid):
    off = recs[rid]
    nxt = [o for o, r in offsets if o > off]
    end = min(nxt) if nxt else len(vp) - 0x40
    return end - off, off

for rid in ("pz012229","pz012231","pz006606","pz006605"):
    size, off = entry_size(rid)
    ent = vp[0x40+off : 0x40+off+size]
    # 44 字节 WAV 头
    dsz = struct.unpack_from("<I", ent, 40)[0]
    ogg = ent[44:]
    ogg_len = len(ogg)
    # 引擎读法：64 字节头 + 20 字节 struct，struct[0x10]=ebx
    # 20 字节 struct 在 ent[64:84]
    ebx = struct.unpack_from("<I", ent, 64+0x10)[0] if len(ent) >= 64+0x10 else -1
    ogg_read = size - ebx - 0x5c
    print(f"{rid}: entry_size={size}  data={dsz}({dsz/2/48000:.4f}s)  ogg_len={ogg_len}  ebx={ebx}  ogg_read={ogg_read}")
    print(f"      ogg_read vs ogg_len: {'OK' if ogg_read==ogg_len else ('TRUNCATED by %d' % (ogg_len-ogg_read))}")
    # 也看 struct 的 5 个 dword
    if len(ent) >= 84:
        st = struct.unpack_from("<5I", ent, 64)
        print(f"      struct[64:84] = {st}")
