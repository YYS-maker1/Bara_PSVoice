# -*- coding: utf-8 -*-
"""sim_recplay.py — 离线复刻 `RecProbe`（记录号通道），用游戏日志里真实的 compose 序列重放一遍，
   看每一句会不会匹配、会不会播、选的是哪条记录。

支持/复刻的规则：
  · ACCN=3 的"上一段 + 这一段"拼接（长优先）
  · 全文档（recs 每行）+ 前缀窗口档（16 字窗口，等于"buffer 是记录文本的子串"）
  · 闸①：同章多条候选按"只能往后走"挑最小的一条；全文档在无前方候选时退而取最小
  · 闸②：拼起来不足 16 字不查前缀档
  · 章偏好 prefer（上一条认出来的章）→ 查不到再退 spt 章号 hint
  · 纯标点行跳过；名字框只进累积不清状态；同一行重复 compose 不重播
  · 履历/追憶 整屏重刷（突发）不播、不动游标，并把游标退回突发前
  · "拼出来 == 刚才那条记录的全文" → 认领但不重播、不动游标

用法: python _analysis/sim_recplay.py <日志> <起始ms> <结束ms> [章号...]
"""
import collections
import io
import re
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
DROP = set("\u2026\u2015\u2014\u2010\uff0d \t\r\n\u3000")
ACCN = 3
ANCHOR = 16
REAL = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff0-9A-Za-z]")


def norm(s):
    return "".join(c for c in s if c not in DROP)


def load_recs(path):
    full = collections.defaultdict(list)          # key -> [(chap,rec)]
    text = {}                                     # (chap,rec) -> key
    for line in open(path, encoding="utf-8"):
        if line.startswith("#"):
            continue
        p = line.rstrip("\n").split("\t")
        if len(p) < 3:
            continue
        chap, rec, key = int(p[0]), int(p[1]), p[2]
        full[key].append((chap, rec))
        text.setdefault((chap, rec), key)
    return full, text


def load_voice(path):
    v = {}
    for line in open(path, encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) >= 3 and not line.startswith("#"):
            v[(int(p[0]), int(p[1]))] = p[2]
    return v


def win_index(text, chapters):
    """前缀窗口档：16 字窗口 -> [(chap,rec)]，只建这几章的（够用且省内存）"""
    idx = collections.defaultdict(list)
    for (chap, rec), key in text.items():
        if chap not in chapters or len(key) < ANCHOR:
            continue
        for c in range(len(key) - ANCHOR + 1):
            idx[key[c:c + ANCHOR]].append((chap, rec))
    return idx


class Sim:
    def __init__(self, full, text, voice, win):
        self.full, self.text, self.voice, self.win = full, text, voice, win
        self.last = {}                 # chap -> cursor
        self.acc = []
        self.played = None
        self.hits = self.miss = self.plays = 0
        self.times = []
        self.burst = False
        self.snap = {}
        self.snap_valid = False

    def buf_find_full(self, key):
        return self.full.get(key)

    def buf_find_seg(self, key):
        if len(key) < ANCHOR:
            return None
        cands = self.win.get(key[:ANCHOR])
        if not cands:
            return None
        out = []
        for chap, rec in cands:
            t = self.text.get((chap, rec))
            if t and key in t and (chap, rec) not in out:
                out.append((chap, rec))
        return out or None

    def pick(self, cands, prefer, hint, exact):
        def in_ch(pch):
            if pch <= 0:
                return None
            sel = [c for c in cands if c[0] == pch]
            if not sel:
                return None
            last = self.last.get(pch, -1)
            fwd = [c for c in sel if last < 0 or c[1] > last]
            if fwd:
                return min(fwd, key=lambda c: c[1])
            if len(sel) == 1 or exact:
                return min(sel, key=lambda c: c[1])
            return False
        r = in_ch(prefer)
        if r is False:
            return None
        if r:
            return r
        if hint and hint != prefer:
            r = in_ch(hint)
            if r is False:
                return None
            if r:
                return r
        if len(cands) == 1:
            return cands[0]
        return None

    def is_last_full(self, key):
        for chap, cur in self.last.items():
            if cur >= 0 and self.text.get((chap, cur)) == key:
                return (chap, cur)
        return None

    def probe(self, src, ms):
        if not src.strip():
            return None
        if not REAL.search(src) and len(src.encode("utf-8")) < 12:
            return None
        # 突发检测
        self.times = [t for t in self.times if ms - t < 300] + [ms]
        recent = len(self.times) - 1
        if recent == 0:
            self.snap = dict(self.last)
            self.snap_valid = True
        if recent >= 4:
            if not self.burst:
                self.burst = True
                if self.snap_valid:
                    self.last = dict(self.snap)
        elif recent <= 2:
            self.burst = False
        prefer = 0
        if self.last:
            prefer = max(self.last, key=lambda c: self.last[c])
        hint = self.hint
        # 重复 compose
        if self.acc and self.acc[-1] == src:
            return ("DUP", None)
        # 名字框：不清状态（这里只需知道它不影响匹配）
        name = True
        if len(src) > 18 or any(q in src for q in ("「", "『", "（", "(")):
            name = False
        hit = None
        for k in range(min(ACCN, len(self.acc) + 1), 0, -1):
            buf = "".join(self.acc[len(self.acc) - (k - 1):]) + src if k > 1 else src
            key = norm(buf)
            if not key:
                continue
            if k >= 2:
                c = self.is_last_full(key)
                if c:
                    hit = (c[0], c[1], k, "CONT")
                    break
            c = self.pick(self.full.get(key) or [], prefer, hint, True)
            kind = "FULL"
            if not c:
                seg = self.buf_find_seg(key)
                if seg:
                    c = self.pick(seg, prefer, hint, False)
                    kind = "SEG"
            if c:
                hit = (c[0], c[1], k, kind)
                break
        self.acc.append(src)
        if len(self.acc) > ACCN:
            self.acc.pop(0)
        if not hit:
            self.miss += 1
            return None
        chap, rec, k, kind = hit
        if self.burst:
            return ("BURST", (chap, rec, k, kind))
        if kind == "CONT":
            return ("CONT", (chap, rec, k))
        self.last[chap] = rec
        vid = self.voice.get((chap, rec))
        play = False
        if vid and vid != "-" and self.played != (chap, rec):
            play = True
            self.played = (chap, rec)
            self.plays += 1
        self.hits += 1
        return ("HIT", (chap, rec, k, kind, vid or "-", play))


def main():
    log, lo, hi = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    chs = {int(x) for x in sys.argv[4:] if x.isdigit()} or {106}
    full, text = load_recs(ROOT + r"\JPVoice.recs")
    voice = load_voice(ROOT + r"\JPVoice.recvoice")
    win = win_index(text, chs)
    print("recs 全文键 %d 条，窗口 %d 条，recvoice %d 条" % (len(full), len(win), len(voice)))

    rows = []
    for line in open(log, "rb").read().split(b"\n"):
        s = line.rstrip(b"\r").decode("utf-8", "replace")
        if "\tCMPTXT\t" not in s:
            continue
        p = s.split("\t")
        try:
            ms = int(p[0])
        except ValueError:
            continue
        if lo <= ms <= hi:
            rows.append((ms, p[3]))
    print("取日志 %d..%d 的 compose %d 条" % (lo, hi, len(rows)))

    sim = Sim(full, text, voice, win)
    sim.hint = chs and sorted(chs)[0] or 0
    # 可选：--preset 106:3268（把游标预置成上一遍留下的位置） --reset 645000（那一刻清掉游标 = spt 重新打开）
    preset = reset = None
    for i, a in enumerate(sys.argv):
        if a == "--preset":
            preset = sys.argv[i + 1]
        if a == "--reset":
            reset = int(sys.argv[i + 1])
    if preset:
        c, r = preset.split(":")
        sim.last[int(c)] = int(r)
        print("游标预置：%s" % preset)
    if reset:
        print("在 %d 清掉游标（= 重新打开 spt）" % reset)
    for ms, txt in rows:
        if reset and ms >= reset:
            sim.last = {}
            reset = None
        r = sim.probe(txt, ms)
        if r is None:
            print("%7d  ---   %s" % (ms, txt.replace("\n", "|")[:56]))
        else:
            tag, d = r
            if tag == "HIT":
                chap, rec, k, kind, vid, play = d
                print("%7d  HIT %d:%-5d %-4s k=%d %-9s %s%s"
                      % (ms, chap, rec, kind, k, vid, "▶" if play else "·",
                         txt.replace("\n", "|")[:44]))
            else:
                print("%7d  %-5s %s %s" % (ms, tag, d, txt.replace("\n", "|")[:44]))
    print("\n命中 %d，播放 %d，未命中 %d" % (sim.hits, sim.plays, sim.miss))


if __name__ == "__main__":
    main()
