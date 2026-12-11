p=r"D:\Cyc Rose\Bara_re\_analysis\scene_quiz.py"
s=open(p,encoding="utf-8").read()
old = """    pages = []
    for k in pairs:
        pages.append({
            "pair": k,
            "ps": ps2.get(k, []),
            "psp": psp.get(k, []),
            "pc": pc.get(k, []),
        })"""
new = """    # PS 里单列的组，PC 合并到了别的组里（用户确认：要×誠司 在 PC 里并入 要×幹彦）
    MERGE = {"要＆誠司": "要＆幹彦"}
    into = collections.defaultdict(list)
    for src, dst in MERGE.items():
        into[dst].append(src)

    pages = []
    for k in pairs:
        if k in MERGE:
            continue
        ps = list(ps2.get(k, []))
        pspx = list(psp.get(k, []))
        for src in into.get(k, []):
            for x in ps2.get(src, []):
                ps.append({"id": x["id"], "vid": x["vid"],
                           "title": "［%s］%s" % (src, x["title"])})
            for x in psp.get(src, []):
                pspx.append({"id": x["id"], "vid": x["vid"],
                             "title": "［%s］%s" % (src, x["title"])})
        pages.append({
            "pair": k,
            "ps": ps,
            "psp": pspx,
            "pc": pc.get(k, []),
            "note": ("PS 侧已并入 " + "、".join(into[k])) if into.get(k) else "",
        })"""
assert old in s, "未找到 pages 构建段"
s = s.replace(old, new, 1)
# h2 里显示 note
s = s.replace(
  '<small>PS ${pg.ps.length} 条 / PC ${pg.pc.length} 条</small>',
  '<small>PS ${pg.ps.length} 条 / PC ${pg.pc.length} 条${pg.note ? "　—　" + pg.note : ""}</small>')
open(p,"w",encoding="utf-8",newline="\n").write(s)
print("patched")
