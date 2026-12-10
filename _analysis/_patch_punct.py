# -*- coding: utf-8 -*-
"""_patch_punct.py — 把纯标点行的闸放宽成按原文长度判断（「…………」要能认）。"""
p = r"D:\Cyc Rose\Bara_re\_jp\jpvoice.c"
s = open(p, encoding="utf-8", newline="").read()
old = '''        /* 纯标点行：多数是「」这种空引号，认不出也不该认。
           但「…………」这种是有录音的（问卷里也填了），所以放宽成长度 >= 4 才跳过。 */
        if (nn <= 0 || (real == 0 && nn < 4))
            return;'''
new = '''        /* 纯标点行：多数是「」这种空引号，认不出也不该认（以前会把整屏的
           「」都当成同一句反复播）。但「…………」这种**是有录音的**（问卷里
           也填了 ID），归一化之后它也是「」，所以这里改成按［原文长度］放行：
           UTF-8 下 >= 12 字节（= 4 个字）才允许拿去认。 */
        if (nn <= 0 || (real == 0 && lstrlenA(src) < 12))
            return;'''
print("jpvoice.c:", s.count(old))
s = s.replace(old, new)
open(p, "w", encoding="utf-8", newline="").write(s)

p2 = r"D:\Cyc Rose\Bara_re\_analysis\sim_recplay.py"
t = open(p2, encoding="utf-8").read()
old2 = '        if not REAL.search(src) and len(norm(src)) < 4:'
new2 = '        if not REAL.search(src) and len(src.encode("utf-8")) < 12:'
print("sim_recplay.py:", t.count(old2))
t = t.replace(old2, new2)
open(p2, "w", encoding="utf-8", newline="").write(t)
