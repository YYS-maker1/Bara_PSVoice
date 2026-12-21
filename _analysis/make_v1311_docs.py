# -*- coding: utf-8 -*-
"""Generate v1.3.11 docs and checksums, based on the v1.3.10 release docs."""
import hashlib
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"D:\Cyc Rose\Bara_re"
BASE = os.path.join(ROOT, "发布", "v1.3.10")
D = os.path.join(ROOT, "发布", "v1.3.11")
ALT = r"D:\Cyc Rose\Bara_re__"

VERSION_LINE = "**版本号：`v1.3.10`** ｜ 发布：**2026-12-19** ｜ 分支：`master`"
NEW_VERSION_LINE = "**版本号：`v1.3.11`** ｜ 发布：**2026-12-21** ｜ 分支：`master`"

OLD_RV_SHORT = "102F9A76…DB76A17"
NEW_RV_SHORT = "22726C50…0C06125"

NEW_SEC2 = """## 2. 这一版新做了什么（相对 v1.3.10）

### 2.1 0306「無視（憲実監禁中）」补齐 5 句语音

- 本次只更新 0306 章的一个场景：**「無視（憲実監禁中）」**（CP：あずさ＆光伸 / 金×火）。
- 该场景新增 **5 句**语音；对应 PC 行 1962 / 1963 / 1967 / 1968 / 1969，PS 编号 114–118。
- 5 条映射均为唯一匹配，无 rec 冲突、无 X 共享、无 native 屏蔽。
- 除 `JPVoice.recvoice` 外，`JPVoice.dll`、`JPVoice.ini`、`JPVoice.map`、`JPVoice.idx`、
  `JPVoice.recs`、启动器、Ogg/FLAC 语音包均与 v1.3.10 相同。

### 2.2 其它

- `JPVoice.recvoice` 重新生成：19,045 条；与 v1.3.10 相比仅上述 5 条变化；
- `JPVoice.sha256` 更新；
- 无损 FLAC 默认播放与 Ogg 回退保持 v1.3.10 的行为。

"""

NEW_INSTALL_SEC3 = """## 三、这一版有什么

- 0306 章「無視（憲実監禁中）」（あずさ＆光伸 / 金×火）补齐 5 句语音（PC 行 1962 / 1963 / 1967 / 1968 / 1969，PS 114–118）；
- 本次只更新 `JPVoice.recvoice`；`JPVoice.dll`、`JPVoice.ini`、启动器、Ogg/FLAC 语音包与 v1.3.10 相同；
- 已有 v1.3.10 的只需覆盖 `JPVoice.recvoice`（并更新 `JPVoice.sha256`）即可；
- 无损 FLAC 默认播放 / Ogg 回退、音量与履历相关功能保持 v1.3.10 的行为。

"""

V1310_ROW = ("| **v1.3.10** | **2026-12-19** | **新增无损 FLAC 语音包（`cdvaw\\pzflac.vpk`，"
             "48k 源 PCM 重打，`flacplay=1` 默认优先，dr_flac 解码走同一 waveOut；"
             "FLAC 缺失自动回退 Ogg）；修 3 屏长句折行时同文重复记录被误认导致重复念开头/两个 ♪"
             "（0107 1766/1810）；DLL、INI 更新，其余同 v1.3.9** |")
V1311_ROW = ("| **v1.3.11** | **2026-12-21** | **0306 章「無視（憲実監禁中）」（あずさ＆光伸 / 金×火）"
             "补齐 5 句语音；`JPVoice.recvoice` 5 条唯一映射；DLL/INI/语音包同 v1.3.10** |")


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest().upper()


def read(p):
    return open(p, encoding="utf-8").read()


def write(p, s):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8", newline="\n").write(s)


# ---- VERSION.md ----
ver = read(os.path.join(BASE, "VERSION.md"))
ver = ver.replace(VERSION_LINE, NEW_VERSION_LINE)
ver = ver.replace(OLD_RV_SHORT, NEW_RV_SHORT)
start = ver.index("## 2. 这一版新做了什么")
end = ver.index("## 3. 覆盖面")
ver = ver[:start] + NEW_SEC2 + ver[end:]
lines = ver.splitlines()
out = []
inserted = False
for line in lines:
    out.append(line)
    if line.startswith("| **v1.3.10**") and not inserted:
        out.append(V1311_ROW)
        inserted = True
if not inserted:
    raise SystemExit("v1.3.10 history row not found in VERSION.md")
ver = "\n".join(out) + "\n"
write(os.path.join(D, "VERSION.md"), ver)
write(os.path.join(ROOT, "VERSION.md"), ver)
write(os.path.join(ALT, "VERSION.md"), ver)

# ---- 安装说明.md ----
ins = read(os.path.join(BASE, "安装说明.md"))
ins = ins.replace("# 语音补丁 v1.3.10 — 安装说明", "# 语音补丁 v1.3.11 — 安装说明")
old_note = ("> 如果之前装过旧版，直接覆盖即可 —— **`JPVoice.recs` / `JPVoice.recvoice` / `cdvaw\\pz.vpk`\n"
            "> 必须一起覆盖**（本版 Ogg 包仍为 10,083 条）。")
new_note = ("> 如果之前装过 v1.3.10，只需覆盖 `JPVoice.recvoice`（并更新 `JPVoice.sha256`）。\n"
            "> 如果从 v1.3.9 或更早升级，仍建议整套覆盖；`JPVoice.recs` / `JPVoice.recvoice` /\n"
            "> `cdvaw\\pz.vpk` / `cdvaw\\pzflac.vpk` 必须同包配套（本版 Ogg/FLAC 包与 v1.3.10 相同）。")
if old_note not in ins:
    raise SystemExit("install note not found")
ins = ins.replace(old_note, new_note)
start = ins.index("## 三、这一版有什么")
end = ins.index("## 四、排错")
ins = ins[:start] + NEW_INSTALL_SEC3 + ins[end:]
write(os.path.join(D, "安装说明.md"), ins)
write(os.path.join(ROOT, "安装说明.md"), ins)
write(os.path.join(ALT, "安装说明.md"), ins)

# ---- JPVoice.sha256 ----
names = ["JPVoice.dll", "JPShim.dll", "JPVoice.map", "JPVoice.idx", "JPVoice.recs",
         "JPVoice.recvoice", "JPVoice.ini", "JPVoice.chara", "StartJP.exe",
         "StartJPNoLocale.exe", "cdvaw/pz.vpk", "cdvaw/pz.vtb",
         "cdvaw/pzflac.vpk", "cdvaw/pzflac.vtb"]
sha_lines = ["# v1.3.11 校验（SHA256  file）"]
for name in names:
    sha_lines.append("%s  %s" % (sha(os.path.join(D, name.replace("/", os.sep))), name))
sha_text = "\n".join(sha_lines) + "\n"
write(os.path.join(D, "JPVoice.sha256"), sha_text)
write(os.path.join(ROOT, "JPVoice.sha256"), sha_text)
write(os.path.join(ALT, "JPVoice.sha256"), sha_text)

# ---- history.tsv: remove the broken duplicate v1.3.10 lines, append 1.3.10 / 1.3.11 ----
hp = os.path.join(ROOT, "发布", "history.tsv")
hl = open(hp, encoding="utf-8").read().splitlines()
hl = [x for x in hl if "v1.3.10" not in x]
hl.append(V1310_ROW)
hl.append(V1311_ROW)
write(hp, "\n".join(hl) + "\n")

# ---- README.md version ----
rp = os.path.join(ROOT, "README.md")
r = read(rp)
r = r.replace("v1.3.10 为 `voice_patch_v1.3.10.zip`", "v1.3.11 为 `voice_patch_v1.3.11.zip`")
write(rp, r)

# ---- 源码说明.md ----
sp = os.path.join(ROOT, "发布", "源码说明.md")
s = read(sp)
s = s.replace("# 源码说明 — 语音补丁 v1.3.10", "# 源码说明 — 语音补丁 v1.3.11")
old = s[s.index("## 四、这一版"):s.index("## 五、免责")]
new = """## 四、这一版（v1.3.11）改了哪里

- 只更新 `JPVoice.recvoice`：0306 章「無視（憲実監禁中）」（あずさ＆光伸 / 金×火）
  新增 5 句语音映射；没有 C / EXE 代码变更。
- `JPVoice.dll`、`JPVoice.ini`、启动器与 Ogg/FLAC 语音包均与 v1.3.10 相同。

"""
s = s.replace(old, new)
write(sp, s)

print("wrote docs; recvoice", sha(os.path.join(D, "JPVoice.recvoice")))
