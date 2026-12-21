# -*- coding: utf-8 -*-
"""Create voice_patch_v1.3.11.zip and locale_patch_v1.3.11.zip."""
import os
import sys

# Avoid local _analysis modules shadowing stdlib imports (grp.py etc.).
sys.path[:] = [p for p in sys.path
               if os.path.abspath(p or ".") != os.path.dirname(os.path.abspath(__file__))]
import zipfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
REL = os.path.join(ROOT, "发布")
SRC = os.path.join(REL, "v1.3.11")

voice = os.path.join(REL, "voice_patch_v1.3.11.zip")
if os.path.exists(voice):
    raise SystemExit("zip already exists: %s" % voice)

files = []
for root, dirs, names in os.walk(SRC):
    for name in names:
        full = os.path.join(root, name)
        files.append((full, os.path.relpath(full, SRC)))
print("voice entries:", len(files), flush=True)
with zipfile.ZipFile(voice, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    for i, (full, rel) in enumerate(files, 1):
        arc = os.path.join("v1.3.11", rel)
        z.write(full, arc)
        if i % 5 == 0 or i == len(files):
            print("%2d/%d  %s" % (i, len(files), arc), flush=True)
print("WROTE", voice, os.path.getsize(voice), flush=True)

locale = os.path.join(REL, "locale_patch_v1.3.11.zip")
if os.path.exists(locale):
    raise SystemExit("zip already exists: %s" % locale)
readme = """\ufeff# 转区补丁（单独版）

只做两件事：**把游戏切成日文区域（CP932）启动**，并注入文本层让中文系统也能正常显示日文。
**不含语音补丁** —— 想要语音请用 GitHub / CNB 的「语音补丁 v1.3.11」包。

## 装法

把 JPShim.dll、StartJP.exe、StartJPNoLocale.exe 三个文件复制到游戏根目录（Bara_re.exe 旁边），
以后用 StartJP.exe 启动。

- 系统"非 Unicode 程序语言"不是日文 → 用 StartJP.exe（自动 CP932 区域模拟）
- 已经是日文环境 / 用 Locale Emulator → 用 StartJPNoLocale.exe

## 说明

- 不改游戏任何原文件，删掉这三个文件即卸载。
- 杀毒软件拦的话，把两个 exe 和 JPShim.dll 加白名单。
- 和 v1.3.3 的转区补丁**功能相同**（这三个文件版本配套，内容和行为不变），已经装过的不必再下。
"""
with zipfile.ZipFile(locale, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    for name in ["JPShim.dll", "StartJP.exe", "StartJPNoLocale.exe"]:
        z.write(os.path.join(SRC, name), name)
    zi = zipfile.ZipInfo("说明.md", date_time=(2026, 12, 21, 0, 0, 0))
    zi.compress_type = zipfile.ZIP_DEFLATED
    z.writestr(zi, readme)
print("WROTE", locale, os.path.getsize(locale), flush=True)
