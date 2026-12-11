import json, collections, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
types=collections.Counter()
samples={}
with open("sess_a.jsonl",encoding="utf-8") as f:
    for line in f:
        line=line.strip()
        if not line: continue
        try: o=json.loads(line)
        except Exception: continue
        t=o.get("type","?")
        types[t]+=1
        if t not in samples: samples[t]=o
print("事件类型:", dict(types))
for t,o in samples.items():
    print("="*60)
    print(t, "->", list(o.keys()))
    s=json.dumps(o, ensure_ascii=False)[:400]
    print(s)
