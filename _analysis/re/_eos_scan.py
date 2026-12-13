import struct
vp = open(r"D:\Cyc Rose\Bara_re\cdvaw\pz.vpk","rb").read()
vt = open(r"D:\Cyc Rose\Bara_re\cdvaw\pz.vtb","rb").read()
recs = {}
for k in range(len(vt)//12):
    rid = vt[k*12:k*12+8].rstrip(b"\0").decode("ascii")
    recs[rid] = struct.unpack_from("<I", vt, k*12+8)[0]

offsets = sorted(off for off in recs.values())

def eos_size(rid):
    off = recs[rid]
    nxt = sorted([o for o in offsets if o > off])
    end = min(nxt) if nxt else len(vp)-0x40
    ent = vp[0x40+off : 0x40+end]
    ogg = ent[44:]
    i = 0; last_page = None
    while True:
        i = ogg.find(b"OggS", i)
        if i < 0 or i+27 > len(ogg): break
        htype = ogg[i+5]
        gran = struct.unpack_from("<q", ogg, i+6)[0]
        nseg = ogg[i+26]
        body = sum(ogg[i+27:i+27+nseg])
        total = 27 + nseg + body
        last_page = (i, total, htype, gran)
        i += total
    return ogg, last_page

sizes = []
small = []
for rid in recs:
    ogg, lp = eos_size(rid)
    if lp is None:
        continue
    off, total, htype, gran = lp
    if htype & 4:  # EOS
        sizes.append(total)
        if total < 64:
            small.append((total, rid))

sizes.sort()
print("EOS 页大小分布（共 %d 条）:" % len(sizes))
print("  min=%d  max=%d  median=%d" % (sizes[0], sizes[-1], sizes[len(sizes)//2]))
import collections
hist = collections.Counter()
for s in sizes:
    bucket = (s//20)*20
    hist[bucket]+=1
for b in sorted(hist):
    print("  %4d-%4d: %d" % (b, b+19, hist[b]))
print("\nEOS < 64 字节的条目（前 20）:")
for s, rid in small[:20]:
    print("  %s: EOS=%d 字节" % (rid, s))
