# -*- coding: utf-8 -*-
"""装配 v1.1.5-beta 发布目录。

- 11 个运行时文件：只有 JPVoice.dll（这一版重编）和 JPVoice.ini（新增 blplay/blbtn/blopen）
  跟 v1.1.4 不同，其余直接沿用 v1.1.4 发布目录里的（哈希已核对一致）；
  700MB 的 cdvaw\\pz.vpk / pz.vtb 用**硬链接**，不占双份空间、内容与 v1.1.4 一致。
- 发布档 ini 从 v1.1.4 那份复制，再把三个新开关和注释补上（保持 CRLF）。
"""
import os
import shutil
import sys

ROOT = r"D:\Cyc Rose\Bara_re"
SRC = os.path.join(ROOT, "发布", "v1.1.4")
DST = os.path.join(ROOT, "发布", "v1.1.5-beta")

COPY = ["JPShim.dll", "JPVoice.map", "JPVoice.idx", "JPVoice.recs", "JPVoice.recvoice",
        "JPVoice.chara", "StartJP.exe"]
LINK = [os.path.join("cdvaw", "pz.vpk"), os.path.join("cdvaw", "pz.vtb")]

EXTRA_INI = [
    "",
    "; ---------- 履历（追憶）界面（v1.1.5 新增）----------",
    "; 1 = 履历里滚轮每翻一行，播刚滚出来的那一句",
    ";     blopen=1 才在刚打开履历的那一刻也播最下面（最新）那句（默认 0：打开不播）",
    ";     blbtn=1  给「我们补过音」的行画一个 ♪，点它就重放这一句",
    "blplay=1",
    "blbtn=1",
    "blopen=0",
    "",
]

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main():
    os.makedirs(DST, exist_ok=True)
    os.makedirs(os.path.join(DST, "cdvaw"), exist_ok=True)

    # 1) 原样沿用 v1.1.4 的（哈希已核对一致）
    for f in COPY:
        shutil.copyfile(os.path.join(SRC, f), os.path.join(DST, f))
        print("  copy  %s" % f)

    # 2) 语音包用硬链接（同卷、内容一致、不占双份）
    for f in LINK:
        d = os.path.join(DST, f)
        if os.path.exists(d):
            os.remove(d)
        os.link(os.path.join(SRC, f), d)
        print("  link  %s  (%d B)" % (f, os.path.getsize(d)))

    # 3) 新编的 DLL
    shutil.copyfile(os.path.join(ROOT, "JPVoice.dll"), os.path.join(DST, "JPVoice.dll"))
    print("  copy  JPVoice.dll (this build)")

    # 4) 发布档 ini：v1.1.4 那份 + 三个新开关
    ini = open(os.path.join(SRC, "JPVoice.ini"), encoding="utf-8", newline="").read()
    assert "blplay=" not in ini
    ini = ini + "\r\n".join(EXTRA_INI)
    open(os.path.join(DST, "JPVoice.ini"), "w", encoding="utf-8", newline="").write(ini)
    print("  write JPVoice.ini (+ blplay/blbtn/blopen)")

    print("\n发布目录 %s 就绪：" % DST)
    for f in sorted(os.listdir(DST)):
        p = os.path.join(DST, f)
        if os.path.isfile(p):
            print("  %-18s %10d B" % (f, os.path.getsize(p)))
    for f in LINK:
        print("  %-18s %10d B" % (f, os.path.getsize(os.path.join(DST, f))))


main()
