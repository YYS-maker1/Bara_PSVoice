"""stitch_pc.py — 把 `_tmp_pc/<src>/*.bin` 拼成引擎能吃的 `<prefix>.vpk` + `.vtb`，并写 manifest。

容器格式（和游戏自带 `cdvaw\\ka.vpk` 一致）：
  0x40 字节固定 banner（"IF PACKTYPE==2  CUT THIS 64 BYTETHEn REMAKE OGG PACKTYPE=2"）
  之后依次是条目（44B WAV 头 + Ogg），`.vtb` = 每条 12 字节: char id[8] + u32 偏移（相对 0x40）

用法:
  python _analysis/stitch_pc.py ps2 pa            # _tmp_pc/ps2 -> cdvaw/pa.vpk + pa.vtb
  python _analysis/stitch_pc.py psp pb
"""
import os
import struct
import sys

import numpy as np
import soundfile as sf

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
BANNER = (b"IF PACKTYPE==2  CUT THIS 64 BYTETHEn REMAKE OGG PACKTYPE=2"
          + b" " * 64)[:64]
assert len(BANNER) == 64
MANIFEST = os.path.join(ROOT, "_dist", "pc_manifest.tsv")


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else "ps2"
    prefix = sys.argv[2] if len(sys.argv) > 2 else "pa"
    assert len(prefix) == 2, "前缀必须是 2 个字符（引擎按 ID 前两位找 vpk）"
    bin_dir = os.path.join(ROOT, "_tmp_pc", src)
    names = sorted(n for n in os.listdir(bin_dir) if n.endswith(".bin"))
    print("%s: %d 条 -> %s.vpk/.vtb" % (src, len(names), prefix), flush=True)

    vpk = os.path.join(ROOT, "cdvaw", prefix + ".vpk")
    vtb = os.path.join(ROOT, "cdvaw", prefix + ".vtb")
    rows = []
    with open(vpk, "wb") as fv, open(vtb, "wb") as ft:
        fv.write(BANNER)
        for n in names:
            blob = open(os.path.join(bin_dir, n), "rb").read()
            entry = int(os.path.splitext(n)[0])
            vid = ("%s%06d" % (prefix, entry)).encode("ascii")
            off = fv.tell() - 0x40
            fv.write(blob)
            ft.write(vid + struct.pack("<I", off))
            data = struct.unpack_from("<I", blob, 40)[0]
            frames = data // 2
            rows.append((prefix, vid.decode(), src, entry, frames, len(blob)))
            if len(rows) % 2000 == 0:
                print("  ...%d/%d" % (len(rows), len(names)), flush=True)

    head = not os.path.exists(MANIFEST)
    with open(MANIFEST, "a", encoding="utf-8") as f:
        if head:
            f.write("pack\tid\tsource\tentry\tframes\tdur_s\tbytes\tkind\n")
        for pack, vid, source, entry, frames, nbytes in rows:
            dur = frames / 22050.0
            kind = "bgm" if dur > 60 else "voice"
            f.write("%s\t%s\t%s\t%d\t%d\t%.3f\t%d\t%s\n" %
                    (pack, vid, source, entry, frames, dur, nbytes, kind))
    print("完成：%s (%.0f MB), %s, manifest 追加 %d 行" %
          (vpk, os.path.getsize(vpk) / 1e6, vtb, len(rows)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
