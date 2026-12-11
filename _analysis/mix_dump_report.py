"""mix_dump_report.py —— 看"混音流整段 dump"里到底有什么。

JPVoice.dll（mixdump=1）会在我们每次开播后的 6 秒窗口里，把引擎 44.1kHz
立体声混音流的每次 Lock 整段落盘到 %TEMP%\\JPVoice.mix\\<ms>_s<seq>_o<off>_n<len>.raw
（s16le 交织，无头）。这个脚本把这些文件和 JPVoice.log 对齐成一条时间线。

用法:
  python _analysis/mix_dump_report.py                # 最近一次运行
  python _analysis/mix_dump_report.py --dump-dir X   # 指定 dump 目录
"""
import os
import re
import struct
import sys

import numpy as np

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

TEMP = os.environ.get("TEMP", r"C:\Users\Cecil\AppData\Local\Temp")
LOG = os.path.join(TEMP, "JPVoice.log")
DUMP_DIR = os.path.join(TEMP, "JPVoice.mix")
RATE = 44100
WIN_MS = 50             # 包络窗口
FLOOR_DB = -55.0        # 低于这个当静音


def parse_log(path):
    """返回 (plays, mixes, regs)：plays = [(ms, id)]，mixes = [(ms, info)]"""
    plays, mixes, regs = [], [], []
    if not os.path.exists(path):
        return plays, mixes, regs
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            parts = line.rstrip("\r\n").split("\t")
            if len(parts) < 3:
                continue
            try:
                ms = int(parts[0])
            except ValueError:
                continue
            kind, arg, text = parts[1], parts[2], (parts[3] if len(parts) > 3 else "")
            if kind in ("NATIVE-PLAY", "NATIVE-PC"):
                plays.append((ms, text.strip()))
            elif kind == "MIX":
                mixes.append((ms, text))
            elif kind == "DSREG":
                regs.append((ms, text))
    return plays, mixes, regs


def dump_files(d):
    out = []
    if not os.path.isdir(d):
        return out
    for n in os.listdir(d):
        m = re.match(r"^(\d+)_s(\d+)_o(\d+)_n(\d+)\.raw$", n)
        if m:
            ms, seq, off, ln = (int(x) for x in m.groups())
            out.append((ms, seq, off, ln, os.path.join(d, n)))
    out.sort()
    return out


def envelope(path, win_ms=WIN_MS):
    raw = np.fromfile(path, dtype="<i2")
    if raw.size < 2:
        return np.zeros(0), 0.0
    x = raw.astype(np.float64).reshape(-1, 2).mean(axis=1)   # 立体声取平均
    per = max(1, int(RATE * win_ms / 1000))
    n = len(x) // per
    if n == 0:
        return np.zeros(0), len(x) / RATE
    r = np.sqrt((x[: n * per].reshape(n, per) ** 2).mean(axis=1)) / 32768.0
    return r, len(x) / RATE


def db(v):
    return 20 * np.log10(np.maximum(v, 1e-9))


def spark(r, width=60):
    """把包络压成一行字符，方便肉眼看"哪里有声、哪里断" """
    if len(r) == 0:
        return ""
    idx = np.linspace(0, len(r) - 1, min(width, len(r))).astype(int)
    levels = " .:-=+*#%@"
    out = []
    for i in idx:
        d = float(db(r[i]))
        k = 0 if d < -60 else int(np.clip((d + 60) / 6, 0, 9))
        out.append(levels[k])
    return "".join(out)


def segments(r, win_ms=WIN_MS, thresh_db=-40.0, gap_ms=120):
    """有声段 [(start_s, end_s, peak_db)]，间隔大于 gap_ms 就当两段"""
    if len(r) == 0:
        return []
    on = db(r) > thresh_db
    segs, start = [], None
    gap = max(1, gap_ms // win_ms)
    silent = 0
    for i, v in enumerate(on):
        if v:
            if start is None:
                start = i
            silent = 0
        elif start is not None:
            silent += 1
            if silent >= gap:
                end = i - silent
                segs.append((start * win_ms / 1000, end * win_ms / 1000,
                             float(db(r[start:end + 1]).max())))
                start, silent = None, 0
    if start is not None:
        segs.append((start * win_ms / 1000, len(r) * win_ms / 1000,
                     float(db(r[start:]).max())))
    return segs


def main():
    dump_dir = DUMP_DIR
    if "--dump-dir" in sys.argv:
        dump_dir = sys.argv[sys.argv.index("--dump-dir") + 1]
    log = LOG
    if "--log" in sys.argv:
        log = sys.argv[sys.argv.index("--log") + 1]

    plays, mixes, regs = parse_log(log)
    files = dump_files(dump_dir)

    print(f"log   : {log}")
    print(f"dump  : {dump_dir}")
    print(f"开播 {len(plays)} 次 / MIX 记录 {len(mixes)} 条 / 缓冲登记 {len(regs)} 条 / dump 文件 {len(files)} 个")
    print()

    if regs:
        print("== 缓冲登记（kind=mix 的才是混音流；同一 addr 出现多次 = 地址被复用）==")
        seen = {}
        for ms, text in regs:
            m = re.search(r"seq=(\d+) addr=(\S+) kind=(\w+) bytes=(\d+) ch=(\d+) rate=(\d+)", text)
            if not m:
                continue
            seq, addr, kind, by, ch, rate = m.groups()
            seen.setdefault(addr, []).append((seq, kind))
            if kind != "other":
                print(f"  {ms:>9}ms seq={seq:>3} {kind:<5} {by:>8}B ch={ch} rate={rate} @{addr}")
        reuse = {a: v for a, v in seen.items() if len(v) > 1}
        print(f"  重复地址 {len(reuse)} 个" + ("" if not reuse else
              "（" + ", ".join(f"{a}×{len(v)}" for a, v in list(reuse.items())[:6]) + "）"))
        print()

    if not files:
        print("没有 dump 文件：要么 mixdump=0，要么观察窗口里混音流一次都没被 Lock"
              "（说明认错了缓冲，见 PROGRESS 的下一步 2）。")
        return

    for ms, seq, off, ln, path in files:
        r, dur = envelope(path)
        prev = [(pms, pid) for pms, pid in plays if pms <= ms]
        rel = f"+{(ms - prev[-1][0]) / 1000:.2f}s after {prev[-1][1]}" if prev else "-"
        segs = segments(r)
        print(f"{os.path.basename(path)}  {dur:.2f}s  rms={db(np.sqrt((r ** 2).mean())):.1f}dB  {rel}")
        print(f"  |{spark(r)}|")
        if segs:
            txt = "  ".join(f"{a:.2f}~{b:.2f}s({p:.0f}dB)" for a, b, p in segs)
            print(f"  有声段: {txt}")
        print()


if __name__ == "__main__":
    main()
