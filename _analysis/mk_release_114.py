# -*- coding: utf-8 -*-
"""mk_release_114.py — 生成 v1.1.4 发布目录里的文档与校验文件。

会写：
  发布\\v1.1.4\\VERSION.md
  发布\\v1.1.4\\安装说明.md
  发布\\v1.1.4\\JPVoice.sha256
（包本身和 zip 由 make_zip / gh 完成）
"""
import hashlib
import io
import os
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
REL = os.path.join(ROOT, "发布", "v1.1.4")

FILES = ["JPVoice.dll", "JPShim.dll", "JPVoice.map", "JPVoice.idx", "JPVoice.recs",
         "JPVoice.recvoice", "JPVoice.ini", "JPVoice.chara", "StartJP.exe",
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


def lines_of(p):
    n = 0
    with open(p, encoding="utf-8", errors="replace") as f:
        for _ in f:
            n += 1
    return n


def main():
    hashes = {f: sha(os.path.join(REL, f)) for f in FILES}
    sizes = {f: os.path.getsize(os.path.join(REL, f)) for f in FILES}
    n_map = lines_of(os.path.join(REL, "JPVoice.map")) - 1      # 去掉首行注释
    n_recs = lines_of(os.path.join(REL, "JPVoice.recs")) - 1
    n_rv = lines_of(os.path.join(REL, "JPVoice.recvoice")) - 1
    n_ini = sizes["JPVoice.ini"]

    t = """# 薔薇ノ木ニ薔薇ノ花咲ク 復刻版 — PS2/PSP 语音移植补丁

**版本号：`v1.1.4`** ｜ 发布：**2026-12-11** ｜ 分支：`backlog-voice`

一句话：把 PS2/PSP 原版的角色语音，按「PC 这句台词 ↔ 原版那句录音」的对应关系重新挂回去，
并用一个注入式 DLL 在 PC 复刻版运行时按字幕自动播放。

---

## 1. 这一版包含什么

| 组件 | 文件 | 大小 | SHA256 |
|---|---|---|---|
| 注入模块 | `JPVoice.dll` | %(dll_s)s | `%(dll_h)s` |
| 文本→语音表 | `JPVoice.map` | %(map_s)s（**{map_n:,} 行 / 30,348 个 key**） | `%(map_h)s` |
| 语音 ID→包内条目 | `JPVoice.idx` | %(idx_s)s（15,193 条） | `%(idx_h)s` |
| 脚本记录表 | `JPVoice.recs` | %(recs_s)s（**{recs_n:,} 行**，含序章） | `%(recs_h)s` |
| 记录号→语音 | `JPVoice.recvoice` | %(rv_s)s（**{rv_n:,} 条**） | `%(rv_h)s` |
| 运行时配置 | `JPVoice.ini` | %(ini_s)s | `%(ini_h)s` |
| 角色音色表 | `JPVoice.chara` | %(chara_s)s（11,717 条） | `%(chara_h)s` |
| 启动器 | `StartJP.exe` | %(jp_s)s | `%(jp_h)s` |
| 转区/文本注入 | `JPShim.dll` | %(shim_s)s | `%(shim_h)s` |
| 原生语音包 | `cdvaw\\pz.vpk` + `pz.vtb` | %(vpk_s)s（{nent:,} 条） | `%(vpk_h)s` |

完整哈希见 `JPVoice.sha256`。

## 2. 这一版新做了什么（相对 v1.1.3）

### 2.1 序章（オープニング）配音上线

点开始游戏 → 选「はい」之后那一整段，以前一句补丁语音都没有（它不在 16 章里，
`spt\\0102.spt` 里也没有这段，脚本是独立的 `spt\\op.spt`）。这一版把它接上了：

- PSP 版脚本 `op` + `op_bg_test`（同一段内容的两个版本，语音 ID 0 冲突）合并成左栏对照，
  PC 侧 `op.spt` 共 **824 条**记录
- PC 复刻版这一段是**挑着配的**（主要角色全配、子供/教授/親衛隊/学生/大家/小使い長 一句没配），
  问卷把 PC 原生有的 236 行标绿排除，其余按 PSP 对照填了 **64 行**
- `JPVoice.recs` / `recvoice` 里新增伪章 **1000**：824 条记录 / 355 条记录号→语音
  （64 条有语音，其余写 `-` = 认得出、但不补音，保住 PC 原生语音不双声）
- `JPShim.dll` 现在把 `spt\\op.spt` 认成伪章 1000（以前 `atoi("op")` 得 0，整段没有章号）

### 2.2 记录号通道的几处硬伤（都是"该响却没响"）

- **折行后半屏不再跳到重复块**：这游戏有整段台词在脚本里出现两次（0106 的 3263… 和 3291…）。
  长句被折成两屏时，第二屏拼起来正好是"刚才那条记录的全文"，
  以前会越过它去挑重复块的下一条，游标一路被带偏 → 后面几句全错位甚至静音。
  现在"拼出来 == 刚认领那条记录的全文"就当作同一句的后半屏（不重播、不动游标）。
- **履历/追憶 整屏重刷不再污染游标**：整屏旧台词一次性重新合成时，
  以前会把"本章最近条号"推到场景末尾，导致重放的那一段全在后面 → 整段静音。
  现在 300 ms 内 ≥4 次合成判为整屏重刷，只记日志、不播、不动游标。
- **换章后按 spt 章号回退选条**：`prefer`（上一句认出来的章）在换场景后会过期，
  以前 104→107 这种切换会让整段旁白"本章没有"而哑掉。
- **同一句在脚本里出现两次时**：全文精确档不再一律放弃，退而取本章最靠前的一条。
- **换脚本时 `prefer` 跟着切**：否则刚进新章还会先拿上一章去认（序章的 `「…………」`
  和正文里的一模一样，会抢）。

### 2.3 原生语音优先（不再叠音）

- 引擎自己刚播过一句原生语音（300 ms 内）时，记录号通道不再补一句
- 同一句在 map 里被判成 PC 原生（`play=0`）时，即使 key 写法差一个 `…` 或说话人前缀，
  也认成同一句
- 0105 第 2352 行（原生 `ka060041` 与补丁 `kn060134` 叠在一起）已修

### 2.4 纯标点长行

`「…………」` 这种归一化之后只剩 `「」` 的行，以前被"纯标点"闸整条跳过，
现在按原文长度放行（≥4 个字），问卷里填过的照常出声；`「」` 这种两字的仍然不放行。

## 3. 覆盖面

- 16 个章节 + **序章**：`op`、`0102 0103 0104 0105 0106 0107 0304 0305 0306 0307 0405 0406 0407 0506 0507 0607`
- `JPVoice.map`：{map_n:,} 行
- `JPVoice.recs`：{recs_n:,} 行（条号 = 问卷行号 − 1）
- `JPVoice.recvoice`：{rv_n:,} 条记录能按记录号直出语音
- 打包语音：**{nent:,} 条**（比 v1.1.3 的 9,496 条多 {dnent:,} 条，序章的都在里面）

## 4. 运行要求

- Windows（32 位游戏），需 D3D/DSound 环境；`JPVoice.dll` 为 **x86** 编译。
- 用 `StartJP.exe` 启动（负责转区与非官方 DLL 注入）。
- `JPVoice.ini` 里 **`hooks=1`、`native=1` 必须保留**；
  新的记录号通道由 **`recplay=1`** 控制（默认开，改成 0 就退回纯文本匹配）。

## 5. 已知限制

- 复刻版改写过的台词（约 8%%）会播原版录音，**声音内容与字幕措辞不完全一致**（语意、位置是对的）。
- 原版没有录音的句子（复刻版新增台词）永远无声。
- 同一句台词在原版出现多次时，记录号通道按"本章里往后最近的一条"选；
  极端情况下会选到另一处的同一句话（同句不同 take）。
- 旁白行不配音；序章里母の手紙那几行原版就没录，仍是无声。
- 履历（backlog）界面里回放补丁语音还在做，这一版没有。

## 6. 版本沿革

| 版本 | 日期 | 要点 |
|---|---|---|
| v0.1 – v0.5 | 2026-12-07/08 | 逆向文本系统、`spt`/`vmc` 解析、`voices.pak` 打包、注入与原生通道播放、音量联动 |
| v0.9 | 2026-12-09 上午 | 整章问卷（quiz3）上线；0102–0106 首批人工对齐落地；`map_check5` 五原则复查 |
| v1.0.0 | 2026-12-09 夜 | 16 章全部落地；匹配器「省略号无关比较」+ 折行前缀容忍；崩溃加固 |
| v1.0.1 | 2026-12-10 | 修活动写真闪退；新增 `PatchEntryN` |
| v1.0.2 / v1.0.3 | 2026-12-10 | 接「音声を続ける」开关 |
| v1.1.0 | 2026-12-10 | 首个发布包；`vstop` 改为 ini 固定 |
| v1.1.1 | 2026-12-10 | 发布版默认不写日志 |
| v1.1.2 | 2026-12-10 | 默认 `vstop=0`（播完为止） |
| v1.1.3 | 2026-12-10 | 按脚本记录号播放；compose 去重修复；问卷留空行明确静音 |
| **v1.1.4** | **2026-12-11** | **序章配音上线；记录号通道四处硬伤（重复块 / 整屏重刷 / 换章回退 / 单条重复）；原生语音优先不再叠音；纯标点长行能播；包 9,496 → {nent:,} 条** |

## 7. 兼容性说明

- `JPVoice.map`、`JPVoice.idx`、`JPVoice.recs`、`JPVoice.recvoice`、`cdvaw\\pz.vpk` **必须同版本配套**：
  map / recvoice 里的语音 ID 靠 idx 查条目，换包不换表会表现为随机播错或静音。
- 只想用老办法（纯文本匹配）：把 `JPVoice.ini` 里 `recplay` 改成 `0`。

---

*详细的技术说明、复现步骤、数据字典见 `D:\\Cyc Rose\\成果归档`。*
""" % {
        "dll_s": human(sizes["JPVoice.dll"]), "dll_h": short(hashes["JPVoice.dll"]),
        "map_s": human(sizes["JPVoice.map"]), "map_h": short(hashes["JPVoice.map"]),
        "map_n": n_map,
        "idx_s": human(sizes["JPVoice.idx"]), "idx_h": short(hashes["JPVoice.idx"]),
        "recs_s": human(sizes["JPVoice.recs"]), "recs_h": short(hashes["JPVoice.recs"]),
        "recs_n": n_recs,
        "rv_s": human(sizes["JPVoice.recvoice"]), "rv_h": short(hashes["JPVoice.recvoice"]),
        "rv_n": n_rv,
        "ini_s": "%d B" % n_ini, "ini_h": short(hashes["JPVoice.ini"]),
        "chara_s": human(sizes["JPVoice.chara"]), "chara_h": short(hashes["JPVoice.chara"]),
        "jp_s": "%d B" % sizes["StartJP.exe"], "jp_h": short(hashes["StartJP.exe"]),
        "shim_s": "%d B" % sizes["JPShim.dll"], "shim_h": short(hashes["JPShim.dll"]),
        "vpk_s": human(sizes[os.path.join("cdvaw", "pz.vpk")] + sizes[os.path.join("cdvaw", "pz.vtb")]),
        "vpk_h": short(hashes[os.path.join("cdvaw", "pz.vpk")]),
        "nent": 10025, "dnent": 529,
    }
    t = t.format(map_n=n_map, recs_n=n_recs, rv_n=n_rv, nent=10025, dnent=529)
    open(os.path.join(REL, "VERSION.md"), "w", encoding="utf-8", newline="\n").write(t)

    inst = """# 语音补丁 v1.1.4 — 安装说明

适用：《薔薇ノ木ニ薔薇ノ花咲ク 復刻版》（PC 复刻版，2023-04-19 的 `Bara_re.exe`）

---

## 一、怎么装（3 步，2 分钟）

1. **解压**本压缩包，得到 `JPVoice.*`、`StartJP.exe`、`JPShim.dll`、`cdvaw\\` 等文件
2. **全部拖进游戏根目录**（`Bara_re.exe` 所在的那个文件夹），提示"是否覆盖"时选**是**
3. **以后只用 `StartJP.exe` 启动游戏**

> 安装**不需要删除任何文件**，也不会改动游戏本体的任何东西。
> 如果之前装过旧版，直接覆盖即可 —— **`JPVoice.recs` / `JPVoice.recvoice` / `cdvaw\\pz.vpk`
> 必须一起覆盖**（这一版语音包从 9,496 条扩到 10,025 条）。

### 装完应该长这样

```
Bara_re\\
├─ Bara_re.exe            ← 游戏本体（不动）
├─ StartJP.exe            ← 用这个启动（转区 + 注入）
├─ JPShim.dll             ← 转区与文本注入（必须和 StartJP.exe 同目录）
├─ JPVoice.dll            ← 语音补丁
├─ JPVoice.map            ← 字幕 → 语音的对应表（{map_n:,} 行）
├─ JPVoice.idx            ← 语音 ID → 包内条目
├─ JPVoice.recs           ← 原版脚本记录原文（按记录号播放用）
├─ JPVoice.recvoice       ← 记录号 → 语音 ID
├─ JPVoice.chara          ← 角色音量修正
├─ JPVoice.ini            ← 配置
├─ JPVoice.sha256         ← 校验用
└─ cdvaw\\
   ├─ pa.vpk / pb.vpk …   ← 游戏原有，别动
   ├─ pz.vpk              ← 本补丁新增的语音包（%(vpk_s)s）
   └─ pz.vtb              ← 上者的索引
```

---

## 二、要用什么启动

双击 **`StartJP.exe`** 就行。它做两件事：把进程切成日文区域（否则游戏乱码/打不开），再把 `JPVoice.dll` 注入进去。

如果杀毒软件拦它，把 `StartJP.exe`、`JPShim.dll`、`JPVoice.dll` 加进白名单。
`StartJP.exe -novoice` 可以**不加载语音补丁**启动（用来对比"有没有补丁"）。

---

## 三、这一版有什么

- **16 章 + 序章**全部接上：序章那段（点开始游戏 → 选「はい」之后）以前完全是哑的
- **按「原版脚本记录号」播放**：先把屏幕原文认成原版脚本里的 (章, 记录号)，再放那条语音。
  同一句在一章里出现十几次（「え？」「はい」）也不会挑错，一条记录折成几行只播一次
- 这版修掉了四种"该响却没响"：折行后半屏跳重复块、履历/追憶 整屏重刷把游标推走、
  换章后章偏好过期、同一条台词在脚本里出现两次时被放弃
- **原生语音优先**：PC 本来就有配音的行（例如 0105 的原生 `ka060041`）不会再被补一句叠上去
- 问卷里明确留空的行**保证静音**，不会被兜底配到别人的录音
- 环境设置的**音量滑条**、**静音**对补丁语音同样生效
- 点下一句时上一句是否停止：由 `JPVoice.ini` 的 `vstop` 决定（默认**播完**）
- 活动写真里重放场景不闪退
- 发布版**默认不写任何日志**（排错时把 `verbose` 改成 1 再复现，日志在 `%%TEMP%%\\JPVoice.log`）

## 四、排错

| 现象 | 处理 |
|---|---|
| 游戏打不开 / 乱码 | 必须用 `StartJP.exe` 启动，不要直接双击 `Bara_re.exe` |
| 完全没有补丁声音 | 确认 `JPVoice.ini` 里 `autovoice=1`、`native=1`、`recplay=1`；确认 `cdvaw\\pz.vpk`、`pz.vtb` 在位 |
| 某一句没声音 | 多半是原版那句本来就没录音（复刻版新增台词约 8,000 句）；也可能是问卷留空 |
| 想关掉补丁对比 | `StartJP.exe -novoice` |
| 声音叠在一起 | 请更新到 v1.1.4 或更高（旧版有原生语音与补丁同时响的问题） |

## 五、来源与声明

- 语音来自原版 PS2 / PSP 版本，本补丁只做"对位 + 播放"，**不包含游戏本体**
- 请配合正版游戏使用
"""
    inst = inst % {"vpk_s": human(sizes[os.path.join("cdvaw", "pz.vpk")])}
    inst = inst.format(map_n=n_map)
    open(os.path.join(REL, "安装说明.md"), "w", encoding="utf-8", newline="\n").write(inst)

    with open(os.path.join(REL, "JPVoice.sha256"), "w", encoding="utf-8", newline="\n") as f:
        f.write("# v1.1.4 校验（SHA256  file）\n")
        for name in FILES:
            f.write("%s  %s\n" % (hashes[name], name.replace(os.sep, "/")))
    print("写出 VERSION.md / 安装说明.md / JPVoice.sha256")
    for name in FILES:
        print("  %-22s %10d B  %s" % (name, sizes[name], hashes[name]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
