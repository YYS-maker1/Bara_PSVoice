import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
p = r"D:\Cyc Rose\Bara_re\_jp\jpvoice.c"
s = open(p, encoding="utf-8", newline="").read()


def sub(a, b):
    global s
    if a not in s:
        print("MISS:", a[:70])
        return
    s = s.replace(a, b, 1)


sub("#define CFG_MAIN_BYTES 0x800", "#define CFG_MAIN_BYTES 0x2000")

sub(
    '            DWORD v = *(DWORD *)((BYTE *)cg + i * 4);\n'
    '            if (g_cfgSnapOk && v != g_cfgMainSnap[i]) {',
    '            DWORD v = *(DWORD *)((BYTE *)cg + i * 4);\n'
    '            /* 这两个字段每秒都在变（计时/动画），滤掉免得刷屏 */\n'
    '            if (i * 4 == 0x270 || i * 4 == 0x2D8) { g_cfgMainSnap[i] = v; continue; }\n'
    '            if (g_cfgSnapOk && v != g_cfgMainSnap[i]) {',
)

open(p, "w", encoding="utf-8", newline="").write(s)
print("done")
