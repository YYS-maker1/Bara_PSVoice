import io, re
p = r"D:\Cyc Rose\Bara_re-native\JPVoice.ini"
t = io.open(p, encoding="utf-8").read()
subs = {
    "id": "pz000001",
    "verbose": "1",
    "hooks": "1",
    "subst": "1",
    "sequence": "pz000002",
}
for k, v in subs.items():
    t = re.sub(r"(?m)^\s*%s\s*=.*$" % re.escape(k), "%s=%s" % (k, v), t)
io.open(p, "w", encoding="utf-8", newline="\r\n").write(t)
for line in t.splitlines():
    if re.match(r"^\s*(id|verbose|hooks|subst|sequence|autovoice|pak|map)\s*=", line):
        print(line)
