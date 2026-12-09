import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
p = r"D:\Cyc Rose\Bara_re\VERSION.md"
s = open(p, encoding="utf-8").read()

s = s.replace("**版本号：`v1.0.3`**", "**版本号：`v1.1.0`**")

i = s.find("| **v1.0.3** |")
e = s.find("\n", i)
row = ("| **v1.1.0** | **2026-12-10** | 首个发布包（zip 覆盖安装）。"
       "「音声を続ける」改为 **ini 固定**（`vstop=1` 每句停 / `0` 不停 / `-1` 跟随游戏）——"
       "因为游戏每次启动会把该设置重置回 ○ 且不落盘。CFGDIFF 诊断范围扩到 CGame 0x2000 并过滤噪声字段 |")
s = s[:e + 1] + row + "\n" + s[e + 1:]
open(p, "w", encoding="utf-8", newline="\n").write(s)
print("ok")
