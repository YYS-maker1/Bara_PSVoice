# -*- coding: utf-8 -*-
"""Sync current v1.3.11 artifacts/answers/code/docs into D:\\Cyc Rose\\成果归档."""
import hashlib
import os
import shutil
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"D:\Cyc Rose\Bara_re"
ARC = r"D:\Cyc Rose\成果归档"
REL = os.path.join(ROOT, "发布")
R = os.path.join(REL, "v1.3.11")
R10 = os.path.join(REL, "v1.3.10")


def cp(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest().upper()


def copy_tree_ext(src, dst, exts):
    os.makedirs(dst, exist_ok=True)
    n = 0
    for name in sorted(os.listdir(src)):
        p = os.path.join(src, name)
        if os.path.isfile(p) and name.lower().endswith(exts):
            cp(p, os.path.join(dst, name))
            n += 1
    return n


# 1) runtime + version docs
runtime = os.path.join(ARC, "03_运行产物")
for root, dirs, files in os.walk(R):
    for name in files:
        src = os.path.join(root, name)
        rel = os.path.relpath(src, R)
        cp(src, os.path.join(runtime, rel))
for name in ("JPTest.exe", "JVTest.exe", "PackDump.exe", "Rectest.exe"):
    p = os.path.join(ROOT, "_jp", "out", name)
    if os.path.exists(p):
        cp(p, os.path.join(runtime, name))

ver = os.path.join(ARC, "00_版本")
for name in ("VERSION.md", "JPVoice.sha256", "安装说明.md"):
    cp(os.path.join(R, name), os.path.join(ver, name))

# 2) code
n = copy_tree_ext(os.path.join(ROOT, "_jp"), os.path.join(ARC, "04_代码", "_jp"),
                  (".c", ".h", ".rc", ".ico", ".cmd"))
print("_jp synced", n)
n = copy_tree_ext(os.path.join(ROOT, "_analysis"), os.path.join(ARC, "04_代码", "_analysis"),
                  (".py", ".ps1"))
print("_analysis top synced", n)
n = copy_tree_ext(os.path.join(ROOT, "_analysis", "re"),
                  os.path.join(ARC, "04_代码", "_analysis", "re"), (".py", ".js"))
print("_analysis/re synced", n)

# 3) docs
n = copy_tree_ext(os.path.join(ROOT, "_analysis"), os.path.join(ARC, "05_文档", "进展记录"), (".md",))
print("进展记录 synced", n)
notes_dst = os.path.join(ARC, "05_文档", "notes")
os.makedirs(notes_dst, exist_ok=True)
n = 0
for name in sorted(os.listdir(os.path.join(REL, "notes"))):
    if name.endswith(".md"):
        cp(os.path.join(REL, "notes", name), os.path.join(notes_dst, name))
        n += 1
cp(os.path.join(REL, "history.tsv"), os.path.join(notes_dst, "history.tsv"))
print("notes synced", n)

# 4) quiz9 + answers9
qsrc = os.path.join(ROOT, "_analysis", "quiz9")
qdst = os.path.join(ARC, "02_问卷与答案", "quiz9")
n = 0
for name in sorted(os.listdir(qsrc)):
    p = os.path.join(qsrc, name)
    if os.path.isfile(p) and name.lower().endswith((".html", ".tsv")):
        cp(p, os.path.join(qdst, name))
        n += 1
print("quiz9 pages/prefill synced", n)

asrc = os.path.join(ROOT, "_answer", "quiz9")
adst = os.path.join(ARC, "02_问卷与答案", "answers9")
os.makedirs(adst, exist_ok=True)
n = 0
for name in sorted(os.listdir(asrc)):
    p = os.path.join(asrc, name)
    if os.path.isfile(p) and name.endswith(".tsv"):
        cp(p, os.path.join(adst, name))
        n += 1
if os.path.isdir(os.path.join(asrc, "checks")):
    for root, dirs, files in os.walk(os.path.join(asrc, "checks")):
        rel = os.path.relpath(root, asrc)
        for f in files:
            cp(os.path.join(root, f), os.path.join(adst, rel, f))
print("answers9 synced", n)

# 5) release assets and docs
pub = os.path.join(ARC, "发布")
os.makedirs(pub, exist_ok=True)
for v in ("v1.3.10", "v1.3.11"):
    for prefix in ("voice_patch", "locale_patch", "source"):
        name = "%s_%s.zip" % (prefix, v)
        p = os.path.join(REL, name)
        if os.path.exists(p):
            cp(p, os.path.join(pub, name))
            print("release +", name)
for name in sorted(os.listdir(os.path.join(REL, "notes"))):
    if name.endswith(".md"):
        cp(os.path.join(REL, "notes", name), os.path.join(pub, "notes", name))
os.makedirs(os.path.join(pub, "notes"), exist_ok=True)
cp(os.path.join(REL, "history.tsv"), os.path.join(pub, "history.tsv"))
cp(os.path.join(R, "安装说明.md"), os.path.join(pub, "安装说明.md"))
cp(os.path.join(R, "安装说明.md"), os.path.join(pub, "安装说明_v1.3.11.md"))
cp(os.path.join(R, "VERSION.md"), os.path.join(pub, "VERSION_v1.3.11.md"))
cp(os.path.join(R, "JPVoice.sha256"), os.path.join(pub, "JPVoice_v1.3.11.sha256"))
cp(os.path.join(R10, "安装说明.md"), os.path.join(pub, "安装说明_v1.3.10.md"))
cp(os.path.join(R10, "VERSION.md"), os.path.join(pub, "VERSION_v1.3.10.md"))
cp(os.path.join(R10, "JPVoice.sha256"), os.path.join(pub, "JPVoice_v1.3.10.sha256"))
if os.path.exists(os.path.join(REL, "源码说明.md")):
    cp(os.path.join(REL, "源码说明.md"), os.path.join(pub, "源码说明.md"))

# 6) checksums
lines = []
for root, dirs, files in os.walk(qdst):
    for f in sorted(files):
        p = os.path.join(root, f)
        relp = os.path.relpath(p, os.path.join(ARC, "02_问卷与答案")).replace(os.sep, "/")
        lines.append("%s  %s" % (sha(p), relp))
with open(os.path.join(ARC, "02_问卷与答案", "quiz9.sha256"), "w",
          encoding="utf-8", newline="\n") as f:
    f.write("# quiz9 全量版（2026-12-21 同步；含全部文件）\n" + "\n".join(sorted(lines)) + "\n")
print("wrote quiz9.sha256", len(lines))

lines = []
for root, dirs, files in os.walk(pub):
    for f in sorted(files):
        p = os.path.join(root, f)
        if os.path.abspath(p) == os.path.abspath(os.path.join(pub, "SHA256.txt")):
            continue
        relp = os.path.relpath(p, pub).replace(os.sep, "/")
        lines.append("%s  %s" % (sha(p), relp))
with open(os.path.join(pub, "SHA256.txt"), "w", encoding="utf-8", newline="\n") as f:
    f.write("# 发布目录 SHA256（2026-12-21 同步）\n" + "\n".join(sorted(lines)) + "\n")
print("wrote 发布/SHA256.txt", len(lines))
