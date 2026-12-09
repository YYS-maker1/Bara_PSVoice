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
    "static int  g_probe;                    /* opt-in: log back traces of every waveOutWrite */",
    "static int  g_probe;                    /* opt-in: log back traces of every waveOutWrite */\n"
    "/* 1 = only match text, never touch the engine (no DS hooks, no chara seed,\n"
    "   no native channel).  Used to bisect 'is the crash ours at all'. */\n"
    "static int  g_safe;",
)

sub(
    'else if (TrimCmp(key, "probe"))      g_probe = (int)strtol(val, NULL, 0);',
    'else if (TrimCmp(key, "probe"))      g_probe = (int)strtol(val, NULL, 0);\n'
    '    else if (TrimCmp(key, "safe"))       { g_safe = (int)strtol(val, NULL, 0);'
    " if (g_safe) g_native = 0; }",
)

sub("    SeedOneChara();", "    if (!g_safe) SeedOneChara();")

sub(
    "if (!g_probe && !g_native) return;   /* native \u4e5f\u8981 DS \u94a9\u5b50\uff1a\u7ed9\u81ea\u5df1\u7684\u7f13\u51b2\u8865\u97f3\u91cf */",
    'if (g_safe) { QLog("SAFE", 0, "ds hooks skipped"); return; }\n'
    "    if (!g_probe && !g_native) return;",
)

sub(
    "static int NativePlay(int entry)\n{\n    void *obj = GameObj();",
    "static int NativePlay(int entry)\n{\n    void *obj;\n\n    if (g_safe) return 0;\n    obj = GameObj();",
)

open(p, "w", encoding="utf-8", newline="").write(s)
print("done")
