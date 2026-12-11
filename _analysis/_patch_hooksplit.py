import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
p = r"D:\Cyc Rose\Bara_re\_jp\jpvoice.c"
s = open(p, encoding="utf-8", newline="").read()


def sub(a, b):
    global s
    if a not in s:
        print("MISS:", a[:60])
        return
    s = s.replace(a, b, 1)


sub(
    "static int  g_dshook = -1;",
    "static int  g_dshook = -1;\n"
    "/* 三个入口钩子可以单独关（默认都开）：用来二分到底是哪一个把游戏弄崩的 */\n"
    "static int  g_hookPV = 1, g_hookLP = 1, g_hookPC = 1;",
)

sub(
    'else if (TrimCmp(key, "dshook"))     g_dshook = (int)strtol(val, NULL, 0);',
    'else if (TrimCmp(key, "dshook"))     g_dshook = (int)strtol(val, NULL, 0);\n'
    '    else if (TrimCmp(key, "hookpv"))     g_hookPV = (int)strtol(val, NULL, 0);\n'
    '    else if (TrimCmp(key, "hooklp"))     g_hookLP = (int)strtol(val, NULL, 0);\n'
    '    else if (TrimCmp(key, "hookpc"))     g_hookPC = (int)strtol(val, NULL, 0);',
)

# 三个 PatchEntry 各自加开关
sub(
    "if (g_trPV && PatchEntry(g_tgPV, (void *)JV_HookPV, sigPV, 12)) mask |= 1;",
    "if (g_trPV && g_hookPV && PatchEntry(g_tgPV, (void *)JV_HookPV, sigPV, 12)) mask |= 1;",
)
sub(
    "if (g_trLP && PatchEntry(g_tgLP, (void *)JV_HookLP, sigLP, 12)) mask |= 2;",
    "if (g_trLP && g_hookLP && PatchEntry(g_tgLP, (void *)JV_HookLP, sigLP, 12)) mask |= 2;",
)
sub(
    "if (g_trPC && PatchEntry(g_tgPC, (void *)JV_HookPC, sigPC, 12)) mask |= 4;",
    "if (g_trPC && g_hookPC && PatchEntry(g_tgPC, (void *)JV_HookPC, sigPC, 12)) mask |= 4;",
)

open(p, "w", encoding="utf-8", newline="").write(s)
print("done")
