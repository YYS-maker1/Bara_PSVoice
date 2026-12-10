"""pz.vpk 尾页修补：让引擎把最后一页的音频也解码出来。

## 为什么能修

`PROGRESS.md` §0.2：引擎只解码到**最后一个非 EOS 页**，而播放缓冲按 WAV 头里
`data` 声明的 PCM 长度整块走。当年的对策是把 `data` 缩到"最后一个非 EOS 页的
granule"，于是缓冲刚好吃满、不再串出上一条语音 —— 代价是**最后一页的音频整页被丢**。

但 `pz.vpk` 里每条的 Ogg **载荷本身是完整的**（当年只动了 44 字节头），
所以可以在字节层面救回来，**不用重新编码**：

* `b2`：把最后一页的 EOS 标志抹掉 → 它变成非 EOS 页，引擎就会解到它。
  **尺寸完全不变**，`pz.vtb` 也不用动，可以原地打。
* `b1`：在流尾追加一个 0 段的空 EOS 页 → 音频全落在非 EOS 页里，
  而且流仍然有合法的结束标志。每条 +28 字节，vpk 要重建、vtb 偏移要重算。

两种都只改 `data` 字段和最后一页的标志位（+CRC），**不动任何音频样本**。

## 用法

    # 只读审计：记录现在丢了多少音频（不改任何文件）
    python _analysis/pz_fix_tail.py audit cdvaw\\pz.vpk cdvaw\\pz.vtb

    # 生成修好的包（推荐先写到临时目录，确认能播再换）
    python _analysis/pz_fix_tail.py b2 cdvaw\\pz.vpk out\\pz.vpk --vtb cdvaw\\pz.vtb
    python _analysis/pz_fix_tail.py b1 cdvaw\\pz.vpk out\\pz.vpk --vtb cdvaw\\pz.vtb

    # 校验产物
    python _analysis/pz_fix_tail.py verify out\\pz.vpk cdvaw\\pz.vtb
"""
import os
import struct
import sys

BANNER = 0x40
HEAD = 44


# ---------------------------------------------------------------- Ogg 小工具
_CRC_TABLE = None


def _crc_table():
    global _CRC_TABLE
    if _CRC_TABLE is not None:
        return _CRC_TABLE
    t = []
    for i in range(256):
        r = i << 24
        for _ in range(8):
            r = ((r << 1) ^ 0x04C11DB7) & 0xFFFFFFFF if r & 0x80000000 else (r << 1) & 0xFFFFFFFF
        t.append(r)
    _CRC_TABLE = t
    return t


def ogg_crc(buf):
    t = _crc_table()
    crc = 0
    for b in buf:
        crc = ((crc << 8) & 0xFFFFFFFF) ^ t[((crc >> 24) & 0xFF) ^ b]
    return crc


def parse_pages(ogg):
    out = []
    i = 0
    while True:
        i = ogg.find(b"OggS", i)
        if i < 0 or i + 27 > len(ogg):
            break
        htype = ogg[i + 5]
        gran = struct.unpack_from("<q", ogg, i + 6)[0]
        serial, seq = struct.unpack_from("<II", ogg, i + 14)
        nseg = ogg[i + 26]
        if i + 27 + nseg > len(ogg):
            break
        body = sum(ogg[i + 27:i + 27 + nseg])
        size = 27 + nseg + body
        out.append(dict(off=i, htype=htype, granule=gran, serial=serial,
                        seq=seq, nseg=nseg, size=size))
        i += size
    return out


def last_noneos_granule(ogg):
    last = -1
    for p in parse_pages(ogg):
        if not (p["htype"] & 0x04) and p["granule"] >= 0:
            last = p["granule"]
    return last


def _rewrite_page(out, page, htype=None):
    """就地改一页的 header_type 并重算 CRC（out 是 bytearray）。"""
    off = page["off"]
    if htype is not None:
        out[off + 5] = htype
    blk = bytes(out[off:off + page["size"]])
    blk = blk[:22] + b"\0\0\0\0" + blk[26:]
    struct.pack_into("<I", out, off + 22, ogg_crc(blk))


def _empty_eos_page(serial, seq, granule):
    hdr = bytearray()
    hdr += b"OggS"
    hdr += bytes([0, 0x04])
    hdr += struct.pack("<q", granule)
    hdr += struct.pack("<I", serial)
    hdr += struct.pack("<I", seq)
    hdr += b"\0\0\0\0"
    hdr += bytes([0])
    struct.pack_into("<I", hdr, 22, ogg_crc(bytes(hdr)))
    return bytes(hdr)


# ---------------------------------------------------------------- vtb / vpk
def read_vtb(path):
    raw = open(path, "rb").read()
    recs = []
    for i in range(0, len(raw) - 11, 12):
        vid = raw[i:i + 8].split(b"\0")[0].decode("ascii", "replace")
        off = struct.unpack_from("<I", raw, i + 8)[0]
        recs.append((vid, off))
    recs.sort(key=lambda r: r[1])
    return recs


def entry(blob):
    """-> (header bytes, ogg bytes)"""
    return blob[:HEAD], blob[HEAD:]


def entry_total(ogg):
    """这条语音真正的总样本数 = 最后一页的 granule（不管它带不带 EOS）。"""
    pages = parse_pages(ogg)
    for p in reversed(pages):
        if p["granule"] >= 0:
            return p["granule"], p
    return -1, None


def iter_entries(vpk_path, vtb_path):
    size = os.path.getsize(vpk_path)
    recs = read_vtb(vtb_path)
    with open(vpk_path, "rb") as f:
        for k, (vid, off) in enumerate(recs):
            start = BANNER + off
            end = BANNER + recs[k + 1][1] if k + 1 < len(recs) else size
            if start >= size or end <= start:
                continue
            f.seek(start)
            yield vid, f.read(end - start)


# ---------------------------------------------------------------- 命令
def audit(vpk, vtb):
    miss = 0
    n = 0
    lost_ms = []
    for vid, blob in iter_entries(vpk, vtb):
        h, ogg = entry(blob)
        if not ogg[:4] == b"OggS":
            miss += 1
            continue
        n += 1
        rate = struct.unpack_from("<I", h, 24)[0] or 22050
        dsz = struct.unpack_from("<I", h, 40)[0]
        g = last_noneos_granule(ogg)
        total, lastp = entry_total(ogg)
        lost = (total - g) if (g >= 0 and total > g) else 0
        lost_ms.append(lost * 1000.0 / rate)
        if n <= 3:
            print("  %s rate=%d data=%d G=%d total=%d 丢=%d 样本(%.0fms) 末页EOS=%s"
                  % (vid, rate, dsz, g, total, lost, lost * 1000.0 / rate,
                     bool(lastp["htype"] & 0x04) if lastp else "?"))
    if not lost_ms:
        print("没有条目")
        return
    lost_ms.sort()
    print("条目 %d（非 Ogg %d）" % (n, miss))
    print("最后一页被丢的音频：中位 %.0fms  p90 %.0fms  最大 %.0fms  合计 %.0f 秒"
          % (lost_ms[len(lost_ms) // 2], lost_ms[int(len(lost_ms) * 0.9)],
             lost_ms[-1], sum(lost_ms) / 1000.0))


def patch(mode, vpk, out, vtb):
    recs = read_vtb(vtb)
    size = os.path.getsize(vpk)
    changed = 0
    total_lost = 0.0
    with open(vpk, "rb") as fi, open(out, "wb") as fo:
        # banner
        fi.seek(0)
        fo.write(fi.read(BANNER))
        new_offs = []
        for k, (vid, off) in enumerate(recs):
            start = BANNER + off
            end = BANNER + recs[k + 1][1] if k + 1 < len(recs) else size
            fi.seek(start)
            blob = bytearray(fi.read(max(0, end - start)))
            if len(blob) > HEAD and blob[HEAD:HEAD + 4] == b"OggS":
                # ⚠ 页偏移是相对 Ogg 流算的，而 blob 前面还有 44 字节 WAV 头：
                #    必须拆开处理再拼回去，否则会改到 WAV 头里（踩过）。
                hdr = bytearray(blob[:HEAD])
                ogg = bytearray(blob[HEAD:])
                total, lastp = entry_total(bytes(ogg))
                g = last_noneos_granule(bytes(ogg))
                rate = struct.unpack_from("<I", hdr, 24)[0] or 22050
                if total > 0:
                    total_lost += max(0, total - g) / float(rate)
                    data = (total & ~1) * 2
                    struct.pack_into("<I", hdr, 4, 36 + data)
                    struct.pack_into("<I", hdr, 40, data)
                    if lastp and (lastp["htype"] & 0x04):
                        _rewrite_page(ogg, lastp, lastp["htype"] & ~0x04)
                    if mode == "b1":
                        ogg += _empty_eos_page(lastp["serial"], lastp["seq"] + 1,
                                               lastp["granule"])
                    changed += 1
                blob = hdr + ogg
            new_offs.append(fo.tell() - BANNER)
            fo.write(blob)
        # 顺序被打乱过就按新偏移重写 vtb
        new_offs_by_id = {vid: o for (vid, _), o in zip(recs, new_offs)}
        fo2 = out + ".vtb"
        with open(fo2, "wb") as fv:
            for vid, _ in recs:
                fv.write(vid.encode("ascii")[:8].ljust(8, b"\0")
                         + struct.pack("<I", new_offs_by_id[vid]))
    print("patched %s -> %s  条目 %d  改动 %d  救回 %.1f 秒音频"
          % (vpk, out, len(recs), changed, total_lost))
    print("同时写出 %s（偏移已按新尺寸重算）" % fo2)
    print("装上：把这两个文件改名为 pz.vpk / pz.vtb 放进 cdvaw\\")


def verify(vpk, vtb):
    bad = 0
    n = 0
    for vid, blob in iter_entries(vpk, vtb):
        h, ogg = entry(blob)
        if ogg[:4] != b"OggS":
            continue
        n += 1
        dsz = struct.unpack_from("<I", h, 40)[0]
        total, lastp = entry_total(ogg)
        g = last_noneos_granule(ogg)
        # 正确状态：data 声明 = 总样本数，且引擎会解码到总样本数。
        # 末页可以带 EOS（b1 的空页）也可以不带（b2），但带 EOS 的那页不能装音频。
        # data 用 samples & ~1 取偶（16bit 单声道字节数必须为偶数），允许差 2 字节
        ok = abs(dsz - total * 2) <= 2 and (g == total)
        if ok and (lastp["htype"] & 0x04) and lastp["nseg"] != 0:
            ok = False
        if not ok:
            bad += 1
            if bad <= 3:
                print("  x %s data=%d total=%d*2=%d G=%d 末页EOS=%s 末页段数=%d"
                      % (vid, dsz, total, total * 2, g,
                         bool(lastp["htype"] & 0x04), lastp["nseg"]))
    print("校验 %d 条，异常 %d 条" % (n, bad))


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    mode = sys.argv[1]
    args = sys.argv[2:]
    vtb = None
    if "--vtb" in args:
        i = args.index("--vtb")
        vtb = args[i + 1]
        del args[i:i + 2]
    if mode == "audit":
        audit(args[0], vtb or (args[1] if len(args) > 1
                               else os.path.join(os.path.dirname(args[0]), "pz.vtb")))
        return 0
    if mode in ("b1", "b2"):
        patch(mode, args[0], args[1], vtb or os.path.join(os.path.dirname(args[0]), "pz.vtb"))
        return 0
    if mode == "verify":
        verify(args[0], args[1])
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main())
