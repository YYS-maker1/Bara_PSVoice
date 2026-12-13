import struct, os, glob

def scan_vtb_vpk(vtb_path, vpk_path):
    vt = open(vtb_path, "rb").read()
    vp = open(vpk_path, "rb").read()
    recs = {}
    for k in range(len(vt)//12):
        rid = vt[k*12:k*12+8].rstrip(b"\0").decode("latin1")
        recs[rid] = struct.unpack_from("<I", vt, k*12+8)[0]
    offsets = sorted(recs.values())
    eos_sizes = []
    bad = 0
    for rid, off in recs.items():
        nxt = sorted([o for o in offsets if o > off])
        end = min(nxt) if nxt else len(vp)-0x40
        ent = vp[0x40+off : 0x40+end]
        if len(ent) < 44: 
            bad += 1
            continue
        ogg = ent[44:]
        i = 0; last = None
        while True:
            i = ogg.find(b"OggS", i)
            if i < 0 or i+27 > len(ogg): break
            htype = ogg[i+5]
            gran = struct.unpack_from("<q", ogg, i+6)[0]
            nseg = ogg[i+26]
            body = sum(ogg[i+27:i+27+nseg])
            total = 27 + nseg + body
            last = (htype, total, gran)
            i += total
        if last and (last[0] & 4):
            eos_sizes.append(last[1])
    if not eos_sizes:
        return None
    return (len(eos_sizes), min(eos_sizes), max(eos_sizes),
            sorted(eos_sizes)[len(eos_sizes)//2],
            sum(1 for s in eos_sizes if s < 64))

for name in ("mi","ka","kn","mn","ma","my","ho","az","nr","sh","mt"):
    vp = os.path.join(r"D:\Cyc Rose\Bara_re\cdvaw", name + ".vpk")
    vt = os.path.join(r"D:\Cyc Rose\Bara_re\cdvaw", name + ".vtb")
    if not (os.path.exists(vp) and os.path.exists(vt)):
        continue
    r = scan_vtb_vpk(vt, vp)
    if r is None:
        print(f"{name}: (无 EOS 页或格式异常)")
        continue
    n, mn, mx, med, small = r
    print(f"{name}: {n} 条  EOS min={mn} max={mx} median={med}   (<64字节的: {small})")
