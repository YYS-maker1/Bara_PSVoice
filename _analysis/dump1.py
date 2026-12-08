import struct, os
P=r"E:\bara psp ps2\PS2\baranoki\AFS02.AFS"
f=open(P,"rb"); f.read(4); n=struct.unpack("<I",f.read(4))[0]
t=f.read(n*8); ent=[struct.unpack("<II",t[i*8:i*8+8]) for i in range(n)]
for idx,name in [(7602,"ps2_7602.adx"),(0,"ps2_0000.adx"),(15203,"ps2_15203.adx")]:
    off,size=ent[idx]; f.seek(off); d=f.read(size)
    open(os.path.join("D:\\Cyc Rose\\Bara_re\\_analysis",name),"wb").write(d)
    print(name,size)
f.close()
