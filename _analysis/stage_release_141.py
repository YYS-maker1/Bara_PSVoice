# -*- coding: utf-8 -*-
"""Stage v1.4.1 runtime files into 发布/v1.4.1.

The BGM event policy reads six TSV tables from _analysis/ relative to the DLL.
They are part of the runtime package; without them BGM falls back to PC-only.
"""
import os
import re
import shutil
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"D:\Cyc Rose\Bara_re"
REL = os.path.join(ROOT, "发布")
DST = os.path.join(REL, "v1.4.1")

RUNTIME = [
    "JPVoice.dll", "JPShim.dll", "JPVoice.map", "JPVoice.idx", "JPVoice.recs",
    "JPVoice.recvoice", "JPVoice.ini", "JPVoice.chara", "StartJP.exe",
    "StartJPNoLocale.exe",
]
BGM_TABLES = [
    "bgm_runtime_chapters.tsv", "bgm_runtime_entry.tsv", "bgm_runtime_inject.tsv",
    "bgm_runtime_linepolicy.tsv", "bgm_runtime_override.tsv",
    "bgm_runtime_pc_remap.tsv",
]
TEXT_LF_RUNTIME = {"JPVoice.map", "JPVoice.recvoice"}


def copy_text_lf(src, dst):
    data = open(src, "rb").read().replace(b"\r\n", b"\n")
    open(dst, "wb").write(data)


def release_ini(text):
    # Release config: no logging, BGM infrastructure ready but new BGM white/off,
    # added voice red/on by default.
    text = text.replace("发布版默认 verbose=1", "发布版默认 verbose=0")
    for key, val in [("verbose", "0"), ("bgm", "1"), ("bgmdebug", "0"),
                     ("bgmconflict", "0"), ("newbgm", "0"), ("newvoice", "1")]:
        pat = re.compile(r"(?m)^" + re.escape(key) + r"=.*$")
        if pat.search(text):
            text = pat.sub(key + "=" + val, text, count=1)
        else:
            text = text.rstrip("\n") + "\n" + key + "=" + val + "\n"
    return text


def main():
    if os.path.exists(DST):
        raise SystemExit("target exists: %s (remove it first)" % DST)
    os.makedirs(os.path.join(DST, "cdvaw"), exist_ok=True)
    os.makedirs(os.path.join(DST, "_analysis"), exist_ok=True)

    for name in RUNTIME:
        src = os.path.join(ROOT, name)
        dst = os.path.join(DST, name)
        if name == "JPVoice.ini":
            txt = open(src, encoding="utf-8").read()
            open(dst, "w", encoding="utf-8", newline="\n").write(release_ini(txt))
        elif name in TEXT_LF_RUNTIME:
            copy_text_lf(src, dst)
        else:
            shutil.copy2(src, dst)
    for name in BGM_TABLES:
        copy_text_lf(os.path.join(ROOT, "_analysis", name),
                     os.path.join(DST, "_analysis", name))
    for name in ["pz.vpk", "pz.vtb", "pzflac.vpk", "pzflac.vtb"]:
        shutil.copy2(os.path.join(ROOT, "cdvaw", name),
                     os.path.join(DST, "cdvaw", name))

    # Keep the working tree ini in sync with the release ini (verbose/bgmdebug).
    root_ini = os.path.join(ROOT, "JPVoice.ini")
    txt = open(root_ini, encoding="utf-8").read()
    new_txt = release_ini(txt)
    if new_txt != txt:
        open(root_ini, "w", encoding="utf-8", newline="\n").write(new_txt)
        print("updated root JPVoice.ini (verbose/bgmdebug)")

    print("staged", DST)
    for root, dirs, files in os.walk(DST):
        for f in sorted(files):
            p = os.path.join(root, f)
            print("  %-48s %12d B" % (os.path.relpath(p, DST), os.path.getsize(p)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
