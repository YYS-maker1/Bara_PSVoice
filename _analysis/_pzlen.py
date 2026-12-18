import struct, os, sys
ROOT = r"D:\Cyc Rose\Bara_re"
VPK = os.path.join(ROOT, "cdvaw", "pz.vpk")
VTB = os.path.join(ROOT, "cdvaw", "pz.vtb")
vtb = open(VTB, "rb").read()
recs = []
for i in range(0, len(vtb) - 11, 12):
    rid = vtb[i:i+8].rstrip(b"\x00").decode("ascii", "replace")
    off = struct.unpack_from("<I", vtb, i+8)[0]
    recs.append((rid, off))
recs.sort(key=lambda r: r[1])
f = open(VPK, "rb")
size = os.path.getsize(VPK)
for want in ("pz012236", "pz006610", "pz006606", "pz006607", "pz012227", "pz012228"):
    start = end = None
    for k, (rid, off) in enumerate(recs):
        if rid == want:
            start = off
            end = recs[k+1][1] if k+1 < len(recs) else size - 0x40
            break
    if start is None:
        print(want, "MISSING"); continue
    f.seek(0x40 + start)
    hdr = f.read(48)
    riff = hdr[0:4]
    # find "fmt " and "data"
    data_len = struct.unpack_from("<I", hdr, 40)[0] if hdr[36:40] == b"data" else None
    rate = struct.unpack_from("<I", hdr, 24)[0]
    ch = struct.unpack_from("<H", hdr, 22)[0]
    bits = struct.unpack_from("<H", hdr, 34)[0]
    ent_len = end - start
    stream = ent_len - 44
    ms_hdr = data_len / (rate*ch*bits/8) * 1000 if data_len else 0
    ms_str = stream / (rate*ch*bits/8) * 1000
    print(f"{want} entry={ent_len}B data_hdr={data_len}B stream={stream}B rate={rate} ch={ch} bits={bits} "
          f"data_ms={ms_hdr:.0f} stream_ms={ms_str:.0f} diff={data_len-stream if data_len else 0}")
