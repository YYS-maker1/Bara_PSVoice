# -*- coding: utf-8 -*-
"""探一下：被迫静音(blprobe=1) 下，原来"补丁自播"的无声场景，引擎到底播不播原生语音。
用 组1 #2「猫」实测：先在场景里走出来到列表，点第 1 页第 2 格（318,157）。
"""
import os
import time

src = open(r"D:\Cyc Rose\Bara_re\_analysis\observe_driver.py", encoding="utf-8").read()
src = src.rsplit("main()", 1)[0]
g = {"__name__": "probe"}
exec(compile(src, "observe_driver", "exec"), g)

hwnd, _, _ = g["main_window"](g["find_pid"]())
print("screen:", g["screen_kind"](g["grab"](hwnd)))

g["advance_until_leave_story"](hwnd, max_clicks=220)
k = g["screen_kind"](g["grab"](hwnd))
print("after advance:", k)
if k == "list":
    g["click"](hwnd, 318, 157)          # 组1 第1页第2格 = 猫
    time.sleep(3)
    print("entry screen:", g["screen_kind"](g["grab"](hwnd)))
    for _ in range(14):
        g["click"](hwnd, 180, 500)
        time.sleep(0.35)

print("done")
