import struct, os, io
ROOT=r"D:\Cyc Rose\Bara_re"
VPK=os.path.join(ROOT,"cdvaw","pz.vpk"); VTB=os.path.join(ROOT,"cdvaw","pz.vtb")
vtb=open(VTB,"rb").read()
recs=[]
for i in range(0,len(vtb)-11,12):
    rid=vtb[i:i+8].rstrip(b"\x00").decode("ascii","replace")
    off=struct.unpack_from("<I",vtb,i+8)[0]
    recs.append((rid,off))
recs.sort(key=lambda r:r[1])
size=os.path.getsize(VPK)
f=open(VPK,"rb")
def last_granule(ogg):
    i=0; g=-1
    while True:
        i=ogg.find(b"OggS",i)
        if i<0 or i+27>len(ogg): break
        htype=ogg[i+5]
        gran=struct.unpack_from("<q",ogg,i+6)[0]
        nseg=ogg[i+26]
        body=sum(ogg[i+27:i+27+nseg])
        if gran>=0: g=gran
        i+=27+nseg+body
    return g
out=io.open(os.path.join(ROOT,"_analysis","_packcheck.txt"),"w",encoding="utf-8")
bad=0; tot=0; rows=[]
sz=[]
for k,(rid,off) in enumerate(recs):
    end=recs[k+1][1] if k+1<len(recs) else size-0x40
    f.seek(0x40+off); hdr=f.read(44)
    if hdr[36:40]!=b"data": continue
    data=struct.unpack_from("<I",hdr,40)[0]
    stream=end-off-44
    if stream<=0: continue
    f.seek(0x40+off+44); ogg=f.read(stream)
    g=last_granule(ogg)
    rate=struct.unpack_from("<I",hdr,24)[0]
    if not rate or g<0: continue
    real_ms=g*1000.0/rate
    data_ms=data/2.0/rate*1000
    tot+=1
    ratio=real_ms/data_ms if data_ms>0 else 0
    sz.append(ratio)
    if ratio>1.15: bad+=1
    if ratio>1.15 and len(rows)<12:
        rows.append("%-10s data=%.3fs 流=%.3fs 比值=%.2f" % (rid, data_ms/1000, real_ms/1000, ratio))
sz.sort()
out.write("条目总数(有效)=%d  流长/声明长 >1.15 的条目=%d (%.1f%%)\n" % (tot,bad,100.0*bad/tot))
out.write("比值分位: 50%%=%.2f 75%%=%.2f 90%%=%.2f 99%%=%.2f max=%.2f\n" %
          (sz[len(sz)//2], sz[len(sz)*3//4], sz[len(sz)*9//10], sz[int(len(sz)*0.99)], sz[-1]))
out.write("\n例子:\n" + "\n".join(rows))
out.close(); print("ok")
