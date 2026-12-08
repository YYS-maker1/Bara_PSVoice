"""dump_last.py — 把最近播过的几条语音从 pz.vpk 解出来写成 WAV，方便直接听。

用法: python _analysis/dump_last.py [条数]
输出: _dist/lastvoices/<条目>_<语音ID>.wav
"""
import io
import os
import struct
import sys

import soundfile as sf

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
LOG = os.path.join(os.environ.get("TEMP", r"C:\Users\Cecil\AppData\Local\Temp"), "JPVoice.log")
PACK = os.path.join(ROOT, "cdvaw", "pz.vpk")
VTB = os.path.join(ROOT, "cdvaw", "pz.vtb")
OUT = os.path.join(ROOT, "_dist", "lastvoices")

n = int(sys.argv[1]) if len(sys.argv) > 1 else 8

entries = []
for line in open(LOG, encoding="utf-8", errors="replace").read().splitlines():
    p = line.split("\t")
    if len(p) >= 4 and p[1] == "AV-PLAY":
        try:
            e = int(p[2])
            vid = p[3]
        except ValueError:
            continue
        if (e, vid) not in entries:
            entries.append((e, vid))

entries = entries[-n:]
vp = open(PACK, "rb").read()
vt = open(VTB, "rb").read()
recs = {}
for k in range(len(vt) // 12):
    rid = vt[k * 12:k * 12 + 8].rstrip(b"\0").decode()
    recs[rid] = struct.unpack_from("<I", vt, k * 12 + 8)[0]
offs = sorted(recs.values())

os.makedirs(OUT, exist_ok=True)
for e, vid in entries:
    rid = "pz%06d" % e
    if rid not in recs:
        print("  缺条目", rid)
        continue
    off = 0x40 + recs[rid]
    nxt = [0x40 + v for v in offs if v > recs[rid]]
    end = nxt[0] if nxt else len(vp)
    ent = vp[off:end]
    p = ent.find(b"OggS")
    y, r = sf.read(io.BytesIO(ent[p:]), dtype="int16")
    path = os.path.join(OUT, "%05d_%s.wav" % (e, vid))
    sf.write(path, y, r, subtype="PCM_16")
    print("  %s  %.2fs @%d" % (path, len(y) / r, r))
print("输出目录:", OUT)
