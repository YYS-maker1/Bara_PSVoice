"""_fix_enc.py — 修复被 PowerShell 5.1 按 GBK 读写搞坏的 UTF-8 源文件。

原理：坏文件 = 原始 UTF-8 字节被当成 cp936（GBK）解码得到字符串，再以 UTF-8 写出。
反向：读取 UTF-8 文本 → 按 cp936 编码 → 得到原始字节。

用法：
    python _fix_enc.py <坏文件> [--write]
不给 --write 只做校验并打印统计。
"""
import sys
import unicodedata

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main():
    path = sys.argv[1]
    write = "--write" in sys.argv
    text = open(path, encoding="utf-8", newline="").read()
    if text.startswith("\ufeff"):
        text = text[1:]
        print("去掉 BOM")
    bad = []
    try:
        raw = text.encode("cp936")
    except UnicodeEncodeError as e:
        print("编码失败 at %d: %r" % (e.start, text[max(0, e.start - 40):e.start + 40]))
        return 1
    print("还原后 %d 字节（原 %d 字符）" % (len(raw), len(text)))
    if b"?\x00" in raw:
        pass
    # 检查有没有变成 '?' 的（cp936 里 '?' = 0x3F，出现在非 ASCII 上下文可疑）
    try:
        back = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        print("还原结果不是合法 UTF-8：%s" % e)
        return 1
    print("还原结果可以按 UTF-8 解码 ✓")
    # 统计非 ASCII 字符数
    n = sum(1 for ch in back if ord(ch) > 127)
    print("非 ASCII 字符 %d 个" % n)
    for ch in back[:0]:
        pass
    if write:
        open(path, "wb").write(raw)
        print("已写回 %s" % path)
    return 0


sys.exit(main())
