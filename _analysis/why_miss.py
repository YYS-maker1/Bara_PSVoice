"""why_miss.py — 看某章漏配的原因：把漏掉的记录文本、它前后实际播了什么打出来。"""
import sys, os, difflib, collections
sys.path.insert(0, r"D:\Cyc Rose\Bara_re\_analysis")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import eval_chapters as E

tag = sys.argv[1] if len(sys.argv) > 1 else "0105"
limit = int(sys.argv[2]) if len(sys.argv) > 2 else 12

rows = E.load_rows()[tag]
feed, expect = E.build_feed(rows)
played, ambig, stats = E.run_chapter(tag, feed, chapter=int(tag))
exp_ids = [e[1] for e in expect]
sm = difflib.SequenceMatcher(a=exp_ids, b=played, autojunk=False)

byrec = {r: (v, t) for r, v, t in rows}
shown = 0
for op, i1, i2, j1, j2 in sm.get_opcodes():
    if op == "equal":
        continue
    for i in range(i1, i2):
        rec, vid = expect[i]
        text = byrec.get(rec, ("", ""))[1].replace("\\n", "|")[:60]
        near = played[max(0, j1 - 1):j2 + 1]
        print("%-6s rec=%-5d id=%-9s 期望文本 %s" % (op, rec, vid, text))
        print("        相邻实播: %s" % (near,))
        shown += 1
        if shown >= limit:
            break
    if shown >= limit:
        break

print("\n--- 这些漏掉的 ID 在整章里出现几次（同 ID 多记录？）---")
cnt = collections.Counter(exp_ids)
for i in range(min(len(exp_ids), 0)):
    pass
miss = []
for op, i1, i2, j1, j2 in sm.get_opcodes():
    if op == "equal":
        continue
    miss.extend(exp_ids[i1:i2])
for m in collections.Counter(miss).most_common(10):
    print("  %s x%d" % m)
