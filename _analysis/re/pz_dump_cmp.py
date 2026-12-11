import io, os, struct, sys
import numpy as np, soundfile as sf
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
TEMP = os.environ["TEMP"]
vp = open(os.path.join(ROOT,"cdvaw","pz.vpk"), "rb").read()
vt = open(os.path.join(ROOT,"cdvaw","pz.vtb"), "rb").read()
recs = {}
for k in range(len(vt)//12):
    recs[vt[k*12:k*12+8].rstrip(b"\0").decode()] = struct.unpack_from("<I", vt, k*12+8)[0]
offs = sorted(recs.values())
def get(ent):
    o = recs["pz%06d"%ent]; s = 0x40+o
    nxt = [0x40+v for v in offs if v > o]
    e = vp[s:(nxt[0] if nxt else len(vp))]
    p = e.find(b"OggS")
    y, r = sf.read(io.BytesIO(e[p:]), dtype="int16")
    return y.astype(np.float64), r
order = [6985, 432, 6986, 433, 563, 434]
dumps = sorted(os.listdir(os.path.join(TEMP, "JPVoice.mix")))
for ent, d in zip(order, dumps):
    buf = np.fromfile(os.path.join(TEMP,"JPVoice.mix",d), dtype="<i2").astype(np.float64)
    y, r = get(ent)
    n = min(len(buf), len(y))
    b, e2 = buf[:n], y[:n]
    def corr(a,b):
        a=a-a.mean(); b=b-b.mean(); d=np.linalg.norm(a)*np.linalg.norm(b)
        return float(a@b/d) if d>1e-9 else 0.0
    print("pz%06d n=%d  相关=%+0.4f  反转后=%+0.4f  rms buf=%6.1f entry=%6.1f  最大差=%d" %
          (ent, n, corr(b,e2), corr(-b,e2),
           20*np.log10(np.sqrt((b**2).mean())+1e-9), 20*np.log10(np.sqrt((e2**2).mean())+1e-9),
           int(np.abs(b-e2).max())))
    # 每 0.5s 的相关系数
    seg = 24000
    cs = []
    for i in range(0, n-seg, seg):
        cs.append("%+0.2f" % corr(b[i:i+seg], e2[i:i+seg]))
    print("       每0.5s:", " ".join(cs[:14]))
