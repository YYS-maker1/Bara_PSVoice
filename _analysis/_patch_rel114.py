# -*- coding: utf-8 -*-
"""_patch_rel114.py — 修正行数统计（去掉注释行）并加千位分隔。"""
p = r"D:\Cyc Rose\Bara_re\_analysis\mk_release_114.py"
s = open(p, encoding="utf-8").read()

old = '''    n_map = lines_of(os.path.join(REL, "JPVoice.map"))
    n_recs = lines_of(os.path.join(REL, "JPVoice.recs"))
    n_rv = lines_of(os.path.join(REL, "JPVoice.recvoice"))'''
new = '''    n_map = lines_of(os.path.join(REL, "JPVoice.map")) - 1      # 去掉首行注释
    n_recs = lines_of(os.path.join(REL, "JPVoice.recs")) - 1
    n_rv = lines_of(os.path.join(REL, "JPVoice.recvoice")) - 1'''
print("count1", s.count(old))
s = s.replace(old, new)

# 行数改成千位分隔（模板里是 %(...)d，换成 format 的逗号写法后再统一 format）
for a, b in (("%(map_n)d 行", "{map_n:,} 行"),
             ("%(recs_n)d 行", "{recs_n:,} 行"),
             ("%(rv_n)d 条", "{rv_n:,} 条"),
             ("%(nent)d 条", "{nent:,} 条"),
             ("%(dnent)d 条", "{dnent:,} 条"),
             ("%(vpk_s)s（%(nent)s 条）", "{vpk_s}（{nent:,} 条）")):
    if a in s:
        s = s.replace(a, b)
        print("replaced", a)
open(p, "w", encoding="utf-8").write(s)
print("ok")
