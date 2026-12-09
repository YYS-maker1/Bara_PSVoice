"""unlock_save.py — 把 sysfile3.sav 里的 CG / 活動写真 解锁位全部点亮。

文件结构（从 section 名与 trailer 反推，已用模板 sysfile3.org 对照验证）：

    每段 = 16 字节段名 + 数据区 + 16 字节 trailer（trailer 与模板完全一致，
    说明只是"段大小 + 段号"这类静态信息，不是校验和，可以放心改数据区）

    CGFLAG     段名 0x09890  数据 0x098A0..0x09D9F  (1280 字节 = 10240 位)
    SCENEFLAG  段名 0x09DB0  数据 0x09DC0..0x0A5BF  (2048 字节 = 16384 位)
    FILMFLAG   段名 0x0A5D0  数据 0x0A5E0..0x0E5DF  (16384 字节 = 131072 位)

按玩家实测：CGFLAG 里正好 4 位被点亮（对应他开着的 4 张 CG），
FILMFLAG 里 6 位被点亮（对应 3 个 活動写真，可能每项占 2 位），
所以这两个就是目标段。

用法:
  python unlock_save.py <源 sysfile3.sav> <输出文件> [--cg] [--film] [--scene]
  不带开关 = CG + FILM 全开
"""
import sys

A = {
    "cg":    (0x098A0, 0x09DA0),
    "scene": (0x09DC0, 0x0A5C0),
    "film":  (0x0A5E0, 0x0E5E0),
}


def main():
    src, dst = sys.argv[1], sys.argv[2]
    want = [k for k in ("cg", "scene", "film") if "--" + k in sys.argv]
    if not want:
        want = ["cg", "film"]

    d = bytearray(open(src, "rb").read())
    for k in want:
        s, e = A[k]
        for i in range(s, e):
            d[i] = 0xFF
        print("  %-6s 0x%05X-0x%05X 全部置 FF (%d 字节)" % (k, s, e - 1, e - s))
    open(dst, "wb").write(bytes(d))
    print("写出", dst, len(d), "字节")


if __name__ == "__main__":
    sys.exit(main())
