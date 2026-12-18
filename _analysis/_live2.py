import numpy as np, os
AN=r"D:\Cyc Rose\Bara_re\_analysis"
L=np.fromfile(os.path.join(AN,"_loop_live.raw"),dtype="<f4").reshape(-1,2)[:,0].astype(np.float64)
def clip(n): return np.fromfile(os.path.join(AN,"_pz%d.raw"%n),dtype="<i2").astype(np.float64)/32768.0
c365,c364=clip(6607),clip(6606)
def corr(ref,tgt):
    n=1
    while n<len(ref)+len(tgt): n*=2
    c=np.fft.irfft(np.conj(np.fft.rfft(ref,n))*np.fft.rfft(tgt,n),n)[:len(tgt)-len(ref)+1]
    cs=np.concatenate(([0.0],np.cumsum(tgt))); cs2=np.concatenate(([0.0],np.cumsum(tgt*tgt)))
    idx=np.arange(len(c)); sm=cs[idx+len(ref)]-cs[idx]; e=np.sqrt(np.maximum(cs2[idx+len(ref)]-cs2[idx],1e-12))
    rm=ref.mean(); return (c-rm*sm)/(np.linalg.norm(ref-rm)*e+1e-12)
for p in (20.21,25.11,31.56):
    i=int(p*48000)
    # 364 前 1.6s 附近有没有 365（用户先点的 365）
    seg=L[i-int(1.6*48000):i-int(1.1*48000)]
    c=corr(seg,c365); j=int(np.argmax(c))
    print("364@%.2fs 之前那 0.5 秒: 与365 corr=%.3f @clip %.2fs (rms=%.4f)" % (p, c[j], j/48000, np.sqrt((seg**2).mean())))
    # 364 放完之后 0.5 秒整段，用 1 秒长窗再查一次
    for ms in (1950, 2100, 2300, 2500):
        s=i+int(ms*48); seg2=L[s:s+24000]
        if len(seg2)<24000: continue
        c=corr(seg2,c365); j=int(np.argmax(c))
        print("   +%d..+%d ms: 365 corr=%.3f @clip %.2fs  rms=%.4f" % (ms, ms+500, c[j], j/48000, np.sqrt((seg2**2).mean())))
