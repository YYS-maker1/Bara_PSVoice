# -*- coding: utf-8 -*-
"""检查页面里 onblur / applyAutoFill 的挂载点（确认 onblur 不再触发自动补齐）。"""
import io
import os
import re
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
AN = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
h = io.open(os.path.join(AN, "quiz6", "0102.html"), encoding="utf-8").read()

print("onblur 写法:", sorted(set(re.findall(r'onblur="[^"]*"', h))))
print("applyAutoFill 出现 %d 次：" % h.count("applyAutoFill"))
for i, line in enumerate(h.splitlines(), 1):
    if "applyAutoFill" in line:
        print("   L%-5d %s" % (i, line.strip()[:120]))
