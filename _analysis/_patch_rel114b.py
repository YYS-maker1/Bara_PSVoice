# -*- coding: utf-8 -*-
"""_patch_rel114b.py — 给模板里的 {xxx:,} 占位符补一个 .format 收尾。"""
p = r"D:\Cyc Rose\Bara_re\_analysis\mk_release_114.py"
s = open(p, encoding="utf-8").read()

# 1) VERSION.md：% 格式化之后再补千位
old = '''        "nent": 10025, "dnent": 529,
    }
    open(os.path.join(REL, "VERSION.md"), "w", encoding="utf-8", newline="\\n").write(t)'''
new = '''        "nent": 10025, "dnent": 529,
    }
    t = t.format(map_n=n_map, recs_n=n_recs, rv_n=n_rv, nent=10025, dnent=529)
    open(os.path.join(REL, "VERSION.md"), "w", encoding="utf-8", newline="\\n").write(t)'''
print("ver", s.count(old))
s = s.replace(old, new)

# 2) 安装说明：同上
old2 = '''    inst = inst % {"map_n": n_map,
                   "vpk_s": human(sizes[os.path.join("cdvaw", "pz.vpk")])}'''
new2 = '''    inst = inst % {"vpk_s": human(sizes[os.path.join("cdvaw", "pz.vpk")])}
    inst = inst.format(map_n=n_map)'''
print("inst", s.count(old2))
s = s.replace(old2, new2)
open(p, "w", encoding="utf-8").write(s)
print("ok")
