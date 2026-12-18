import numpy as np, os
AN=r"D:\Cyc Rose\Bara_re\_analysis"
L=np.fromfile(os.path.join(AN,"_loop_pair.raw"),dtype="<f4").reshape(-1,2)[:,0].astype(np.float64)
def clip(n): return np.fromfile(os.path.join(AN,"_pz%d.raw"%n),dtype="<i2").astype(np.float64)/32768.0
c365,c363,c364=clip(6607),clip(12231),clip(6606)
t0=int(4.186*48000)
def bm(ref, seg):
    n=1
    while n<len(ref)+len(seg): n*=2
    c=np.fft.irfft(np.conj(np.fft.rfft(seg,n))*np.fft.rfft(ref,n),n)[:len(ref)-len(seg)+1]
    cs=np.concatenate(([0.0],np.cumsum(ref))); cs2=np.concatenate(([0.0],np.cumsum(ref*ref)))
    idx=np.arange(len(c)); sm=cs[idx+len(seg)]-cs[idx]; e=np.sqrt(np.maximum(cs2[idx+len(seg)]-cs2[idx],1e-12))
    rm=seg.mean(); cc=(c-rm*sm)/(np.linalg.norm(seg-rm)*e+1e-12)
    i=int(np.argmax(cc)); return float(cc[i]), i/48000.0
W=9600  # 0.2s
print("相对364起点 | 对365最佳 | 对363最佳 | 对364最佳")
for ms in range(1600, 4200, 200):
    s=t0+int(ms*48)
    seg=L[s:s+W]
    a,b,c=bm(c365,seg),bm(c363,seg),bm(c364,seg)
    print("  %5d ms | %.3f @%.2fs | %.3f @%.2fs | %.3f @%.2fs" % (ms, a[0],a[1], b[0],b[1], c[0],c[1]))
