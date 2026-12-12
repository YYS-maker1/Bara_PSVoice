# -*- coding: utf-8 -*-
"""doc_release_130.py — 生成 v1.3.0-beta 发布目录里的 VERSION.md / 安装说明.md。

数字（大小、行数、SHA256）全部现算，不手抄。
模板用 @XXX@ 占位 + replace（不用 % 格式化：正文里有 % 号）。
"""
import hashlib
import io
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"D:\Cyc Rose\Bara_re"
REL = os.path.join(ROOT, "发布", "v1.3.0-beta")
VER = "v1.3.0-beta"
DATE = "2026-12-12"

FILES = ["JPVoice.dll", "JPVoice.map", "JPVoice.idx", "JPVoice.recs", "JPVoice.recvoice",
         "JPVoice.ini", "JPVoice.chara", "StartJP.exe", "StartJPNoLocale.exe", "JPShim.dll",
         os.path.join("cdvaw", "pz.vpk"), os.path.join("cdvaw", "pz.vtb")]


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest().upper()


def short(h):
    return h[:8] + "…" + h[-7:]


def human(n):
    for unit, s in (("GB", 1 << 30), ("MB", 1 << 20), ("KB", 1 << 10)):
        if n >= s:
            return "%.1f %s" % (n / s, unit)
    return "%d B" % n


def nlines(p):
    return sum(1 for _ in io.open(p, encoding="utf-8", errors="replace"))


VERSION_TPL = """# 薔薇ノ木ニ薔薇ノ花咲ク 復刻版 — PS2/PSP 语音移植补丁

**版本号：`@VER@`** ｜ 发布：**@DATE@** ｜ 分支：`chara-volume`

一句话：把 PS2/PSP 原版的角色语音，按「PC 这句台词 ↔ 原版那句录音」的对应关系重新挂回去，
并用一个注入式 DLL 在 PC 复刻版运行时按字幕自动播放。

---

## 1. 这一版包含什么

| 组件 | 文件 | 大小 | SHA256 |
|---|---|---|---|
@TABLE@

完整哈希见 `JPVoice.sha256`。

## 2. 这一版新做了什么（相对 v1.2.0-beta）

### 2.1 「登場人物個別音声」现在真的生效了（本版主要改动）

環境設定 第三页那 7 条角色音量滑条（日向／月村／火浦／水川／木下／金子／土田），
以前对**补丁语音**基本没作用 —— 补丁是按"总音量 × 自己估的角色系数"算的，
拖了滑条要么没反应，要么要等下一句**原生**语音播过才刷新。

现在改成**每次播放时现读引擎自己的那 7 个值**，用引擎同一条算式算：

```
引擎：pct = 音声% + val × [CGame+0x741C]   →  夹到 0..100  →  SetVolume((pct-100)*100)
补丁：完全一样（val 就是 snd+0x5D4 里那 7 个 5 位有符号位域，[CGame+0x741C] = 2）
```

所以：**滑条拖到哪，下一句补丁语音就是那个音量**；拉到最小就静音；拉回中间立刻恢复。
88.8% 的补丁语音 id 能归到 7 个主角（其余是親衛隊・子供・通行人这类路人，引擎里本来就没有他们的滑条）。

### 2.2 履历（追憶）滚动不再自动出声

v1.1.5 起「履历里滚一格播一句」是默认开的，反馈是"只是滚着看，语音自己一句句响"太吵。
这一版 **`blplay` 默认改成 0**：滚动完全静音，只有点行首的粉色 ♪ 才出声（引擎自己播）。
想回到旧行为，把 `JPVoice.ini` 的 `blplay` 改回 `1`。

### 2.3 新增非转区启动器 `StartJPNoLocale.exe`

和 `StartJP.exe` 同一份源码编出来的第二个入口，区别只是**默认不做 CP932 区域模拟**：

- 适合：系统"非 Unicode 程序语言"已经是**日文**、或用 Locale Emulator 启动的玩家；
- 它仍然会注入 `JPShim.dll`（文本）和 `JPVoice.dll`（语音），补丁功能一个不少；
- **原来那个 `StartJP.exe` 照旧可用**，两个 exe 放同一个目录，任选一个启动。

### 2.4 数据表

`JPVoice.map` / `.recs` / `.recvoice` / `.idx` / `.chara` 与 v1.2.0-beta **内容一致**
（recs 的 58,968 行逐行比对过，只差换行符）。原版剧本对位还在继续修，
下一版会把修完的问卷结果重新生成这几张表 —— 那时候才有新的语音覆盖。

## 3. 这个补丁的完整功能

- **正文章节全覆盖**：16 章 + 序章，按「原版脚本记录号」播放（不是靠文本猜）；
- **原生通道播放**：走引擎自己的语音通道，音量滑条 / 静音 / **登場人物別音声** / 混音全部跟随游戏设置；
- **履历（追憶）完整支持**：补过音的行由**引擎自己画粉色 ♪**、点它由**引擎自己**回放；滚动静音；
- **原生语音优先**：本来就有 PC 配音的行不去抢，两条音轨不会叠在一起；
- **「音声を続ける」开关联动**；
- **自动翻页会等补丁语音播完**（`autowait=1`，v1.2.0 起）；
- **包完整性闸**：写 ♪ / 播语音前核对 `cdvaw\\pz.vtb`，包里没有就不写；
- **不改游戏任何原文件**：运行时注入 + 一个独立语音包，删掉文件即卸载。

## 4. 实现原理（一句话）

补丁做三件事：**对齐**（三份剧本逐句配对，生成 `JPVoice.map` / `JPVoice.recvoice`）、
**打包**（原版录音打成引擎能吃的 `cdvaw\\pz.vpk`）、**运行时注入**（`JPVoice.dll` 钩住引擎的文本合成
拿到"这一行是第几章第几条"，查表得到语音 ID，写进引擎通道槽并调引擎自己的 `PlayChannel` 播出去）。

这一版改的是**音量**：`DesiredPzVol()` 每次现读 `snd+0x5D4` 的位域，
按引擎的 `pct = 音声% + val × [CGame+0x741C]` 算，和引擎逐位一致（自检日志打 `CHARA-CHK`）。

## 5. 安装

解压 zip，把里面的文件**覆盖到游戏根目录**（`Bara_re.exe` 所在文件夹），
以后用 `StartJP.exe`（或在日文环境里用 `StartJPNoLocale.exe`）启动。
**不需要删除任何文件**，也不改动游戏本体。详细步骤见包内 `安装说明.md`。

## 6. 已知限制

- 复刻版**新增的约 8,000 句台词**原版没有录音，这些行不会有补丁语音；
- 路人角色（親衛隊・子供・通行人）没有滑条，音量只跟随总音量；
- 履历里滚动只认"我们补过音"的行，旁白行不出声；
- 问卷（对位表）还在修，个别行可能对不上或对错，发现就到仓库提 issue。

## 7. 附件

- `voice_patch_@VER@.zip` —— 补丁本体（DLL + 两张启动器 + 数据表 + 语音包，约 705 MB）
- `source_@VER@.zip` —— 源码（`_jp/` C 代码 + `_analysis/` 脚本与逆向文档）
"""

INSTALL_TPL = """# 语音补丁 @VER@ — 安装说明

适用：《薔薇ノ木ニ薔薇ノ花咲ク 復刻版》（PC 复刻版，2023-04-19 的 `Bara_re.exe`）

---

## 一、怎么装（3 步，2 分钟）

1. **解压**本压缩包，得到 `JPVoice.*`、`StartJP.exe`、`StartJPNoLocale.exe`、`JPShim.dll`、`cdvaw\\` 等文件
2. **全部拖进游戏根目录**（`Bara_re.exe` 所在的那个文件夹），提示"是否覆盖"时选**是**
3. **以后用 `StartJP.exe` 启动游戏**

> 安装**不需要删除任何文件**，也不会改动游戏本体的任何东西。
> 装过旧版的直接覆盖即可；`cdvaw\\pz.vpk` / `pz.vtb` 内容与上一版相同，覆盖或跳过都行。

### 装完应该长这样

```
Bara_re\\
├─ Bara_re.exe              ← 游戏本体（不动）
├─ StartJP.exe              ← 用这个启动（转区 + 注入）
├─ StartJPNoLocale.exe      ← 非转区启动器（系统已是日文环境时用这个）
├─ JPShim.dll               ← 转区与文本注入（必须和启动器同目录）
├─ JPVoice.dll              ← 语音补丁
├─ JPVoice.map              ← 字幕 → 语音的对应表
├─ JPVoice.idx              ← 语音 ID → 包内条目
├─ JPVoice.recs             ← 原版脚本记录原文（按记录号播放用）
├─ JPVoice.recvoice         ← 记录号 → 语音 ID
├─ JPVoice.chara            ← 角色音色表
├─ JPVoice.ini              ← 配置
├─ JPVoice.sha256           ← 校验用
└─ cdvaw\\
   ├─ pa.vpk / pb.vpk …     ← 游戏原有，别动
   ├─ pz.vpk                ← 本补丁新增的语音包（@PACK@）
   └─ pz.vtb                ← 上者的索引
```

---

## 二、要用什么启动

| 你的情况 | 用哪个 |
|---|---|
| 一般情况（系统区域不是日文） | **`StartJP.exe`** —— 把进程切成日文区域 + 注入补丁 |
| "非 Unicode 程序语言"已经是日文，或用 Locale Emulator | **`StartJPNoLocale.exe`** —— 不做区域模拟，只注入补丁 |

两个 exe 都要求 `JPShim.dll` 与它们同目录。杀毒软件拦的话，把
`StartJP*.exe`、`JPShim.dll`、`JPVoice.dll` 加进白名单。

命令行开关（两个启动器都支持）：
`-novoice` 不加载语音补丁（用来对比）、`-locale` / `-nolocale` 强制开/关区域模拟、
`-log` 记录游戏输出、`-shortcut` 建桌面快捷方式。

---

## 三、这一版有什么

- 16 章 + 序章全部接上，按「原版脚本记录号」播放
- **「登場人物個別音声」的 7 条滑条现在真的生效** ← 本版主要改动
- **履历（追憶）滚动不再自动出声**（`blplay=0`；只有点行首 ♪ 才播）
- 自动翻页（自動字幕送り）会等补丁语音播完
- **新增非转区启动器 `StartJPNoLocale.exe`**

## 四、排错

| 现象 | 处理 |
|---|---|
| 游戏打不开 / 乱码 | 一般情况必须用 `StartJP.exe`；已经是日文环境才用 `StartJPNoLocale.exe` |
| 完全没有补丁声音 | 确认 `JPVoice.ini` 里 `autovoice=1`、`native=1`、`recplay=1`；确认 `cdvaw\\pz.vpk`、`pz.vtb` 在位 |
| 某一句没声音 | 多半是原版那句本来就没录音（复刻版新增台词约 8,000 句）；也可能问卷留空 |
| 人物音量滑条拖了没反应 | 这一版起会立即生效；请确认 `JPVoice.dll` 是本版（看 `JPVoice.sha256` 里的哈希） |
| 履历里滚动没声音 | 这是本版有意为之（`blplay=0`），点行首的粉色 ♪ 才播；想恢复滚动出声就把 `blplay` 改 1 |
| 想关掉补丁对比 | `StartJP.exe -novoice` |
| 声音叠在一起 | 请更新到最新版（旧版有原生语音与补丁同时响的问题） |

## 五、来源与声明

- 语音来自原版 PS2 / PSP 版本，本补丁只做"对位 + 播放"，**不包含游戏本体**
- 请配合正版游戏使用
"""


def main():
    sz = {f: os.path.getsize(os.path.join(REL, f)) for f in FILES}
    hs = {f: sha(os.path.join(REL, f)) for f in FILES}
    n_map = nlines(os.path.join(REL, "JPVoice.map")) - 1
    n_recs = nlines(os.path.join(REL, "JPVoice.recs")) - 1
    n_rv = nlines(os.path.join(REL, "JPVoice.recvoice")) - 1
    n_idx = nlines(os.path.join(REL, "JPVoice.idx"))
    n_chara = nlines(os.path.join(REL, "JPVoice.chara"))
    pack = human(sz[os.path.join("cdvaw", "pz.vpk")])

    rows = [
        ("注入模块", "JPVoice.dll", human(sz["JPVoice.dll"]), hs["JPVoice.dll"]),
        ("文本→语音表", "JPVoice.map", "%s（%s 行）" % (human(sz["JPVoice.map"]), format(n_map, ",")),
         hs["JPVoice.map"]),
        ("语音 ID→包内条目", "JPVoice.idx", "%s（%s 条）" % (human(sz["JPVoice.idx"]), format(n_idx, ",")),
         hs["JPVoice.idx"]),
        ("脚本记录表", "JPVoice.recs",
         "%s（%s 行，含序章）" % (human(sz["JPVoice.recs"]), format(n_recs, ",")), hs["JPVoice.recs"]),
        ("记录号→语音", "JPVoice.recvoice",
         "%s（%s 条）" % (human(sz["JPVoice.recvoice"]), format(n_rv, ",")), hs["JPVoice.recvoice"]),
        ("运行时配置", "JPVoice.ini", "%d B" % sz["JPVoice.ini"], hs["JPVoice.ini"]),
        ("角色音色表", "JPVoice.chara",
         "%s（%s 条）" % (human(sz["JPVoice.chara"]), format(n_chara, ",")), hs["JPVoice.chara"]),
        ("启动器（转区）", "StartJP.exe", "%d B" % sz["StartJP.exe"], hs["StartJP.exe"]),
        ("启动器（非转区）", "StartJPNoLocale.exe", "%d B" % sz["StartJPNoLocale.exe"],
         hs["StartJPNoLocale.exe"]),
        ("转区/文本注入", "JPShim.dll", "%d B" % sz["JPShim.dll"], hs["JPShim.dll"]),
        ("原生语音包", "cdvaw\\pz.vpk + pz.vtb",
         "%s / %s" % (human(sz[os.path.join("cdvaw", "pz.vpk")]),
                      human(sz[os.path.join("cdvaw", "pz.vtb")])),
         hs[os.path.join("cdvaw", "pz.vpk")]),
    ]
    table = "\n".join("| %s | `%s` | %s | `%s` |" % (a, b, c, short(d)) for a, b, c, d in rows)

    ver_md = (VERSION_TPL.replace("@VER@", VER).replace("@DATE@", DATE)
              .replace("@TABLE@", table))
    ins_md = INSTALL_TPL.replace("@VER@", VER).replace("@PACK@", pack)

    io.open(os.path.join(REL, "VERSION.md"), "w", encoding="utf-8", newline="\n").write(ver_md)
    io.open(os.path.join(REL, "安装说明.md"), "w", encoding="utf-8", newline="\n").write(ins_md)
    print("写出 VERSION.md (%d B) 与 安装说明.md (%d B)"
          % (os.path.getsize(os.path.join(REL, "VERSION.md")),
             os.path.getsize(os.path.join(REL, "安装说明.md"))))


main()
