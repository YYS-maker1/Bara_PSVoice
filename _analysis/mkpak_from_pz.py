"""从 cdvaw/pz.vpk（Vorbis）造一份 DLL 自播用的 IMA ADPCM 包。

背景：走引擎通道时，引擎只解码到 Ogg 的倒数第二页，最后一页的音频必丢；
`data` 声明与解码长度一旦对不齐，尾部就会串出上一条语音的 PCM（"尾音杂音"）。
试过在字节层救（追加空 EOS 页），引擎照样无视。所以改成 DLL 自己解码自己播。

但 DLL 里只有 IMA ADPCM 解码器（`DecodeIma`），没有 Vorbis。所以这里把 pz.vpk 里的
Vorbis 解成 PCM，按 DLL 已经支持的 `JPVPAK2` 格式写成新包 —— **不用重新找源、
不用改 DLL 的播放代码**。

实测（48k / IMA 4bit / 二阶预测）：SNR 中位 32.1 dB，体积约为 Vorbis 包的 1.28 倍。

用法：
    python _analysis/mkpak_from_pz.py                 # 全量
    python _analysis/mkpak_from_pz.py --limit 200     # 先做一小撮试听
    python _analysis/mkpak_from_pz.py --stitch-only   # 只拼接（中断后续做）
"""
import argparse
import importlib.util
import os
import struct
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "_analysis"))
import pz_fix_tail as P                                    # noqa: E402

VPK = os.path.join(ROOT, "cdvaw", "pz.vpk")
VTB = os.path.join(ROOT, "cdvaw", "pz.vtb")
OUTDIR = os.path.join(ROOT, "_dist", "selfplay")
TMP = os.path.join(OUTDIR, "tmp")
PAK = os.path.join(OUTDIR, "voices48.pak")
RATE = 48000
ORDER = 2

# IMA 编码器在 mkvoicepack.py 里，直接复用，别写第二份
_spec = importlib.util.spec_from_file_location(
    "mvp", os.path.join(ROOT, "_analysis", "mkvoicepack.py"))
mvp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mvp)


def entries():
    """[(entry_no, offset, length)]，entry_no = int(pzNNNNNN[2:])"""
    size = os.path.getsize(VPK)
    recs = P.read_vtb(VTB)
    out = []
    for k, (vid, off) in enumerate(recs):
        start = 0x40 + off
        end = 0x40 + recs[k + 1][1] if k + 1 < len(recs) else size
        if start >= size or end <= start:
            continue
        try:
            no = int(vid[2:])
        except ValueError:
            continue
        out.append((no, start, end - start))
    return out


def _one(job):
    """worker：解一条 Ogg -> IMA，写临时文件。"""
    import io
    import soundfile as sf

    no, start, ln, dst = job
    if os.path.exists(dst):
        return (no, -1, "skip")
    with open(VPK, "rb") as f:
        f.seek(start)
        blob = f.read(ln)
    ogg = blob[44:]
    if ogg[:4] != b"OggS":
        return (no, 0, "not-ogg")
    try:
        x = sf.SoundFile(io.BytesIO(ogg)).read(dtype="float32", always_2d=False)
    except Exception as e:                                  # noqa: BLE001
        return (no, 0, "decode-fail:%s" % e)
    if x.ndim > 1:
        x = x.mean(axis=1)
    x = np.clip(x, -1.0, 1.0)
    pcm = (x * 32767.0).astype(np.int16)
    adp = mvp.ima_encode(pcm, ORDER)
    with open(dst, "wb") as f:
        f.write(adp)
    return (no, len(adp), "ok")


def stitch(limit=None):
    ents = entries()
    if limit:
        ents = ents[:limit]
    rows = []
    total = 0
    os.makedirs(OUTDIR, exist_ok=True)
    with open(PAK, "wb") as f:
        f.write(b"JPVPAK2\0")
        f.write(struct.pack("<IIII", 2, RATE, ORDER, len(ents)))
        table = f.tell()
        f.write(b"\0" * (12 * len(ents)))
        for no, start, ln in ents:
            path = os.path.join(TMP, "%06d.adp" % no)
            if not os.path.exists(path):
                continue
            data = open(path, "rb").read()
            if not data:
                continue
            rows.append((no, f.tell(), len(data)))
            f.write(data)
            total += len(data)
        f.seek(table)
        for no, off, nb in rows:
            f.write(struct.pack("<I", no))
        for no, off, nb in rows:
            f.write(struct.pack("<I", off))
        for no, off, nb in rows:
            f.write(struct.pack("<I", nb))
        f.seek(0, 2)
    print("写出 %s  条目 %d  %.0f MB" % (PAK, len(rows), total / 1e6))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--procs", type=int, default=8)
    ap.add_argument("--stitch-only", action="store_true")
    a = ap.parse_args()

    os.makedirs(TMP, exist_ok=True)
    if a.stitch_only:
        stitch(a.limit or None)
        return

    ents = entries()
    if a.limit:
        ents = ents[:a.limit]
    jobs = [(no, s, ln, os.path.join(TMP, "%06d.adp" % no)) for no, s, ln in ents]
    print("待编码 %d 条，%d 进程" % (len(jobs), a.procs), flush=True)
    t0 = time.time()
    done = enc = fail = 0
    total = 0
    with ProcessPoolExecutor(max_workers=a.procs) as ex:
        for no, nb, st in ex.map(_one, jobs, chunksize=16):
            done += 1
            if st == "ok":
                enc += 1
                total += nb
            elif st not in ("skip",):
                fail += 1
                if fail <= 5:
                    print("  ! %06d %s" % (no, st), flush=True)
            if done % 500 == 0:
                el = time.time() - t0
                print("  %d/%d  ok=%d  失败=%d  %.0f MB  %.0f 秒"
                      % (done, len(jobs), enc, fail, total / 1e6, el), flush=True)
    print("编码完成 ok=%d 失败=%d 用时 %.0f 秒" % (enc, fail, time.time() - t0), flush=True)
    stitch(a.limit or None)


if __name__ == "__main__":
    main()
