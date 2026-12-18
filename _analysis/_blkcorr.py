import numpy as np, os, io, glob
AN=r"D:\Cyc Rose\Bara_re\_analysis"; MIX=os.path.join(os.environ["TEMP"],"JPVoice.mix")
f=sorted(glob.glob(os.path.join(MIX,"pz_*_n77696.raw")))[-1]
b=np.fromfile(f,dtype="<i2").astype(np.float64)
c=np.fromfile(os.path.join(AN,"_pz6606.raw"),dtype="<i2").astype(np.float64)
out=io.open(os.path.join(AN,"_blkcorr.txt"),"w",encoding="utf-8")
out.write("dump=%s\n"%os.path.basename(f))
for off in range(0, len(b)-480, 480):
    a=b[off:off+480]; d=c[off:off+480]
    ma=a.mean(); md=d.mean()
    da=np.linalg.norm(a-ma); db=np.linalg.norm(d-md)
    corr=float(((a-ma)*(d-md)).mean()/(da*db)) if da>0 and db>0 else 0.0
    rms=float(np.sqrt((a**2).mean()))
    if off>=22000 or rms>300:
        out.write("off=%6d (%.3fs)  rms=%-5.0f  与6606同偏移相关=%.3f\n" % (off, off/48000, rms, corr))
out.close(); print("ok")
