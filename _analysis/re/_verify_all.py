"""全面离线验证 OGGPATCH：对**所有** EOS<64 的短句 + 抽样长句，用 T=16 截断解码，
确认解码样本数 == data（last_noneos_granule）。"""
import struct, io
import soundfile as sf

vp = open(r"D:\Cyc Rose\Bara_re\cdvaw\pz.vpk","rb").read()
vt = open(r"D:\Cyc Rose\Bara_re\cdvaw\pz.vtb","rb").read()
recs = {}
for k in range(len(vt)//12):
    rid = vt[k*12:k*12+8].rstrip(b"\0").decode("ascii")
    recs[rid] = struct.unpack_from("<I", vt, k*12+8)[0]
offsets = sorted(recs.values())

def entry(rid):
    off = recs[rid]
    nxt = sorted([o for o in offsets if o > off])
    end = min(nxt) if nxt else len(vp)-0x40
    return vp[0x40+off : 0x40+end]

def eos_and_granule(ogg):
    i=0; last_noneos=-1; eos_size=None
    while True:
        i = ogg.find(b"OggS", i)
        if i<0 or i+27>len(ogg): break
        htype = ogg[i+5]
        gran = struct.unpack_from("<q", ogg, i+6)[0]
        nseg = ogg[i+26]
        body = sum(ogg[i+27:i+27+nseg])
        total = 27 + nseg + body
        if (htype & 4):
            eos_size = total
        elif gran >= 0:
            last_noneos = gran
        i += total
    return eos_size, last_noneos

short = []   # EOS < 64
long_samp = []
for rid in recs:
    ent = entry(rid)
    if len(ent) < 44: continue
    dsz = struct.unpack_from("<I", ent, 40)[0]
    ogg = ent[44:]
    eos, gran = eos_and_granule(ogg)
    if eos is None or gran < 0: continue
    if eos < 64:
        short.append((rid, ent, dsz, gran))
    elif len(long_samp) < 30:
        long_samp.append((rid, ent, dsz, gran))

def decode_trunc(ent, T):
    size = len(ent)
    read = size - 16 - (28 + T)   # X = 28 + T; 引擎 read = size-ebx(16)-X
    ogg = ent[44:]
    y, r = sf.read(io.BytesIO(ogg[:read]), dtype="int16", always_2d=False)
    return len(y)

print("短句(EOS<64)共 %d 条，抽样长句 %d 条" % (len(short), len(long_samp)))

bad = 0
for rid, ent, dsz, gran in short:
    n = decode_trunc(ent, 16)     # T=16（补丁）
    if n != gran:
        bad += 1
        if bad <= 10:
            print("  短句 %s: T=16 解码 %d != data %d  !!" % (rid, n, gran))
print("短句 T=16 全部解满 data: %s (bad=%d)" % ("是" if bad==0 else "否", bad))

bad2 = 0
for rid, ent, dsz, gran in long_samp:
    n = decode_trunc(ent, 16)
    if n != gran:
        bad2 += 1
        print("  长句 %s: T=16 解码 %d != data %d" % (rid, n, gran))
print("长句 T=16 解码==data: %s (bad=%d)" % ("是" if bad2==0 else "否", bad2))
