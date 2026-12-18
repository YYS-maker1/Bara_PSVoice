import numpy as np, os
AN=r"D:\Cyc Rose\Bara_re\_analysis"
L=np.fromfile(os.path.join(AN,"_loop_live.raw"),dtype="<f4").reshape(-1,2)[:,0].astype(np.float64)
print("录音 %.2f 秒" % (len(L)/48000))
def clip(n): return np.fromfile(os.path.join(AN,"_pz%d.raw"%n),dtype="<i2").astype(np.float64)/32768.0
c364,c365=clip(6606),clip(6607)
def corr(ref, tgt):
    n=1
    while n<len(ref)+len(tgt): n*=2
    c=np.fft.irfft(np.conj(np.fft.rfft(ref,n))*np.fft.rfft(tgt,n),n)[:len(tgt)-len(ref)+1]
    cs=np.concatenate(([0.0],np.cumsum(tgt))); cs2=np.concatenate(([0.0],np.cumsum(tgt*tgt)))
    idx=np.arange(len(c)); sm=cs[idx+len(ref)]-cs[idx]; e=np.sqrt(np.maximum(cs2[idx+len(ref)]-cs2[idx],1e-12))
    rm=ref.mean(); return (c-rm*sm)/(np.linalg.norm(ref-rm)*e+1e-12)
cc=corr(c364[0:24000], L)
order=np.argsort(cc)[::-1]
peaks=[]
for i in order:
    if cc[i]<0.6: break
    if all(abs(i-p)>48000*1.5 for p in peaks): peaks.append(int(i))
peaks.sort()
print("找到 364 的位置(秒):", [round(p/48000,2) for p in peaks])
for p in peaks:
    print()
    print("=== 364 @ %.2fs (corr=%.2f)，364 结束于 %.2fs ===" % (p/48000, cc[p], p/48000+1.951))
    for ms in range(1700, 3600, 150):
        s=p+int(ms*48); seg=L[s:s+7200]
        if s<0 or len(seg)<7200: continue
        c1=corr(seg, c365); c2=corr(seg, c364)
        j1=int(np.argmax(c1)); j2=int(np.argmax(c2))
        r=float(np.sqrt((seg**2).mean()))
        print("   +%4d ms rms=%.4f | 365: %.3f @%.2fs | 364: %.3f @%.2fs"
              % (ms, r, c1[j1], j1/48000, c2[j2], j2/48000))

