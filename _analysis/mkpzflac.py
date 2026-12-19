# -*- coding: utf-8 -*-
"""Build a lossless FLAC voice pack from the original 48k PCM source.

Output format mirrors pz.vpk:
  cdvaw/pzflac.vpk = 64-byte marker + entries (44-byte WAV header + FLAC stream)
  cdvaw/pzflac.vtb = 12 bytes per entry: pzNNNNNN + u32 offset (relative to 0x40)

The PCM processing matches mkpzvpk.py (mono, 48k, -5.3 dB, 200ms tail), so this
pack is the same content as the Ogg pack minus the Ogg lossy generation.
Usage: python _analysis/mkpzflac.py [outdir] [--procs N] [--limit N]
"""
import io
import multiprocessing as mp
import os
import shutil
import struct
import sys
import time

import numpy as np
import soundfile as sf

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
A = os.path.join(ROOT, "_analysis")
sys.path.insert(0, A)
import mkpzvpk as mk  # noqa: E402

MARKER = mk.MARKER
VOICES = mk.VOICES
RATE = 48000
GAIN_DB = mk.GAIN_DB
TAIL_MS = mk.TAIL_MS


def work(job):
    """Read one source PCM entry, apply the same processing, encode to FLAC."""
    idx, entry, tmpdir = job
    src = os.path.join(VOICES, "%05d.ogg" % entry)
    if not os.path.exists(src):
        return None
    x, rin = mk.read_wav(src)
    if len(x) == 0:
        return None
    y = mk.resample_fft(x, rin, RATE) if rin != RATE else x
    true_samples = len(y)
    if TAIL_MS > 0:
        pad = np.zeros(int(RATE * TAIL_MS / 1000.0), dtype=y.dtype)
        y = np.concatenate([y, pad])
    if GAIN_DB:
        g = 10.0 ** (GAIN_DB / 20.0)
        y = np.clip(np.rint(y.astype(np.float64) * g), -32768, 32767).astype(np.int16)
    b = io.BytesIO()
    sf.write(b, y, RATE, format="FLAC", subtype="PCM_16", compression_level=1.0)
    flac = b.getvalue()
    data = (true_samples & ~1) * 2
    hdr = b"RIFF" + struct.pack("<I", 36 + data) + b"WAVE"
    hdr += b"fmt " + struct.pack("<IHHIIHH", 16, 1, 1, RATE, RATE * 2, 2, 16)
    hdr += b"data" + struct.pack("<I", data)
    assert len(hdr) == 44
    path = os.path.join(tmpdir, "%05d.bin" % idx)
    with open(path, "wb") as f:
        f.write(hdr + flac)
    return idx, entry, path, len(hdr) + len(flac), len(y), len(flac)


def main():
    args = sys.argv[1:]
    outdir = os.path.join(ROOT, "_dist", "pzflac")
    procs = 8
    limit = None
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--procs":
            procs = int(args[i + 1]); i += 2
        elif a == "--limit":
            limit = int(args[i + 1]); i += 2
        else:
            outdir = a; i += 1
    os.makedirs(outdir, exist_ok=True)
    tmpdir = os.path.join(outdir, "_tmp")
    shutil.rmtree(tmpdir, ignore_errors=True)
    os.makedirs(tmpdir, exist_ok=True)
    entries = mk.needed_entries()
    if limit:
        entries = entries[:limit]
    print("entries", len(entries), "procs", procs, "out", outdir, flush=True)
    vpk = os.path.join(outdir, "pzflac.vpk")
    vtb = os.path.join(outdir, "pzflac.vtb")
    recs = []
    total = 0
    t0 = time.time()
    with open(vpk, "wb") as f:
        f.write(MARKER)
        jobs = [(n, e, tmpdir) for n, e in enumerate(entries)]
        if procs > 1 and len(jobs) > 20:
            with mp.Pool(procs) as pool:
                it = pool.imap(work, jobs, chunksize=8)
                for n, r in enumerate(it):
                    if r is None:
                        continue
                    idx, entry, path, size, frames, fsz = r
                    with open(path, "rb") as g:
                        blob = g.read()
                    os.remove(path)
                    f.write(blob)
                    recs.append(("pz%06d" % entry, f.tell() - 0x40 - len(blob)))
                    total += size
                    if n % 250 == 0:
                        print("  %d/%d  %.1f MB  %.1fs" % (n, len(jobs), f.tell() / 1e6, time.time() - t0),
                              flush=True)
        else:
            for n, e in enumerate(entries):
                r = work((n, e, tmpdir))
                if r is None:
                    continue
                idx, entry, path, size, frames, fsz = r
                with open(path, "rb") as g:
                    blob = g.read()
                os.remove(path)
                f.write(blob)
                recs.append(("pz%06d" % entry, f.tell() - 0x40 - len(blob)))
                total += size
    with open(vtb, "wb") as f:
        for vid, off in recs:
            f.write(vid.encode("ascii")[:8].ljust(8, b"\0") + struct.pack("<I", off))
    size = os.path.getsize(vpk)
    print("done", len(recs), "entries", "%.1f MB" % (size / 1e6),
          "vpk", vpk, "vtb", vtb, "%.1fs" % (time.time() - t0))
    shutil.rmtree(tmpdir, ignore_errors=True)


if __name__ == "__main__":
    main()
