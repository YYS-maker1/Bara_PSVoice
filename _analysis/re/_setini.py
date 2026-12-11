# -*- coding: utf-8 -*-
"""_setini.py - 按字节改 JPVoice.ini 里的一个键（不碰编码，非 UTF-8 注释原样保留）。

用法：
    python _analysis\\re\\_setini.py chara "_analysis\\_test_chvol.chara"
    python _analysis\\re\\_setini.py chara JPVoice.chara
    python _analysis\\re\\_setini.py --show chara
"""
import os
import sys

INI = r"D:\Cyc Rose\Bara_re\JPVoice.ini"


def main():
    args = sys.argv[1:]
    show = False
    if args and args[0] == "--show":
        show = True
        args = args[1:]
    if len(args) < 1:
        raise SystemExit(__doc__)
    key = args[0]
    val = args[1] if len(args) > 1 else None

    with open(INI, "rb") as f:
        raw = f.read()
    lines = raw.split(b"\n")
    kk = key.encode("ascii")
    hits = 0
    out = []
    for ln in lines:
        s = ln.strip()
        if s and not s.startswith(b";") and b"=" in s and s.split(b"=", 1)[0].strip() == kk:
            cur = s.split(b"=", 1)[1].strip()
            hits += 1
            if show:
                print("%s=%s" % (key, cur.decode("ascii", "replace")))
                continue
            if val is None:
                print("%s=%s" % (key, cur.decode("ascii", "replace")))
                continue
            ln = kk + b"=" + val.encode("utf-8")
        out.append(ln)
    if hits == 0:
        raise SystemExit("ini 里没有键 %s" % key)
    if not show and val is not None:
        with open(INI, "wb") as f:
            f.write(b"\n".join(out))
        print("set %s=%s" % (key, val))


main()
