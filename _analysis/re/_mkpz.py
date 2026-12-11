"""Build cdvaw\\pz.vpk + pz.vtb test pack by copying one existing entry."""
import struct, os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SRC = r"D:\Cyc Rose\Bara_re\cdvaw"
vp = open(os.path.join(SRC, "mi.vpk"), "rb").read()
vt = open(os.path.join(SRC, "mi.vtb"), "rb").read()
recs = {}
for k in range(len(vt) // 12):
    rid = vt[k * 12:k * 12 + 8].decode("ascii", "replace")
    off = struct.unpack_from("<I", vt, k * 12 + 8)[0]
    recs[rid] = off
print("first ids:", list(recs.items())[:3])

# verify offsets are relative to 0x40
off1 = recs["mi020002"]
print("bytes at 0x40+off1:", vp[0x40 + off1:0x40 + off1 + 8])
off0 = recs["mi020001"]
end0 = 0x40 + recs["mi020002"]
ent0 = vp[0x40 + off0:end0]
print("entry0 bytes:", len(ent0), "starts", ent0[:4], "riff size", struct.unpack_from("<I", ent0, 4)[0])

DST = sys.argv[1] if len(sys.argv) > 1 else r"D:\Cyc Rose\Bara_re\_dist\packtest"
os.makedirs(DST, exist_ok=True)

MARK = (b"IF PACKTYPE==2  CUT THIS 64 BYTE"
        b"THEN REMAKE OGG PACKTYPE=2      ")
assert len(MARK) == 64, len(MARK)

ids = ["pz000001", "pz000002"]
srcs = ["mi020001", "mi020002"]
blob = bytearray(MARK)
vtb = bytearray()
for newid, oldid in zip(ids, srcs):
    o0 = 0x40 + recs[oldid]
    o1 = 0x40 + recs[[k for k in sorted(recs) if k > oldid][0]]
    ent = vp[o0:o1]
    rel = len(blob) - 0x40
    vtb += newid.encode("ascii") + struct.pack("<I", rel)
    blob += ent
    print("added %s <- %s len=%d rel=0x%x" % (newid, oldid, len(ent), rel))

open(os.path.join(DST, "pz.vpk"), "wb").write(bytes(blob))
open(os.path.join(DST, "pz.vtb"), "wb").write(bytes(vtb))
print("wrote", DST, len(blob), len(vtb))
