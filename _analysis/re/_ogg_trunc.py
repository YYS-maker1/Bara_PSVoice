import struct, io
import soundfile as sf
import numpy as np

vp = open(r"D:\Cyc Rose\Bara_re\cdvaw\pz.vpk","rb").read()
vt = open(r"D:\Cyc Rose\Bara_re\cdvaw\pz.vtb","rb").read()
recs = {}
for k in range(len(vt)//12):
    rid = vt[k*12:k*12+8].rstrip(b"\0").decode("ascii")
    recs[rid] = struct.unpack_from("<I", vt, k*12+8)[0]

def entry(rid):
    off = recs[rid]
    nxt = sorted([o for r,o in recs.items() if o > off])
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

for rid in ("pz012229","pz012231","pz006606"):
    ent = entry(rid)
    dsz = struct.unpack_from("<I", ent, 40)[0]
    ogg = ent[44:]
    ogg_len = len(ogg)
    # 引擎读取量 = size - ebx(16) - 0x5c(92) = size - 108
    size = len(ent)
    read = size - 16 - 0x5c
    print(f"\n{rid}: entry={size} ogg_len={ogg_len} read={read} (截断 {ogg_len-read} 字节) data={dsz}({dsz/2/48000:.4f}s)")
    gran = last_noneos_granule(ogg)
    print(f"   last_noneos_granule={gran} ({gran/48000:.4f}s)")
    # 用 soundfile 解"截断后的" Ogg（模拟引擎只读到 read 字节）
    trunc = ogg[:read]
    try:
        y, r = sf.read(io.BytesIO(trunc), dtype="int16", always_2d=False)
        print(f"   截断解码: {len(y)} 帧 ({len(y)/r:.4f}s)  rate={r}")
    except Exception as e:
        print(f"   截断解码失败: {e}")
    # 全量解码
    try:
        y2, r2 = sf.read(io.BytesIO(ogg), dtype="int16", always_2d=False)
        print(f"   全量解码: {len(y2)} 帧 ({len(y2)/r2:.4f}s)")
    except Exception as e:
        print(f"   全量解码失败: {e}")
