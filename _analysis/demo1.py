import struct, subprocess, os
P=r"E:\bara psp ps2\PS2\baranoki\AFS02.AFS"
IDX=10295
f=open(P,"rb"); f.read(4); n=struct.unpack("<I",f.read(4))[0]
t=f.read(n*8); ent=[struct.unpack("<II",t[i*8:i*8+8]) for i in range(n)]
off,size=ent[IDX]; f.seek(off); d=f.read(size)
open("demo_mn070040.adx","wb").write(d); f.close()
print("提取:", size, "字节")
vg=r"D:\Cyc Rose\Bara_re\_analysis\tools\vgm\vgmstream-cli.exe"
r=subprocess.run([vg,"-m","demo_mn070040.adx"],capture_output=True,text=True,encoding="utf-8",errors="replace")
print(r.stdout or r.stderr)
subprocess.run([vg,"-o","demo_mn070040.ogg","demo_mn070040.adx"],capture_output=True)
print("OGG:", os.path.getsize("demo_mn070040.ogg"), "字节")
