import io, os, struct, sys
import numpy as np, soundfile as sf
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"; TEMP = os.environ["TEMP"]; MIX = os.path.join(TEMP,"JPVoice.mix")
vp = open(os.path.join(ROOT,"cdvaw","pz.vpk"), "rb").read()
vt = open(os.path.join(ROOT,"cdvaw","pz.vtb"), "rb").read()
recs = {}
for k in range(len(vt)//12):
    recs[vt[k*12:k*12+8].rstrip(b"\0").decode()] = struct.unpack_from("<I", vt, k*12+8)[0]
offs = sorted(recs.values())
def pcm(ent):
    o = recs["pz%06d"%ent]; s = 0x40+o
    nxt = [0x40+v for v in offs if v > o]
    e = vp[s:(nxt[0] if nxt else len(vp))]
    p = e.find(b"OggS")
    y, r = sf.read(io.BytesIO(e[p:]), dtype="int16")
    return y.astype(np.int16), e[p:]
def pages(data):
    out=[]; i=0
    while True:
        i = data.find(b"OggS", i)
        if i < 0: break
        gran = struct.unpack_from("<q", data, i+6)[0]
        nseg = data[i+26]; seg = data[i+27:i+27+nseg]; body = sum(seg)
        out.append((i, data[i+5], gran, body))
        i = i+27+nseg+body
    return out
pairs = [(6985,"pz_18828_n292804.raw"),(432,"pz_23672_n435960.raw"),(6986,"pz_28922_n70828.raw"),
         (433,"pz_30672_n348800.raw"),(563,"pz_36781_n749348.raw"),(434,"pz_45640_n380496.raw"),
         (564,"pz_50453_n837336.raw")]
for ent, f in pairs:
    y, ogg = pcm(ent)
    buf = np.fromfile(os.path.join(MIX,f), dtype="<i2")
    n = min(len(buf), len(y))
    d = np.abs(buf[:n].astype(int) - y[:n].astype(int))
    big = np.nonzero(d > 64)[0]
    cut = int(big[0]) if len(big) else n
    pg = pages(ogg)
    grans = [p[2] for p in pg]
    pos = [p[0] for p in pg]
    sizes = [p[3] for p in pg]
    print("\npz%06d 声明=%d  引擎写入到=%d (%.3fs)  尾部缺失=%.1f%%" %
          (ent, len(y), cut, cut/48000.0, 100.0*(len(y)-cut)/len(y)))
    print("   页 granule: %s" % grans)
    print("   页起始字节: %s   body: %s" % (pos, sizes))
    if cut < len(y):
        # 找 granule == cut 的页
        hit = [p for p in pg if p[2] == cut]
        print("   截断点正好是某页的 granule: %s" % ([(h[0],h[1],h[3]) for h in hit] or "否"))
