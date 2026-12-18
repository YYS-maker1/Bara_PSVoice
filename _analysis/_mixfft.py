import os, numpy as np, glob, re
MIX=os.path.join(os.environ["TEMP"],"JPVoice.mix"); AN=r"D:\Cyc Rose\Bara_re\_analysis"
def rd(p): return np.fromfile(p, dtype="<i2")
fs=[]
for p in glob.glob(os.path.join(MIX,"*.raw")):
    m=re.match(r"^(\d+)_s(\d+)_o(\d+)_n(\d+)\.raw$", os.path.basename(p))
    if m and 91000 <= int(m.group(1)) <= 99000: fs.append((int(m.group(1)),int(m.group(3)),p))
fs.sort()
mix=np.concatenate([rd(p)[0::2].astype(np.float64) for _,_,p in fs])
print("mix: %d 段, %.2f 秒, 起点 tick %d" % (len(fs), len(mix)/44100, fs[0][0]))
def peak(ref, tgt, name, maxoff=None):
    L=len(tgt)-len(ref)+1
    n=1
    while n < len(tgt)+len(ref): n*=2
    c=np.fft.irfft(np.conj(np.fft.rfft(ref,n))*np.fft.rfft(tgt,n), n)[:L]
    cs=np.concatenate(([0.0], np.cumsum(tgt)))
    cs2=np.concatenate(([0.0], np.cumsum(tgt*tgt)))
    idx=np.arange(L)
    s=cs[idx+len(ref)]-cs[idx]
    e=np.sqrt(np.maximum(cs2[idx+len(ref)]-cs2[idx],1e-9))
    rm=ref.mean()
    num=c-rm*s
    den=np.linalg.norm(ref-rm)*e+1e-9
    cc=num/den
    order=np.argsort(cc)[-3:][::-1]
    print("%-14s 最好相关=%.3f @mix %.3fs" % (name, cc[order[0]], order[0]/44100.0))
    for j in order:
        print("      corr=%.3f @ mix %.3fs" % (cc[j], j/44100.0))
c365=rd(os.path.join(AN,"_pz6607.raw")).astype(np.float64)
c364=rd(os.path.join(AN,"_pz6606.raw")).astype(np.float64)
peak(c365[0:88200], mix, "365 前2秒")
peak(c364[0:88200], mix, "364 前2秒")
peak(c365[88200:176400], mix, "365 2-4秒")
peak(c365[500000:588200], mix, "365 10-12秒")
