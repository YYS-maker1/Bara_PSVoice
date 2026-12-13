r"""add_pz_entries.py — 把缺的语音条目补进 cdvaw\pz.vpk / pz.vtb（只追加，不重打包）。

背景：pz.vpk 是"只装补丁要用的那些 PS2 语音"，条目名 = pz + 六位 AFS 条目号。
序章（伪章 1000）这次按 quiz6 的新答案实装后，recvoice 里出现了 32 个包里没有的 ID，
所以这里按**和全量打包完全一致**的参数（48kHz / 增益 -5.3dB / 尾部补 200ms / 不补到固定长度）
把它们编码出来，追加到包尾，再往 pz.vtb 追加对应的 12 字节记录。

用法：
    python _analysis\\add_pz_entries.py --dry      # 只列出缺哪些、时长多少
    python _analysis\\add_pz_entries.py            # 真的追加（先备份 pz.vtb！）
"""
import io
import os
import shutil
import struct
import sys
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import mkpzvpk as M

ROOT = M.ROOT
VPK = os.path.join(ROOT, "cdvaw", "pz.vpk")
VTB = os.path.join(ROOT, "cdvaw", "pz.vtb")
RATE = 48000
TAIL_MS = 200
PAD_TO_MS = 0
GAIN_DB = -5.3


def read_vtb(path):
    d = io.open(path, "rb").read()
    recs = {}
    for i in range(len(d) // 12):
        rid = d[i * 12:i * 12 + 8].rstrip(b"\x00").decode("latin1")
        recs[rid] = struct.unpack_from("<I", d, i * 12 + 8)[0]
    return recs


def main():
    dry = "--dry" in sys.argv
    need = M.needed_entries()
    have = read_vtb(VTB)
    miss = [e for e in need if ("pz%06d" % e) not in have]
    print("需要的条目 %d，包里已有 %d，缺 %d" % (len(need), len(have), len(miss)))
    if not miss:
        return 0
    tmpdir = os.path.join(M.DIST, "pzadd_tmp")
    shutil.rmtree(tmpdir, ignore_errors=True)
    os.makedirs(tmpdir, exist_ok=True)

    blobs = []
    for n, e in enumerate(miss):
        r = M._encode_one((n, "pz%06d" % e, e, RATE, tmpdir, TAIL_MS, PAD_TO_MS, GAIN_DB))
        if r is None:
            print("  !! 条目 %d 没有源文件，跳过" % e)
            continue
        _i, vid, path, size, srcb, dur = r
        blob = io.open(path, "rb").read()
        os.remove(path)
        blobs.append((vid, e, blob))
        dsz = struct.unpack_from("<I", blob, 40)[0]
        g = M.last_noneos_granule(blob[44:])
        samples = dsz // 2
        print("  %s  条目%-6d 源 %.2fs  data %.3fs  gran %.3fs  %d KB"
              % (vid, e, dur, samples / RATE, (g if g > 0 else samples) / RATE, len(blob) // 1024))
        if g > 0 and samples > g:
            print("     !! data(%d) > granule(%d)，引擎会多等 %d 样本"
                  % (samples, g, samples - g))
    shutil.rmtree(tmpdir, ignore_errors=True)
    if dry:
        print("--dry：没有写文件")
        return 0

    size0 = os.path.getsize(VPK)
    vtbc = len(have) * 12
    offs, pos = [], size0 - 0x40
    for vid, e, blob in blobs:
        offs.append((vid, pos))
        pos += len(blob)
    with open(VPK, "ab") as f:
        for vid, e, blob in blobs:
            f.write(blob)
    with open(VTB, "ab") as f:
        for vid, off in offs:
            f.write(vid.encode("ascii")[:8].ljust(8, b"\x00") + struct.pack("<I", off))
    print("追加 %d 条：pz.vpk %d -> %d 字节；pz.vtb %d -> %d 字节"
          % (len(offs), size0, os.path.getsize(VPK), vtbc, os.path.getsize(VTB)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
