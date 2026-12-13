import struct
vp = open(r"D:\Cyc Rose\Bara_re\cdvaw\pz.vpk","rb").read()
vt = open(r"D:\Cyc Rose\Bara_re\cdvaw\pz.vtb","rb").read()
recs = {}
for k in range(len(vt)//12):
    rid = vt[k*12:k*12+8].rstrip(b"\0").decode("ascii")
    recs[rid] = struct.unpack_from("<I", vt, k*12+8)[0]

rid = "pz012229"
off = recs[rid]
ent = vp[0x40+off : 0x40+off+200]
print("entry[0:120] hex:")
for i in range(0, 120, 16):
    print("  %3d: %s  %r" % (i, ent[i:i+16].hex(' '), ent[i:i+16]))
print()
# 44 字节 WAV 头字段
print("data len @40:", struct.unpack_from("<I", ent, 40)[0])
# fmt 字段
print("fmt @20:", struct.unpack_from("<HHIIHH", ent, 20))
