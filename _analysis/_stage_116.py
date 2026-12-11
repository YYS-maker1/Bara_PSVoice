"""_stage_116.py — 装配 v1.1.6-beta 发布目录（拷文件 + 生成发布档 ini）。

用法：
    python _analysis/_stage_116.py [--dry]
"""
import os
import shutil
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
OUT = os.path.join(ROOT, "发布", "v1.1.6-beta")
BASE_INI = os.path.join(ROOT, "发布", "v1.1.5-beta", "JPVoice.ini")   # 已经是发布档

FILES = ["JPVoice.dll", "JPShim.dll", "JPVoice.map", "JPVoice.idx", "JPVoice.recs",
         "JPVoice.recvoice", "JPVoice.chara", "StartJP.exe"]
PACK = [r"cdvaw\pz.vpk", r"cdvaw\pz.vtb"]

# 发布档 ini 的最终取值（在 v1.1.5-beta 基础上改这几条）
INI_SET = {"native": "1", "voicedir": "", "pak": "", "verbose": "0", "recprobe": "0",
           "blplay": "1", "blbtn": "0", "blid": "1", "blopen": "0", "recplay": "1",
           "hooks": "1", "vstop": "0"}


def main():
    dry = "--dry" in sys.argv
    os.makedirs(os.path.join(OUT, "cdvaw"), exist_ok=True)
    for f in FILES:
        src = os.path.join(ROOT, f)
        dst = os.path.join(OUT, f)
        if not os.path.exists(src):
            print("!! 缺文件", f)
            continue
        if not dry:
            shutil.copy2(src, dst)
        print("copy %-18s %10d" % (f, os.path.getsize(src)))
    for f in PACK:
        src = os.path.join(ROOT, f)
        dst = os.path.join(OUT, f)
        if not os.path.exists(src):
            print("!! 缺文件", f)
            continue
        if not dry:
            shutil.copy2(src, dst)
        print("copy %-18s %10d" % (f, os.path.getsize(src)))

    # 发布档 ini
    lines = []
    for line in open(BASE_INI, encoding="utf-8").read().splitlines():
        s = line.strip()
        key = s.split("=", 1)[0].strip().lower() if ("=" in s and not s.startswith(";")) else None
        if key in INI_SET:
            lines.append("%s=%s" % (key, INI_SET.pop(key)))
        else:
            lines.append(line)
    for k, v in INI_SET.items():          # 老 ini 里没有的键，补在末尾
        lines.append("%s=%s" % (k, v))
    if not dry:
        open(os.path.join(OUT, "JPVoice.ini"), "w", encoding="utf-8", newline="\n").write(
            "\n".join(lines) + "\n")
    print("ini 写好：%d 行（新增 %s）" % (len(lines), "blid" if "blid" in INI_SET else "-"))


main()
