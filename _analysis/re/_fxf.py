"""_fxf.py — 读/改 init2\\*.fxf（文件内容是 cp932 文本做 XOR 0xFF）。

用法：
    python _analysis\\re\\_fxf.py dump config.fxf [关键字]
    python _analysis\\re\\_fxf.py set  config.fxf <键> <新值>
    python _analysis\\re\\_fxf.py restore config.fxf
"""
import os
import shutil
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
INIT = os.path.join(ROOT, "init2")


def load(name):
    p = os.path.join(INIT, name)
    raw = open(p, "rb").read()
    return p, raw, bytes(x ^ 0xFF for x in raw).decode("cp932", "replace")


def save(p, txt):
    open(p, "wb").write(bytes(b ^ 0xFF for b in txt.encode("cp932", "replace")))


def main():
    cmd = sys.argv[1]
    name = sys.argv[2]
    if cmd == "dump":
        _, _, txt = load(name)
        kw = sys.argv[3] if len(sys.argv) > 3 else ""
        for ln in txt.splitlines():
            if kw and kw not in ln:
                continue
            s = ln.strip()
            if s and not s.startswith("#"):
                print(ln)
    elif cmd == "set":
        key, val = sys.argv[3], sys.argv[4]
        p, raw, txt = load(name)
        bak = p + ".bak-fxf"
        if not os.path.exists(bak):
            shutil.copy2(p, bak)
        import re
        pat = re.compile(r"(%s[ \t]+)(\S+)" % re.escape(key))
        m = pat.search(txt)
        if not m:
            raise SystemExit("没找到键 %s" % key)
        print("旧值: %r -> %r" % (m.group(0), m.group(1) + val))
        txt2 = pat.sub(lambda mm: mm.group(1) + val, txt, count=1)
        save(p, txt2)
        p2, _, chk = load(name)
        m2 = pat.search(chk)
        print("写回校验: %r" % (m2.group(0) if m2 else "?"))
    elif cmd == "restore":
        p, _, _ = load(name)
        bak = p + ".bak-fxf"
        if not os.path.exists(bak):
            raise SystemExit("没有备份 %s" % bak)
        shutil.copy2(bak, p)
        print("已还原", p)
    else:
        raise SystemExit("未知子命令")


main()
