"""把 ini 里的 vstop 设为 0（默认：不掐断），并把上面那行注释改成实话。"""
import sys

p = sys.argv[1] if len(sys.argv) > 1 else "JPVoice.ini"
raw = open(p, "rb").read()
lines = raw.split(b"\r\n")

NOTE = ("; vstop=0：推进到下一句时**不**掐断上一句（0=不掐断 / 1=每句停）。"
        "游戏里那个「音声継続」勾选框的值我们暂时读不到（见 _analysis\\交接_音声继续_没找到那个字段.md）")

out = []
hit = 0
skip_note = False
for l in lines:
    if l.startswith(b"vstop="):
        out.append(NOTE.encode("gbk"))
        out.append(b"vstop=0")
        hit += 1
        skip_note = True
    elif skip_note and l.startswith("; vstop=".encode("gbk")):
        skip_note = False          # 删掉旧的 vstop 注释
        continue
    else:
        out.append(l)
assert hit == 1, hit
open(p, "wb").write(b"\r\n".join(out))
print("vstop=0 写好")
