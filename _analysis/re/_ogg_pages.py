import struct
vp = open(r"D:\Cyc Rose\Bara_re\cdvaw\pz.vpk","rb").read()
vt = open(r"D:\Cyc Rose\Bara_re\cdvaw\pz.vtb","rb").read()
recs = {}
for k in range(len(vt)//12):
    rid = vt[k*12:k*12+8].rstrip(b"\0").decode("ascii")
    recs[rid] = struct.unpack_from("<I", vt, k*12+8)[0]

def pages(rid):
    off = recs[rid]
    nxt = sorted([o for r,o in recs.items() if o > off])
    end = min(nxt) if nxt else len(vp)-0x40
    ent = vp[0x40+off : 0x40+end]
    ogg = ent[44:]
    out = []
    i = 0
    while True:
        i = ogg.find(b"OggS", i)
        if i < 0 or i+27 > len(ogg): break
        htype = ogg[i+5]
        gran = struct.unpack_from("<q", ogg, i+6)[0]
        nseg = ogg[i+26]
        body = sum(ogg[i+27:i+27+nseg])
        total = 27 + nseg + body
        out.append((i, total, htype, gran))
        i += total
    return ogg, out

for rid in ("pz012231","pz012229","pz006606"):
    ogg, ps = pages(rid)
    size = 44 + len(ogg)
    read = size - 108  # 引擎读取量
    print(f"\n{rid}: ogg_len={len(ogg)}  read={read} (截断 {len(ogg)-read})")
    for i,(off,total,htype,gran) in enumerate(ps):
        eos = "EOS" if (htype & 4) else ("BOS" if (htype & 2) else "   ")
        cut = "  <== 截断点" if (off <= read < off+total) else ""
        print(f"  page{i:2d} off={off:6d}..{off+total:6d} size={total:5d} gran={gran:6d} {eos}{cut}")
