# -*- coding: utf-8 -*-
"""小幅验证：blprobe 模式下，一个 pass1 判为「无原生语音」的场景（组1 #2 猫）会不会出 PC。"""
import time

src = open(r"D:\Cyc Rose\Bara_re\_analysis\observe_driver.py", encoding="utf-8").read()
src = src.rsplit("main()", 1)[0]
g = {"__name__": "probe"}
exec(compile(src, "observe_driver", "exec"), g)

hwnd, _, _ = g["main_window"](g["find_pid"]())
print("screen:", g["screen_kind"](g["grab"](hwnd)))
if g["screen_kind"](g["grab"](hwnd)) != "list":
    print("不在列表，放弃")
    raise SystemExit
g["set_page"](hwnd, g["load_scenes"]()["geom"], 1)
g["click"](hwnd, 318, 157)          # 组1 第1页第2格 = 猫
time.sleep(3)
print("entry:", g["screen_kind"](g["grab"](hwnd)))
for _ in range(16):
    g["click"](hwnd, 180, 500)
    time.sleep(0.35)
print("after:", g["screen_kind"](g["grab"](hwnd)))
