"""encode_all.py — 把所有条目无条件编成"PC 格式"的单条 bin。

PC 格式（与游戏自带 `cdvaw\\ka.vpk` / `mi.vpk` 等逐字段一致）：
  44 字节 WAV 头: RIFF(36+data) WAVE "fmt " 16 | PCM tag=1 ch=1 22050Hz
                  byte rate=44100 block=2 bits=16 | "data" + data
  data = 解码帧数 * 2（PC 包就是这么写的；注意它比"引擎实际写入长度"长，
         装进 pz.vpk 前要过一遍 pz_trim_tail.py，否则会有尾音残留）
  后面紧跟 Ogg Vorbis 流（单声道 22050Hz）

来源：
  ps2 : _analysis/ps2_voices/<条目号>.ogg（其实是 48k PCM WAV）
  psp : _analysis/psp_voices/<条目号>.wav（vgmstream 解出来的 22050 PCM）

输出：_tmp_pc/<src>/<条目号>.bin（可反复重跑，已存在的跳过）

用法: python _analysis/encode_all.py ps2|psp [起始] [结束]
"""
import multiprocessing as mp
import os
import struct
import sys

import numpy as np
import soundfile as sf

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
sys.path.insert(0, os.path.join(ROOT, "_analysis"))
import mkpzvpk as M          # noqa: E402  复用 read_wav / resample_fft / encode_ogg

RATE = 22050
SRC = {
    "ps2": os.path.join(ROOT, "_analysis", "ps2_voices"),
    "psp": os.path.join(ROOT, "_analysis", "psp_voices"),
}
OUT = os.path.join(ROOT, "_tmp_pc")


def entry_pc(x, rate):
    x = M.resample_fft(x, rate, RATE)
    ogg = M.encode_ogg(x, RATE)
    data = len(x) * 2
    hdr = b"RIFF" + struct.pack("<I", 36 + data) + b"WAVE"
    hdr += b"fmt " + struct.pack("<IHHIIHH", 16, 1, 1, RATE, RATE * 2, 2, 16)
    hdr += b"data" + struct.pack("<I", data)
    assert len(hdr) == 44
    return hdr + ogg


def work(job):
    src, dst = job
    try:
        x, rate = M.read_wav(src)
        if len(x) == 0:
            return (src, 0, "empty")
        blob = entry_pc(x, rate)
        tmp = dst + ".tmp"
        with open(tmp, "wb") as f:
            f.write(blob)
        os.replace(tmp, dst)
        return (src, len(blob), "%dHz %.2fs" % (rate, len(x) / float(rate)))
    except Exception as e:                       # noqa: BLE001
        return (src, -1, "%s: %s" % (type(e).__name__, e))


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "ps2"
    src_dir = SRC[which]
    out_dir = os.path.join(OUT, which)
    os.makedirs(out_dir, exist_ok=True)

    names = sorted(n for n in os.listdir(src_dir) if n.lower().endswith((".ogg", ".wav")))
    if len(sys.argv) > 3:
        lo, hi = int(sys.argv[2]), int(sys.argv[3])
        names = names[lo:hi]
    jobs = []
    for n in names:
        stem = os.path.splitext(n)[0]
        dst = os.path.join(out_dir, stem + ".bin")
        if os.path.exists(dst) and os.path.getsize(dst) > 44:
            continue
        jobs.append((os.path.join(src_dir, n), dst))
    print("%s: 源 %d 个文件，待编 %d 条 -> %s" % (which, len(names), len(jobs), out_dir), flush=True)
    if not jobs:
        return 0

    done = fail = 0
    with mp.Pool(6) as pool:
        for i, (src, size, info) in enumerate(pool.imap_unordered(work, jobs, chunksize=8), 1):
            if size >= 0:
                done += 1
            else:
                fail += 1
                if fail <= 10:
                    print("  !! %s -> %s" % (os.path.basename(src), info), flush=True)
            if i % 500 == 0:
                print("  ...%d/%d 好 %d 坏 %d" % (i, len(jobs), done, fail), flush=True)
    print("完成：好 %d 坏 %d" % (done, fail), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
