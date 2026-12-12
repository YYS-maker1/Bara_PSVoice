# -*- coding: utf-8 -*-
"""_pz_extract.py — 从 cdvaw\\pz.vpk + pz.vtb 里按 AFS 条目号抠出一条语音，存成 wav。

用法：
    py _analysis\\re\\_pz_extract.py 12231 [-o 输出.wav]

pz.vpk 格式（mkpzvpk.py 头注释）：64 字节 marker + 条目；pz.vtb 每条 12 字节
（id[8] + u32 offset，offset 相对 0x40）；条目 = 44 字节 WAV 头 + OggS 流。
"""
import io
import os
import struct
import subprocess
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
VPK = os.path.join(ROOT, "cdvaw", "pz.vpk")
VTB = os.path.join(ROOT, "cdvaw", "pz.vtb")
FF = r"C:\Users\Cecil\AppData\Local\JianyingPro\Apps\11.1.0.14287\ffmpeg.exe"

entry = int(sys.argv[1])
out = None
if "-o" in sys.argv:
    out = sys.argv[sys.argv.index("-o") + 1]
else:
    out = os.path.join(ROOT, "record", "pz_%06d.wav" % entry)

vtb = open(VTB, "rb").read()
recs = []
for i in range(0, len(vtb) - 11, 12):
    rid = vtb[i:i + 8].rstrip(b"\x00").decode("ascii", "replace")
    off = struct.unpack_from("<I", vtb, i + 8)[0]
    recs.append((rid, off))
recs.sort(key=lambda r: r[1])
want = "pz%06d" % entry
nxt = None
for k, (rid, off) in enumerate(recs):
    if rid == want:
        nxt = recs[k + 1][1] if k + 1 < len(recs) else os.path.getsize(VPK) - 0x40
        start, end = off, nxt
        break
if nxt is None:
    print("pz.vtb 里没有 %s（共 %d 条，头几条：%s）" % (want, len(recs), recs[:4]))
    sys.exit(1)

vpk = open(VPK, "rb").read()
blob = vpk[0x40 + start:0x40 + end]
print("%s  offset=0x%X 长度=%d 字节  头 48 字节: %s" % (want, start, len(blob), blob[:48].hex(" ")))
# 44 字节 WAV 头之后是 OggS
i = blob.find(b"OggS")
print("OggS 位置:", i)
ogg = blob[i:]
tmp = out + ".ogg"
open(tmp, "wb").write(ogg)
r = subprocess.run([FF, "-v", "error", "-y", "-i", tmp, "-ac", "1", "-ar", "48000",
                    "-acodec", "pcm_s16le", out], capture_output=True, text=True)
if r.returncode != 0:
    print("解码失败:", (r.stderr or "")[:300])
    sys.exit(2)
os.remove(tmp)
print("写出 %s（%d 字节，%.2f 秒 @48k 单声道）"
      % (out, os.path.getsize(out), (os.path.getsize(out) - 44) / 2 / 48000))
