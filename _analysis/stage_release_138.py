# -*- coding: utf-8 -*-
"""Assembly v1.3.8 local test release.

v1.3.8 only changes JPVoice.recvoice:
  - native PC voice lines (quiz9 HTML native=true) that were inherited from the
    v1.3.3 recvoice baseline are now "-" so the patch does not add pz notes or
    play a pz copy over the engine's own native voice;
  - 16 non-native answer rows that happen to use a native nvid are protected;
  - JPVoice.dll is v1.3.7 (unchanged).
"""
import hashlib
import os
import shutil
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"D:\Cyc Rose\Bara_re"
PREV = os.path.join(ROOT, "发布", "v1.3.7")
DST = os.path.join(ROOT, "发布", "v1.3.8")

COPY_PREV = ["JPVoice.dll", "JPShim.dll", "StartJP.exe", "StartJPNoLocale.exe",
             "JPVoice.ini"]
COPY_ROOT = ["JPVoice.recvoice", "JPVoice.map", "JPVoice.idx", "JPVoice.recs",
             "JPVoice.chara"]
COPY_CDVAW = ["pz.vpk", "pz.vtb"]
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

recvoice = os.path.join(DST, "JPVoice.recvoice")
rv_hash = sha256(recvoice)
rv_short = rv_hash[:8] + "…" + rv_hash[-7:]
rv_size = os.path.getsize(recvoice)

# VERSION.md
vp = os.path.join(DST, "VERSION.md")
text = open(vp, encoding="utf-8").read()
text = text.replace("**版本号：`v1.3.7`** ｜ 发布：**2026-12-18**",
                    "**版本号：`v1.3.8`** ｜ 发布：**2026-12-18**")
text = text.replace(
    "| 记录号→语音 | `JPVoice.recvoice` | 265.7 KB（**19,045 条**） | `6A968764…4C236EF` |",
    "| 记录号→语音 | `JPVoice.recvoice` | %.1f KB（**19,045 条**） | `%s` |"
    % (rv_size / 1024.0, rv_short))
start = text.index("## 2. 这一版新做了什么")
end = text.index("## 3. 覆盖面")
new_sec = """## 2. 这一版新做了什么（相对 v1.3.7）

### 2.1 native PC 行不再由补丁写 ♪/语音

- quiz9 页面上 `native=true` 的 PC 台词本来由引擎原生语音通道播放，追憶里也有引擎自己的 ♪；
- 但 v1.3.3 基线的 `JPVoice.recvoice` 仍把这些记录写成 native/pz 语音 ID。补丁在追憶里又写了一枚，
  同一句会出现**两个 ♪**；点补丁那一枚播放的是同一文本的另一处 pz 录音，不是 PC 原声。
- 现在从 quiz9 HTML 的 `native` 行提取 6,137 个 native nvid；把 `JPVoice.recvoice` 中
  **不在 quiz9 答题集合**里的 **1,154 个 native 键**置为 `-`；
  quiz9 答题集合内的 16 个非 native 键（恰好与 native nvid 同 ID）保留 quiz9 答案不动。
- 验证：105/9、105/10 等变为 `-`；正常播放仍走引擎原声；追憶只剩引擎原生 ♪；
  点它日志为 `PV-BLCLICK 0 ka040003` / `LOAD … ka040003`（原声），不再出现补丁 pz 音符。
- 其余：v1.3.7 的追憶去重（行号）/折屏挂起/新脚本清场修复继续包含；
  `JPVoice.dll` 仍是 v1.3.7（`0CF9CF25…C80F9`）。

"""
text = text[:start] + new_sec + text[end:]
open(vp, "w", encoding="utf-8").write(text)
print("updated VERSION.md")

# install guide
ip = os.path.join(DST, "安装说明.md")
g = open(ip, encoding="utf-8").read()
g = g.replace("# 语音补丁 v1.3.7 — 安装说明", "# 语音补丁 v1.3.8 — 安装说明")
old = """## 三、这一版有什么

- 修复活动写真重放/追憶翻页后旧句没有 ♪：履历去重改为带行号，新页/新行号照写；
- 修复同一句折成两屏时，第一屏挂起的 200ms 兜底被第二屏清掉；
- 新脚本/读档时清空上一场"最后播放记录"；
- v1.3.6 的 0105 4790 `要「何故……」` PS 557（`105/3141 → kn060544`）继续包含；
- 语音包、配置与 v1.3.6 相同，仍不带日志/调试文件。
"""
new = """## 三、这一版有什么

- native PC 行不再由补丁写 ♪/语音：补丁 `recvoice` 中 native 行置 `-`，追憶只保留引擎原生 ♪，点它播原声；
- v1.3.7 的追憶去重/折屏挂起/新脚本清场修复继续包含；
- v1.3.6 的 0105 4790 `要「何故……」` PS 557（`105/3141 → kn060544`）继续包含；
- 语音包、配置与 v1.3.7 相同，仍不带日志/调试文件。
"""
if old not in g:
    raise SystemExit("install guide section not found")
g = g.replace(old, new)
open(ip, "w", encoding="utf-8").write(g)
print("updated 安装说明.md")

# JPVoice.sha256
sha_names = ["JPVoice.dll", "JPShim.dll", "JPVoice.map", "JPVoice.idx",
             "JPVoice.recs", "JPVoice.recvoice", "JPVoice.ini",
             "JPVoice.chara", "StartJP.exe", "cdvaw/pz.vpk", "cdvaw/pz.vtb"]
lines = ["# v1.3.8 校验（SHA256  file）"]
for name in sha_names:
    lines.append("%s  %s" % (sha256(os.path.join(DST, name.replace("/", os.sep))), name))
sp = os.path.join(DST, "JPVoice.sha256")
open(sp, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
print("updated JPVoice.sha256")

for target in [ROOT, r"D:\Cyc Rose\Bara_re__"]:
    shutil.copyfile(vp, os.path.join(target, "VERSION.md"))
    shutil.copyfile(sp, os.path.join(target, "JPVoice.sha256"))
    shutil.copyfile(ip, os.path.join(target, "安装说明.md"))
print("copied docs/checksums to main and test copies")

print("STAGED", DST)
print("DLL", sha256(os.path.join(DST, "JPVoice.dll")))
print("recvoice", rv_size, rv_hash)
