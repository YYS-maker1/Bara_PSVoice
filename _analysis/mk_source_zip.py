# -*- coding: utf-8 -*-
"""mk_source_zip.py — 打源码包（_jp 源码 + _analysis 脚本与文档）。

用法：py _analysis\\mk_source_zip.py v1.3.0-beta
"""
import io
import os
import sys

# 注意：`py _analysis\xx.py` 会把 _analysis 放到 sys.path[0]，于是 `import zipfile`
# 会先撞上 _analysis 里同名的本地模块（实测撞到 grp.py，它在 import 时就打一堆东西）。
# 这个脚本不需要本目录的任何模块，先把脚本目录从 sys.path 里摘掉，再 import 标准库。
sys.path[:] = [p for p in sys.path
               if os.path.abspath(p or ".") != os.path.dirname(os.path.abspath(__file__))]

import zipfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"D:\Cyc Rose\Bara_re"
ver = sys.argv[1] if len(sys.argv) > 1 else "v1.3.0-beta"
dst = os.path.join(ROOT, "发布", "source_%s.zip" % ver)

JP_EXT = (".c", ".h", ".rc", ".ico", ".cmd", ".txt")
SKIP_DIR = {"out", "backup-20261207"}


def add(z, path, arc):
    zi = zipfile.ZipInfo.from_file(path, arc)
    zi.compress_type = zipfile.ZIP_DEFLATED
    with open(path, "rb") as fh, z.open(zi, "w", force_zip64=True) as out:
        while True:
            b = fh.read(1 << 20)
            if not b:
                break
            out.write(b)


def main():
    if os.path.exists(dst):
        os.remove(dst)
    n = 0
    with zipfile.ZipFile(dst, "w", allowZip64=True) as z:
        add(z, os.path.join(ROOT, "发布", "源码说明.md"), "源码说明.md")
        n += 1
        # README / VERSION 也放进来（2026-12-13 起）：源码包自己就能说明是哪一版
        for extra in ("README.md", "VERSION.md"):
            p = os.path.join(ROOT, extra)
            if os.path.isfile(p):
                add(z, p, extra)
                n += 1
        # 各版发版说明（gitee release 正文）也一起带上，方便对照。
        # 当前版本的 .release.md 含本包 SHA256，带进去会自引用导致哈希循环；
        # 因此源码包里放不带附件哈希的当前版说明，历史版本照旧带 .release.md。
        notes = os.path.join(ROOT, "发布", "notes")
        if os.path.isdir(notes):
            for f in sorted(os.listdir(notes)):
                p = os.path.join(notes, f)
                if not os.path.isfile(p):
                    continue
                if f.endswith(".release.md"):
                    if f == ver + ".release.md":
                        continue
                    add(z, p, "docs/" + f)
                    n += 1
                elif f == ver + ".md":
                    add(z, p, "docs/" + f)
                    n += 1
        for f in sorted(os.listdir(os.path.join(ROOT, "_jp"))):
            p = os.path.join(ROOT, "_jp", f)
            if not os.path.isfile(p) or not f.lower().endswith(JP_EXT):
                continue
            add(z, p, "_jp/" + f)
            n += 1
        a = os.path.join(ROOT, "_analysis")
        for f in sorted(os.listdir(a)):
            p = os.path.join(a, f)
            if not os.path.isfile(p):
                continue
            if not f.lower().endswith((".py", ".md")):
                continue
            add(z, p, "_analysis/" + f)
            n += 1
        re_dir = os.path.join(a, "re")
        for f in sorted(os.listdir(re_dir)):
            p = os.path.join(re_dir, f)
            if os.path.isfile(p) and f.lower().endswith((".py", ".js")):
                add(z, p, "_analysis/re/" + f)
                n += 1
        # v1.4.0: BGM runtime policy tables (needed by the DLL at run time)
        for f in sorted(os.listdir(a)):
            if f.startswith("bgm_runtime_") and f.endswith(".tsv"):
                add(z, os.path.join(a, f), "_analysis/" + f)
                n += 1
        # v1.4.3: manual line-policy override (needed to regenerate the
        # final-duel PC stop pass at 0102/2934)
        f = "bgm_linepolicy_overrides.tsv"
        p = os.path.join(a, f)
        if os.path.isfile(p):
            add(z, p, "_analysis/" + f)
            n += 1
        # v1.4.0: quiz10 questionnaire/prefill and answer export
        for sub, arc in ((os.path.join(a, "quiz10"), "_analysis/quiz10"),
                         (os.path.join(ROOT, "_answer", "quiz10"), "_answer/quiz10")):
            if not os.path.isdir(sub):
                continue
            for f in sorted(os.listdir(sub)):
                p = os.path.join(sub, f)
                if os.path.isfile(p):
                    add(z, p, arc + "/" + f)
                    n += 1
        # v1.4.0: final quiz10 verification reports and expected table
        for f in ("报告_quiz10全量验证.md", "报告_quiz10语音与原生策略.md",
                  "报告_quiz10语音包实装.md", "verify_quiz10.txt",
                  "quiz10_expected_voice.tsv"):
            p = os.path.join(a, "pc_psp_test", f)
            if os.path.isfile(p):
                add(z, p, "_analysis/pc_psp_test/" + f)
                n += 1
    print("源码包 %s：%d 个文件，%.2f MB" % (dst, n, os.path.getsize(dst) / 1e6))


main()
