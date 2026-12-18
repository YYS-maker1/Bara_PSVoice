# -*- coding: utf-8 -*-
r"""_q7_scenelist.py —— 从 scene_list_pc.md 生成 _analysis\quiz7\scene_list.json。

网格（实测，客户区坐标）：
    列左边界 193/274/355/436/517/598，宽 76；行上边界 132/179/226/273/320/367/414，高 42
    列 = 日向要 / 炎浦あずさ / 水川抱月 / 木下真弓 / 金子光伸 / 土田逸美
    行 = 同上 6 人 + 月村幹彦（这一行只有「要」那一列有格子）

数据里只有 16 组配对（上半三角 + 要&幹彦 = 月村行第 1 列）；
下半三角是**镜像**（点进去是同一个列表），所以不重复跑。
"""
import json
import os
import re

ROOT = r"D:\Cyc Rose\Bara_re"
SRC = os.path.join(ROOT, "_analysis", "scene_list_pc.md")
OUT = os.path.join(ROOT, "_analysis", "quiz7", "scene_list.json")

# 短名 → (行号, 列号)；月村幹彦没有列
CHARS = {
    "要": (1, 1, "日向 要"),
    "あずさ": (2, 2, "炎浦 あずさ"),
    "抱月": (3, 3, "水川 抱月"),
    "真弓": (4, 4, "木下 真弓"),
    "光伸": (5, 5, "金子 光伸"),
    "憲実": (6, 6, "土田 逸美"),
    "幹彦": (7, 0, "月村 幹彦"),
}

GEOM = {
    "grid": {
        "col_x": [193, 274, 355, 436, 517, 598],     # 左边界
        "row_y": [132, 179, 226, 273, 320, 367, 414],  # 上边界
        "cell_w": 76, "cell_h": 42,
        "cols": ["日向 要", "炎浦 あずさ", "水川 抱月", "木下 真弓", "金子 光伸", "土田 逸美"],
        "rows": ["日向 要", "炎浦 あずさ", "水川 抱月", "木下 真弓", "金子 光伸",
                 "土田 逸美", "月村 幹彦"],
    },
    "list": {
        "col_x": [150, 318, 483, 648],   # 格子中心
        "row_y": [157, 289, 419],
        "per_page": 12,
        "page_up": [400, 87],
        "page_down": [400, 486],
    },
    "nav": {
        "furoku": [95, 215],            # 标题 → 付録
        "event_photo": [404, 302],      # 付録 → 活動写真（中列第 2 只蝴蝶的身体中心）
        "story_click": [180, 470],      # 正文推进
        "back": [400, 300],             # 右键（列表→矩阵→付録→标题）
    },
}


def parse():
    groups, cur = [], None
    head = re.compile(r"^##\s*(.+?)＆(.+?)（(\d+)）")
    row = re.compile(r"^\|\s*(\d+)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*$")
    for line in open(SRC, encoding="utf-8"):
        line = line.rstrip("\n")
        m = head.match(line)
        if m:
            a, b, n = m.group(1), m.group(2), int(m.group(3))
            cur = {"name": "%s＆%s" % (a, b), "a": a, "b": b, "n": n, "scenes": []}
            groups.append(cur)
            continue
        m = row.match(line)
        if m and cur is not None:
            idx, place, vid, title, note = m.groups()
            cur["scenes"].append({
                "idx": int(idx), "place": place, "vid": vid,
                "title": title, "note": note, "done": False,
            })
    return groups


def main():
    groups = parse()
    out = []
    for i, g in enumerate(groups, 1):
        ra, ca, na = CHARS[g["a"]]
        rb, cb, nb = CHARS[g["b"]]
        # 格子 = (第一人在的行, 第二人在的列)
        row, col = ra, cb
        if cb == 0:                 # 第二人是月村（无列）→ 他的格子在第 7 行、第一人的列
            row, col = rb, ca
        out.append({
            "gid": i, "name": g["name"], "list_title": "%s｜%s" % (na, nb),
            "row": row, "col": col, "row_name": na, "col_name": nb,
            "cell_center": [GEOM["grid"]["col_x"][col - 1] + GEOM["grid"]["cell_w"] // 2,
                            GEOM["grid"]["row_y"][row - 1] + GEOM["grid"]["cell_h"] // 2],
            "n_scenes": len(g["scenes"]),
            "pages": (len(g["scenes"]) + 11) // 12,
            "scenes": g["scenes"],
        })

    # 已有进度就继承 done 标记（断点续跑）
    if os.path.exists(OUT):
        try:
            old = json.load(open(OUT, encoding="utf-8"))
            done = set()
            for og in old.get("groups", []):
                for os_ in og.get("scenes", []):
                    if os_.get("done"):
                        done.add((og["gid"], os_["idx"]))
            for g in out:
                for s in g["scenes"]:
                    if (g["gid"], s["idx"]) in done:
                        s["done"] = True
            print("继承已有进度：%d 个场景已 done" % len(done))
        except Exception as e:                       # noqa: BLE001
            print("旧 scene_list.json 读不了，忽略：%s" % e)

    data = {"geom": GEOM, "built": "from scene_list_pc.md", "groups": out}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    tmp = OUT + ".tmp"
    json.dump(data, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(tmp, OUT)

    tot = sum(g["n_scenes"] for g in out)
    print("组数 %d，场景总数 %d" % (len(out), tot))
    for g in out:
        print("  %2d. %-10s 行%d 列%d 格心%s  %2d 场 / %d 页"
              % (g["gid"], g["name"], g["row"], g["col"], g["cell_center"],
                 g["n_scenes"], g["pages"]))
    print("→ %s" % OUT)


main()
