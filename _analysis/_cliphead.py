import numpy as np, os, io
AN=r"D:\Cyc Rose\Bara_re\_analysis"
out=io.open(os.path.join(AN,"_cliphead.txt"),"w",encoding="utf-8")
for name in ("_pz6606.raw","_pz12231.raw","_pz6607.raw","_pz6603.raw"):
    p=os.path.join(AN,name)
    if not os.path.exists(p): continue
    a=np.fromfile(p,dtype="<i2").astype(np.float64)
    def rms(x): return float(np.sqrt((x**2).mean())) if len(x) else 0
    # 逐 100ms 打前 600ms 和最后 400ms 的 rms
    hdr=" ".join("%.0f"%rms(a[i:i+4800]) for i in range(0,min(len(a),28800),4800))
    tail=" ".join("%.0f"%rms(a[max(0,len(a)-4800*i-4800):max(0,len(a)-4800*i)]) for i in range(4))
    out.write("%-14s len=%.2fs  head每100ms:[%s]   tail每100ms:[%s]\n" % (name, len(a)/48000, hdr, tail))
out.close(); print("ok")
