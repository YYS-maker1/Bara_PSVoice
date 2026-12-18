import numpy as np, os, io, glob
AN=r"D:\Cyc Rose\Bara_re\_analysis"
L=np.fromfile(os.path.join(AN,"_loop_fix.raw"),dtype="<f4").reshape(-1,2)[:,0].astype(np.float64)
def clip(n): return np.fromfile(os.path.join(AN,"_pz%d.raw"%n),dtype="<i2").astype(np.float64)/32768.0
c6606,c12231=clip(6606),clip(12231)
def corr(ref,tgt):
    n=1
    while n<len(ref)+len(tgt): n*=2
    c=np.fft.irfft(np.conj(np.fft.rfft(ref,n))*np.fft.rfft(tgt,n),n)[:len(tgt)-len(ref)+1]
    cs=np.concatenate(([0.0],np.cumsum(tgt))); cs2=np.concatenate(([0.0],np.cumsum(tgt*tgt)))
    idx=np.arange(len(c)); sm=cs[idx+len(ref)]-cs[idx]; e=np.sqrt(np.maximum(cs2[idx+len(ref)]-cs2[idx],1e-9))
    rm=ref.mean(); return (c-rm*sm)/(np.linalg.norm(ref-rm)*e+1e-9)
cc=corr(c6606[0:24000],L); i6606=int(np.argmax(cc))
cc2=corr(c12231[0:24000],L); i12231=int(np.argmax(cc2))
out=io.open(os.path.join(AN,"_fix.txt"),"w",encoding="utf-8")
out.write("录音 %.2fs\n"%(len(L)/48000))
out.write("6606(僕のことは) 起点 @%.2fs corr=%.2f  6606全长=%.2fs\n"%(i6606/48000,cc[i6606],len(c6606)/48000))
out.write("12231(…………) 起点 @%.2fs corr=%.2f  12231 data=0.809s\n"%(i12231/48000,cc2[i12231]))
out.write("\n6606 之后逐 0.2s 电平（看是不是被截短/后面静音）:\n")
for k in range(0,16):
    s=i6606+int(k*0.2*48000); seg=L[s:s+int(0.2*48000)]
    out.write("  +%.1fs rms=%.4f\n"%(k*0.2, float(np.sqrt((seg**2).mean()))))
out.write("\n12231 之后逐 0.2s 电平（看尾巴是不是静音、有没有别人音频）:\n")
for k in range(0,8):
    s=i12231+int(k*0.2*48000); seg=L[s:s+int(0.2*48000)]
    out.write("  +%.1fs rms=%.4f\n"%(k*0.2, float(np.sqrt((seg**2).mean()))))
out.close(); print("ok")
