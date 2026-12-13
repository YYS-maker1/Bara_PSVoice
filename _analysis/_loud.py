"""_loud.py — P2：把"我们播的补丁语音"和"游戏原生语音"按 RMS 摆一起比。

自播走的是 voices48.pak（48k IMA，增益 db=0 时原样输出）；
原生语音是引擎自己播 cdvaw\\<前缀>.vpk 里的 22.05k Ogg。
两边都解成 16-bit PCM，统一算：
  · RMS(dBFS)                   —— 绝对响度
  · 95 分位峰值（dBFS）          —— 峰值余量
  · 语音段 RMS（去掉首尾 -45dBFS 以下的静音） —— 更接近"听感响度"

用法: python _analysis/_loud.py            # 默认抽样对比
"""
import importlib.util
import io
import os
import struct
import sys

import numpy as np
import soundfile as sf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "_analysis"))
import pz_fix_tail as P                                    # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "mvp", os.path.join(ROOT, "_analysis", "mkvoicepack.py"))
mvp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mvp)

PAK = os.path.join(ROOT, "voices48.pak")


def db(x):
    return 20.0 * np.log10(max(x, 1e-9))


def stats(x, rate):
    """x: float32 -1..1"""
    if len(x) == 0:
        return None
    peak = float(np.percentile(np.abs(x), 99.5))
    rms = float(np.sqrt(np.mean(x ** 2)))
    # 语音段：用 20ms 帧能量找有声音的部分
    hop = max(1, int(rate * 0.02))
    n = len(x) // hop
    if n >= 4:
        fr = x[:n * hop].reshape(n, hop)
        e = np.sqrt(np.mean(fr ** 2, axis=1))
        th = max(e.max() * 0.01, 1e-5)
        voiced = e > th
        seg = fr[voiced]
        vrms = float(np.sqrt(np.mean(seg ** 2))) if seg.size else rms
    else:
        vrms = rms
    return dict(dur=len(x) / rate, rms=db(rms), vdb=db(vrms), peak=db(peak))


def pak_entries():
    with open(PAK, "rb") as f:
        hdr = f.read(24)
        ver, rate, order, n = struct.unpack("<IIII", hdr[8:24])
        tbl = f.read(12 * n)
    ents = list(struct.unpack("<%dI" % n, tbl[:4 * n]))
    offs = list(struct.unpack("<%dI" % n, tbl[4 * n:8 * n]))
    nbs = list(struct.unpack("<%dI" % n, tbl[8 * n:12 * n]))
    return rate, order, dict(zip(ents, zip(offs, nbs)))


def pak_pcm(entry, idx, order, want=6):
    """抽 want 条（以 entry 为起点往后的几条），返回 [(entry, stats)]"""
    out = []
    keys = sorted(idx)
    i = keys.index(entry) if entry in idx else len(keys) // 2
    for e in keys[i:i + want]:
        off, nb = idx[e]
        with open(PAK, "rb") as f:
            f.seek(off)
            adp = f.read(nb)
        pcm = mvp.ima_decode(adp, nsamples=None, order=order).astype(np.float32) / 32768.0
        out.append((e, stats(pcm, 48000)))
    return out


def vpk_ids(prefix):
    vtb = os.path.join(ROOT, "cdvaw", prefix + ".vtb")
    vpk = os.path.join(ROOT, "cdvaw", prefix + ".vpk")
    if not (os.path.exists(vtb) and os.path.exists(vpk)):
        return None
    vt = P.read_vtb(vtb)
    size = os.path.getsize(vpk)
    out = {}
    for k, (vid, off) in enumerate(vt):
        s = 0x40 + off
        e = 0x40 + vt[k + 1][1] if k + 1 < len(vt) else size
        out[vid] = (s, e - s)
    return out


def vpk_pcm(prefix, idx, want=6, stride=None):
    vpk = open(os.path.join(ROOT, "cdvaw", prefix + ".vpk"), "rb")
    ids = sorted(idx)
    step = stride or max(1, len(ids) // want)
    out = []
    for vid in ids[::step]:
        if len(out) >= want:
            break
        s, ln = idx[vid]
        if ln <= 50:                     # vtb 里有的 offset 是 0/越界，跳过
            continue
        vpk.seek(s)
        ogg = vpk.read(ln)[44:]
        try:
            x, sr = sf.read(io.BytesIO(ogg), dtype="float32")
        except Exception as e:                              # noqa: BLE001
            print("  ! %s %s" % (vid, e))
            continue
        if x.ndim > 1:
            x = x.mean(axis=1)
        out.append((vid, stats(np.clip(x, -1, 1), sr)))
    vpk.close()
    return out


def row(name, st):
    print("  %-12s %5.2fs  RMS=%6.1f dBFS  语音段=%6.1f dBFS  峰值=%6.1f dBFS"
          % (name, st["dur"], st["rms"], st["vdb"], st["peak"]))


def main():
    rate, order, idx = pak_entries()
    print("== 我们自己播的（voices48.pak，增益 db=0，条目 314 起 6 条）==")
    pak = pak_pcm(314, idx, order)
    for e, st in pak:
        row("pz%06d" % e, st)

    print("\n== 引擎自己播的原生语音（各包抽 6 条）==")
    nat = []
    for pf in ("ka", "mi", "nr", "ho", "az", "ma", "mt", "sh"):
        ix = vpk_ids(pf)
        if not ix:
            continue
        print(" [%s.vpk]" % pf)
        got = vpk_pcm(pf, ix)
        for vid, st in got:
            row(vid, st)
        nat += [st for _, st in got]

    pv = [st["vdb"] for _, st in pak]
    nv = [st["vdb"] for st in nat]
    print("\n== 汇总（语音段 RMS）==")
    print("  补丁自播 %d 条：中位 %.1f dBFS  范围 %.1f..%.1f"
          % (len(pv), np.median(pv), min(pv), max(pv)))
    if nv:
        print("  原生语音 %d 条：中位 %.1f dBFS  范围 %.1f..%.1f"
              % (len(nv), np.median(nv), min(nv), max(nv)))
        print("  ⇒ 差值（补丁 − 原生）中位 %+.1f dB"
              % (np.median(pv) - np.median(nv)))


if __name__ == "__main__":
    main()
