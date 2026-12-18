import os, array, math
T = os.environ["TEMP"]; MIX = os.path.join(T, "JPVoice.mix"); AN = r"D:\Cyc Rose\Bara_re\_analysis"
files = [
 ("238156_s2_o176400_n176400.raw", 237156), ("239156_s2_o0_n176400.raw", 238156),
 ("240156_s2_o176400_n176400.raw", 239156), ("241156_s2_o0_n176400.raw", 240156),
 ("242156_s2_o176400_n176400.raw", 241156), ("243156_s2_o0_n176400.raw", 242156),
 ("244156_s2_o176400_n176400.raw", 243156)]
mix=[]
for fn,_ in files:
    a=array.array("h")
    with open(os.path.join(MIX,fn),"rb") as f: a.frombytes(f.read())
    mix.extend(a[0::2])
BASE=237156
def rd(p):
    a=array.array("h")
    with open(p,"rb") as f: a.frombytes(f.read())
    return a
c606=rd(os.path.join(AN,"_pz6606.44k.raw")); c607=rd(os.path.join(AN,"_pz6607.44k.raw"))
def ncc(mix, pos, ref, maxlag=300):
    best=(-2,0)
    for lag in range(-maxlag,maxlag+1,1):
        s=pos+lag
        if s<0 or s+len(ref)>len(mix): continue
        a=mix[s:s+len(ref)]
        ma=sum(a)/len(a); mb=sum(ref)/len(ref)
        num=sum((x-ma)*(y-mb) for x,y in zip(a,ref))
        da=math.sqrt(sum((x-ma)**2 for x in a)); db=math.sqrt(sum((y-mb)**2 for y in ref))
        c=num/(da*db) if da>0 and db>0 else 0
        if c>best[0]: best=(c,lag)
    return best
pos364=(238812-BASE)*441//10
ref=c606[4410:4410+8820]      # 100..300ms of clip364
print("control 364 @238812+100ms:", "corr=%.3f lag=%d" % ncc(mix,pos364+4410,ref))
print("ctrl    364 @241500+100ms:", "corr=%.3f lag=%d" % ncc(mix,(241500-BASE)*441//10+4410,ref))
# 365: 若还在响，240763 时它在 3310ms
pos=(240780-BASE)*441//10
ref365=c607[3310*441//10:3310*441//10+8820]
print("TEST    365 @240780(off3310ms):", "corr=%.3f lag=%d" % ncc(mix,pos,ref365))
print("ctrl    365 @237200+0ms      :", "corr=%.3f lag=%d" % ncc(mix,(237200-BASE)*441//10,ref365))
pos2=(242800-BASE)*441//10
ref2=c607[5400*441//10:5400*441//10+8820]
print("TEST    365 @242800(off5400ms):", "corr=%.3f lag=%d" % ncc(mix,pos2,ref2))
