p=r"D:\Cyc Rose\Bara_re\_analysis\export_scene_text.py"
s=open(p,encoding="utf-8").read()
old = """        p = line.rstrip("\\n").split("\\t")
        if len(p) < 7 or p[0] == "file":
            continue
        out[p[0]].append((int(p[1]), p[4], p[6].replace("\\\\n", "\\n")))"""
new = """        p = line.rstrip("\\n").split("\\t")
        if p[0] == "file":
            continue
        # vmc_pairs.tsv 7 列(file rec pos no voice_id txtpos text)
        # psp_pairs.tsv 5 列(file rec no voice_id text)
        if len(p) >= 7:
            rec, vid, text = p[1], p[4], p[6]
        elif len(p) >= 5:
            rec, vid, text = p[1], p[3], p[4]
        else:
            continue
        out[p[0]].append((int(rec), vid, text.replace("\\\\n", "\\n")))"""
assert old in s, "load_pairs 段未找到"
s=s.replace(old,new,1)
open(p,"w",encoding="utf-8",newline="\n").write(s)
print("patched export_scene_text")
