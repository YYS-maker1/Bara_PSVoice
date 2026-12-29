# -*- coding: utf-8 -*-
"""Sync v1.4.4 artifacts, quiz10, verification data and BGM data into 成果归档."""
import hashlib
import os
import shutil
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"D:\Cyc Rose\Bara_re"
ARC = r"D:\Cyc Rose\成果归档"
REL = os.path.join(ROOT, "发布")
R = os.path.join(REL, "v1.4.4")


def cp(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest().upper()


def tree_files(src):
    for root, dirs, names in os.walk(src):
        for name in names:
            yield os.path.join(root, name)


def copy_tree_all(src, dst):
    n = 0
    for p in tree_files(src):
        rel = os.path.relpath(p, src)
        cp(p, os.path.join(dst, rel))
        n += 1
    return n


def copy_tree_ext(src, dst, exts):
    os.makedirs(dst, exist_ok=True)
    n = 0
    for name in sorted(os.listdir(src)):
        p = os.path.join(src, name)
        if os.path.isfile(p) and name.lower().endswith(exts):
            cp(p, os.path.join(dst, name))
            n += 1
    return n


def write_sha(path, base, prefix=""):
    lines = []
    for p in tree_files(base):
        if os.path.abspath(p) == os.path.abspath(path):
            continue
        rel = os.path.relpath(p, base).replace(os.sep, "/")
        lines.append("%s  %s%s" % (sha(p), prefix, rel))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("# %s\n" % prefix.rstrip("/") if prefix else "# SHA256\n")
        f.write("\n".join(sorted(lines)) + "\n")
    print("wrote", path, len(lines), "entries", flush=True)


# 1) runtime + version docs
runtime = os.path.join(ARC, "03_运行产物")
n = copy_tree_all(R, runtime)
print("runtime synced", n, flush=True)
for name in ("JPTest.exe", "JVTest.exe", "PackDump.exe", "Rectest.exe"):
    p = os.path.join(ROOT, "_jp", "out", name)
    if os.path.exists(p):
        cp(p, os.path.join(runtime, name))
ver = os.path.join(ARC, "00_版本")
for name in ("VERSION.md", "JPVoice.sha256", "安装说明.md"):
    cp(os.path.join(R, name), os.path.join(ver, name))

# 2) code
codedir = os.path.join(ARC, "04_代码")
n = copy_tree_ext(os.path.join(ROOT, "_jp"), os.path.join(codedir, "_jp"),
                  (".c", ".h", ".rc", ".ico", ".cmd", ".inc"))
print("_jp synced", n, flush=True)
n = copy_tree_ext(os.path.join(ROOT, "_analysis"), os.path.join(codedir, "_analysis"),
                  (".py", ".ps1"))
print("_analysis top synced", n, flush=True)
n = copy_tree_ext(os.path.join(ROOT, "_analysis", "re"),
                  os.path.join(codedir, "_analysis", "re"), (".py", ".js"))
print("_analysis/re synced", n, flush=True)
n = copy_tree_ext(os.path.join(ROOT, "_analysis", "pc_psp_test"),
                  os.path.join(codedir, "_analysis", "pc_psp_test"), (".py",))
print("pc_psp_test scripts synced", n, flush=True)

# 3) docs
docs = os.path.join(ARC, "05_文档", "进展记录")
n = copy_tree_ext(os.path.join(ROOT, "_analysis"), docs, (".md",))
print("top docs synced", n, flush=True)
n = copy_tree_ext(os.path.join(ROOT, "_analysis", "pc_psp_test"), docs, (".md",))
print("verification docs synced", n, flush=True)
notes_dst = os.path.join(ARC, "05_文档", "notes")
os.makedirs(notes_dst, exist_ok=True)
n = 0
for name in sorted(os.listdir(os.path.join(REL, "notes"))):
    if name.endswith(".md"):
        cp(os.path.join(REL, "notes", name), os.path.join(notes_dst, name))
        n += 1
cp(os.path.join(REL, "history.tsv"), os.path.join(notes_dst, "history.tsv"))
cp(os.path.join(REL, "源码说明.md"), os.path.join(ARC, "05_文档", "源码说明.md"))
print("notes synced", n, flush=True)

# 4) quiz10 pages/prefill/answers
qsrc = os.path.join(ROOT, "_analysis", "quiz10")
qdst = os.path.join(ARC, "02_问卷与答案", "quiz10")
nq = 0
for p in tree_files(qsrc):
    cp(p, os.path.join(qdst, os.path.relpath(p, qsrc)))
    nq += 1
print("quiz10 synced", nq, flush=True)
asrc = os.path.join(ROOT, "_answer", "quiz10")
adst = os.path.join(ARC, "02_问卷与答案", "answers10")
na = 0
for p in tree_files(asrc):
    cp(p, os.path.join(adst, os.path.relpath(p, asrc)))
    na += 1
print("answers10 synced", na, flush=True)

# 5) BGM data
bgm_dst = os.path.join(ARC, "01_素材", "BGM")
os.makedirs(bgm_dst, exist_ok=True)
prefixes = ("bgm_", "event_bgm_", "psp_bgm_", "pc_bgm_", "ps2_bgm_")
nb = 0
for name in sorted(os.listdir(os.path.join(ROOT, "_analysis"))):
    p = os.path.join(ROOT, "_analysis", name)
    if os.path.isfile(p) and name.startswith(prefixes) and name.endswith((".tsv", ".txt")):
        cp(p, os.path.join(bgm_dst, name))
        nb += 1
print("BGM data synced", nb, flush=True)

# 6) verification data
vroot = os.path.join(ARC, "07_quiz10验证")
srcroot = os.path.join(ROOT, "_analysis", "pc_psp_test")
copy_tree_all(os.path.join(srcroot, "reports"), os.path.join(vroot, "reports"))
copy_tree_all(os.path.join(srcroot, "runs", "all_pc_quiz10"),
              os.path.join(vroot, "runs", "all_pc_quiz10"))
copy_tree_all(os.path.join(srcroot, "runs", "quiz10_0307_nativefix"),
              os.path.join(vroot, "runs", "quiz10_0307_nativefix"))
cp(os.path.join(srcroot, "state", "pc_checkpoint_all_pc_quiz10.json"),
   os.path.join(vroot, "state", "pc_checkpoint_all_pc_quiz10.json"))
for name in ("all_pc_quiz10_console.log", "all_pc_quiz10_watcher.log",
             "all_pc_quiz10_FINISHED.txt"):
    p = os.path.join(srcroot, "runs", name)
    if os.path.exists(p):
        cp(p, os.path.join(vroot, "logs", name))
for name in ("quiz10_voicepack_stage.log", "quiz10_voicepack_install.log"):
    p = os.path.join(srcroot, "runs", name)
    if os.path.exists(p):
        cp(p, os.path.join(vroot, "logs", name))
for name in ("报告_quiz10全量验证.md", "报告_quiz10语音与原生策略.md",
             "报告_quiz10语音包实装.md", "verify_quiz10.txt",
             "voice_residual_all_pc_quiz10.tsv", "voice_residual_all_pc_quiz10_quiz9.tsv",
             "quiz10_expected_voice.tsv"):
    p = os.path.join(srcroot, name)
    if os.path.exists(p):
        cp(p, os.path.join(vroot, name))

# 6a) dedicated targeted native-fix verification folder
fixsrc = os.path.join(srcroot, "runs", "quiz10_0307_nativefix")
fixdst = os.path.join(ARC, "05_文档", "quiz10_native修正验证")
if os.path.isdir(fixsrc):
    nfix = copy_tree_all(fixsrc, fixdst)
    print("native-fix verification synced", nfix, flush=True)
    fixreadme = """# quiz10 原生语音误标修正验证（0307 スリ / 10:11）

日期：2026-12-29　｜　版本：v1.4.4

- 修正前：native 37 行、PSP 目标 6 条。
- 修正后：native 30 行（仅あずさ、憲兵）、PSP 目标 13 条。
- `verify_quiz10_scene.py`：targets=13、target_ok=13、native_rows=30、
  native_patch_violation=0、native_ok=8、native_silent=22、seq_equal=1、seq_ratio=1.0。
- 7 条恢复目标：PC 1210/1212/1215/1217/1225/1228/1240（掏摸男）。
- 原始日志：`10_11.raw.log`；逐行验证：`verify_10_11.tsv`；事件：`10_11.events.tsv`。

完整背景见 `07_quiz10验证/报告_quiz10语音与原生策略.md`。482 场全量 run 是修正前的数据，
本版未重跑；`报告_quiz10全量验证.md` 已标注为历史口径。
"""
    with open(os.path.join(fixdst, "README.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write(fixreadme)
p = os.path.join(ROOT, "_dist", "quiz10_voicepack", "install_report.json")
if os.path.exists(p):
    cp(p, os.path.join(vroot, "install_report.json"))
# top-level scripts/reports (text only, no screenshots)
sdir = os.path.join(vroot, "scripts")
os.makedirs(sdir, exist_ok=True)
ns = 0
for name in sorted(os.listdir(srcroot)):
    p = os.path.join(srcroot, name)
    if os.path.isfile(p) and name.lower().endswith((".py", ".md", ".txt", ".tsv", ".log")):
        cp(p, os.path.join(sdir, name))
        ns += 1
print("verification scripts synced", ns, flush=True)

# 7) release assets/docs
pub = os.path.join(ARC, "发布")
os.makedirs(pub, exist_ok=True)
for name in ("voice_patch_v1.4.4.zip", "locale_patch_v1.4.4.zip", "source_v1.4.4.zip"):
    cp(os.path.join(REL, name), os.path.join(pub, name))
for name in sorted(os.listdir(os.path.join(REL, "notes"))):
    if name.endswith(".md"):
        cp(os.path.join(REL, "notes", name), os.path.join(pub, "notes", name))
cp(os.path.join(REL, "history.tsv"), os.path.join(pub, "history.tsv"))
cp(os.path.join(R, "安装说明.md"), os.path.join(pub, "安装说明.md"))
cp(os.path.join(R, "安装说明.md"), os.path.join(pub, "安装说明_v1.4.4.md"))
cp(os.path.join(R, "VERSION.md"), os.path.join(pub, "VERSION_v1.4.4.md"))
cp(os.path.join(R, "JPVoice.sha256"), os.path.join(pub, "JPVoice_v1.4.4.sha256"))
cp(os.path.join(REL, "源码说明.md"), os.path.join(pub, "源码说明.md"))

# 8) checksums
lines = []
for base in (qdst, adst):
    for p in tree_files(base):
        lines.append("%s  %s" % (sha(p), os.path.relpath(p, os.path.join(ARC, "02_问卷与答案")).replace(os.sep, "/")))
with open(os.path.join(ARC, "02_问卷与答案", "quiz10.sha256"), "w",
          encoding="utf-8", newline="\n") as f:
    f.write("# quiz10 全量版（v1.4.4，2026-12-29 同步；含问卷、预填与答案）\n")
    f.write("\n".join(sorted(lines)) + "\n")
print("wrote quiz10.sha256", len(lines), flush=True)
write_sha(os.path.join(bgm_dst, "SHA256.txt"), bgm_dst)
write_sha(os.path.join(vroot, "SHA256.txt"), vroot)
write_sha(os.path.join(pub, "SHA256.txt"), pub)
print("DONE", flush=True)
