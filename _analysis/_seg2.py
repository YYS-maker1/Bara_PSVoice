import numpy as np, os, io
AN=r"D:\Cyc Rose\Bara_re\_analysis"; MIX=os.path.join(os.environ["TEMP"],"JPVoice.mix")
def rd(p): return np.fromfile(p,dtype="<i2").astype(np.float64)
buf=rd(os.path.join(MIX,"pz_92031_n77696.raw"))
seg=buf[24000:38848]                       # 缓冲里最响的那段 (500..800ms)
out=io.open(os.path.join(AN,"_seg2.txt"),"w",encoding="utf-8")
def bm(ref, seg):
    n=1
    while n<len(ref)+len(seg): n*=2
    c=np.fft.irfft(np.conj(np.fft.rfft(seg,n))*np.fft.rfft(ref,n),n)[:len(ref)-len(seg)+1]
    cs=np.concatenate(([0.0],np.cumsum(ref))); cs2=np.concatenate(([0.0],np.cumsum(ref*ref)))
    idx=np.arange(len(c)); sm=cs[idx+len(seg)]-cs[idx]; e=np.sqrt(np.maximum(cs2[idx+len(seg)]-cs2[idx],1e-9))
    rm=seg.mean(); cc=(c-rm*sm)/(np.linalg.norm(seg-rm)*e+1e-9)
    i=int(np.argmax(cc)); return float(cc[i]), i/48000.0
for name,fn in (("上一条 6606(僕のことは)","_pz6606.raw"),
                ("再上一条 6607(そりゃ)","_pz6607.raw"),
                ("自己 12231(…………)","_pz12231.raw"),
                ("6603(？それは？)","_pz6603.raw")):
    p=os.path.join(AN,fn)
    if not os.path.exists(p): out.write("%s 缺\n"%name); continue
    ref=rd(p)
    c,o=bm(ref,seg)
    out.write("那 0.31 秒跟 %-22s 最佳相关=%.3f @ clip %.3fs\n" % (name, c, o))
out.close(); print("ok")
