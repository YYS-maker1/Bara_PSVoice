# -*- coding: utf-8 -*-
"""stage_release_130.py — 装配 v1.3.0-beta 发布目录。

和 v1.1.5 那次一样：
  · 二进制用这一版刚编的（_jp\\out）：JPVoice.dll / JPShim.dll / StartJP.exe / StartJPNoLocale.exe
  · 数据表用仓库根目录那份（就是在跑的、也是实机验过的那份）
  · 700MB 的 cdvaw\\pz.vpk / pz.vtb 用**硬链接**指向上一个发布目录（同卷、内容一致，不占双份）
  · JPVoice.ini 从 v1.2.0-beta 那份发布档改：blplay 默认改 0（履历滚动静音）+ 补 arm=0

只改发布目录，不动游戏根目录。
"""
import hashlib
import io
import os
import shutil
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"D:\Cyc Rose\Bara_re"
PREV = os.path.join(ROOT, "发布", "v1.2.0-beta")
DST = os.path.join(ROOT, "发布", "v1.3.0-beta")
BUILD = os.path.join(ROOT, "_jp", "out")

COPY_BUILD = ["JPVoice.dll", "JPShim.dll", "StartJP.exe", "StartJPNoLocale.exe"]
COPY_ROOT = ["JPVoice.map", "JPVoice.idx", "JPVoice.recs", "JPVoice.recvoice", "JPVoice.chara"]
LINK = [os.path.join("cdvaw", "pz.vpk"), os.path.join("cdvaw", "pz.vtb")]

FILES = COPY_BUILD + COPY_ROOT + ["JPVoice.ini"] + LINK


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest().upper()


def main():
    os.makedirs(os.path.join(DST, "cdvaw"), exist_ok=True)

    for f in COPY_BUILD:
        shutil.copyfile(os.path.join(BUILD, f), os.path.join(DST, f))
        print("  build %-22s %10d B" % (f, os.path.getsize(os.path.join(DST, f))))
    for f in COPY_ROOT:
        shutil.copyfile(os.path.join(ROOT, f), os.path.join(DST, f))
        print("  root  %-22s %10d B" % (f, os.path.getsize(os.path.join(DST, f))))

    for f in LINK:
        d = os.path.join(DST, f)
        if os.path.exists(d):
            os.remove(d)
        os.link(os.path.join(PREV, f), d)
        print("  link  %-22s %10d B" % (f, os.path.getsize(d)))

    # ---- 发布档 ini：v1.2.0-beta 的 + blplay=0 + arm=0 ----
    src = os.path.join(PREV, "JPVoice.ini")
    ini = io.open(src, encoding="utf-8", newline="").read()
    assert "blplay=1" in ini and "arm=" not in ini

    old_blk = ("; 1 = 打开：履历界面里滚轮每翻一行，播刚滚出来的那一句（补丁语音）\r\n"
               ";     刚打开履历时播最下面（最新）那一句；刚在剧情里播过的那条不重播。\r\n")
    new_blk = ("; 1 = 履历界面里滚轮每翻一行，播刚滚出来的那一句（补丁语音）—— **v1.3.0 起默认 0**：\r\n"
               ";     玩家反馈\"只是滚着看，语音自己一句句响\"太吵，所以滚动静音，只有点行首的 ♪ 才出声；\r\n"
               ";     想要旧行为（滚一格播一句）就把它改回 1。\r\n")
    if old_blk in ini:
        ini = ini.replace(old_blk, new_blk)
    ini = ini.replace("blplay=1", "blplay=0")

    ini = ini.rstrip("\r\n") + (
        "\r\n\r\n"
        "; 1 = 原生播放时额外补上\"引擎 arm 一条语音\"的那两笔记账（实验开关，默认 0；见 jpvoice.c 文件头）\r\n"
        "arm=0\r\n")
    io.open(os.path.join(DST, "JPVoice.ini"), "w", encoding="utf-8", newline="").write(ini)
    print("  write JPVoice.ini (blplay=0, arm=0)  %d B" % os.path.getsize(os.path.join(DST, "JPVoice.ini")))

    # ---- sha256 ----
    lines = []
    for f in FILES:
        lines.append("%s  %s" % (sha(os.path.join(DST, f)), f))
    io.open(os.path.join(DST, "JPVoice.sha256"), "w", encoding="utf-8", newline="\r\n").write(
        "\n".join(lines) + "\n")
    print("  write JPVoice.sha256 (%d 条)" % len(lines))

    print("\n发布目录 %s：" % DST)
    tot = 0
    for f in sorted(os.listdir(DST)):
        p = os.path.join(DST, f)
        if os.path.isfile(p):
            print("  %-22s %12d B" % (f, os.path.getsize(p)))
            tot += os.path.getsize(p)
    for f in LINK:
        print("  %-22s %12d B" % (f, os.path.getsize(os.path.join(DST, f))))
        tot += os.path.getsize(os.path.join(DST, f))
    print("  合计 %.1f MB" % (tot / 1e6))


main()
