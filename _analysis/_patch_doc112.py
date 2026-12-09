import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# 安装说明：改版本号 + vstop 默认值描述
p = r"D:\Cyc Rose\Bara_re\发布\v1.1.2\安装说明.md"
s = open(p, encoding="utf-8").read()
s = s.replace("语音补丁 v1.1.1", "语音补丁 v1.1.2")
s = s.replace(
    "vstop=1         ; 1 = 点下一句就停掉上一句的补丁语音（推荐）",
    "vstop=0         ; 0 = 让补丁语音一直播完（默认）",
)
s = s.replace(
    "                ; 0 = 让它一直播完",
    "                ; 1 = 点下一句就停掉上一句",
)
s = s.replace(
    "> **为什么 `vstop` 不推荐设成 `-1`**",
    "> **为什么 `vstop` 默认是 0（播完）**：游戏每次启动约 2 秒会把「音声を続ける」重置回 ○，\n"
    "> 跟随它等于这功能时灵时不灵，所以干脆在 ini 里写死。\n"
    "> 想要\"点下一句就停\"，把 `vstop` 改成 **1** 即可。\n"
    ">\n"
    "> **另一个取值 `-1` 不推荐**",
)
open(p, "w", encoding="utf-8", newline="\n").write(s)

# VERSION.md
p2 = r"D:\Cyc Rose\Bara_re\VERSION.md"
v = open(p2, encoding="utf-8").read()
v = v.replace("**版本号：`v1.1.1`**", "**版本号：`v1.1.2`**")
i = v.find("| **v1.1.1** |")
e = v.find("\n", i)
row = ("| **v1.1.2** | **2026-12-10** | 默认改为 `vstop=0`（补丁语音**播完为止**，"
       "不再每句打断）；想要\"点下一句就停\"把它改成 1 |")
v = v[:e + 1] + row + "\n" + v[e + 1:]
open(p2, "w", encoding="utf-8", newline="\n").write(v)
print("docs updated")
