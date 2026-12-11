"""_waittest.py — 用日志统计判定："自动翻页到底等不等语音"。

做法：对每一个"新行"，取
    · 文字长度（LINE 日志里那一段台词的字数，多段折行累加）
    · 该行引擎自己播的语音时长（PC 事件归到这一行，id 查 cdvaw\\<前缀>.vtb+.vpk）
    · 这一行到下一行的间隔
然后比较两个模型：
    A（只看文字）  gap ≈ k * len
    B（文字+语音） gap ≈ k * len + voice
做法就是看 "gap 和 len 的残差" 是否与 voice 时长相关（相关系数）。

用法：python _analysis\\re\\_waittest.py [只看最后N行=120]
"""
import bisect
import os
import re
import struct
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
LOG = os.path.join(os.environ["TEMP"], "JPVoice.log")
ROOT = r"D:\Cyc Rose\Bara_re"
_DUR = {}


def vtb_dur(prefix):
    if prefix in _DUR:
        return _DUR[prefix]
    vtb = os.path.join(ROOT, "cdvaw", prefix + ".vtb")
    vpk = os.path.join(ROOT, "cdvaw", prefix + ".vpk")
    out = {}
    if os.path.exists(vtb) and os.path.exists(vpk):
        vt = open(vtb, "rb").read()
        vp = open(vpk, "rb").read()
        for k in range(len(vt) // 12):
            rid = vt[k * 12:k * 12 + 8].rstrip(b"\0").decode("latin1")
            off = struct.unpack_from("<I", vt, k * 12 + 8)[0]
            try:
                dsz = struct.unpack_from("<I", vp, 0x40 + off + 40)[0]
                rate = struct.unpack_from("<I", vp, 0x40 + off + 24)[0]
                if rate:
                    out[rid] = dsz / 2.0 / rate
            except Exception:
                pass
    _DUR[prefix] = out
    return out


def dur_ms(vid):
    for n in (2, 4):
        t = vtb_dur(vid[:n])
        if vid in t:
            return t[vid] * 1000.0
    return 0


def main():
    tail = int(sys.argv[1]) if len(sys.argv) > 1 else 120
    line_t, rec2, pc, linetxt = [], [], [], []
    for ln in open(LOG, encoding="utf-8", errors="replace"):
        p = ln.split("\t")
        if len(p) < 3 or not p[0].isdigit():
            continue
        t, k = int(p[0]), p[1]
        if k == "LINE" and len(p) >= 4:
            line_t.append((t, p[3]))
        elif k == "REC2":
            m = re.search(r"chap=(\d+) rec=(\d+)", p[3])
            if m:
                rec2.append((t, int(m.group(1)), int(m.group(2))))
        elif k == "PC":
            pc.append((t, p[3].strip()))

    rows, last = [], None
    for t, c, r in rec2:
        if (c, r) != last:
            last = (c, r)
            rows.append(dict(t=t, chap=c, rec=r, text="", voice=0))
    lt = [x[0] for x in line_t]
    for i, row in enumerate(rows):
        end = rows[i + 1]["t"] if i + 1 < len(rows) else row["t"] + 8000
        a = bisect.bisect_left(lt, row["t"] - 50)
        b = bisect.bisect_left(lt, end - 50)
        row["text"] = "".join(x[1] for x in line_t[a:b])
        # 引擎语音：归给"第一个 t >= 事件 t"的行
        row["voice"] = 0
    for t, vid in pc:
        j = bisect.bisect_left([r["t"] for r in rows], t)
        if 0 <= j < len(rows):
            rows[j]["voice"] += dur_ms(vid)
    for i in range(len(rows) - 1):
        rows[i]["gap"] = rows[i + 1]["t"] - rows[i]["t"]
    data = [r for r in rows[:-1] if "gap" in r and len(r["text"]) >= 6]
    data = data[-tail:]
    if len(data) < 8:
        print("样本太少（%d）" % len(data))
        return

    import statistics
    n = len(data)
    xs = [len(r["text"]) for r in data]
    vs = [r["voice"] for r in data]
    gs = [r["gap"] for r in data]

    def corr(a, b):
        ma, mb = statistics.mean(a), statistics.mean(b)
        num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
        da = sum((x - ma) ** 2 for x in a) ** 0.5
        db = sum((y - mb) ** 2 for y in b) ** 0.5
        return num / (da * db) if da and db else 0.0

    # 只用"没有语音"的行拟合 gap = a*len + b
    nov = [(len(r["text"]), r["gap"]) for r in data if r["voice"] == 0]
    print("样本 %d 行（其中无语音 %d 行）" % (n, len(nov)))
    if len(nov) >= 6:
        sx = sum(x for x, _ in nov)
        sy = sum(y for _, y in nov)
        sxx = sum(x * x for x, _ in nov)
        sxy = sum(x * y for x, y in nov)
        k = (len(nov) * sxy - sx * sy) / (len(nov) * sxx - sx * sx)
        b0 = (sy - k * sx) / len(nov)
        print("无语音行拟合：gap ≈ %.1fms * 字 + %.0fms" % (k, b0))
        resid = [(r["gap"] - (k * len(r["text"]) + b0), r["voice"]) for r in data]
        r_ = corr([a for a, _ in resid], [b / 1000.0 for _, b in resid])
        print("残差 与 语音时长 的相关系数 = **%.3f**" % r_)
        print("  样本里带语音的行：%d；这些行残差均值 %.0fms，语音均值 %.0fms"
              % (sum(1 for r in data if r["voice"]),
                 statistics.mean([a for a, v in resid if v]) if any(v for _, v in resid) else 0,
                 statistics.mean([v for _, v in resid if v]) if any(v for _, v in resid) else 0))
    print("\n  t         chap  rec   字数  语音s   间隔s   残差s")
    for r in data[-18:]:
        print("  %-8d  %-4d  %-4d  %-4d  %-6.1f  %-6.2f  %s"
              % (r["t"], r["chap"], r["rec"], len(r["text"]), r["voice"] / 1000,
                 r["gap"] / 1000,
                 "%.2f" % ((r["gap"] - (k * len(r["text"]) + b0)) / 1000) if len(nov) >= 6 else "-"))


main()
