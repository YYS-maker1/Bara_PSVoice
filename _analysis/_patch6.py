p=r"D:\Cyc Rose\Bara_re\_analysis\scene_quiz.py"
s=open(p,encoding="utf-8").read()
anchor = """    data = json.dumps(pages, ensure_ascii=False)"""
new_page = """    # 付録里的"月村手記"：活动写真之外的单篇，PS/PC 各一份，单独一页确认
    pages.append({
        "pair": "月村手記（付録）",
        "ps": [{"id": "月村手記", "vid": "", "title": "月村手記（PS 版・有配音）"}],
        "psp": [{"id": "月村手記", "vid": "", "title": "月村手記（PSP 版・有配音）"}],
        "pc": [{"id": "月村手記", "vid": "", "title": "月村手記（PC 版）"}],
        "note": "付録单篇：确认 PS/PC 是同一篇即可（填 1 或留空）",
    })

    data = json.dumps(pages, ensure_ascii=False)"""
assert anchor in s
s=s.replace(anchor, new_page, 1)
open(p,"w",encoding="utf-8",newline="\n").write(s)
print("patched")
