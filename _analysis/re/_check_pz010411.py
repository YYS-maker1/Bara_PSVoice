import struct
vp = open(r"D:\Cyc Rose\Bara_re\cdvaw\pz.vpk","rb").read()
vt = open(r"D:\Cyc Rose\Bara_re\cdvaw\pz.vtb","rb").read()
recs = {}
for k in range(len(vt)//12):
    rid = vt[k*12:k*12+8].rstrip(b"\0").decode("ascii")
    recs[rid] = struct.unpack_from("<I", vt, k*12+8)[0]
offsets = sorted(recs.values())

def eos_size(ogg):
    i=0; last=None
    while True:
        i = ogg.find(b"OggS", i)
        if i<0 or i+27>len(ogg): break
        htype = ogg[i+5]
        gran = struct.unpack_from("<q", ogg, i+6)[0]
        nseg = ogg[i+26]
        body = sum(ogg[i+27:i+27+nseg])
        last = (htype, 27+nseg+body, gran)
        i += 27+nseg+body
    return last

for rid in ("pz010411","pz012231","pz012229"):
    if rid not in recs:
        print(rid, "不在包")
        continue
    off = recs[rid]
    nxt = sorted([o for o in offsets if o > off])
    end = min(nxt) if nxt else len(vp)-0x40
    ent = vp[0x40+off : 0x40+end]
    dsz = struct.unpack_from("<I", ent, 40)[0]
    ogg = ent[44:]
    e = eos_size(ogg)
    print(f"{rid}: data={dsz}({dsz/2/48000:.3f}s)  Ogg_len={len(ogg)}  EOS页={e[1]}字节  最后非EOS granule={e[2]}")
