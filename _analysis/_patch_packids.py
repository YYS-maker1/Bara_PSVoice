# -*- coding: utf-8 -*-
"""_patch_packids.py — 打包清单改成 map(play=1) ∪ recvoice（记录号通道也会播）。"""
p = r"D:\Cyc Rose\Bara_re\_analysis\mkpzvpk.py"
s = open(p, encoding="utf-8").read()
old = '''def needed_entries():
    """JPVoice.map(play=1) ∩ JPVoice.idx 的 AFS 条目号。"""
    ids = set()
    for line in open(os.path.join(ROOT, "JPVoice.map"), encoding="utf-8"):
        p = line.rstrip("\\n").split("\\t")
        if len(p) >= 3 and p[2] == "1" and p[1]:
            ids.add(p[1])'''
new = '''def needed_entries():
    """JPVoice.map(play=1) ∪ JPVoice.recvoice 的语音 ID -> AFS 条目号。

    记录号通道（recplay=1）播的是 recvoice 里的 ID，它们不一定出现在 map 里
    （序章伪章 1000 就完全不在 map 中），所以打包必须把两边并起来。"""
    ids = set()
    for line in open(os.path.join(ROOT, "JPVoice.map"), encoding="utf-8"):
        p = line.rstrip("\\n").split("\\t")
        if len(p) >= 3 and p[2] == "1" and p[1]:
            ids.add(p[1])
    for line in open(os.path.join(ROOT, "JPVoice.recvoice"), encoding="utf-8"):
        if line.startswith("#"):
            continue
        p = line.rstrip("\\n").split("\\t")
        if len(p) >= 3 and p[2] and p[2] != "-":
            ids.add(p[2])'''
print("count", s.count(old))
s = s.replace(old, new)
open(p, "w", encoding="utf-8").write(s)
print("ok")
