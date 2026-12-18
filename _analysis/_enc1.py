import sys, os, io, struct
sys.path.insert(0, r"D:\Cyc Rose\Bara_re\_analysis")
import mkpzvpk as M
out=io.open(r"D:\Cyc Rose\Bara_re\_analysis\_enc1.txt","w",encoding="utf-8")
for e in (6603, 6606, 12231, 6607):
    src=os.path.join(M.VOICES, "%05d.ogg" % e)
    if not os.path.exists(src):
        out.write("%d 源缺失\n"%e); continue
    x,rin=M.read_wav(src)
    rate=48000
    y=M.resample_fft(x,rin,rate) if rin!=rate else x
    true=len(y)
    blob=M.entry_bytes(y, rate, true)
    data=struct.unpack_from("<I",blob,40)[0]
    ogg=blob[44:]
    g=M.last_noneos_granule(ogg)
    # 全流 granule（含 EOS）
    i=0; last=-1
    while True:
        i=ogg.find(b"OggS",i)
        if i<0 or i+27>len(ogg): break
        gran=struct.unpack_from("<q",ogg,i+6)[0]
        nseg=ogg[i+26]; body=sum(ogg[i+27:i+27+nseg])
        if gran>=0: last=gran
        i+=27+nseg+body
    out.write("entry %d: 源=%.3fs  编码后 data=%.3fs  非EOS granule=%.3fs  全流 granule=%.3fs  比=%.2f\n"
              % (e, len(x)/rin, data/2/rate, (g or 0)/rate, last/rate, (last/rate)/(data/2/rate)))
out.close(); print("ok")
