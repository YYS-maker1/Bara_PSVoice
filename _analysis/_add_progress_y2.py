# -*- coding: utf-8 -*-
"""往 PROGRESS.md 的履历回放那一节补上"正章实测 + BL-OUT 修好"的记录。"""
import sys

P = r"D:\Cyc Rose\Bara_re\PROGRESS.md"
s = open(P, encoding="utf-8", newline="").read()
if "正章实测（0106 夜歩く・弐）" in s:
    print("already added")
    sys.exit(0)

anchor = "**细节与已知限制**：见 `_analysis\\履历回放.md`。"
i = s.index(anchor)
block = """**正章实测（0106 夜歩く・弐，用户新存的测试档 `sav\\data3.sav`）**：
读档 → 前进 9 句 → 滚轮朝上。这一场 PC 一句原生语音都没有，听到的全是补丁语音：

```
88062  BL-PAGE 7 n=7 prev=0 new=0 pick=6 cur: 106 107 108 189 110 111 112
88062  BL-PLAY 112 chap=106 rec=112 vid=27070001    ← 打开：最下面（最新）
119875 BL-PAGE 7 n=7 prev=6 new=1 pick=0 cur: 108 189 110 111 112 113 114
119875 BL-PLAY 108 chap=106 rec=108 vid=26070002    ← 上翻一格
122078 BL-PLAY 107 chap=106 rec=107 vid=kn070025
152484 BL-PAGE 6 n=6 prev=6 new=1 pick=0 cur: 110 111 112 113 114 115
152484 BL-PLAY 110 chap=106 rec=110 vid=26070003    ← 修好之后 110 正常播
```

中途 `BL-NOV 103/104/105/254`（旁白）、`BL-SAME`、`BL-OUT` 都出现过；
右键退出后剧情继续 `REC2 116 → 117` 正常，没有多播。

**这一趟抓到一个真 bug（已修）**：页里第 4 行被认出 **189**（voice `kn070049`），其实该是 109
（两条记录文本完全相同，游标挑了别处那条）。最初的 `BL-OUT` 只看**紧邻**邻居，
于是旁边**合法**的 110 也被判成"离邻居太远"→ 该播却没播（`BL-OUT 110`）。
改成看"到页里同章其它条号的**最小距离**"后 110 恢复（`BL-PLAY 110`）。
复现/验证记录见 `_analysis\\履历回放.md` §6.2。

**三个现成的测试存档**（`文档\\CYCrose\\bara_re\\sav\\`，读档画面第 1 页；
画面上显示的时间是游戏内时钟，不是文件时间）：
`data2` = 日金 夜歩く壱（自带原生语音）、`data3` = 夜歩く弐（纯缺口）、`data7` = 序章（原生 + 补丁）。
以后测履历/补音直接用这三个档，别再去附录里绕（附录的「写真帳／活動写真」点进去都是 CG 鉴赏）。

"""
s = s[:i] + block + s[i:]
open(P, "w", encoding="utf-8", newline="").write(s)
print("added")
