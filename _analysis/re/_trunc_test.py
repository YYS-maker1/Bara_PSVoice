import struct, io
import soundfile as sf

vp = open(r"D:\Cyc Rose\Bara_re\cdvaw\pz.vpk","rb").read()
vt = open(r"D:\Cyc Rose\Bara_re\cdvaw\pz.vtb","rb").read()
recs = {}
for k in range(len(vt)//12):
    rid = vt[k*12:k*12+8].rstrip(b"\0").decode("ascii")
    recs[rid] = struct.unpack_from("<I", vt, k*12+8)[0]
offsets = sorted(off for off in recs.values())

def entry(rid):
    off = recs[rid]
    nxt = sorted([o for o in offsets if o > off])
    end = min(nxt) if nxt else len(vp)-0x40
    return vp[0x40+off : 0x40+end]

def last_noneos_granule(ogg):
    i=0; last=-1
    while True:
        i = ogg.find(b"OggS", i)
        if i<0 or i+27>len(ogg): break
        htype = ogg[i+5]
        gran = struct.unpack_from("<q", ogg, i+6)[0]
        nseg = ogg[i+26]
        body = sum(ogg[i+27:i+27+nseg])
        if not (htype & 4) and gran >= 0:
            last = gran
        i += 27 + nseg + body
    return last

for rid in ("pz012229","pz012231","pz006606","pz000140","pz000183"):
    ent = entry(rid)
    dsz = struct.unpack_from("<I", ent, 40)[0]
    ogg = ent[44:]
    gran = last_noneos_granule(ogg)
    size = len(ent)
    print(f"\n{rid}: data={dsz}({dsz/2/48000:.4f}s)  last_noneos_granule={gran}")
    for T in (64, 40, 28, 24, 16):
        read = size - 16 - (28 + T)  # X = 28 + T  (X=0x5c=92 对应 T=64)
        trunc = ogg[:read]
        try:
            y, r = sf.read(io.BytesIO(trunc), dtype="int16", always_2d=False)
            n = len(y)
            flag = "OK" if (n == gran) else ("<data(残留)" if n < gran else ">data(溢出)")
            print(f"  T={T:2d} read={read}: 解码 {n} 帧 ({n/r:.4f}s) {flag}")
        except Exception as e:
            print(f"  T={T:2d} read={read}: 解码失败 {e}")
