import os, array, math
AN=r"D:\Cyc Rose\Bara_re\_analysis"; MIX=os.path.join(os.environ["TEMP"],"JPVoice.mix")
def rd(p):
    a=array.array("h")
    with open(p,"rb") as f: a.frombytes(f.read())
    return a
buf=rd(os.path.join(MIX,"pz_94406_n187264.raw"))     # 364 那块缓冲（点 365 之后点的）
c606=rd(os.path.join(AN,"_pz6606.raw"))              # 364 自己
c607=rd(os.path.join(AN,"_pz6607.raw"))              # 365（上一条）
print("buffer=%d  clip364=%d  clip365=%d" % (len(buf), len(c606), len(c607)))
# 1) 和 364 自己逐样本比（先做增益归一）
n=min(len(buf),len(c606))
num=sum(buf[i]*c606[i] for i in range(n)); den=sum(c606[i]*c606[i] for i in range(n))
k=num/den if den else 0
err=math.sqrt(sum((buf[i]-k*c606[i])**2 for i in range(n))/n)
print("vs 364: 增益=%.4f 残差rms=%.1f 信号rms=%.1f" % (k, err, math.sqrt(sum(c606[i]**2 for i in range(n))/n)))
# 哪些样本差得多？（>2000 视为不同 = 不是这条录音）
bad=[i for i in range(n) if abs(buf[i]-k*c606[i])>2000]
print("   差异>2000 的样本数=%d" % len(bad))
if bad:
    print("   第一处 @%d (%.0f ms)  最后一处 @%d (%.0f ms)" % (bad[0], bad[0]/48.0, bad[-1], bad[-1]/48.0))
    print("   这一段 buffer rms=%.0f，364 自己在那一段 rms=%.0f"
          % (math.sqrt(sum(buf[i]**2 for i in bad)/len(bad)),
             math.sqrt(sum(c606[i]**2 for i in bad)/len(bad))))
# 2) 缓冲里有没有 365 的碎片？用 0.5s 窗在 365 里滑，找最佳匹配
W=24000   # 0.5s
def best_match(seg, ref):
    best=(-2,-1)
    step=2400
    for pos in range(0, len(ref)-len(seg), step):
        a=ref[pos:pos+len(seg)]
        ma=sum(a)/len(a); mb=sum(seg)/len(seg)
        da=math.sqrt(sum((x-ma)**2 for x in a)); db=math.sqrt(sum((y-mb)**2 for y in seg))
        if da==0 or db==0: continue
        c=sum((x-ma)*(y-mb) for x,y in zip(a,seg))/(da*db)
        if c>best[0]: best=(c,pos)
    return best
# 用"364 自己"和"365"分别去解释缓冲里有差异的那一段
if bad:
    s=max(0,bad[0]-1200); seg=buf[s:s+W]
    if len(seg)==W:
        c1,p1=best_match(seg,c606)
        c2,p2=best_match(seg,c607)
        print("   可疑段 buffer[%d..%d] (%.0fms 起 0.5s):" % (s,s+W,s/48.0))
        print("     对 364: corr=%.3f @clip位置 %.0f ms" % (c1,p1/48.0))
        print("     对 365: corr=%.3f @clip位置 %.0f ms" % (c2,p2/48.0))
