# -*- coding: utf-8 -*-
"""_autofilltest.py — 真浏览器验证：载入时自动补齐会填，但**手动清空后不再自动填回来**。

做法：拷一份 quiz6/<章>.html，塞自检脚本，headless Chrome --dump-dom 把结果打回 DOM。
自检步骤：
  1. 记下载入后"黄框（weak）且已填"的行 —— 这些就是自动补齐填的；
  2. 挑第一行，把它清空（setv(no,'')）+ 触发 onblur；
  3. 等一下看它是不是又被填上了（期望：空着不动）；
  4. 再点一次「自动补齐」按钮（applyAutoFill(1)），确认功能本身还在（期望：又填上）。
"""
import io
import os
import re
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
CHROME = r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"
ch = sys.argv[1] if len(sys.argv) > 1 else "0102"

src = os.path.join(ROOT, "_analysis", "quiz6", ch + ".html")
html = io.open(src, encoding="utf-8").read()

TEST = r"""
<script>
window.addEventListener("load", function(){
  var out = [];
  function pick(){
    var ins = document.querySelectorAll("input[id^='in-']");
    for (var i = 0; i < ins.length; i++){
      if (ins[i].classList.contains("weak") && ins[i].value) return ins[i];
    }
    return null;
  }
  var inp = pick();
  if (!inp){ out.push("没有黄框已填的行，测试略过"); }
  else {
    var no = inp.id.slice(3);
    var val0 = inp.value;
    out.push("载入后自动补齐样例：行 " + (parseInt(no, 10) + 1) + " = " + val0);
    // 清空 + 触发 onblur
    inp.value = "";
    setv(no, "");
    try { inp.dispatchEvent(new Event("blur")); } catch(e) { if (inp.onblur) inp.onblur(); }
    setTimeout(function(){
      var now = document.getElementById("in-" + no);
      out.push("清空并失焦后：" + (now.value === "" ? "仍是空的 ✓" : "又被填成 " + now.value + " ✗"));
      // 再点一次「自动补齐」按钮，确认功能还在
      var n = applyAutoFill(1);
      var again = document.getElementById("in-" + no);
      out.push("手动点自动补齐：" + n + " 条，这一行 = " + (again ? (again.value || "(空)") : "(无输入框)"));
      var d = document.createElement("div");
      d.id = "afout";
      d.textContent = "AFTEST||" + out.join(" ;; ") + "||END";
      document.body.appendChild(d);
    }, 60);
  }
});
</script>
"""
out_html = html.replace("</body>", TEST + "</body>")
tmp = os.path.join(tempfile.gettempdir(), "_autofill_%s.html" % ch)
io.open(tmp, "w", encoding="utf-8").write(out_html)

cmd = [CHROME, "--headless", "--disable-gpu", "--no-sandbox", "--window-size=1440,1000",
       "--virtual-time-budget=5000", "--dump-dom", "file:///" + tmp.replace("\\", "/")]
res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
dom = res.stdout or ""
m = re.search(r'<div id="afout">(.*?)</div>', dom, re.S)
if not m:
    print("没拿到结果（dump 长度 %d）" % len(dom))
    print((res.stderr or "")[:800])
else:
    for part in m.group(1).replace("AFTEST||", "").replace("||END", "").split(" ;; "):
        print("  " + part.strip())
