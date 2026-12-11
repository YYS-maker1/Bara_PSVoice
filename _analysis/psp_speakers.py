"""psp_speakers.py — PSP 版：每条语音 ID 对应的说话人 + 每个说话人的语音数量/时长统计。"""
import sys, os, re, collections

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
A = r"D:\Cyc Rose\Bara_re\_analysis"
SRC = os.path.join(A, "psp_pairs.tsv")
DUR = os.path.join(A, "id_dur.tsv")

dur = {}
for line in open(DUR, encoding="utf-8"):
    p = line.rstrip("\n").split("\t")
    if len(p) == 3 and p[2] and p[2] != "seconds":
        try:
            dur[p[0]] = float(p[2])
        except ValueError:
            pass

NAME = re.compile(r"^[\u3040-\u30ff\u4e00-\u9fffA-Za-zＡ-Ｚａ-ｚ]{1,6}$")

rows = []
for line in open(SRC, encoding="utf-8"):
    p = line.rstrip("\n").split("\t")
    if len(p) < 5 or p[0] == "file":
        continue
    rows.append(p)

last = None
recs = []
for f, rec, no, vid, text in rows:
    parts = [x for x in text.replace("\\n", "\n").split("\n") if x.strip()]
    who, body = None, ""
    if parts:
        head = parts[0].strip()
        if NAME.match(head) and not head.startswith("「") and not head.startswith("bg"):
            who, body = head, "".join(parts[1:])
        else:
            body = "".join(parts)
    if who is None:
        who = last if last else "(旁白/无说话人)"
    else:
        last = who
    recs.append((f, int(rec), vid, who))

voiced = [r for r in recs if r[2]]
by = collections.defaultdict(lambda: {"ids": set(), "lines": 0, "sec": 0.0})
for f, rec, vid, who in voiced:
    d = by[who]
    d["ids"].add(vid)
    d["lines"] += 1
    d["sec"] += dur.get(vid, 0.0)

stat = os.path.join(A, "speaker_stats.tsv")
with open(stat, "w", encoding="utf-8", newline="\n") as f:
    f.write("说话人\t唯一语音\t台词条数\t总时长(秒)\n")
    for who, d in sorted(by.items(), key=lambda x: -len(x[1]["ids"])):
        f.write("%s\t%d\t%d\t%.1f\n" % (who, len(d["ids"]), d["lines"], d["sec"]))

vs = os.path.join(A, "voice_speaker.tsv")
with open(vs, "w", encoding="utf-8", newline="\n") as f:
    f.write("语音ID\t说话人\t章节\t记录号\t秒\n")
    for f2, rec, vid, who in voiced:
        f.write("%s\t%s\t%s\t%d\t%.2f\n" % (vid, who, f2, rec, dur.get(vid, 0)))

tot_ids = len({r[2] for r in voiced})
tot_sec = sum(dur.get(r[2], 0) for r in voiced)
print("PSP：%d 条带语音的记录，%d 个唯一语音 ID，%.1f 小时，%d 个说话人\n"
      % (len(voiced), tot_ids, tot_sec / 3600, len(by)))
print("%-8s %8s %8s %12s" % ("说话人", "唯一语音", "台词条数", "总时长"))
for who, d in sorted(by.items(), key=lambda x: -len(x[1]["ids"])):
    h = int(d["sec"] // 3600); m = int(d["sec"] % 3600 // 60)
    print("%-8s %8d %8d %9s" % (who, len(d["ids"]), d["lines"],
                                ("%d:%02d" % (h, m)) if h else ("%d分" % m)))
