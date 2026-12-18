r"""_q7_prologue.py —— 跑序章（最初から始める → オープニング見ますか？→ はい → 正文）。

从「当前画面已经是序章正文」开始：
  · 每下点 (180,500) 推进
  · 每下 poll 一次日志 → 配 PC 真值进 observed_native.tsv（复用 observe_driver）
  · 停止条件：**连续 25 下没有新的 REC2**，或者画面离开 story（列表/标题/付録/矩阵）
  · 停下后把这整段日志切片（CMPTXT/REC2/PC/AV-DRY/CHAP…）存成
      _analysis\quiz7\scenes\op_0001.tsv
  · 再截一张图 → _analysis\_q7_op_end.png（确认是不是"组合选择页面"）
"""
import os
import time

SRC = r"D:\Cyc Rose\Bara_re\_analysis\quiz9_all_obs\observe_driver.py"
src = open(SRC, encoding="utf-8").read().rsplit("main()", 1)[0]
G = {"__name__": "prologue"}
exec(compile(src, "observe_driver", "exec"), G)

LOG = G["LOG"]
OUT = os.path.join(G["QUIZ7"], "scenes", "op_0001.tsv")


def main():
    hwnd, _, _ = G["main_window"](G["find_pid"]())
    st = G["load_state"]()
    seen = G["load_seen"]()
    stats = st.setdefault("stats", {"clicks": 0, "lines": 0, "pc": 0})
    G["KNOWN_HEADERS"][:] = [gg["header_sig"] for gg in G["load_scenes"]()["groups"]
                             if gg.get("header_sig")]

    start = os.path.getsize(LOG)
    print("起始 log 偏移", start, flush=True)

    n_rec_ok = 0            # 连续没 REC2 的下数
    clicks = 0
    last_reported = 0
    while True:
        if clicks >= 6000:
            print("!! 点了 6000 下还没停，手动停", flush=True)
            break
        G["click"](hwnd, 180, 500)
        clicks += 1
        time.sleep(0.35)
        ev, n_rec, rows = G["poll"](st, seen, stats)
        if n_rec:
            n_rec_ok = 0
        else:
            n_rec_ok += 1
        if clicks % 50 == 0:
            print("点了 %d 下；REC2 安静 %d 下；唯一 id %d"
                  % (clicks, n_rec_ok, len({v[0] for v in seen.values()})), flush=True)
            G["save_state"](st)
        if n_rec_ok >= 25:
            print("连续 25 下没有 REC2 → 停", flush=True)
            break
        k = G["screen_kind"](G["grab"](hwnd))
        if k != "story":
            print("画面变成 %s → 停（点了 %d 下）" % (k, clicks), flush=True)
            break

    end = os.path.getsize(LOG)
    print("结束 log 偏移", end, flush=True)
    G["save_state"](st)

    # 存日志切片
    try:
        with open(LOG, "rb") as f:
            f.seek(start)
            blob = f.read(end - start)
        os.makedirs(os.path.dirname(OUT), exist_ok=True)
        a4 = ""
        lines = []
        for ln in blob.decode("utf-8", "replace").splitlines():
            p = ln.split("\t")
            if len(p) < 3 or not p[0].isdigit():
                continue
            kind = p[1]
            if kind == "COMPOSE":
                m = G["re"].search(r"a4=(\d+)", ln) if hasattr(G.get("re"), "search") else None
                a4 = m.group(1) if m else ""
                continue
            if kind == "CMPTXT":
                if a4 and a4.isdigit() and int(a4) < 400:
                    continue
                txt = p[3].replace("\t", " ") if len(p) > 3 else ""
                lines.append("%s\tCMPTXT\t%s\t%s" % (p[0], a4, txt))
                continue
            if kind in ("REC2", "REC2B", "PC", "PV", "AV-DRY", "AV-PLAY",
                        "NATIVE-PLAY", "PC-EMPTY", "LOAD", "CHAP"):
                payload = p[3].strip().replace("\t", " ") if len(p) > 3 else ""
                lines.append("%s\t%s\t\t%s" % (p[0], kind, payload))
        with open(OUT, "w", encoding="utf-8") as f:
            f.write("# op_0001 序章（最初から始める）clicks=%d\n" % clicks)
            f.write("t\tkind\ta4\tpayload\n")
            f.write("\n".join(lines))
            f.write("\n")
        print("写出 %s（%d 行）" % (OUT, len(lines)), flush=True)
    except OSError as e:
        print("存切片失败", e, flush=True)

    # 截图
    try:
        w, h, raw = G["grab"](hwnd)
        with open(os.path.join(G["QUIZ7"], "op_end_screen.raw"), "wb") as f:
            f.write(("%d %d\n" % (w, h)).encode() + raw)
        print("已存结束画面 op_end_screen.raw", flush=True)
    except Exception as e:                               # noqa: BLE001
        print("截图失败", e, flush=True)


main()
