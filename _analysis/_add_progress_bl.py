# -*- coding: utf-8 -*-
"""在 PROGRESS.md 顶部插一段 2026-12-11 的进展（履历回放），并把「最后更新」改到今天。"""
import sys

P = r"D:\Cyc Rose\Bara_re\PROGRESS.md"
s = open(P, encoding="utf-8", newline="").read()
if "2026-12-11：履历（追憶）回放做完" in s:
    print("already inserted")
    sys.exit(0)

s = s.replace("最后更新：2026-12-08 23:10", "最后更新：2026-12-11 02:0x")

anchor = "## 0. 本轮"
i = s.index(anchor)
block = """## ★ 2026-12-11：履历（追憶）回放做完（分支 `backlog-voice`，未发版）

**目标**：剧情画面滚轮朝上打开履历（界面标题「追憶」），滚轮翻页、右键退出 ——
以前履历里一句补丁语音都不响，现在**滚一格就播刚滚出来的那一句**。

**引擎侧实测**（序章，`verbose=1` 的日志）：

- 履历**不是**增量画，而是**每 47ms 把整页从头重画一轮**（`COMPOSE` 周期 47ms）；
- 每次 compose 的 `a4` 就是那一行的屏幕 **y**（行高 24px，104→440），一轮内单调递增、然后回绕；
- 履历行的调用点和正文不同（`ret=D29269` vs 正文那几条）；
- 滚轮一格 = 顶上新露一行、底下挤掉一行（实测 `12 176 14 15 16 17` → `11 12 176 14 15 16`）。

**做法**（`_jp/jpvoice.c`，`BlNote` / `BlPageEnd` / `BlPlayOne`）：

1. 沿用 RECBURST 的突发判定，但突发期间**记账**：按 compose 顺序攒这一页的 `(章,条号)`；
2. `y` 变小 = 又从页面顶端画起了 → 上一页画完；**连续两轮一模一样**才算"这页画好了"
   （刚进履历的第一轮常少认一条，不能当基准）；
3. 按**位置**挑要播的那条：刚打开 = 最下面（最新）；往上翻 = 顶上刚露出来的；
   往下翻 = 底下刚露出来的；页面没变就不播；
4. 不播的四种：`vid=-`（问卷留空）/ `recvoice` 没这条 / 和刚播过的同一条 / 条号离邻居 >12；
5. **不动游标**（履历里不写 `SetLastRec`），所以退出后剧情照播；
6. 只认持续 400ms 以上的重刷，正文里连点跳过的两三帧突发不会误判成履历。

**ini 新开关 `blplay=1`**（默认开；0 = 退回 v1.1.4 的"履历里不播"）。

**实机验证**（读档 2026/12/10 15:35 序章走廊，前进 7 句后滚轮朝上）：

```
87828 BL-PAGE 6 n=6 prev=0 new=0 pick=5 cur: 12 176 14 15 16 17   ← 打开：挑最下面那条
87828 BL-SKIP 17 chap=1000 rec=17 vid=-                            ← 问卷留空
93781 BL-PAGE 6 n=6 prev=6 new=1 pick=0 cur: 11 12 176 14 15 16   ← 上翻一格
93781 BL-PLAY 11 chap=1000 rec=11 vid=22020001
93781 AV-PLAY 314 22020001 / 93797 WAVPLAY 0 file 48000hz 1ch 530538b   ← 真出声
```

`native=1`（发布档配置）同样：`BL-PLAY 11 → AV-PLAY 314 → NATIVE-PLAY 0 pz000314`。
退出履历后剧情继续 `REC2 18 → AV-PLAY 316`，没有多播。

**一键复测**：`python _analysis\\bl_verify_run.py [1]`（重启游戏 → 读档 → 前进 7 句 →
开履历 → 上翻两格，截两张图）。新增辅助脚本：`game_click2.ps1`（客户区坐标点击，
每次重新 ClientToScreen）、`game_wheelmsg.ps1`（**必须 PostMessage WM_MOUSEWHEEL**，
这引擎不吃 SendInput 的滚轮）、`game_drag.ps1`（拖拽）。

**细节与已知限制**：见 `_analysis\\履历回放.md`。
最大的一个：页里出现"别处的同一句"时会认错条号（序章 `うわっ！` 认成 176，该是 13），
现在用 `BL-OUT` 兜底（宁可不播），要根治得做页内连续化。

---

"""
s = s[:i] + block + s[i:]
open(P, "w", encoding="utf-8", newline="").write(s)
print("inserted")
