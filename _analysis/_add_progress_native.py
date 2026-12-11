# -*- coding: utf-8 -*-
"""PROGRESS.md：把"原生通道"这条线的进展与交接文档挂到最上面。"""
import sys

P = r"D:\Cyc Rose\Bara_re\PROGRESS.md"
s = open(P, encoding="utf-8", newline="").read()
if "把补丁语音做成引擎眼里的一等公民" in s:
    print("already")
    sys.exit(0)

anchor = "## ★ 2026-12-11（三）"
i = s.index(anchor)
block = """## ★ 2026-12-11（四）：分支 `backlog-native-id` —— 履历 ♪ 走引擎原生通道（机制已通）

**目标（用户定的）**：把补丁语音做成引擎眼里的**一等公民** —— 引擎自己知道"这一行有语音、
id 是 `pzNNNNNN`"。做到的话，♪ 由引擎画、点击由引擎接、播放走引擎 `PlayVoice → LoadPack → 通道`，
音量/混音/人物音量/**自动模式等语音结束** 全都自动成立。

**这一晚挖到的（静态 + 实机都对上了）**：

- `CCommonBackLog`（vftable `0x589460`）的 slot 15（`0x498B80`）里，`0x498E12` 起 30 字节
  就是"点 ♪ 回放"全过程：
  `shl edx,4` → `add edx,[esi+0x1E0]` → `cmp byte[edx],0` → `push edx` → `call [CGame+0x104]`
  （= `0x429810` = PlayVoice）。
- **`[CCommonBackLog+0x1E0]` 是"每视觉行 16 字节"的 voice id 表**：`char id[16]`，首字节 0 = 无语音。
  它既决定 ♪ 画不画，也决定点 ♪ 放什么。
- 实机三颗原生 ♪ 的 id 指针差是 16 的整数倍（+0x20=2 格、+0xC0=12 格）→ 步长 16、索引 = 视觉行。
- **写进去就生效**：poke 一个 `pz000315` 到空格子 → 引擎自己画出粉色 ♪ → 点它 → `PV pz000315`
  → （第一次 `LOADMISS`，这一局还没加载过 pz 包）→ 按 F8 强制加载后再点 → `LOAD pz000315` → 原生播放 ✓
- 表**跨帧持久**（写一次 30 秒后还在）。

**顺手加的诊断日志**：`PVRET`（PlayVoice 的**调用者 RVA**）、`PVID`（id 指针）——就是靠这两条
从"点一下"直接定位到 `0x498E2C` 和 id 表的。以后挖别的函数照抄（stub 里取 `[esp+36]`）。

**⚠ 一个必须处理的坑**：点 ♪ 走 `PlayVoice→LoadPack`，这一局若还没加载过 `pz` 包，
第一次是 `LOADMISS`（静音）→ DLL 启动后要**预热一次**（`CallLP(g_audioMgr, "pz000001")`）。

**还没做（下一步）**：钉死表基址（静态搜 `.text` 里位移 `0x1E0` + 附近 `shl reg,4`，找"写表"那段）、
行号 ↔ (章,记录号) 对上（并行 0x200 文本表是线索）、DLL 里写 id、预热 pz 包、然后把 `blbtn` 关掉；
之后再评估正文（自动模式等语音结束、人物音量）。

**文档**：`_analysis\\履历原生通道.md`（结论/地址/待办/落地草图）、
`_analysis\\逆向经验_反汇编与内存.md`（方法论、工具、环境坑，**下次先读这份**）、
`_analysis\\交接_2026-12-11_原生通道.md`（给下一个对话的交接 + 开场话）。

---

"""
s = s[:i] + block + s[i:]
open(P, "w", encoding="utf-8", newline="").write(s)
print("added")
