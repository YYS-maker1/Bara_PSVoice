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


# 1) 默认不写详细日志
sub("static int  g_verbose = 1;",
    "static int  g_verbose = 0;   /* 默认关：发布版不写日志；排错时 ini 里设 1 */")

# 2) 未匹配清单单独开关（默认关，避免游戏目录里堆几十 MB 且含台词原文）
sub("static int  g_vstop = -1;",
    "static int  g_vstop = -1;\n"
    "/* 1 = 把没配上的字幕追加到 游戏目录\\JPVoice.unmatched.tsv（只增不减，排错用） */\n"
    "static int  g_unmatched = 0;",
)

# 3) ini 解析
sub('else if (TrimCmp(key, "verbose"))    g_verbose = (int)strtol(val, NULL, 0);',
    'else if (TrimCmp(key, "verbose"))    g_verbose = (int)strtol(val, NULL, 0);\n'
    '    else if (TrimCmp(key, "unmatched"))  g_unmatched = (int)strtol(val, NULL, 0);')

# 4) LogUnmatched 加开关
sub("static void LogUnmatched(const char *text)\n{\n    char path[MAX_PATH];",
    "static void LogUnmatched(const char *text)\n{\n    char path[MAX_PATH];\n"
    "    if (!g_unmatched) return;")

open(p, "w", encoding="utf-8", newline="").write(s)
print("done")
