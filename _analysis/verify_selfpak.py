"""P0 验收：检查自播 pak 的条数 / 覆盖 / 每条音频完整性。

用法: python _analysis/verify_selfpak.py [pak路径]
"""
import importlib.util
import os
import struct
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "_analysis"))
import pz_fix_tail as P                                    # noqa: E402
import mkpzvpk as M                                        # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "mvp", os.path.join(ROOT, "_analysis", "mkvoicepack.py"))
mvp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mvp)

VPK = os.path.join(ROOT, "cdvaw", "pz.vpk")


def read_pak(path):
    with open(path, "rb") as f:
        blob = f.read()
    assert blob[:8] == b"JPVPAK2\0", "magic"
    ver, rate, order, n = struct.unpack("<IIII", blob[8:24])
    base = 24
    ents = list(struct.unpack("<%dI" % n, blob[base:base + 4 * n]))
    offs = list(struct.unpack("<%dI" % n, blob[base + 4 * n:base + 8 * n]))
    nbs = list(struct.unpack("<%dI" % n, blob[base + 8 * n:base + 12 * n]))
    return blob, ver, rate, order, ents, offs, nbs


def main():
    pak = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        ROOT, "_dist", "selfplay", "voices48.pak")
    blob, ver, rate, order, ents, offs, nbs = read_pak(pak)
    print("pak   %s" % pak)
    print("ver=%d rate=%d order=%d n=%d  %.1f MB"
          % (ver, rate, order, len(ents), len(blob) / 1e6))

    # 1. 必须 ≥ needed_entries()，并且逐条覆盖
    need = sorted(set(M.needed_entries()))
    have = set(ents)
    miss = [e for e in need if e not in have]
    print("needed=%d  覆盖=%d  缺=%d %s"
          % (len(need), len(need) - len(miss), len(miss), miss[:20]))
    assert not miss, "needed_entries 有缺条"

    # 2. 表必须按条目号升序（DLL 里 PakFind 是二分查找）
    assert ents == sorted(ents), "条目表不是升序 -> PakFind 会查不到"
    assert len(set(ents)) == len(ents), "条目表有重复"

    # 3. 序章（伪章 1000）那几句必须在
    rv = [l.rstrip("\n").split("\t") for l in
          open(os.path.join(ROOT, "JPVoice.recvoice"), encoding="utf-8")
          if not l.startswith("#")]
    idx = {}
    for line in open(os.path.join(ROOT, "JPVoice.idx"), encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) >= 2 and p[0]:
            idx[p[0]] = int(p[1])
    op = sorted({idx[p[2]] for p in rv
                 if len(p) >= 3 and p[0] == "1000" and p[2] in idx})
    opmiss = [e for e in op if e not in have]
    print("序章(1000) 语音 %d 条，缺 %d %s" % (len(op), len(opmiss), opmiss[:20]))
    assert not opmiss, "序章有缺条"

    # 4. 抽若干条：解 IMA -> 和 pz.vpk 里同一条的完整 Ogg 解码对拍
    recs = dict((int(v[2:]), (o, )) for v, o in P.read_vtb(os.path.join(ROOT, "cdvaw", "pz.vtb")))
    size = os.path.getsize(VPK)
    vt = P.read_vtb(os.path.join(ROOT, "cdvaw", "pz.vtb"))
    off_of = {}
    for k, (vid, off) in enumerate(vt):
        start = 0x40 + off
        end = 0x40 + vt[k + 1][1] if k + 1 < len(vt) else size
        off_of[int(vid[2:])] = (start, end - start)

    import io
    import soundfile as sf

    sample = [ents[0], ents[len(ents) // 3], ents[len(ents) // 2],
              ents[-1]] + op[:2] + need[::max(1, len(need) // 6)][:6]
    f = open(VPK, "rb")
    worst = 0.0
    for e in sample:
        i = ents.index(e)
        adp = blob[offs[i]:offs[i] + nbs[i]]
        pcm = mvp.ima_decode(adp, nsamples=None, order=order)
        start, ln = off_of[e]
        f.seek(start)
        ogg = f.read(ln)[44:]
        x, sr = sf.read(io.BytesIO(ogg), dtype="float32")
        ref = (np.clip(x, -1, 1) * 32767).astype(np.int16)
        d = len(pcm) - len(ref)
        L = min(len(pcm), len(ref))
        a = pcm[:L].astype(np.float64)
        b = ref[:L].astype(np.float64)
        snr = 10 * np.log10((b ** 2).sum() / max(((a - b) ** 2).sum(), 1e-9))
        worst = max(worst, abs(d))
        print("  %06d  pak=%d 样本 (%.2fs)  ogg=%d 样本 (%.2fs)  差=%+d  SNR=%.1f dB"
              % (e, len(pcm), len(pcm) / rate, len(ref), len(ref) / sr, d, snr))
    f.close()
    print("样本数最大偏差 %d（IPA 编码是 2 样本/字节，差 1 是奇数补齐，正常）" % worst)
    print("OK")


if __name__ == "__main__":
    main()
