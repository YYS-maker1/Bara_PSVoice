import re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
h=open(r"D:\Cyc Rose\Bara_re\_analysis\scene_quiz.html",encoding="utf-8").read()
for k in ('class="col"','tr.used td','id="ps-','markUnclaimed','top:0;z-index:1','max-height:calc(100vh - 180px)'):
    print("%-32s %s" % (k, "✓" if k in h else "✗ 缺失"))
print("col 容器数:", h.count('class="col"'), " PS 行模板:", h.count('id="ps-'))
