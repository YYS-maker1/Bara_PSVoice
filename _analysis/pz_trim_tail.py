"""pz_trim_tail.py — 把 pz.vpk 每条 WAV 头里的 `data` 长度改成"引擎真正会写入的长度"。

为什么：引擎播放一条语音时，只把解码到的那部分样本写进 DirectSound 缓冲，但按
`data` 声明的长度整块播放；`data` 比解码长度大的部分留着那块堆内存上一任主人的
PCM（实测：逐样本等于上一条语音的同一段，听起来就是"另一个角色的声音"）。
实测引擎固定在**最后一个非 EOS 的 Ogg 页**的 granule 处停下，所以把 `data` 设成
那个 granule，缓冲刚好被填满，残留就没了。代价是每条丢掉 G 之后的尾部（多数是
录音自带的静音段）。

用法:
  python _analysis/pz_trim_tail.py <pz.vpk> <pz.vtb>            # 只看，不改
  python _analysis/pz_trim_tail.py <pz.vpk> <pz.vtb> --apply    # 原地改（写回滚表）
"""
import os
import struct
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def read_vtb(vtb_path):
    vt = open(vtb_path, "rb").read()
    recs = []
    for k in range(len(vt) // 12):
        rid = vt[k * 12:k * 12 + 8].rstrip(b"\0").decode("ascii", "replace")
        recs.append((rid, struct.unpack_from("<I", vt, k * 12 + 8)[0]))
    recs.sort(key=lambda x: x[1])
    return recs


def last_noneos_granule(ogg):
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


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 1
    vpk, vtb = sys.argv[1], sys.argv[2]
    apply = "--apply" in sys.argv

    recs = read_vtb(vtb)
    offs = [o for _, o in recs]
    vp = open(vpk, "rb").read()
    print("vpk %.1f MB, %d 条, %s" % (len(vp) / 1e6, len(recs), "APPLY" if apply else "DRY-RUN"))

    patch = []           # (file_offset, old, new, rid)
    total_old = total_new = 0
    for rid, o in recs:
        start = 0x40 + o
        nxt = [0x40 + v for v in offs if v > o]
        ent = vp[start:(nxt[0] if nxt else len(vp))]
        p = ent.find(b"OggS")
        if p < 0 or len(ent) < 44:
            continue
        old = struct.unpack_from("<I", ent, 40)[0]
        g = last_noneos_granule(ent[p:])
        if g <= 0:
            continue
        new = (g & ~1) * 2
        total_old += old
        total_new += new
        if 0 < new < old:
            patch.append((start + 40, old, new, rid))

    print("需要修改 %d 条；声明总长 %.1f MB -> %.1f MB（少 %.1f%%）" %
          (len(patch), total_old / 1e6, total_new / 1e6, 100.0 * (1 - total_new / max(total_old, 1))))

    if not apply:
        for off, old, new, rid in patch[:8]:
            print("   %-9s %d -> %d  (%.0f ms)" % (rid, old, new, (old - new) / 2 / 48.0))
        print("（--apply 才会真的写）")
        return 0

    rollback = vpk + ".trimrollback.tsv"
    with open(rollback, "w", encoding="utf-8") as f:
        for off, old, new, rid in patch:
            f.write("%s\t%d\t%d\t%d\n" % (rid, off, old, new))
    with open(vpk, "r+b") as f:
        for i, (off, old, new, rid) in enumerate(patch):
            f.seek(off)
            f.write(struct.pack("<I", new))
            if (i + 1) % 2000 == 0:
                print("  ...%d/%d" % (i + 1, len(patch)), flush=True)
    print("已改写 %d 处；回滚表 %s" % (len(patch), rollback))
    return 0


if __name__ == "__main__":
    sys.exit(main())
