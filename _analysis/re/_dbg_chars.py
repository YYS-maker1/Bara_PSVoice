import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
for ch in "♪♫▶►■◆○●☆★◎":
    try:
        b = ch.encode("cp932")
        print("%s U+%04X -> %s" % (ch, ord(ch), b.hex()))
    except UnicodeEncodeError as e:
        print("%s U+%04X -> 不在 cp932" % (ch, ord(ch)))
