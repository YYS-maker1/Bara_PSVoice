# -*- coding: utf-8 -*-
"""mk_release.py — 生成一个发布目录里的 VERSION.md / 安装说明.md / JPVoice.sha256。

**版本号、日期、条数全部从参数和文件里推**，脚本里不再写死任何"10,025 条""38,631 行"：

  · 大小 / SHA256          → 发布目录里那 11 个文件本身
  · map 行数 / key 数      → JPVoice.map 的数据行 + 第一列去重
  · idx / recs / recvoice / chara 条数 → 各文件的数据行（跳过 # 注释行）
  · 语音包条数             → cdvaw\\pz.vtb 大小 / 12（一条 12 字节）
  · 章节清单               → JPVoice.recs 里出现过的章号（1000 = 序章 op，>=1000 的其它 = 伪章）
  · "比上一版多 N 条"      → 直接算上一版发布目录里的 pz.vtb

用法
----
  # 生成（发布目录里已经放好文件之后）
  python _analysis/mk_release.py --version v1.1.5 --date 2026-12-11 \
         --prev v1.1.4 --notes 发布\\notes\\next.md

  # 只试算/写到别处，不碰发布目录（先看效果最稳）
  python _analysis/mk_release.py --version v1.1.5 --prev v1.1.4 \
         --notes 发布\\notes\\next.md --dry-run _tmp\\rel115

  # 自查：发布目录里的 JPVoice.sha256 与文件对不对得上、VERSION.md 里的数字与实测一致吗
  python _analysis/mk_release.py --version v1.1.4 --check

notes 文件格式（`发布\\notes\\<version>.md`，一节一个大标题，按标题取用）
----------------------------------------------------------------------
  # 这一版新做了什么      （必填）整段插进 VERSION.md §2 的正文
  # 版本沿革              （必填）一行表格：| v1.1.5 | 2026-12-11 | 要点 |
  # 覆盖面                （可选）追加到 VERSION.md §3 的条目
  # 已知限制              （可选）整段替换 VERSION.md §5 的默认列表
  # 安装说明·这一版有什么  （可选）整段替换 安装说明.md 第三节的要点
"""
import argparse
import hashlib
import os
import re
import sys

sys.stdout = __import__("io").TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

ROOT = r"D:\Cyc Rose\Bara_re"
RELROOT = os.path.join(ROOT, "发布")

FILES = ["JPVoice.dll", "JPShim.dll", "JPVoice.map", "JPVoice.idx", "JPVoice.recs",
         "JPVoice.recvoice", "JPVoice.ini", "JPVoice.chara", "StartJP.exe",
         os.path.join("cdvaw", "pz.vpk"), os.path.join("cdvaw", "pz.vtb")]

HISTORY = os.path.join(RELROOT, "history.tsv")


# ---------------------------------------------------------------- 小工具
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


def data_lines(p):
    """数据行数（跳过空行与 # 注释行）"""
    n = 0
    with open(p, encoding="utf-8", errors="replace") as f:
        for line in f:
            if line.strip() and not line.startswith("#"):
                n += 1
    return n


# ---------------------------------------------------------------- 统计
def stats(d):
    """把一个发布目录里的 11 个文件统计成一份 dict（缺文件就抛错并说清缺谁）"""
    miss = [f for f in FILES if not os.path.exists(os.path.join(d, f))]
    if miss:
        raise SystemExit("发布目录 %s 缺文件：%s" % (d, ", ".join(miss)))

    st = {}
    st["size"] = {f: os.path.getsize(os.path.join(d, f)) for f in FILES}
    st["hash"] = {f: sha(os.path.join(d, f)) for f in FILES}

    mp = os.path.join(d, "JPVoice.map")
    keys = set()
    n = 0
    with open(mp, encoding="utf-8", errors="replace") as f:
        for line in f:
            if not line.strip() or line.startswith("#"):
                continue
            n += 1
            keys.add(line.split("\t", 1)[0])
    st["map_n"] = n
    st["map_keys"] = len(keys)

    st["idx_n"] = data_lines(os.path.join(d, "JPVoice.idx"))
    st["recs_n"] = data_lines(os.path.join(d, "JPVoice.recs"))
    st["rv_n"] = data_lines(os.path.join(d, "JPVoice.recvoice"))
    st["chara_n"] = data_lines(os.path.join(d, "JPVoice.chara"))

    vtb = os.path.join(d, "cdvaw", "pz.vtb")
    if os.path.getsize(vtb) % 12:
        raise SystemExit("pz.vtb 不是 12 的整数倍：%d" % os.path.getsize(vtb))
    st["nent"] = os.path.getsize(vtb) // 12

    chapters = set()
    with open(os.path.join(d, "JPVoice.recs"), encoding="utf-8", errors="replace") as f:
        for line in f:
            if not line.strip() or line.startswith("#"):
                continue
            try:
                chapters.add(int(line.split("\t", 1)[0]))
            except ValueError:
                pass
    st["chapters"] = sorted(chapters)
    return st


def prev_stats(prev):
    """上一版的条数：优先数它的发布目录，目录不在就退而读它的 VERSION.md"""
    if not prev:
        return None
    d = os.path.join(RELROOT, prev)
    if os.path.isdir(d):
        try:
            s = stats(d)
            return {"ver": prev, "nent": s["nent"], "src": "目录"}
        except SystemExit:
            pass
    vm = os.path.join(d, "VERSION.md")
    if os.path.exists(vm):
        t = open(vm, encoding="utf-8", errors="replace").read()
        m = re.search(r"`pz\.vpk`.*?（([\d,]+) 条）", t, re.S)
        if m:
            return {"ver": prev, "nent": int(m.group(1).replace(",", "")), "src": "VERSION.md"}
    return None


# ---------------------------------------------------------------- notes
def read_notes(p):
    """按 `# 标题` 切段；标题里的空白归一化，方便按名字取"""
    if not p or not os.path.exists(p):
        raise SystemExit("notes 文件不存在：%s" % p)
    out = {}
    key = None
    buf = []
    for line in open(p, encoding="utf-8").read().split("\n"):
        if line.startswith("# "):
            if key:
                out[key] = "\n".join(buf).strip("\n")
            key = line[2:].strip()
            buf = []
        elif key:
            buf.append(line)
    if key:
        out[key] = "\n".join(buf).strip("\n")
    return out


def req(notes, p, name, path):
    if name not in notes or not notes[name].strip():
        raise SystemExit("%s 里缺一节：「# %s」" % (path, name))
    return notes[name].strip("\n")


# ---------------------------------------------------------------- 渲染
def render_version(st, notes, args, prev):
    s, h = st["size"], st["hash"]
    nent = st["nent"]
    normal = [c for c in st["chapters"] if c < 1000]          # spt\NNNN.spt 的正章
    pseudo = [c for c in st["chapters"] if c >= 1000 and c != 1000]   # 1000 = op（序章），其余是伪章
    chaps = " ".join("%04d" % c for c in normal)
    has_op = 1000 in st["chapters"]

    cov = []
    head = "- %d 个章节" % len(normal)
    if has_op:
        head += " + **序章**"
    head += "：%s`%s`" % ("`op`、" if has_op else "", chaps)
    cov.append(head)
    if pseudo:
        cov.append("- 伪章（非剧情脚本，只参与记录号对齐）：%s"
                   % "、".join("`%d`" % c for c in pseudo))
    cov.append("- `JPVoice.map`：%s 行" % format(st["map_n"], ","))
    cov.append("- `JPVoice.recs`：%s 行（条号 = 问卷行号 − 1）" % format(st["recs_n"], ","))
    cov.append("- `JPVoice.recvoice`：%s 条记录能按记录号直出语音" % format(st["rv_n"], ","))
    if prev:
        d = nent - prev["nent"]
        if d == 0:
            cov.append("- 打包语音：**%s 条**（和 %s 一样）" % (format(nent, ","), prev["ver"]))
        else:
            cov.append("- 打包语音：**%s 条**（比 %s 的 %s 条多 %s 条）"
                       % (format(nent, ","), prev["ver"], format(prev["nent"], ","), format(d, ",")))
    else:
        cov.append("- 打包语音：**%s 条**" % format(nent, ","))
    if notes.get("覆盖面", "").strip():
        cov.append(notes["覆盖面"].strip("\n"))

    limits = notes.get("已知限制", "").strip("\n")
    if not limits:
        limits = "\n".join([
            "- 复刻版改写过的台词（约 8%）会播原版录音，**声音内容与字幕措辞不完全一致**（语意、位置是对的）。",
            "- 原版没有录音的句子（复刻版新增台词）永远无声。",
            "- 同一句台词在原版出现多次时，记录号通道按\"本章里往后最近的一条\"选；",
            "  极端情况下会选到另一处的同一句话（同句不同 take）。",
            "- 旁白行不配音。",
        ])

    hist = history_table(notes.get("版本沿革", "").strip())

    return """# 薔薇ノ木ニ薔薇ノ花咲ク 復刻版 — PS2/PSP 语音移植补丁

**版本号：`{ver}`** ｜ 发布：**{date}** ｜ 分支：`{branch}`

一句话：把 PS2/PSP 原版的角色语音，按「PC 这句台词 ↔ 原版那句录音」的对应关系重新挂回去，
并用一个注入式 DLL 在 PC 复刻版运行时按字幕自动播放。

---

## 1. 这一版包含什么

| 组件 | 文件 | 大小 | SHA256 |
|---|---|---|---|
| 注入模块 | `JPVoice.dll` | {dll_s} | `{dll_h}` |
| 文本→语音表 | `JPVoice.map` | {map_s}（**{map_n} 行 / {map_keys} 个 key**） | `{map_h}` |
| 语音 ID→包内条目 | `JPVoice.idx` | {idx_s}（{idx_n} 条） | `{idx_h}` |
| 脚本记录表 | `JPVoice.recs` | {recs_s}（**{recs_n} 行**，含序章） | `{recs_h}` |
| 记录号→语音 | `JPVoice.recvoice` | {rv_s}（**{rv_n} 条**） | `{rv_h}` |
| 运行时配置 | `JPVoice.ini` | {ini_s} | `{ini_h}` |
| 角色音色表 | `JPVoice.chara` | {chara_s}（{chara_n} 条） | `{chara_h}` |
| 启动器 | `StartJP.exe` | {jp_s} | `{jp_h}` |
| 转区/文本注入 | `JPShim.dll` | {shim_s} | `{shim_h}` |
| 原生语音包 | `cdvaw\\pz.vpk` + `pz.vtb` | {vpk_s}（{nent} 条） | `{vpk_h}` |

完整哈希见 `JPVoice.sha256`。

## 2. 这一版新做了什么（相对 {prev_ver}）

{body}

## 3. 覆盖面

{coverage}

## 4. 运行要求

- Windows（32 位游戏），需 D3D/DSound 环境；`JPVoice.dll` 为 **x86** 编译。
- 用 `StartJP.exe` 启动（负责转区与非官方 DLL 注入）。
- `JPVoice.ini` 里 **`hooks=1`** 必须保留；默认 **`native=0` + `oggplay=1`**：
  补丁语音由 DLL 自己用 waveOut 播放，并直接解 `cdvaw\pz.vpk` 里的 48 kHz Ogg（不经 IMA 重打包）；
  `pak=` 留空（本版不再附带 IMA 自播包）；
  `recplay=1` 控制记录号通道（默认开）；
  履历（追憶）界面里的 ♪ 由 **`blid=1` + `pvself=1`** 控制（引擎画 ♪、接点击，实际播放由自播接管）；
  `blplay=0` 是更早"我们自己画 ♪"的老办法，不用。

## 5. 已知限制

{limits}

## 6. 版本沿革

| 版本 | 日期 | 要点 |
|---|---|---|
{history}

## 7. 兼容性说明

- `JPVoice.map`、`JPVoice.idx`、`JPVoice.recs`、`JPVoice.recvoice`、`cdvaw\\pz.vpk` **必须同版本配套**：
  map / recvoice 里的语音 ID 靠 idx 查条目，换包不换表会表现为随机播错或静音。
- 只想用老办法（纯文本匹配）：把 `JPVoice.ini` 里 `recplay` 改成 `0`。

---

*详细的技术说明、复现步骤、数据字典见 `D:\\Cyc Rose\\成果归档`。*
""".format(
        ver=args.version, date=args.date, branch=args.branch,
        dll_s=human(s["JPVoice.dll"]), dll_h=short(h["JPVoice.dll"]),
        map_s=human(s["JPVoice.map"]), map_h=short(h["JPVoice.map"]),
        map_n=format(st["map_n"], ","), map_keys=format(st["map_keys"], ","),
        idx_s=human(s["JPVoice.idx"]), idx_h=short(h["JPVoice.idx"]),
        idx_n=format(st["idx_n"], ","),
        recs_s=human(s["JPVoice.recs"]), recs_h=short(h["JPVoice.recs"]),
        recs_n=format(st["recs_n"], ","),
        rv_s=human(s["JPVoice.recvoice"]), rv_h=short(h["JPVoice.recvoice"]),
        rv_n=format(st["rv_n"], ","),
        ini_s="%d B" % s["JPVoice.ini"], ini_h=short(h["JPVoice.ini"]),
        chara_s=human(s["JPVoice.chara"]), chara_h=short(h["JPVoice.chara"]),
        chara_n=format(st["chara_n"], ","),
        jp_s="%d B" % s["StartJP.exe"], jp_h=short(h["StartJP.exe"]),
        shim_s="%d B" % s["JPShim.dll"], shim_h=short(h["JPShim.dll"]),
        vpk_s=human(s[os.path.join("cdvaw", "pz.vpk")] + s[os.path.join("cdvaw", "pz.vtb")]),
        vpk_h=short(h[os.path.join("cdvaw", "pz.vpk")]),
        nent=format(nent, ","),
        prev_ver=prev["ver"] if prev else "上一版",
        body=req(notes, args.notes, "这一版新做了什么", args.notes).strip("\n"),
        coverage="\n".join(cov),
        limits=limits,
        history=hist,
    )


def render_install(st, notes, args, prev):
    s = st["size"]
    what = notes.get("安装说明·这一版有什么", "").strip("\n")
    if not what:
        what = "- 16 章 + 序章全部接上；按「原版脚本记录号」播放；音量滑条/静音同样生效"
    if prev:
        if prev["nent"] == st["nent"]:
            pack_line = "这一版语音包保持 %s 条（与 %s 相同）" % (
                format(st["nent"], ","), prev["ver"])
        else:
            pack_line = "这一版语音包从 %s 条扩到 %s 条" % (
                format(prev["nent"], ","), format(st["nent"], ","))
    else:
        pack_line = "这一版语音包 %s 条" % format(st["nent"], ",")

    return """# 语音补丁 {ver} — 安装说明

适用：《薔薇ノ木ニ薔薇ノ花咲ク 復刻版》（PC 复刻版，2023-04-19 的 `Bara_re.exe`）

---

## 一、怎么装（3 步，2 分钟）

1. **解压**本压缩包，得到 `JPVoice.*`、`StartJP.exe`、`JPShim.dll`、`cdvaw\\` 等文件
2. **全部拖进游戏根目录**（`Bara_re.exe` 所在的那个文件夹），提示"是否覆盖"时选**是**
3. **以后只用 `StartJP.exe` 启动游戏**

> 安装**不需要删除任何文件**，也不会改动游戏本体的任何东西。
> 如果之前装过旧版，直接覆盖即可 —— **`JPVoice.recs` / `JPVoice.recvoice` / `cdvaw\\pz.vpk`
> 必须一起覆盖**（{pack_line}）。

### 装完应该长这样

```
Bara_re\\
├─ Bara_re.exe            ← 游戏本体（不动）
├─ StartJP.exe            ← 用这个启动（转区 + 注入）
├─ JPShim.dll             ← 转区与文本注入（必须和 StartJP.exe 同目录）
├─ JPVoice.dll            ← 语音补丁
├─ JPVoice.map            ← 字幕 → 语音的对应表（{map_n} 行）
├─ JPVoice.idx            ← 语音 ID → 包内条目
├─ JPVoice.recs           ← 原版脚本记录原文（按记录号播放用）
├─ JPVoice.recvoice       ← 记录号 → 语音 ID
├─ JPVoice.chara          ← 角色音量修正
├─ JPVoice.ini            ← 配置
├─ JPVoice.sha256         ← 校验用
└─ cdvaw\\
   ├─ pa.vpk / pb.vpk …   ← 游戏原有，别动
   ├─ pz.vpk              ← 本补丁新增的语音包（{vpk_s}）
   └─ pz.vtb              ← 上者的索引
```

---

## 二、要用什么启动

双击 **`StartJP.exe`** 就行。它做两件事：把进程切成日文区域（否则游戏乱码/打不开），再把 `JPVoice.dll` 注入进去。

如果杀毒软件拦它，把 `StartJP.exe`、`JPShim.dll`、`JPVoice.dll` 加进白名单。
`StartJP.exe -novoice` 可以**不加载语音补丁**启动（用来对比"有没有补丁"）。

---

## 三、这一版有什么

{what}

## 四、排错

| 现象 | 处理 |
|---|---|
| 游戏打不开 / 乱码 | 必须用 `StartJP.exe` 启动，不要直接双击 `Bara_re.exe` |
| 完全没有补丁声音 | 确认 `JPVoice.ini` 里 `autovoice=1`、`native=0`、`oggplay=1`、`recplay=1`；确认 `cdvaw\\pz.vpk`、`pz.vtb` 在位 |
| 履历（追憶）界面里没声音 | 确认 `JPVoice.ini` 里 `blid=1`、`pvself=1`（默认开） |
| 某一句没声音 | 多半是原版那句本来就没录音（复刻版新增台词约 8,000 句）；也可能是问卷留空 |
| 想关掉补丁对比 | `StartJP.exe -novoice` |
| 声音叠在一起 | 请更新到最新版（旧版有原生语音与补丁同时响的问题） |

## 五、来源与声明

- 语音来自原版 PS2 / PSP 版本，本补丁只做"对位 + 播放"，**不包含游戏本体**
- 请配合正版游戏使用
""".format(
        ver=args.version,
        nent=format(st["nent"], ","),
        pack_line=pack_line,
        map_n=format(st["map_n"], ","),
        vpk_s=human(s[os.path.join("cdvaw", "pz.vpk")]),
        what=what,
    )


def render_sha256(st, args):
    out = ["# %s 校验（SHA256  file）" % args.version]
    for name in FILES:
        out.append("%s  %s" % (st["hash"][name], name.replace(os.sep, "/")))
    return "\n".join(out) + "\n"


def history_table(new_row):
    """历史行（发布/history.tsv）+ 这一版的行（同一版已存在就替换，不重复追加）"""
    rows = []
    if os.path.exists(HISTORY):
        for line in open(HISTORY, encoding="utf-8"):
            t = line.strip()
            if t and not t.startswith("#"):
                rows.append(t if t.startswith("|") else "| " + t + " |")
    if new_row:
        row = new_row if new_row.startswith("|") else "| " + new_row + " |"
        m = re.search(r"v[\d.]+", row)
        ver = m.group(0) if m else None
        hit = -1
        if ver:
            for i, r in enumerate(rows):
                if ver in r:
                    hit = i
                    break
        if hit < 0:
            rows.append(row)
        else:
            rows[hit] = row
    return "\n".join(rows)


# ---------------------------------------------------------------- 自查
def check(args):
    d = os.path.join(RELROOT, args.version)
    st = stats(d)
    bad = 0

    shp = os.path.join(d, "JPVoice.sha256")
    if os.path.exists(shp):
        want = {}
        for line in open(shp, encoding="utf-8"):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if len(parts) >= 2:
                want[parts[1].replace("/", os.sep)] = parts[0].upper()
        for f in FILES:
            if f not in want:
                print("  [缺] sha256 里没有 %s" % f)
                bad += 1
            elif want[f] != st["hash"][f]:
                print("  [不符] %s  登记 %s  实际 %s" % (f, short(want[f]), short(st["hash"][f])))
                bad += 1
        print("sha256：%d 个文件，%s" % (len(FILES), "一致" if not bad else "%d 处不符" % bad))

    vm = os.path.join(d, "VERSION.md")
    if os.path.exists(vm):
        t = open(vm, encoding="utf-8").read()
        want = [
            ("map 行数", st["map_n"], r"`JPVoice\.map` \| .*?\*\*([\d,]+) 行"),
            ("map key 数", st["map_keys"], r"\*\*[\d,]+ 行 / ([\d,]+) 个 key"),
            ("idx 条数", st["idx_n"], r"`JPVoice\.idx` \| .*?（([\d,]+) 条）"),
            ("recs 行数", st["recs_n"], r"`JPVoice\.recs` \| .*?\*\*([\d,]+) 行"),
            ("recvoice 条数", st["rv_n"], r"`JPVoice\.recvoice` \| .*?\*\*([\d,]+) 条"),
            ("chara 条数", st["chara_n"], r"`JPVoice\.chara` \| .*?（([\d,]+) 条）"),
            ("语音包条数", st["nent"], r"`pz\.vtb` \| .*?（([\d,]+) 条）"),
        ]
        for name, got, pat in want:
            m = re.search(pat, t, re.S)
            if not m:
                print("  [查不到] VERSION.md 里的 %s" % name)
                bad += 1
            elif int(m.group(1).replace(",", "")) != got:
                print("  [不符] %s：文档 %s，实测 %s" % (name, m.group(1), format(got, ",")))
                bad += 1
        print("VERSION.md 数字：%s" % ("一致" if not bad else "%d 处不符（用本脚本重新生成即可）" % bad))

    w = ini_warnings(os.path.join(d, "JPVoice.ini"))
    if w:
        print("发布档 ini 自查：")
        for line in w:
            print("  - " + line)
    else:
        print("发布档 ini 自查：OK")
    return 1 if bad else 0


# ---------------------------------------------------------------- 发布档 ini 自查
def ini_scan(p):
    """读 JPVoice.ini 的 key=value（跳过注释/空行/节名）"""
    out = {}
    if not os.path.exists(p):
        return out
    for line in open(p, encoding="utf-8", errors="replace"):
        t = line.strip()
        if not t or t[0] in ";#[" or "=" not in t:
            continue
        k, v = t.split("=", 1)
        out[k.strip()] = v.strip()
    return out


def ini_warnings(p):
    """发布档该长什么样：native=1、voicedir 空、verbose=0、recprobe=0、blid=1、blplay=0

    2026-12-11 起履历 ♪ 改成"把语音 ID 写进引擎自己的表"（blid=1），引擎自己画 ♪、
    自己播；老的"我们自己画 ♪"（blplay）已经退回 0。所以这里查的是 blid=1 / blplay=0。
    """
    kv = ini_scan(p)
    if not kv:
        return ["%s 读不到（发布前请确认 it is 发布档 ini）" % p]
    w = []
    if kv.get("native", "") != "0":
        w.append("native=%s（v1.3.3 发布档默认应为 0：waveOut 自播；1 是旧引擎原生通道）" % kv.get("native", "(缺)"))
    if kv.get("oggplay", "") != "1":
        w.append("oggplay=%s（发布档应为 1：直接解 cdvaw\\pz.vpk 的 48k Ogg，不走 IMA 重打包）" % kv.get("oggplay", "(缺)"))
    if kv.get("pak", ""):
        w.append("pak=%s（发布档应为空；本版不附带 IMA 自播包 voices48.pak）" % kv["pak"])
    if kv.get("voicedir", ""):
        w.append("voicedir=%s（发布档应为空，靠 cdvaw\\pz.vpk）" % kv["voicedir"])
    if kv.get("verbose", "0") != "0":
        w.append("verbose=%s（发布档应为 0，否则会写日志）" % kv["verbose"])
    if kv.get("recprobe", "0") != "0":
        w.append("recprobe=%s（发布档应为 0）" % kv["recprobe"])
    if kv.get("blprobe", "0") != "0":
        w.append("blprobe=%s（发布档应为 0，否则补丁语音静音）" % kv["blprobe"])
    if kv.get("blid", "0") != "1":
        w.append("blid=%s（发布档应为 1，否则履历里没有 ♪ / 点了不播）" % kv.get("blid", "(缺)"))
    if kv.get("pvself", "1") != "1":
        w.append("pvself=%s（发布档应为 1，履历 ♪ 才会走自播）" % kv.get("pvself", "(缺)"))
    if kv.get("blplay", "0") != "0":
        w.append("blplay=%s（老办法「我们自己画 ♪」现在已经不用，应为 0）" % kv["blplay"])
    return w


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description="生成发布目录的 VERSION.md / 安装说明.md / JPVoice.sha256")
    ap.add_argument("--version", required=True, help="版本号，如 v1.1.5")
    ap.add_argument("--date", default=None, help="发布日期，如 2026-12-11（默认今天）")
    ap.add_argument("--prev", default=None, help="上一版版本号，如 v1.1.4（算\"多了几条\"）")
    ap.add_argument("--branch", default="backlog-voice")
    ap.add_argument("--notes", default=None, help="notes/ 里的版本说明（生成时必填）")
    ap.add_argument("--dir", default=None, help="发布目录（默认 发布\\<version>）")
    ap.add_argument("--dry-run", default=None, help="写到这个目录，不碰发布目录")
    ap.add_argument("--check", action="store_true", help="只自查，不生成")
    ap.add_argument("--write-history", action="store_true", help="把这一版追加进 发布/history.tsv")
    args = ap.parse_args()

    if not args.date:
        import datetime
        args.date = datetime.date.today().strftime("%Y-%m-%d")

    if args.check:
        return check(args)

    if not args.notes:
        raise SystemExit("生成时必须给 --notes（格式见脚本头部说明）")

    src = args.dir or os.path.join(RELROOT, args.version)
    out = args.dry_run or src
    st = stats(src)
    prev = prev_stats(args.prev)
    notes = read_notes(args.notes)

    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "VERSION.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write(render_version(st, notes, args, prev))
    with open(os.path.join(out, "安装说明.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write(render_install(st, notes, args, prev))
    with open(os.path.join(out, "JPVoice.sha256"), "w", encoding="utf-8", newline="\n") as f:
        f.write(render_sha256(st, args))

    print("写出 %s\\{VERSION.md, 安装说明.md, JPVoice.sha256}" % out)
    print("  源目录 %s" % src)
    for name in FILES:
        print("  %-22s %10d B  %s" % (name, st["size"][name], st["hash"][name]))
    print("  统计：map %s 行 / %s key；idx %s；recs %s；recvoice %s；chara %s；语音包 %s 条"
          % (format(st["map_n"], ","), format(st["map_keys"], ","), format(st["idx_n"], ","),
             format(st["recs_n"], ","), format(st["rv_n"], ","), format(st["chara_n"], ","),
             format(st["nent"], ",")))
    w = ini_warnings(os.path.join(src, "JPVoice.ini"))
    if w:
        print("  ⚠ 发布档 ini 自查（%s）：" % os.path.join(src, "JPVoice.ini"))
        for line in w:
            print("    - " + line)
    else:
        print("  发布档 ini 自查：OK")
    if prev:
        print("  上一版 %s 语音包 %s 条（来源：%s）→ 本版 %s 条"
              % (prev["ver"], format(prev["nent"], ","), prev["src"], format(st["nent"], ",")))
    else:
        print("  ⚠ 没给 --prev，\"比上一版多几条\"那份对照就省掉了")

    if args.write_history and prev:
        row = notes.get("版本沿革", "").strip()
        if row.startswith("|"):
            have = open(HISTORY, encoding="utf-8").read() if os.path.exists(HISTORY) else ""
            if args.version not in have:
                with open(HISTORY, "a", encoding="utf-8", newline="\n") as f:
                    f.write(row + "\n")
                print("  已追加进 %s" % HISTORY)
    return 0


if __name__ == "__main__":
    sys.exit(main())
