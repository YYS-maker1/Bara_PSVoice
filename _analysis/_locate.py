import numpy as np, os
AN=r"D:\Cyc Rose\Bara_re\_analysis"
cap=np.fromfile(os.path.join(AN,"_loop_pair.raw"), dtype="<f4")
cap=cap.reshape(-1,2)
L=cap[:,0].astype(np.float64)
print("录音 %.2f 秒, rms=%.4f" % (len(L)/48000, np.sqrt((L**2).mean())))
def clip(n):
    a=np.fromfile(os.path.join(AN,"_pz%d.raw"%n), dtype="<i2").astype(np.float64)/32768.0
    return a
c364, c365, c363 = clip(6606), clip(6607), clip(12231)
print("clip 364=%.3fs 365=%.3fs 363=%.3fs" % (len(c364)/48e3, len(c365)/48e3, len(c363)/48e3))
def find(ref, tgt, name):
    L2=len(tgt)-len(ref)+1
    n=1
    while n < len(tgt)+len(ref): n*=2
    c=np.fft.irfft(np.conj(np.fft.rfft(ref,n))*np.fft.rfft(tgt,n), n)[:L2]
    cs=np.concatenate(([0.0],np.cumsum(tgt))); cs2=np.concatenate(([0.0],np.cumsum(tgt*tgt)))
    idx=np.arange(L2); s=cs[idx+len(ref)]-cs[idx]
    e=np.sqrt(np.maximum(cs2[idx+len(ref)]-cs2[idx],1e-12))
    rm=ref.mean(); cc=(c-rm*s)/(np.linalg.norm(ref-rm)*e+1e-12)
    i=int(np.argmax(cc)); 
    print("  %-12s 最佳相关=%.3f @ 录音 %.3fs" % (name, cc[i], i/48000.0))
    return i, cc[i]
print("找 364 在录音里的位置：")
p,i = find(c364[0:24000], L, "364 前0.5s")
