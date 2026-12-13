import struct, os
# 看原生 mi.vpk 的入口格式
vp = open(r"D:\Cyc Rose\Bara_re\cdvaw\mi.vpk","rb").read()
print("mi.vpk marker:", vp[:64].decode("latin1"))
# 第一条入口（紧跟 marker 之后）
ent = vp[0x40:0x40+160]
print("mi entry[0:96]:")
for i in range(0, 96, 16):
    print("  %3d: %s  %r" % (i, ent[i:i+16].hex(' '), ent[i:i+16]))
# 找 "RIFF" / "OggS"
print("RIFF at", ent.find(b"RIFF"), "OggS at", ent.find(b"OggS"))
