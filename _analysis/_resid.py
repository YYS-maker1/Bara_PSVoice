import numpy as np, os
AN=r"D:\Cyc Rose\Bara_re\_analysis"
cap=np.fromfile(os.path.join(AN,"_loop_pair.raw"), dtype="<f4").reshape(-1,2)
L=cap[:,0].astype(np.float64)
def clip(n):
    return np.fromfile(os.path.join(AN,"_pz%d.raw"%n), dtype="<i2").astype(np.float64)/32768.0
c364,c365,c363 = clip(6606),clip(6607),clip(12231)
t0=int(4.186*48000)
print("=== 录音里 3.9~9.0 秒的 rms（每 100ms）===")
for k in range(0,51):
    s=t0-int(0.29*48000)+k*4800
    seg=L[s:s+4800]
    if len(seg)<4800: break
    ms=(s-t0)/48.0
    print("  %6.0f ms (相对 364 起点)  rms=%.4f %s" % (ms, np.sqrt((seg**2).mean()), "#"*int(np.sqrt((seg**2).mean())*300)))
def best(ref, tgt, name, tstart, tlen):
    s=int(tstart*48000); seg=tgt[s:s+int(tlen*48000)]
    L2=len(tgt)-len(ref)+1
    n=1
    while n < len(tgt)+len(ref): n*=2
    c=np.fft.irfft(np.conj(np.fft.rfft(ref,n))*np.fft.rfft(tgt,n), n)[:L2]
    cs=np.concatenate(([0.0],np.cumsum(tgt))); cs2=np.concatenate(([0.0],np.cumsum(tgt*tgt)))
    idx=np.arange(L2); sm=cs[idx+len(ref)]-cs[idx]; e=np.sqrt(np.maximum(cs2[idx+len(ref)]-cs2[idx],1e-12))
    rm=ref.mean(); cc=(c-rm*sm)/(np.linalg.norm(ref-rm)*e+1e-12)
    i=int(np.argmax(cc))
    print("  %-22s corr=%.3f 在录音 %.3fs  (=clip 内 %.3fs)" % (name, cc[i], i/48000.0, 0))
    return cc[i], i
print()
print("=== 364 起 2.0~3.2 秒那一段，跟谁像？ ===")
seg=L[t0+int(2.0*48000):t0+int(2.6*48000)]
np.save(os.path.join(AN,"_seg.npy"), seg)
def scan(ref, name):
    # 用 0.35s 的参考窗去整段录音里扫，看它出现在哪
    best=(-2,0,0)
    for off in range(0, len(ref)-16800, 2400):
        w=ref[off:off+16800]
        n=1
        while n < len(L)+16800: n*=2
        L2=len(L)-16800+1
        c=np.fft.irfft(np.conj(np.fft.rfft(w,n))*np.fft.rfft(L,n),n)[:L2]
        cs=np.concatenate(([0.0],np.cumsum(L))); cs2=np.concatenate(([0.0],np.cumsum(L*L)))
        idx=np.arange(L2); sm=cs[idx+16800]-cs[idx]; e=np.sqrt(np.maximum(cs2[idx+16800]-cs2[idx],1e-12))
        rm=w.mean(); cc=(c-rm*sm)/(np.linalg.norm(w-rm)*e+1e-12)
        i=int(np.argmax(cc))
        if cc[i]>best[0]: best=(float(cc[i]), i, off)
    print("  %-14s 最强相关=%.3f  出现在录音 %.3fs  (clip 内 %.3fs)" % (name, best[0], best[1]/48000.0, best[2]/48000.0))
scan(c365, "365")
scan(c363, "363")
scan(c364, "364")
