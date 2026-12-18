import numpy as np, os, io
AN=r"D:\Cyc Rose\Bara_re\_analysis"
L=np.fromfile(os.path.join(AN,"_loop_p4.raw"),dtype="<f4").reshape(-1,2)[:,0].astype(np.float64)
def clip(n): return np.fromfile(os.path.join(AN,"_pz%d.raw"%n),dtype="<i2").astype(np.float64)/32768.0
c606,c12231=clip(6606),clip(12231)          # 6606=「僕のことは…」  12231=「…………」
def corr(ref,tgt):
    n=1
    while n<len(ref)+len(tgt): n*=2
    c=np.fft.irfft(np.conj(np.fft.rfft(ref,n))*np.fft.rfft(tgt,n),n)[:len(tgt)-len(ref)+1]
    cs=np.concatenate(([0.0],np.cumsum(tgt))); cs2=np.concatenate(([0.0],np.cumsum(tgt*tgt)))
    idx=np.arange(len(c)); sm=cs[idx+len(ref)]-cs[idx]; e=np.sqrt(np.maximum(cs2[idx+len(ref)]-cs2[idx],1e-12))
    rm=ref.mean(); return (c-rm*sm)/(np.linalg.norm(ref-rm)*e+1e-12)
cc=corr(c606[0:24000],L); i606=int(np.argmax(cc))
cc2=corr(c12231[0:24000],L); i12231=int(np.argmax(cc2))
out=io.open(os.path.join(AN,"_p4_out.txt"),"w",encoding="utf-8")
out.write("recording %.2fs\n" % (len(L)/48000))
out.write("「僕のことは…」(6606) @%.3fs corr=%.3f\n" % (i606/48000, cc[i606]))
out.write("「…………」(12231) @%.3fs corr=%.3f\n" % (i12231/48000, cc2[i12231]))
def bm(ref,seg):
    c=corr(seg,ref); j=int(np.argmax(c)); return float(c[j]), j/48000
t0=i12231
out.write("\n相对「…………」起点 | rms | 对 6606(僕のことは) | 对 12231 自己\n")
for ms in range(-1600, 2600, 100):
    s=t0+int(ms*48); seg=L[s:s+4800]
    if s<0 or len(seg)<4800: continue
    a=bm(c606,seg); b=bm(c12231,seg)
    out.write("  %5d ms | %.4f | 6606: %.3f @%.2fs | 12231: %.3f @%.2fs\n"
              % (ms, float(np.sqrt((seg**2).mean())), a[0],a[1], b[0],b[1]))
out.close()
print("ok")
