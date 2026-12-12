"""_mkzip.py — 打发布包（纯 Python，避开系统上 System.IO.Compression 加载失败的问题）。

策略：`.vpk` / `.pak` 本身已经是压缩过的 ogg，用 STORED 直接拷（快且不再膨胀）；
其余文件用 deflate（level 1，够快）。

用法：
    python _analysis\\_mkzip.py <源目录> <目标.zip>
"""
import os
import sys
import time

# `py _analysis\xx.py` 会把 _analysis 放进 sys.path[0]：`import zipfile` 会先撞上
# 本目录的同名模块（实测撞到 grp.py，import 时就打一堆东西）。本脚本不需要本目录模块，
# 先摘掉脚本目录再 import 标准库。
sys.path[:] = [p for p in sys.path
               if os.path.abspath(p or ".") != os.path.dirname(os.path.abspath(__file__))]

import zipfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

STORED = (".vpk", ".pak", ".ogg", ".wav", ".mp3")


def main():
    src, dst = sys.argv[1], sys.argv[2]
    if not os.path.isdir(src):
        raise SystemExit("源目录不存在：%s" % src)
    if os.path.exists(dst):
        os.remove(dst)
    t0 = time.time()
    n = 0
    total = 0
    with zipfile.ZipFile(dst, "w", allowZip64=True) as z:
        for root, dirs, files in os.walk(src):
            dirs.sort()
            for f in sorted(files):
                p = os.path.join(root, f)
                arc = os.path.relpath(p, src).replace(os.sep, "/")
                comp = zipfile.ZIP_STORED if f.lower().endswith(STORED) else zipfile.ZIP_DEFLATED
                zi = zipfile.ZipInfo.from_file(p, arc)
                zi.compress_type = comp
                if comp == zipfile.ZIP_DEFLATED:
                    zi._compresslevel = 1
                with open(p, "rb") as fh, z.open(zi, "w", force_zip64=True) as out:
                    while True:
                        b = fh.read(1 << 22)
                        if not b:
                            break
                        out.write(b)
                n += 1
                total += os.path.getsize(p)
                print("  %-40s %10.1f MB" % (arc, os.path.getsize(p) / 1e6), flush=True)
    sz = os.path.getsize(dst)
    print("zip = %s  (%d 个文件, 源 %.1f MB, 包 %.1f MB, %.1f s)"
          % (dst, n, total / 1e6, sz / 1e6, time.time() - t0))


main()
