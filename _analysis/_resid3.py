import numpy as np, os
AN=r"D:\Cyc Rose\Bara_re\_analysis"
L=np.fromfile(os.path.join(AN,"_loop_pair2.raw"),dtype="<f4").reshape(-1,2)[:,0].astype(np.float64)
def clip(n): return np.fromfile(os.path.join(AN,"_pz%d.raw"%n),dtype="<i2").astype(np.float64)/32768.0
c365,c364=clip(6607),clip(6606)
def bm_t(ref, seg):
    n=1
    while n<len(ref)+len(seg): n*=2
    c=np.fft.irfft(np.conj(np.fft.rfft(seg,n))*np.fft.rfft(ref,n),n)[:len(ref)-len(seg)+1]
    cs=np.concatenate(([0.0],np.cumsum(ref))); cs2=np.concatenate(([0.0],np.cumsum(ref*ref)))
    idx=np.arange(len(c)); sm=cs[idx+len(seg)]-cs[idx]; e=np.sqrt(np.maximum(cs2[idx+len(seg)]-cs2[idx],1e-12))
    rm=seg.mean(); cc=(c-rm*sm)/(np.linalg.norm(seg-rm)*e+1e-12)
    i=int(np.argmax(cc)); return float(cc[i]), i
cc0,i0=bm_t(L, c364[0:24000])
print("364 起点 = 录音 %.3f s (corr=%.3f), 364 结束于 %.3f s" % (i0/48000, cc0, i0/48000+1.951))
print("相对364起点 | 对365最佳匹配 | 对364最佳匹配")
for ms in range(0, 4400, 200):
    s=i0+int(ms*48); seg=L[s:s+9600]
    if len(seg)<9600: break
    c1,o1=bm_t(c365,seg); c2,o2=bm_t(c364,seg)
    print("  %5d ms | 365: %.3f @%.2fs | 364: %.3f @%.2fs" % (ms, c1, o1/48000, c2, o2/48000))
