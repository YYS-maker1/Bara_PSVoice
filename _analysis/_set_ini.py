"""_set_ini.py — 按字节安全地改 JPVoice.ini（绝不用 PowerShell Set-Content）。

用法：
    python _set_ini.py blid=1 blbtn=0
    python _set_ini.py --show
不存在就用 `--add key=val` 追加到文件末尾。
"""
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
INI = r"D:\Cyc Rose\Bara_re\JPVoice.ini"


def main():
    args = [a for a in sys.argv[1:] if a != "--add"]
    add = "--add" in sys.argv
    if not args or args == ["--show"]:
        for line in open(INI, encoding="utf-8", newline="").read().splitlines():
            if "=" in line and not line.lstrip().startswith(";"):
                print(line)
        return

    s = open(INI, encoding="utf-8", newline="").read()
    for kv in args:
        if "=" not in kv:
            continue
        k, v = kv.split("=", 1)
        pat = re.compile(r"(?m)^(\s*%s\s*=)([^\r\n]*)" % re.escape(k))
        if pat.search(s):
            s = pat.sub(lambda m: m.group(1) + v, s)
            print("set %s=%s" % (k, v))
        elif add:
            if not s.endswith("\n"):
                s += "\n"
            s += "%s=%s\n" % (k, v)
            print("add %s=%s" % (k, v))
        else:
            print("MISS %s（想新增加 --add）" % k)
    open(INI, "w", encoding="utf-8", newline="").write(s)


main()
