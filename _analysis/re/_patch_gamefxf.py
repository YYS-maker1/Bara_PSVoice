import io, os, shutil

src = r"D:\Cyc Rose\Bara_re-native\init2\game.fxf"
bak = src + ".bak-orig"
if not os.path.exists(bak):
    shutil.copy2(src, bak)

raw = open(src, "rb").read()
txt = bytes(x ^ 0xFF for x in raw).decode("cp932", "replace")

adds = [
    "",
    "@@ auto test (added by JPVoice probe)",
    "autoDebugMode 1",
    "autoDebugWait 400",
]
if "autoDebugMode" not in txt:
    txt = txt.rstrip("\r\n") + "\r\n" + "\r\n".join(adds) + "\r\n"

out = bytes((ord(c) if ord(c) < 0x100 else 0x3F) for c in txt)
# re-encode properly as cp932
out = txt.encode("cp932", "replace")
open(src, "wb").write(bytes(b ^ 0xFF for b in out))
print("patched", len(raw), "->", len(out))
print(txt[-200:])
