"""_ini_blid_doc.py — 把 ini 里 blbtn/blid 的注释改成"现在的做法"。按字节安全改写。"""
import io
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
INI = r"D:\Cyc Rose\Bara_re\JPVoice.ini"

OLD_BTN = "; 1 = 履历里给「我们补过音」的行画一个 ♪，点它就重放这一句"
NEW_BTN = ("; 1 = 履历里给「我们补过音」的行**我们自己在文本里插**一个 ♪，点它我们自己去播。\n"
           ";     默认 0：现在由下面的 blid 接管（引擎自己画原生 ♪、自己播），\n"
           ";     这条只在想回退到\"自己画/自己接点击\"时才开。")
OLD_ID = "blid=1"
NEW_ID = ("; 1 = 履历里把 pzNNNNNN 写进**引擎自己的 voice id 表**：引擎会自己画粉色 ♪、\n"
          ";     点它引擎自己 PlayVoice→LoadPack 原生播放（音量/混音/人物音量都跟着游戏走）。\n"
          ";     写之前会先预热一次 pz 包（否则第一次点 ♪ 是 LOADMISS 静音）。\n"
          "blid=1")

s = open(INI, encoding="utf-8", newline="").read()
n1 = s.count(OLD_BTN)
n2 = s.count(OLD_ID)
s = s.replace(OLD_BTN, NEW_BTN).replace(OLD_ID, NEW_ID)
open(INI, "w", encoding="utf-8", newline="").write(s)
print("blbtn 注释替换 %d 处，blid 注释替换 %d 处" % (n1, n2))
