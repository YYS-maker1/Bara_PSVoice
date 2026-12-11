"""psp_extract_voices.py — 把 PSP `afs02.afs` 的语音全量解成 WAV。

PSP 的语音是 CRI **AHX（MPEG Layer II，40kbps / 22050Hz 单声道）**，少数几条是
普通 ADX 4-bit 44.1kHz（BGM，两分钟以上）。用仓库自带的
`_analysis/tools/vgm/vgmstream-cli.exe` 解；AHX 必须用 `.ahx` 后缀喂它，否则
vgmstream 按 ADX 解析会失败。

输出：`_analysis/psp_voices/<条目号 5 位>.wav`（22.05kHz 单声道 PCM16）。
可反复重跑（已存在的跳过）。

用法: python _analysis/psp_extract_voices.py [起始] [结束]
"""
import os
import shutil
import struct
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"D:\Cyc Rose\Bara_re"
AFS = os.path.join(ROOT, "_analysis", "psp", "afs02.afs")
OUT = os.path.join(ROOT, "_analysis", "psp_voices")
VGM = os.path.join(ROOT, "_analysis", "tools", "vgm", "vgmstream-cli.exe")


def main():
    os.makedirs(OUT, exist_ok=True)
    tmpdir = os.path.join(tempfile.gettempdir(), "psp_ahx")
    os.makedirs(tmpdir, exist_ok=True)

    with open(AFS, "rb") as f:
        f.read(4)
        n = struct.unpack("<I", f.read(4))[0]
        tab = f.read(n * 8)

    lo = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    hi = int(sys.argv[2]) if len(sys.argv) > 2 else n
    hi = min(hi, n)
    print("afs02: %d 条，处理 %d..%d，输出 %s" % (n, lo, hi - 1, OUT), flush=True)

    done = skipped = failed = 0
    with open(AFS, "rb") as f:
        for i in range(lo, hi):
            dst = os.path.join(OUT, "%05d.wav" % i)
            if os.path.exists(dst) and os.path.getsize(dst) > 44:
                skipped += 1
                continue
            off, size = struct.unpack_from("<II", tab, i * 8)
            f.seek(off)
            data = f.read(size)
            if len(data) < 12:
                failed += 1
                continue
            enc = data[4]
            ext = ".ahx" if enc == 0x11 else ".adx"
            src = os.path.join(tmpdir, "e%05d%s" % (i, ext))
            with open(src, "wb") as g:
                g.write(data)
            r = subprocess.run([VGM, "-o", dst, src],
                               capture_output=True, text=True)
            os.remove(src)
            if r.returncode == 0 and os.path.exists(dst) and os.path.getsize(dst) > 44:
                done += 1
            else:
                failed += 1
                msg = (r.stdout + r.stderr).strip().splitlines()
                print("  !! #%d 失败: %s" % (i, msg[-1] if msg else "?"), flush=True)
            if (done + failed) % 500 == 0:
                print("  ...%d/%d 转好 %d 跳过 %d 失败 %d" %
                      (i - lo + 1, hi - lo, done, skipped, failed), flush=True)

    print("\n完成：转好 %d，跳过 %d，失败 %d" % (done, skipped, failed), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
