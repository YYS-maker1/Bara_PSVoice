import numpy as np, os
AN=r"D:\Cyc Rose\Bara_re\_analysis"
L=np.fromfile(os.path.join(AN,"_loop_live.raw"),dtype="<f4").reshape(-1,2)[:,0].astype(np.float64)
print("录音 %.2f 秒" % (len(L)/48000))
def clip(n): return np.fromfile(os.path.join(AN,"_pz%d.raw"%n),dtype="<i2").astype(np.float64)/32768.0
def crashes(ref,tgt,thr=0.5,gap=1.2):
    n=1
    while n<len(ref)+len(tgt): n*=2
    c=np.fft.irfft(np.conj(np.fft.rfft(ref,n))*np.fft.rfft(tgt,n),n)[:len(tgt)-len(ref)+1]
    cs=np.concatenate(([0.0],np.cumsum(tgt))); cs2=np.concatenate(([0.0],np.cumsum(tgt*tgt)))
    idx=np.arange(len(c)); sm=cs[idx+len(ref)]-cs[idx]; e=np.sqrt(np.maximum(cs2[idx+len(ref)]-cs2[idx],1e-12))
    rm=ref.mean(); cc=(c-rm*sm)/(np.linalg.norm(ref-rm)*e+1e-12)
    out=[]
    for i in np.argsort(cc)[::-1]:
        if cc[i]<thr: break
        if all(abs(i-p)>48000*gap for p in out): out.append(int(i))
    return sorted(out), cc
for name,n in (("365",6607),("364",6606),("363",12231)):
    c=clip(n)
    out,cc=crashes(c[0:24000],L,0.45)
    print("%s 出现在(秒): %s" % (name, [(round(p/48000,2), round(float(cc[p]),2)) for p in out]))
# 每 2 秒看一次 rms，找"有声音"的段落
print("\n整体电平（每 1s）:")
print(" ".join("%.2f" % np.sqrt((L[i:i+48000]**2).mean()) for i in range(0,len(L)-48000,48000)))
