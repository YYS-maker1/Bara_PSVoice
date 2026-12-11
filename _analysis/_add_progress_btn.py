# -*- coding: utf-8 -*-
"""把"履历 ♪ 按钮"这一段写进 PROGRESS.md 的履历回放那一节。"""
import sys

P = r"D:\Cyc Rose\Bara_re\PROGRESS.md"
s = open(P, encoding="utf-8", newline="").read()
if "履历里的 ♪ 按钮（点它就重放这一句）" in s:
    print("already added")
    sys.exit(0)

anchor = "**三个现成的测试存档**"
i = s.index(anchor)
block = """**♪ 按钮（点它就重放这一句，`blbtn=1`）**：引擎只给"脚本里有 voice 指令"的行画 ♪，
我们补的行它不知道，所以自己补一个 ——

- **画**：合成钩子在引擎读文本**之前**调用（`JV_HookCompose` → `JV_OnCompose` → trampoline），
  所以在引擎的文本缓冲行首插一个 ♪（cp932 `81 F4`），引擎自己就把它画在文本最左边
  （说话人名字那一列）。每 47ms 重合成一次 → 每轮都插；插之前看行首有没有（幂等）；
  读的时候先剥掉再喂 `RecProbe`，否则第二轮就认不出。
- **只插本轮第一次出现的那一行**：折行的第二屏（`RECCONT`）不插，否则一句长台词两个 ♪。
  （这里踩过：第二屏单独也能靠 16 字锚窗认上同一条 → 现在 `BlNote` 返回"是否新条目"。）
- **点**：后台线程 10ms 轮询左键（worker 的 40ms 会漏快按），命中框就 `PlayMapped`，
  日志 `BL-CLICK rec=… vid=… at=x,y`。
- **坐标（实机量的）**：客户区文本左上角 = `(a3+14, a4+11)`，行距 24px；
  按钮框 `x∈[a3+2,a3+40]`、`y∈[a4-2,a4+26]`。量法见 `_analysis\\_blrows.ps1`（截图逐行量亮度）。

实机（两章都验过）：序章 `BL-CLICK 16 → AV-PLAY 315`、`BL-CLICK 18 → AV-PLAY 316`；
0106 `BL-CLICK 107/108/110 → AV-PLAY 6985/432/433`。剧情画面和正文没有多出任何 ♪。

跟原生 ♪ 的差别：原生是引擎画在固定列（`x≈78`）的粉色音符，我们这个是白色的文本 ♪、
贴在这一行文本最左边（`x≈110`），所以那一行正文会整体右移一个字。

"""
s = s[:i] + block + s[i:]
open(P, "w", encoding="utf-8", newline="").write(s)
print("added")
