# -*- coding: utf-8 -*-
"""repack_trim.py — 重打 cdvaw\\pz.vpk，修"流比 data 长"的越界问题。

背景（2026-12-13 深夜量的）：
  · 旧包 10,048 条里有 4,989 条（49.7%）的 Ogg 流比 WAV 头 `data` 长，
    中位多 15%、p90 多 76%、最坏多 6.8 倍；
  · 引擎按 `data` 分配 DS 缓冲、却把整条流解进去 → 多出来的那段（别的台词的音频）
    绕圈写回缓冲 → 用户听到"新句尾巴里冒出另一句的片段"（短句最明显）；
  · 旧包的 `data` 本身**是对的**（= 每句真实时长，来自当初的时长表），
    错的是"编码的流比 data 长"（源文件里带了后面几句的录音 + 200ms 尾巴）。

所以重打规则：
  1. `data`（旧包里的值）= 这一句的真实时长 → 作为截断目标；
  2. 源音频重采样后**截到该长度**（源比它短就原样保留）；
  3. 施加和上次一样的统一增益 GAIN_DB（-5.3dB，保持条与条之间的相对音量）；
  4. 新头部 `data` = 截断后 PCM 的精确字节数 → **data == 流解码长度**，
     引擎写多少放多少，不再越界、也不会带出别的句子。
  5. 源文件缺失的条目：从旧包原样搬过来（保持可用）。

用法：
    python _analysis/repack_trim.py            # 全量（可反复重跑，已编码的会跳过）
    python _analysis/repack_trim.py --procs 8
"""
import io
import os
import struct
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mkpzvpk as M

ROOT = r"D:\Cyc Rose\Bara_re"
VPK = os.path.join(ROOT, "cdvaw", "pz.vpk")
VTB = os.path.join(ROOT, "cdvaw", "pz.vtb")
OUT = os.path.join(ROOT, "_dist", "pztrim")
TMP = os.path.join(OUT, "_tmp")
RATE = 48000


def read_entries():
    """[(vid, off, end, data_bytes)]，按 offset 排序（和 _pz_extract.py 一致）。"""
    vtb = open(VTB, "rb").read()
    recs = []
    for i in range(0, len(vtb) - 11, 12):
        rid = vtb[i:i + 8].rstrip(b"\x00").decode("ascii", "replace")
        off = struct.unpack_from("<I", vtb, i + 8)[0]
        recs.append([rid, off])
    recs.sort(key=lambda r: r[1])
    size = os.path.getsize(VPK)
    out = []
    f = open(VPK, "rb")
    for k, (rid, off) in enumerate(recs):
        end = recs[k + 1][1] if k + 1 < len(recs) else size - 0x40
        f.seek(0x40 + off)
        hdr = f.read(44)
        data = struct.unpack_from("<I", hdr, 40)[0] if hdr[36:40] == b"data" else 0
        out.append((rid, off, end, data))
    f.close()
    return out


def entry_num(vid):
    return int(vid[2:])


def enc_one(job):
    """返回 (vid, ok/why)。已存在则跳过。"""
    vid, e, off, end, data_bytes, procs_tag = job
    path = os.path.join(TMP, "%06d.bin" % e)
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return (vid, "skip")
    src = os.path.join(M.VOICES, "%05d.ogg" % e)
    if not os.path.exists(src):
        return (vid, "nosrc")
    try:
        import numpy as np
        x, rin = M.read_wav(src)
        if len(x) == 0:
            return (vid, "empty")
        y = M.resample_fft(x, rin, RATE) if rin != RATE else x
        target = data_bytes // 2
        if target <= 0:
            return (vid, "nodata")
        if len(y) > target:
            y = y[:target]                      # 截到"这一句的真实时长"
        g = 10.0 ** (M.GAIN_DB / 20.0)           # 和上一次打包同样的统一增益（实测旧包就是 -5.26dB）
        y = np.clip(np.rint(y.astype(np.float64) * g), -32768, 32767).astype(np.int16)
        ogg = M.encode_ogg(y, RATE)
        data = (len(y) & ~1) * 2                 # data == 流解码长度
        hdr = b"RIFF" + struct.pack("<I", 36 + data) + b"WAVE"
        hdr += b"fmt " + struct.pack("<IHHIIHH", 16, 1, 1, RATE, RATE * 2, 2, 16)
        hdr += b"data" + struct.pack("<I", data)
        assert len(hdr) == 44
        tmp = path + ".part"
        with open(tmp, "wb") as f:
            f.write(hdr + ogg)
        os.replace(tmp, path)
        return (vid, "ok")
    except Exception as ex:
        return (vid, "err:%s" % ex)


def main():
    procs = 8
    if "--procs" in sys.argv:
        procs = int(sys.argv[sys.argv.index("--procs") + 1])
    os.makedirs(TMP, exist_ok=True)
    ents = read_entries()
    print("旧包条目 %d" % len(ents), flush=True)
    jobs = [(vid, entry_num(vid), off, end, data, 0) for vid, off, end, data in ents]
    log = io.open(os.path.join(OUT, "build.log"), "a", encoding="utf-8")
    t0 = time.time()
    stats = {"ok": 0, "skip": 0, "nosrc": 0, "empty": 0, "nodata": 0, "err": 0}
    from multiprocessing import Pool
    with Pool(procs) as pool:
        for i, (vid, why) in enumerate(pool.imap_unordered(enc_one, jobs, chunksize=8)):
            k = why if why in stats else "err"
            stats[k] += 1
            if i % 500 == 0:
                msg = "  %d/%d  %s  %.0fs  %s" % (i, len(jobs), stats, time.time() - t0, time.strftime("%X"))
                print(msg, flush=True)
                log.write(msg + "\n")
                log.flush()
    log.write("encode done %s %s\n" % (stats, time.strftime("%X")))
    log.close()
    print("encode done", stats, flush=True)

    # stitch：顺序沿用旧包，缺源的从旧包原样拷
    np = os.path.join(OUT, "pz.vpk")
    nt = os.path.join(OUT, "pz.vtb")
    old = open(VPK, "rb")
    recs = []
    with open(np, "wb") as f:
        f.write(M.MARKER)
        for vid, off, end, data in ents:
            e = entry_num(vid)
            p = os.path.join(TMP, "%06d.bin" % e)
            if os.path.exists(p) and os.path.getsize(p) > 0:
                blob = open(p, "rb").read()
            else:
                old.seek(0x40 + off)
                blob = old.read(end - off)
            o = f.tell() - 0x40
            f.write(blob)
            recs.append((vid, o))
    old.close()
    with open(nt, "wb") as f:
        for vid, o in recs:
            f.write(vid.encode("ascii")[:8].ljust(8, b"\0") + struct.pack("<I", o))
    print("stitched %d 条 / %.1f MB -> %s" % (len(recs), os.path.getsize(np) / 1e6, np), flush=True)


if __name__ == "__main__":
    main()
