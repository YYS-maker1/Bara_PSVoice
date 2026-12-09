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


# 1) 开关变量
sub(
    "static int  g_cfgWatch = 0;",
    "static int  g_cfgWatch = 0;\n"
    "/* -1 = 跟随游戏里的「音声を続ける」，0 = 永不自动停，1 = 总是每句停 */\n"
    "static int  g_vstop = -1;",
)

sub(
    'else if (TrimCmp(key, "cfgwatch"))   g_cfgWatch = (int)strtol(val, NULL, 0);',
    'else if (TrimCmp(key, "cfgwatch"))   g_cfgWatch = (int)strtol(val, NULL, 0);\n'
    '    else if (TrimCmp(key, "vstop"))      g_vstop = (int)strtol(val, NULL, 0);',
)

# 2) 判断函数：放在 ReadVoiceMuted 之后
sub(
    "/* 把「环境设置」里那个声音配置对象整片打出来。",
    "/* 「音声を続ける」：实测在声音配置对象 +0x114 的最低位。\n"
    "   设置成「×」(每句停) 时该位为 1；「○」(继续) 时为 0。\n"
    "   我们补的台词在剧本里没有 voice 指令，引擎不会替我们停上一句，\n"
    "   所以这里自己读这个开关，交给 AutoLine 决定要不要停。 */\n"
    "static int StopOnAdvance(void)\n"
    "{\n"
    "    BYTE *base = (BYTE *)g_exe;\n"
    "    void *cg, *snd;\n"
    "    int v;\n"
    "\n"
    "    if (g_vstop >= 0) return g_vstop;\n"
    "    if (!base) return 0;\n"
    "    __try {\n"
    "        cg = *(void **)(base + 0x1AE554);\n"
    "        if (!cg) return 0;\n"
    "        snd = *(void **)((BYTE *)cg + OFF_SNDCFG);\n"
    "        if (!snd) return 0;\n"
    "        v = (int)*(DWORD *)((BYTE *)snd + 0x114);\n"
    "    } __except (EXCEPTION_EXECUTE_HANDLER) {\n"
    "        return 0;\n"
    "    }\n"
    "    return (v & 1) ? 1 : 0;\n"
    "}\n"
    "\n"
    "/* 把「环境设置」里那个声音配置对象整片打出来。",
)

# 3) AutoLine：新的一句到来时，按设置停掉上一句
sub(
    "    now = GetTickCount();\n"
    "    if (g_lastLine[0] && lstrcmpA(n, g_lastLine) == 0 && (now - g_lastLineTick) < 800)\n"
    "        return;",
    "    now = GetTickCount();\n"
    "    if (g_lastLine[0] && lstrcmpA(n, g_lastLine) == 0 && (now - g_lastLineTick) < 800)\n"
    "        return;\n"
    "    /* 「音声を続ける」= × 时，出现新的一句就把我们上一句停掉（和原版行为一致）。\n"
    "       我们的补丁台词在剧本里没有 voice 指令，引擎不会替我们停。 */\n"
    "    if (g_prevBuf && StopOnAdvance()) {\n"
    "        StopPrevVoice();\n"
    "        QLog(\"VSTOP\", 0, \"advance\");\n"
    "    }",
)

open(p, "w", encoding="utf-8", newline="").write(s)
print("done")
