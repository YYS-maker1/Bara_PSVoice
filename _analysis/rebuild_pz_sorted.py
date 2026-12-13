r"""rebuild_pz_sorted.py — 把 cdvaw\pz.vpk / pz.vtb 按「语音 ID 升序」重排一遍。

为什么必须重排：2026-12-13 给序章补 32 条语音时是**追加**到包尾的，
结果 `.vtb` 里 ID 不再是升序（前 10,048 条升序，追加的 32 条在最后）。
游戏的语音包查表如果是**二分查找**（现有条目抽样 200/200 都能二分查到，
追加的 32/32 都查不到），那这 32 条就等于不存在 —— 点了没声音。

做法：按 id 升序，把每条**原始字节**依次写进新包（offset 因此也升序），
重建 vtb。内容字节一个不改，只是顺序变。

用法：
    python _analysis\rebuild_pz_sorted.py --dry       # 只算，不写
    python _analysis\rebuild_pz_sorted.py            # 写 _tmp\pz_sorted\，验证通过后自己替换
"""
import hashlib
import io
import os
import shutil
import struct
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"D:\Cyc Rose\Bara_re"
VPK = os.path.join(ROOT, "cdvaw", "pz.vpk")
VTB = os.path.join(ROOT, "cdvaw", "pz.vtb")
TMP = os.path.join(ROOT, "_tmp", "pz_sorted")
MARK = 0x40


def read_vtb(p):
    d = io.open(p, "rb").read()
    out = []
    for i in range(len(d) // 12):
        rid = d[i * 12:i * 12 + 8].rstrip(b"\x00").decode("latin1")
        off = struct.unpack_from("<I", d, i * 12 + 8)[0]
        out.append((rid, off))
    return out


def main():
    dry = "--dry" in sys.argv
    recs = read_vtb(VTB)
    total = os.path.getsize(VPK)
    print("现有 %d 条，vpk %d 字节" % (len(recs), total))
    srt = sorted(recs, key=lambda x: x[0])
    moved = sum(1 for a, b in zip(recs, srt) if a[0] != b[0])
    print("按 ID 升序重排：位置变化的条目 %d / %d" % (moved, len(recs)))
    if dry:
        return 0

    os.makedirs(TMP, exist_ok=True)
    nvp = os.path.join(TMP, "pz.vpk")
    nvtb = os.path.join(TMP, "pz.vtb")
    # 旧包每条的长度 = 下一个 offset - 本 offset（最后一条到文件尾）
    by_off = sorted(recs, key=lambda x: x[1])
    nxt = {}
    for i, (rid, off) in enumerate(by_off):
        end = by_off[i + 1][1] if i + 1 < len(by_off) else total - MARK
        nxt[rid] = (off, end - off)

    src = open(VPK, "rb")
    new = open(nvp, "wb")
    src.seek(0)
    new.write(src.read(MARK))                      # 64 字节固定 marker
    out = []
    pos = 0
    written = 0
    for rid, _ in srt:
        off, ln = nxt[rid]
        src.seek(MARK + off)
        blob = src.read(ln)
        if len(blob) != ln:
            raise SystemExit("读 %s 失败（%d/%d）" % (rid, len(blob), ln))
        new.write(blob)
        out.append((rid, pos))
        pos += ln
        written += 1
    new.close()
    src.close()

    vtb = b"".join(r.encode("ascii")[:8].ljust(8, b"\x00") + struct.pack("<I", o) for r, o in out)
    io.open(nvtb, "wb").write(vtb)
    print("写出 %s（%d 字节）/ %s（%d 条）" % (nvp, os.path.getsize(nvp), nvtb, len(out)))

    # ---- 验证 ----
    bad = 0
    s2 = open(VPK, "rb")
    n2 = open(nvp, "rb")
    for rid, o in out:
        s2.seek(MARK + nxt[rid][0])
        n2.seek(MARK + o)
        a = s2.read(nxt[rid][1])
        b = n2.read(nxt[rid][1])
        if a != b:
            bad += 1
            print("  !! %s 内容不一致" % rid)
    s2.close()
    n2.close()
    ids = [r for r, _ in out]
    offs = [o for _, o in out]
    print("逐条比对：%d 条不一致" % bad)
    print("ID 升序: %s   offset 升序: %s" % (ids == sorted(ids), offs == sorted(offs)))
    print("新包大小 == 旧包大小: %s" % (os.path.getsize(nvp) == total))
    if bad or ids != sorted(ids) or offs != sorted(offs) or os.path.getsize(nvp) != total:
        raise SystemExit("验证没过，不替换")
    print("验证通过。替换请加 --install（游戏必须先关掉）")
    if "--install" in sys.argv:
        shutil.copy2(VPK, VPK + ".bak-presort")
        shutil.copy2(VTB, VTB + ".bak-presort")
        shutil.copy2(nvp, VPK)
        shutil.copy2(nvtb, VTB)
        print("已替换 %s / %s（备份 *.bak-presort）" % (VPK, VTB))
    return 0


if __name__ == "__main__":
    sys.exit(main())
