import numpy as np, os, io
AN=r"D:\Cyc Rose\Bara_re\_analysis"; MIX=os.path.join(os.environ["TEMP"],"JPVoice.mix")
def rd(p): return np.fromfile(p,dtype="<i2").astype(np.float64)
buf=rd(os.path.join(MIX,"pz_92031_n77696.raw"))
c12231=rd(os.path.join(AN,"_pz12231.raw"))
c6606=rd(os.path.join(AN,"_pz6606.raw"))
out=io.open(os.path.join(AN,"_dumpcmp.txt"),"w",encoding="utf-8")
out.write("缓冲=%d  录音12231=%d (%.3fs)  上一条6606=%d\n" % (len(buf),len(c12231),len(c12231)/48000,len(c6606)))
def cc(x,y):
    x=np.asarray(x); y=np.asarray(y)
    m=min(len(x),len(y))
    if m<20: return 0.0
    x=x[:m]; y=y[:m]
    mx=x.mean(); my=y.mean()
    d=np.linalg.norm(x-mx)*np.linalg.norm(y-my)
    return float(((x-mx)*(y-my)).mean()/d) if d>0 else 0.0
def rms(x):
    x=np.asarray(x); return float(np.sqrt((x**2).mean())) if len(x) else 0.0
n=len(buf)
out.write("每 50ms： 时间 | rms | vs自己 | vs上一条 | 结论\n")
for s in range(0, n, 2400):
    seg=buf[s:s+2400]
    a=c12231[s:s+2400]; b=c6606[s:s+2400]
    c1=cc(seg,a); c2=cc(seg,b)
    tag="自己" if c1>c2+0.1 else ("上一条" if c2>c1+0.1 else "静/其他")
    out.write("  +%5dms rms=%-5.0f  %.2f  %.2f  -> %s\n" % (s/48, rms(seg), c1, c2, tag))
out.close(); print("ok")
