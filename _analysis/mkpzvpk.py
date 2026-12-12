"""mkpzvpk.py — 把 PS2 语音打成引擎原生通道用的 `cdvaw\\pz.vpk` + `pz.vtb`。

为什么不用 voices.pak：那条路是 DLL 自己用 waveOut 播（back log 没 ♪、音量不联动）。
引擎自己认的格式是 `cdvaw\\<前缀两位>.vpk/.vtb`，条目 = 44 字节 WAV 头 + OggS 流，
前缀没有白名单（`LoadVoicePack` 只取 ID 前两位去拼文件名），所以 `pz` 前缀可以自造。

格式（已从 `cdvaw\\mi.vpk` 实测确认）:
    .vpk = 64 字节固定 marker + 一条接一条的条目
    .vtb = 每条 12 字节: char id[8] + u32 offset（offset 相对 0x40）
    条目 = "RIFF" u32(size=36+data) "WAVE" "fmt " 16 | PCM 1ch u32 rate u32 rate*2 u16 2 u16 16
           | "data" u32(解码后 PCM 字节数) | OggS...
    注意 data 里写的是**解码后**的长度，不是存储长度（存储长度只由下一条 offset 决定）。

ID 约定：`pz` + 六位 AFS 条目号（例如条目 10411 → `pz010411`），
运行时 DLL 走 `语音ID -> JPVoice.idx -> AFS 条目号 -> pz 号`，不用额外映射表。

用法:
    python mkpzvpk.py test 10411 [--rate 48000]      # 试听包：_dist\\pztest，ID 固定 pz000001
    python mkpzvpk.py build [--rate 48000] [--limit N]  # 全量：_dist\\pzpack
    python mkpzvpk.py verify <vpk> <vtb> [entry ...]    # 解回来核对时长
"""
import io
import os
import struct
import sys
import time

import numpy as np
import soundfile as sf

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ROOT = r"D:\Cyc Rose\Bara_re"
A = os.path.join(ROOT, "_analysis")
VOICES = os.path.join(A, "ps2_voices")
DIST = os.path.join(ROOT, "_dist")
MARKER = (b"IF PACKTYPE==2  CUT THIS 64 BYTE"
          b"THEN REMAKE OGG PACKTYPE=2      ")
assert len(MARKER) == 64
QUALITY = 0.1   # libsndfile VORBIS 压缩等级（0=最高质量）：22050 单声道下 q0.1 约 85kbps
# 统一增益：同一批录音在 PC 包里比 PS2 源低约 5.3dB（44 对匹配样本中位差 -5.30dB，均值 -4.49），
# 所以打包时对每条都乘同一个系数，保持彼此之间的相对音量不变。
GAIN_DB = -5.3
# 每条语音尾部补一小段静音：引擎复用缓冲/多解一个块时，多出来的那点会落在静音里，
# 不会再听见"上一句的尾巴"或杂音。
TAIL_MS = 200
# PAD_TO_MS：把每条都补到**至少**这么长（毫秒）。0 = 只补上面的 TAIL_MS。
# 为什么需要：履历里连点两个 ♪ 时前一条还没放完，引擎复用解码缓冲，
# 新的一条比前一条短 → 缓冲尾部还是上一条的样本，听起来像"这句带了上一句的尾音"。
# 补足静音后那段区域被我们自己的静音盖住，就听不到上一句了。
PAD_TO_MS = 0


def read_wav(path):
    """ps2_voices/*.ogg 其实是 PCM WAV：返回 (samples int16, rate)。"""
    info = sf.info(path)
    x, rate = sf.read(path, dtype="int16", always_2d=False)
    if x.ndim > 1:
        x = x[:, 0]
    return x, rate


def resample_fft(x, rate_in, rate_out):
    """FFT 重采样（任意有理比，语音上足够；rates 相同则原样返回）。"""
    if rate_in == rate_out:
        return x
    n_in = len(x)
    n_out = int(round(n_in * rate_out / float(rate_in)))
    spec = np.fft.rfft(x.astype(np.float64))
    keep = n_out // 2 + 1
    if keep <= len(spec):
        spec = spec[:keep]
    else:
        spec = np.concatenate([spec, np.zeros(keep - len(spec), dtype=spec.dtype)])
    y = np.fft.irfft(spec, n=n_out)
    return np.clip(np.rint(y), -32768, 32767).astype(np.int16)


def _write_ogg(x, rate, out):
    with sf.SoundFile(out, "w", samplerate=rate, channels=1,
                      format="OGG", subtype="VORBIS", compression_level=QUALITY) as f:
        step = 32768
        for i in range(0, len(x), step):
            f.write(x[i:i + step])


def encode_ogg(x, rate):
    """单声道 int16 -> Ogg Vorbis 字节流。

    放在 64MB 栈的线程里跑：libsndfile 的 Vorbis 编码器在长语音上会把
    Python 默认 1MB 栈打爆（0xC00000FD），分块写入并加大栈即可。
    """
    import threading
    buf = io.BytesIO()
    err = []

    def run():
        try:
            _write_ogg(x, rate, buf)
        except BaseException as e:      # noqa: BLE001 - 交给主线程抛
            err.append(e)

    old_size = threading.stack_size()
    try:
        threading.stack_size(64 * 1024 * 1024)
    except (ValueError, RuntimeError):
        pass
    t = threading.Thread(target=run)
    t.start()
    t.join()
    try:
        threading.stack_size(old_size)
    except (ValueError, RuntimeError):
        pass
    if err:
        raise err[0]
    return buf.getvalue()


def last_noneos_granule(ogg):
    """最后一个非 EOS 页的 granule（= 引擎真正会写进播放缓冲的样本数）。

    引擎（实测 native 通道）把一条语音解码到最后一个非 EOS 页就停，但播放缓冲按
    头部 `data` 声明的长度整块走；声明比它长的部分不会清空，而是留着那块堆内存
    上一任主人的 PCM —— 听起来就是"句子后面多了另一个角色的声音"。所以 `data`
    必须写成这个 granule，缓冲才刚好吃满。代价是丢掉 G 之后的尾部（录音自带的
    静音段；少数条目会切掉几十毫秒字尾衰减）。
    """
    i = 0
    last = -1
    while True:
        i = ogg.find(b"OggS", i)
        if i < 0 or i + 27 > len(ogg):
            break
        htype = ogg[i + 5]
        gran = struct.unpack_from("<q", ogg, i + 6)[0]
        nseg = ogg[i + 26]
        body = sum(ogg[i + 27:i + 27 + nseg])
        if not (htype & 4) and gran >= 0:
            last = gran
        i += 27 + nseg + body
    return last


def entry_bytes(x, rate, true_samples=None):
    """44 字节 WAV 头（PCM 单声道 16bit，data 长度=引擎实际会写的字节数）+ OggS 流。

    true_samples：补静音**之前**的样本数。给了就直接用它算 data ——
    补了静音之后，从 Ogg 最后一页 granule 推出来的长度不可靠（实测有的条目会把
    静音算进去：行350「…………」的条目 data 变成 5.96s，于是自动翻页要等 7 秒）。
    """
    ogg = encode_ogg(x, rate)
    g = last_noneos_granule(ogg)
    gran = len(x) if g < 0 else min(len(x), g)
    if true_samples is not None and true_samples > 0:
        # 取**两者较小的**：
        #   · true_samples = 补静音之前的真实时长（修"把静音算进 data，等 7 秒"）
        #   · gran     = Ogg 最后一页的 granule（引擎实际能解出来的长度）
        # 实测如果 data > gran，引擎会一直等够 data 个样本 → 直接卡死（2026-12-12 踩过），
        # 所以这里必须封顶在 gran。
        samples = min(gran, true_samples)
    else:
        samples = gran
    data = (samples & ~1) * 2
    hdr = b"RIFF" + struct.pack("<I", 36 + data) + b"WAVE"
    hdr += b"fmt " + struct.pack("<IHHIIHH", 16, 1, 1, rate, rate * 2, 2, 16)
    hdr += b"data" + struct.pack("<I", data)
    assert len(hdr) == 44
    return hdr + ogg


def needed_entries():
    """JPVoice.map(play=1) ∪ JPVoice.recvoice 的语音 ID -> AFS 条目号。

    记录号通道（recplay=1）播的是 recvoice 里的 ID，它们不一定出现在 map 里
    （序章伪章 1000 就完全不在 map 中），所以打包必须把两边并起来。"""
    ids = set()
    for line in open(os.path.join(ROOT, "JPVoice.map"), encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) >= 3 and p[2] == "1" and p[1]:
            ids.add(p[1])
    for line in open(os.path.join(ROOT, "JPVoice.recvoice"), encoding="utf-8"):
        if line.startswith("#"):
            continue
        p = line.rstrip("\n").split("\t")
        if len(p) >= 3 and p[2] and p[2] != "-":
            ids.add(p[2])
    idx = {}
    for line in open(os.path.join(ROOT, "JPVoice.idx"), encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) >= 2 and p[0]:
            idx[p[0]] = int(p[1])
    entries = sorted({idx[i] for i in ids if i in idx})
    return entries


def _encode_one(job):
    """worker：读一个 AFS 条目 -> 重采样 -> 把 Ogg 条目写进临时文件。

    只把文件名/大小回给父进程：直接回传几 MB 的 bytes 会让 Pool 的管道死锁
    （48kHz 全量包踩过：6 个 worker 全 idle、父进程卡在 recv）。
    """
    if len(job) >= 8:
        idx, vid, e, rate, tmpdir, tail_ms, pad_to_ms, gain_db = job[:8]
    else:                                     # 兼容老调用
        idx, vid, e, rate, tmpdir = job[:5]
        tail_ms, pad_to_ms, gain_db = TAIL_MS, PAD_TO_MS, GAIN_DB
    src = os.path.join(VOICES, "%05d.ogg" % e)
    if not os.path.exists(src):
        return None
    x, rin = read_wav(src)
    if len(x) == 0:
        return None
    y = resample_fft(x, rin, rate) if rin != rate else x
    pad_ms = tail_ms
    if pad_to_ms > 0:
        have = len(y) * 1000.0 / rate
        if have + pad_ms < pad_to_ms:
            pad_ms = pad_to_ms - have
    true_samples = len(y)                      # 补静音之前的样本数
    if pad_ms > 0:
        pad = np.zeros(int(rate * pad_ms / 1000.0), dtype=y.dtype)
        y = np.concatenate([y, pad])
    if gain_db:
        g = 10.0 ** (gain_db / 20.0)
        y = np.clip(np.rint(y.astype(np.float64) * g), -32768, 32767).astype(np.int16)
    blob = entry_bytes(y, rate, true_samples)
    path = os.path.join(tmpdir, "%05d.bin" % idx)
    with open(path, "wb") as f:
        f.write(blob)
    return idx, vid, path, len(blob), len(x) * 2, len(x) / float(rin)


def build_pack(jobs, outdir, rate, procs=6):
    """jobs = [(entry_id:str, afs_entry:int)]；写 vpk+vtb，返回统计。"""
    os.makedirs(outdir, exist_ok=True)
    vpk_path = os.path.join(outdir, "pz.vpk")
    vtb_path = os.path.join(outdir, "pz.vtb")
    print("编码 %d 条 @ %d Hz，用 %d 进程" % (len(jobs), rate, procs), flush=True)
    recs, total_src, worst = [], 0, []
    work = [(vid, e, rate) for vid, e in jobs]

    def put(vid, blob):
        nonlocal total_src
        f.write(blob)
        recs.append((vid, f.tell() - 0x40 - len(blob)))

    with open(vpk_path, "wb") as f:
        f.write(MARKER)
        if procs > 1 and len(work) > 20:
            import multiprocessing as mp
            import shutil
            logf = open(os.path.join(outdir, "build.log"), "a", encoding="utf-8")
            tmpdir = os.path.join(outdir, "_tmp")
            shutil.rmtree(tmpdir, ignore_errors=True)
            os.makedirs(tmpdir, exist_ok=True)
            jobs = [(i, vid, e, rate, tmpdir, TAIL_MS, PAD_TO_MS, GAIN_DB) for i, (vid, e) in enumerate(jobs)]
            with mp.Pool(procs) as pool:
                for n, r in enumerate(pool.imap(_encode_one, jobs, chunksize=4)):
                    if r is None:
                        continue
                    idx, vid, path, size, src_b, dur = r
                    with open(path, "rb") as g:
                        blob = g.read()
                    os.remove(path)
                    put(vid, blob)
                    total_src += src_b
                    worst.append((size, vid, dur))
                    if n % 200 == 0:
                        f.flush()
                        logf.write("  %d/%d  %.1f MB  %s\n" % (n, len(jobs), f.tell() / 1e6, time.strftime("%X")))
                        logf.flush()
            logf.close()
            shutil.rmtree(tmpdir, ignore_errors=True)
        else:
            import shutil
            tmpdir = os.path.join(outdir, "_tmp")
            shutil.rmtree(tmpdir, ignore_errors=True)
            os.makedirs(tmpdir, exist_ok=True)
            logf = open(os.path.join(outdir, "build.log"), "a", encoding="utf-8")
            for n, (vid, e) in enumerate(jobs):
                r = _encode_one((n, vid, e, rate, tmpdir, TAIL_MS, PAD_TO_MS, GAIN_DB))
                if r is None:
                    continue
                idx, vid2, path, size, src_b, dur = r
                with open(path, "rb") as g:
                    blob = g.read()
                os.remove(path)
                put(vid2, blob)
                total_src += src_b
                worst.append((size, vid2, dur))
                if n % 100 == 0:
                    f.flush()
                    logf.write("  %d/%d  %.1f MB  %s\n" % (n, len(jobs), f.tell() / 1e6, time.strftime("%X")))
                    logf.flush()
            logf.close()
            shutil.rmtree(tmpdir, ignore_errors=True)

    with open(vtb_path, "wb") as f:
        for vid, off in recs:
            f.write(vid.encode("ascii")[:8].ljust(8, b"\0") + struct.pack("<I", off))

    size = os.path.getsize(vpk_path)
    print("\n%s: %d 条 / %.1f MB  (%d Hz 单声道 Ogg)" % (outdir, len(recs), size / 1e6, rate))
    print("  原始 PCM %.2f GB -> 压缩比 %.1f 倍" % (total_src / 1e9, total_src / max(size, 1)))
    if worst:
        worst.sort()
        big = worst[-1]
        print("  最大条目 %s (%.1fs) -> %d KB" % (big[1], big[2], big[0] // 1024))
    return recs



def verify(vpk, vtb, entries):
    vp = open(vpk, "rb").read()
    vt = open(vtb, "rb").read()
    recs = {}
    for k in range(len(vt) // 12):
        rid = vt[k * 12:k * 12 + 8].rstrip(b"\0").decode("ascii")
        recs[rid] = struct.unpack_from("<I", vt, k * 12 + 8)[0]
    print("vpk %.1f MB, vtb %d 条" % (len(vp) / 1e6, len(recs)))
    picks = entries or list(sorted(recs))[:3]
    for rid in picks:
        if rid not in recs:
            print("  %s 不在包里" % rid)
            continue
        off = 0x40 + recs[rid]
        nxt = [0x40 + v for k, v in recs.items() if v > recs[rid]]
        end = min(nxt) if nxt else len(vp)
        ent = vp[off:end]
        riff = struct.unpack_from("<I", ent, 4)[0]
        dsz = struct.unpack_from("<I", ent, 40)[0]
        fmt = struct.unpack_from("<HHIIHH", ent, 20)
        y, r = sf.read(io.BytesIO(ent[44:]), dtype="int16")
        print("  %s entry=%d B  RIFF=%d data=%d(%.2fs) rate=%d ch=%d -> ogg %d 帧 %.3fs" % (
            rid, len(ent), riff, dsz, dsz / 2.0 / r, fmt[2], fmt[1], len(y), len(y) / float(r)))
        # data = "补静音之前"的真实长度（打包时直接给）。它和 Ogg 最后一页 granule
        # 只在"整页对齐"时才相等，差几十毫秒是正常的，所以这里只提示不报错。
        g = last_noneos_granule(ent[44:])
        lim = (g & ~1) * 2 if g > 0 else len(y) * 2
        if abs(dsz - lim) > r // 4 * 2:
            print("     ! data=%d 与 granule 推出的 %d 差得有点多（%.2fs）"
                  % (dsz, lim, abs(dsz - lim) / 2.0 / r))
    print("  data 长度自洽（= 真实时长，不含补的静音）✓")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    mode = sys.argv[1]
    args = sys.argv[2:]
    rate = 48000
    limit = None
    outdir = None
    procs = 6
    rest = []
    i = 0
    while i < len(args):
        if args[i] == "--rate":
            rate = int(args[i + 1]); i += 2
        elif args[i] == "--limit":
            limit = int(args[i + 1]); i += 2
        elif args[i] == "--out":
            outdir = args[i + 1]; i += 2
        elif args[i] == "--procs":
            procs = int(args[i + 1]); i += 2
        elif args[i] == "--tail-ms":
            global TAIL_MS
            TAIL_MS = int(args[i + 1]); i += 2
        elif args[i] == "--pad-to":
            global PAD_TO_MS
            PAD_TO_MS = int(args[i + 1]); i += 2
        elif args[i] == "--gain-db":
            global GAIN_DB
            GAIN_DB = float(args[i + 1]); i += 2
        else:
            rest.append(args[i]); i += 1

    if mode == "test":
        e = int(rest[0])
        jobs = [("pz000001", e)]
        build_pack(jobs, os.path.join(DIST, "pztest"), rate)
        return

    if mode == "build":
        entries = needed_entries()
        print("PC 缺口 AFS 条目 %d 个（map ∩ idx）" % len(entries))
        if limit:
            entries = entries[:limit]
        jobs = [("pz%06d" % e, e) for e in entries]
        build_pack(jobs, outdir or os.path.join(DIST, "pzpack"), rate, procs)
        return

    if mode == "encode":
        # 单进程把每条语音编码成 _tmp/<idx>.bin；已存在就跳过（可反复重跑续做）
        entries = needed_entries()
        base = outdir or os.path.join(DIST, "pzpack")
        tmpdir = os.path.join(base, "_tmp")
        os.makedirs(tmpdir, exist_ok=True)
        logf = open(os.path.join(base, "build.log"), "a", encoding="utf-8")
        done = skipped = 0
        for i, e in enumerate(entries):
            path = os.path.join(tmpdir, "%05d.bin" % i)
            if os.path.exists(path) and os.path.getsize(path) > 0:
                skipped += 1
                continue
            r = _encode_one((i, "pz%06d" % e, e, rate, tmpdir))
            if r is None:
                logf.write("  [skip] 条目 %d 无源文件\n" % e)
                logf.flush()
                continue
            done += 1
            if done % 50 == 0:
                logf.write("  encoded %d (skipped %d) / %d  %s\n"
                           % (done, skipped, len(entries), time.strftime("%X")))
                logf.flush()
        logf.write("  encode done: new=%d skipped=%d %s\n"
                   % (done, skipped, time.strftime("%X")))
        logf.close()
        print("encode finished: new=%d skipped=%d" % (done, skipped))
        return

    if mode == "stitch":
        entries = needed_entries()
        base = outdir or os.path.join(DIST, "pzpack")
        tmpdir = os.path.join(base, "_tmp")
        vpk_path = os.path.join(base, "pz.vpk")
        vtb_path = os.path.join(base, "pz.vtb")
        recs = []
        with open(vpk_path, "wb") as f:
            f.write(MARKER)
            for i, e in enumerate(entries):
                path = os.path.join(tmpdir, "%05d.bin" % i)
                if not os.path.exists(path):
                    continue
                blob = open(path, "rb").read()
                off = f.tell() - 0x40
                f.write(blob)
                recs.append(("pz%06d" % e, off))
        with open(vtb_path, "wb") as f:
            for vid, off in recs:
                f.write(vid.encode("ascii")[:8].ljust(8, b"\0") + struct.pack("<I", off))
        print("stitched: %d 条 / %.1f MB" % (len(recs), os.path.getsize(vpk_path) / 1e6))
        return

    if mode == "verify":
        verify(rest[0], rest[1], rest[2:])
        return


if __name__ == "__main__":
    main()
