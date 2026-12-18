import os, array, math
T=os.environ["TEMP"]; MIX=os.path.join(T,"JPVoice.mix"); AN=r"D:\Cyc Rose\Bara_re\_analysis"
files=[("238156_s2_o176400_n176400.raw",237156),("239156_s2_o0_n176400.raw",238156),
 ("240156_s2_o176400_n176400.raw",239156),("241156_s2_o0_n176400.raw",240156),
 ("242156_s2_o176400_n176400.raw",241156),("243156_s2_o0_n176400.raw",242156),
 ("244156_s2_o176400_n176400.raw",243156)]
mix=[]
for fn,_ in files:
    a=array.array("h")
    with open(os.path.join(MIX,fn),"rb") as f: a.frombytes(f.read())
    mix.extend(a[0::2])
def rd(p):
    a=array.array("h")
    with open(p,"rb") as f: a.frombytes(f.read())
    return a
c606=rd(os.path.join(AN,"_pz6606.44k.raw"))
ref=c606[4410:4410+4410]      # 100..200ms
mr=sum(ref)/len(ref); dr=math.sqrt(sum((y-mr)**2 for y in ref))
best=(-2,0)
step=441
for pos in range(0,len(mix)-len(ref),step):
    a=mix[pos:pos+len(ref)]
    ma=sum(a)/len(a)
    num=sum((x-ma)*(y-mr) for x,y in zip(a,ref))
    da=math.sqrt(sum((x-ma)**2 for x in a))
    c=num/(da*dr) if da>0 else 0
    if c>best[0]: best=(c,pos)
print("clip364 100-200ms 全盘扫描: 最佳 corr=%.3f 位于 %d ms (%.3fs)" % (best[0], best[1]*1000//441, best[1]/44100.0))
