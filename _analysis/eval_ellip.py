"""eval_ellip.py — 对比旧/新 JPVoice.dll 在 16 章显示行上的匹配结果。

新 DLL 增加了"忽略行首省略号"的兜底（引擎会把「……はっ」画成「…はっ」/「はっ」）。
这里逐章喂 pcfeed_<章>.txt，解析 %TEMP%\\JPVoice.log 的 SELF/SEL/NOMAP：
  - 恢复：旧 NOMAP → 新 SEL
  - 风险：旧 SEL → 新 SEL 但 rec 变了（可能是被兜底抢走）
  - 退化：旧 SEL → 新 NOMAP

用法: python _analysis/eval_ellip.py [--new-only]
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = ROOT
EVAL = os.path.join(ROOT, "_analysis", "eval")
JV = os.path.join(GAME, "JVTest.exe")
DLL = os.path.join(GAME, "JPVoice.dll")
OLD = os.path.join(GAME, "JPVoice.dll.bak-before-ellip")
NEW = os.path.join(ROOT, "_jp", "out", "JPVoice.dll")
LOG = os.path.join(tempfile.gettempdir(), "JPVoice.log")

CHAPS = ["0102", "0103", "0104", "0105", "0106", "0107",
         "0304", "0305", "0306", "0307", "0405", "0406", "0407",
         "0506", "0507", "0607"]


def run(ch, dll):
    feed = os.path.join(EVAL, "pcfeed_%s.txt" % ch)
    if not os.path.exists(feed):
        return None
    shutil.copy2(dll, DLL)
    try:
        os.remove(LOG)
    except OSError:
        pass
    subprocess.run([JV, "-c", str(int(ch)), feed], cwd=GAME,
                   capture_output=True, timeout=600)
    out = []
    if not os.path.exists(LOG):
        return out
    cur = None
    for line in open(LOG, encoding="utf-8", errors="replace"):
        p = line.rstrip("\r\n").split("\t")
        if len(p) < 4:
            continue
        kind, arg, txt = p[1], p[2], "\t".join(p[3:])
        if kind == "SELF":
            cur = {"text": txt, "rec": None, "id": None, "key": None}
            out.append(cur)
        elif kind in ("SEL",) and cur is not None:
            cur["rec"] = arg
            cur["key"] = txt
        elif kind in ("AV-DRY", "AV-PC", "LOAD", "NATIVE-PLAY") and cur is not None:
            if cur["id"] is None:
                cur["id"] = txt
        elif kind == "NOMAP" and cur is not None and cur["rec"] is None:
            pass
    return out


def main():
    newonly = "--new-only" in sys.argv
    tot = {"old_ok": 0, "new_ok": 0, "rec": 0, "recovered": 0, "regress": 0}
    detail = []
    for ch in CHAPS:
        new = run(ch, NEW)
        if new is None:
            continue
        if newonly:
            old = []
        else:
            old = run(ch, OLD)
        if not newonly:
            run(ch, NEW)          # 把新 DLL 放回去（run 会覆盖）
        n_old = sum(1 for r in old if r["rec"])
        n_new = sum(1 for r in new if r["rec"])
        tot["old_ok"] += n_old
        tot["new_ok"] += n_new
        for i, r in enumerate(new):
            o = old[i] if i < len(old) else None
            if o is None:
                continue
            if r["rec"] and o["rec"] and r["rec"] != o["rec"]:
                tot["rec"] += 1
                detail.append(("REC", ch, r["text"][:40], o["rec"], r["rec"]))
            elif r["rec"] and not o["rec"]:
                tot["recovered"] += 1
                detail.append(("NEW", ch, r["text"][:40], "-", r["rec"]))
            elif o["rec"] and not r["rec"]:
                tot["regress"] += 1
                detail.append(("LOST", ch, r["text"][:40], o["rec"], "-"))
        print("%s 旧 %d / 新 %d （共 %d 行）" % (ch, n_old, n_new, len(new)))

    shutil.copy2(NEW, DLL)
    print()
    print("合计：旧匹配 %d → 新匹配 %d  (+%d)"
          % (tot["old_ok"], tot["new_ok"], tot["new_ok"] - tot["old_ok"]))
    print("  新救回 %d，rec 变化 %d，退化 %d"
          % (tot["recovered"], tot["rec"], tot["regress"]))
    for k, ch, t, a, b in detail[:40]:
        print("   %-4s %s %-42s %s -> %s" % (k, ch, t, a, b))
    if len(detail) > 40:
        print("   ... 共 %d 条" % len(detail))
    return 0


if __name__ == "__main__":
    sys.exit(main())
