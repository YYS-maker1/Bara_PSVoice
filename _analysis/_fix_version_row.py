import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
p = r"D:\Cyc Rose\Bara_re\VERSION.md"
s = open(p, encoding="utf-8").read()
bad_start = s.find("| **v1.0.2** |")
bad_end = s.find("\n", bad_start)
row = ("| **v1.0.2** | **2026-12-10** | 接受「音声を続ける」开关：读声音配置对象 "
       "+0x114 的 bit0（× = 每句停），出现新字幕时停掉补丁语音；"
       "ini 新增 `vstop`（-1 跟随 / 0 不停 / 1 总停） |")
s = s[:bad_start] + row + s[bad_end:]
open(p, "w", encoding="utf-8", newline="\n").write(s)
print("fixed")
