import struct, subprocess, os, shutil
ROOT=r"D:\Cyc Rose\Bara_re"
VG=os.path.join(ROOT,"_analysis","tools","vgm","vgmstream-cli.exe")
AFS=r"E:\bara psp ps2\PS2\baranoki\AFS02.AFS"

def get_entry(idx):
    f=open(AFS,"rb"); f.read(4); n=struct.unpack("<I",f.read(4))[0]
    t=f.read(n*8); ent=[struct.unpack("<II",t[i*8:i*8+8]) for i in range(n)]
    off,size=ent[idx]; f.seek(off); d=f.read(size); f.close(); return d

def make_ogg(idx, name):
    open("_t.adx","wb").write(get_entry(idx))
    subprocess.run([VG,"-o",name,"_t.adx"],capture_output=True)
    return open(name,"rb").read()

def wav_wrap(ogg, rate, ch):
    data = ogg
    hdr = b"RIFF" + struct.pack("<I", 36+len(data)) + b"WAVE"
    hdr += b"fmt " + struct.pack("<IHHIIHH", 16, 1, ch, rate, rate*ch*2, ch*2, 16)
    hdr += b"data" + struct.pack("<I", len(data))
    return hdr + data

MARK = b"IF PACKTYPE==2  CUT THIS 64 BYTETHEN REMAKE OGG PACKTYPE=2      "
assert len(MARK)==64, len(MARK)

items = [("mn070040", 10295, 48000, 1)]
body = b""; recs=[]
for vid, idx, rate, ch in items:
    ogg = make_ogg(idx, f"_t_{vid}.ogg")
    payload = wav_wrap(ogg, rate, ch)
    recs.append((vid, len(body)))
    body += payload
vpk = MARK + body
# .vtb: 12 字节记录，按 offset 升序
vtb = b"".join(vid.encode().ljust(8,b"\x00") + struct.pack("<I", off) for vid,off in recs)

os.makedirs(os.path.join(ROOT,"cdvaw"), exist_ok=True)
open(os.path.join(ROOT,"cdvaw","mn.vpk"),"wb").write(vpk)
open(os.path.join(ROOT,"cdvaw","mn.vtb"),"wb").write(vtb)
print("mn.vpk:", len(vpk), " mn.vtb:", len(vtb), " 记录:", recs)

# 回读校验
b=open(os.path.join(ROOT,"cdvaw","mn.vpk"),"rb").read()
t=open(os.path.join(ROOT,"cdvaw","mn.vtb"),"rb").read()
for i in range(0,len(t),12):
    vid=t[i:i+8].rstrip(b"\x00").decode(); off=struct.unpack("<I",t[i+8:i+12])[0]
    p=0x40+off
    print(f"  回读 {vid}: off={off} 标记={b[p:p+4]} 找到OggS={'OggS' in b[p:p+200]}")
