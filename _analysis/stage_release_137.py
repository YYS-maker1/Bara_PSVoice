# -*- coding: utf-8 -*-
"""Assembly v1.3.7 local test release.

v1.3.7 only changes JPVoice.dll:
  - backlog note dedup now includes the line index, so a replay / new
    backlog page writes the note into the new empty slot instead of
    being skipped by the old (chap, rec) key;
  - preserve an unclaimed pending voice across the second screen of the
    same record (cached/shared text may skip TextOutA on the first screen);
  - clear the last-played/pending state on JV_OnScript.

All other runtime files are copied from v1.3.6.
"""
import hashlib
import os
import shutil
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"D:\Cyc Rose\Bara_re"
PREV = os.path.join(ROOT, "发布", "v1.3.6")
DST = os.path.join(ROOT, "发布", "v1.3.7")

# From v1.3.6 (unchanged engines/config/docs).
COPY_PREV = ["JPShim.dll", "StartJP.exe", "StartJPNoLocale.exe", "JPVoice.ini"]
# From the working tree.
COPY_ROOT = ["JPVoice.dll", "JPVoice.map", "JPVoice.idx", "JPVoice.recs",
             "JPVoice.recvoice", "JPVoice.chara"]
COPY_CDVAW = ["pz.vpk", "pz.vtb"]
# Root files to update in the release (docs/checksums).
DOCS = ["VERSION.md", "安装说明.md"]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for blk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(blk)
    return h.hexdigest()


def copy(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copyfile(src, dst)
    print("  %-28s %10d B" % (os.path.relpath(dst, DST), os.path.getsize(dst)))


if os.path.exists(DST):
    raise SystemExit("目标已存在，先确认/清理：%s" % DST)

os.makedirs(os.path.join(DST, "cdvaw"), exist_ok=True)
print("copy previous:")
for name in COPY_PREV:
    copy(os.path.join(PREV, name), os.path.join(DST, name))
print("copy working tree:")
for name in COPY_ROOT:
    copy(os.path.join(ROOT, name), os.path.join(DST, name))
for name in COPY_CDVAW:
    copy(os.path.join(ROOT, "cdvaw", name), os.path.join(DST, "cdvaw", name))
for name in DOCS:
    copy(os.path.join(PREV, name), os.path.join(DST, name))

DLL = os.path.join(DST, "JPVoice.dll")
dll_hash = sha256(DLL)
dll_size = os.path.getsize(DLL)
short_hash = dll_hash[:8] + "…" + dll_hash[-7:]

# VERSION.md: bump header, DLL row, and replace the v1.3.6 feature section.
vp = os.path.join(DST, "VERSION.md")
text = open(vp, encoding="utf-8").read()
text = text.replace("**版本号：`v1.3.6`** ｜ 发布：**2026-12-17**",
                    "**版本号：`v1.3.7`** ｜ 发布：**2026-12-18**")
text = text.replace("| 注入模块 | `JPVoice.dll` | 657.0 KB | `C960761B…1F5EDA7` |",
                    "| 注入模块 | `JPVoice.dll` | %.1f KB | `%s` |"
                    % (dll_size / 1024.0, short_hash))
start = text.index("## 2. 这一版新做了什么")
end = text.index("## 3. 覆盖面")
new_sec = """## 2. 这一版新做了什么（相对 v1.3.6）

### 2.1 重放/翻页后追憶里的旧句没有 ♪

- 复现：活动写真进入「情報入手（文集 真弓独り）」，重放同一场或把追憶翻到新一页后，
  旧句只有最新一句有 ♪，4735 也没有 ♪。
- 原因：履历 ♪ 的去重只用 `(章, 条号)`。引擎在重放/翻页后会把同一个记录放进
  **新的行号槽**，旧槽的 id 被清空；补丁却认为这条已经写过，不再往新槽写。
- 修：去重键加入**行号**。只有相邻行号（同一句折成两屏）才跳过；新页/新行号一律照写。
- 验证：活动写真重放后 `BLID-W` 对新行号 144/148/152/155 全部写出，`BL-SLOT` 全为 `O`。

### 2.2 同一句折成两屏时，第一屏挂起的语音不再被第二屏清掉

- 共享字面量或复用字形时，第一屏可能只到 `CMPTXT`/`REC2` 而没到 `TextOutA`；
  语音要靠 `g_recPending` 的 200ms 兜底。
- 第二屏 compose 会先清 `g_recPending`；若第二屏来得快，语音就永远不播。
- 修：第一屏未领取的挂起记录在第二屏认到**同一条记录**时接回来，并由本屏触发播放；
  不同记录仍按旧逻辑清掉，避免串音。

### 2.3 新脚本/读档时清掉上一场的“最后播放记录”

- `JV_OnScript` 里清空 `g_playedChap/Rec`、挂起和命中状态，避免保存点正好重复同一句时不播。

### 2.4 其余

- `JPVoice.recvoice`、`JPVoice.recs`、`JPVoice.map`、`JPVoice.idx`、语音包和 v1.3.6 相同；
- 发布包仍不含日志/调试文件，日志与观察开关全部为 0。

"""
text = text[:start] + new_sec + text[end:]
open(vp, "w", encoding="utf-8").write(text)
print("updated VERSION.md")

# JPVoice.sha256: all files in the release.
sha_names = ["JPVoice.dll", "JPShim.dll", "JPVoice.map", "JPVoice.idx",
             "JPVoice.recs", "JPVoice.recvoice", "JPVoice.ini",
             "JPVoice.chara", "StartJP.exe", "cdvaw/pz.vpk", "cdvaw/pz.vtb"]
lines = ["# v1.3.7 校验（SHA256  file）"]
for name in sha_names:
    lines.append("%s  %s" % (sha256(os.path.join(DST, name.replace("/", os.sep))), name))
sp = os.path.join(DST, "JPVoice.sha256")
open(sp, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
print("updated JPVoice.sha256")

# Copy docs to the working tree and test copy too.
for target in [ROOT, r"D:\Cyc Rose\Bara_re__"]:
    shutil.copyfile(vp, os.path.join(target, "VERSION.md"))
    shutil.copyfile(sp, os.path.join(target, "JPVoice.sha256"))
print("copied VERSION.md / JPVoice.sha256 to main and test copies")

print("STAGED", DST)
print("DLL", dll_size, dll_hash)
