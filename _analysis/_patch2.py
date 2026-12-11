p=r"D:\Cyc Rose\Bara_re\_analysis\scene_quiz.py"
s=open(p,encoding="utf-8").read()
old="""                secs[sec].append({"id": sid, "vid": vid, "title": title})
    return secs"""
new="""                secs[sec].append({"id": sid, "vid": vid, "title": title})
    # 同一配对在表里会出现两遍（日×金 / 金×日 内容相同），按"标识+语音ID+标题"去重
    for k, rows in secs.items():
        seen, keep = set(), []
        for r in rows:
            key = (r["id"], r["vid"], r["title"])
            if key in seen:
                continue
            seen.add(key)
            keep.append(r)
        secs[k] = keep
    return secs"""
assert old in s
open(p,"w",encoding="utf-8",newline="\n").write(s.replace(old,new))
print("patched")
