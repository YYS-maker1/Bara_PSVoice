import struct
vp = open(r"D:\Cyc Rose\Bara_re\cdvaw\pz.vpk", "rb").read()
marker = vp[:64]
print("marker len", len(marker))
print("marker[0x39] =", repr(chr(marker[0x39])), "hex", hex(marker[0x39]))
print("marker[0x38:0x3b]:", marker[0x38:0x3b])
print("full marker:", marker.decode("latin1"))
# 也看 mi.vpk 的原生 marker（如果有）
import os
for name in ("mi", "ka", "kn", "mn"):
    p = os.path.join(r"D:\Cyc Rose\Bara_re\cdvaw", name + ".vpk")
    if os.path.exists(p):
        m = open(p, "rb").read()[:64]
        print(name, "marker[0x39] =", hex(m[0x39]), repr(chr(m[0x39])), "->", m.decode("latin1")[:48])
