# -*- coding: utf-8 -*-
"""从已发布的 发布\\v1.1.4\\{VERSION.md,安装说明.md} 里把"这一版写了什么"抽成
发布\\notes\\v1.1.4.md，并生成 发布\\history.tsv（版本沿革表）。

一次性脚本：把 v1.1.4 的说明固化成 notes，之后 mk_release.py 就能重放它。
"""
import io
import os
import re
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

ROOT = r"D:\Cyc Rose\Bara_re"
REL = os.path.join(ROOT, "发布")
D = os.path.join(REL, "v1.1.4")


def between(text, start, end):
    i = text.index(start) + len(start)
    j = text.index(end, i)
    return text[i:j].strip("\n")


def main():
    vm = open(os.path.join(D, "VERSION.md"), encoding="utf-8").read()
    inst = open(os.path.join(D, "安装说明.md"), encoding="utf-8").read()

    body = between(vm, "## 2. 这一版新做了什么（相对 v1.1.3）", "## 3. 覆盖面")
    limits = between(vm, "## 5. 已知限制", "## 6. 版本沿革")
    hist = between(vm, "## 6. 版本沿革", "## 7. 兼容性说明")
    what = between(inst, "## 三、这一版有什么", "## 四、排错")

    # 版本沿革表：去掉表头与分隔行，只留数据行
    rows = [l for l in hist.split("\n")
            if l.strip().startswith("|") and "版本" not in l and not re.match(r"^\|\s*-{3}", l.strip())]
    os.makedirs(os.path.join(REL, "notes"), exist_ok=True)
    with open(os.path.join(REL, "notes", "v1.1.4.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("# 这一版新做了什么\n%s\n\n# 版本沿革\n%s\n\n# 已知限制\n%s\n\n"
                "# 安装说明·这一版有什么\n%s\n" % (
                    body.strip("\n"),
                    [r for r in rows if "v1.1.4" in r][0].strip(),
                    limits.strip("\n"),
                    what.strip("\n")))

    with open(os.path.join(REL, "history.tsv"), "w", encoding="utf-8", newline="\n") as f:
        f.write("# 版本沿革（mk_release.py 读这个生成 VERSION.md §6；一行一版）\n")
        for r in rows:
            f.write(r.strip().strip("|").strip() + "\n")

    print("notes/v1.1.4.md 与 history.tsv 已生成，历史 %d 行" % len(rows))
    for r in rows:
        print("   " + r.strip())


if __name__ == "__main__":
    main()
