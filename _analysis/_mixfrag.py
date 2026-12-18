import os, numpy as np, glob, re
MIX=os.path.join(os.environ["TEMP"],"JPVoice.mix"); AN=r"D:\Cyc Rose\Bara_re\_analysis"
def rd(p):
    return np.fromfile(p, dtype="<i2")
def loadmix(lo, hi):
    fs=[]
    for p in glob.glob(os.path.join(MIX,"*.raw")):
        b=os.path.basename(p)
        m=re.match(r"^(\d+)_s(\d+)_o(\d+)_n(\d+)\.raw$", b)
        if not m: continue
        t=int(m.group(1))
        if lo<=t<=hi: fs.append((t,int(m.group(3)),p))
    fs.sort()
    chans=[rd(p)[0::2].astype(np.float64) for _,_,p in fs]
    return fs, (np.concatenate(chans) if chans else np.zeros(0))
fs, mix = loadmix(91000, 99000)
print("mix 文件:", [(t,o) for t,o,_ in fs], "共 %d 秒" % (len(mix)/44100))
c364 = rd(os.path.join(AN,"_pz6606.raw")).astype(np.float64)
c365 = rd(os.path.join(AN,"_pz6607.raw")).astype(np.float64)
def match(ref, win, name, stepms=20, wms=300):
    w=int(44100*wms/1000); step=int(44100*stepms/1000)
    best=(-2,-1,-1)
    for s in range(0, len(win)-w, step):
        seg=win[s:s+w]
        sd=seg.std()
        if sd < 30: continue
        # 归一化互相关，扫整条 ref
        r=(ref-ref.mean())/ (ref.std()+1e-9)
        sg=(seg-seg.mean())/sd
        corr=np.correlate(r, sg, mode="valid")/len(sg)
        i=int(np.argmax(corr))
        if corr[i]>best[0]: best=(float(corr[i]), s, i)
    print("%-28s best corr=%.3f  在 mix %.2fs  ~  %s 的 %.2fs" %
          (name, best[0], best[1]/44100.0, "clip", best[2]/44100.0))
    return best
match(c365, mix, "mix vs 365(11.5s, 全长扫)")
match(c364, mix, "mix vs 364(2.39s, 全长扫)")
