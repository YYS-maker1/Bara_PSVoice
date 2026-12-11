import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
p = r"D:\Cyc Rose\Bara_re\_jp\jpvoice.c"
s = open(p, encoding="utf-8", newline="").read()


def sub(a, b):
    global s
    if a not in s:
        print("MISS:", a[:50])
        return
    s = s.replace(a, b, 1)


sub(
    "static int  g_safe;",
    "static int  g_safe;\n"
    "/* -1 = auto (install when probe/native wants them); 0 = never; 1 = always.\n"
    "   Lets us test 'DS hooks only, no playback' without a new build. */\n"
    "static int  g_dshook = -1;",
)

sub(
    'else if (TrimCmp(key, "safe"))       { g_safe = (int)strtol(val, NULL, 0); if (g_safe) g_native = 0; }',
    'else if (TrimCmp(key, "safe"))       { g_safe = (int)strtol(val, NULL, 0); if (g_safe) g_native = 0; }\n'
    '    else if (TrimCmp(key, "dshook"))     g_dshook = (int)strtol(val, NULL, 0);',
)

sub(
    'if (g_safe) { QLog("SAFE", 0, "ds hooks skipped"); return; }\n'
    "    if (!g_probe && !g_native) return;",
    'if (g_safe) { QLog("SAFE", 0, "ds hooks skipped"); return; }\n'
    '    if (g_dshook == 0) { QLog("DSHOOK", 0, "off"); return; }\n'
    "    if (g_dshook < 0 && !g_probe && !g_native) return;",
)

open(p, "w", encoding="utf-8", newline="").write(s)
print("done")
