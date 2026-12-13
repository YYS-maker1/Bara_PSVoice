/* rectest.c - 离线跑 JPVoice.dll 的"记录号"识别（RecProbe）。
 *
 * 把一份 cp932 文本（一行 = 一段 compose 原文，顺序照运行时来）喂进去，
 * 结果落在 %TEMP%\JPVoice.log：REC2 一行一个 (章,条号,语音ID)。
 * 用来在开游戏之前先核对"前缀三道闸"的效果。
 *
 *   rectest.exe [-c chapter] <cp932-lines.txt>
 *
 * -c 和游戏里打开 spt\NNNN.spt 一样，先告诉 DLL 当前是哪一章
 *    （序章用 1000，和 JPShim 的伪章号一致）。
 */
#include <windows.h>
#include <stdio.h>

typedef int (__cdecl *RECTEST)(const char *path);
typedef void (__cdecl *SETCHAPTER)(int chapter);

int main(int argc, char **argv)
{
    HMODULE dll;
    RECTEST fn;
    SETCHAPTER setch;
    int n, i, chapter = 0;
    char path[MAX_PATH];

    if (argc < 2) {
        printf("usage: rectest.exe [-c chapter] <cp932-lines.txt>\n");
        return 2;
    }
    path[0] = 0;
    for (i = 1; i < argc; i++) {
        if (argv[i][0] == '-' && (argv[i][1] == 'c' || argv[i][1] == 'C')) {
            if (i + 1 < argc) chapter = atoi(argv[++i]);
        } else {
            lstrcpynA(path, argv[i], MAX_PATH);
        }
    }
    if (!path[0]) {
        printf("usage: rectest.exe [-c chapter] <cp932-lines.txt>\n");
        return 2;
    }
    dll = LoadLibraryA("JPVoice.dll");
    if (!dll) {
        printf("LoadLibraryA(JPVoice.dll) failed: %lu\n", GetLastError());
        return 3;
    }
    fn = (RECTEST)GetProcAddress(dll, "JpVoice_RecTest");
    if (!fn) {
        printf("GetProcAddress(JpVoice_RecTest) failed: %lu\n", GetLastError());
        return 4;
    }
    setch = (SETCHAPTER)GetProcAddress(dll, "JpVoice_SetChapter");
    if (chapter > 0 && setch) setch(chapter);
    n = fn(path);
    printf("RecTest fed %d lines%s\n", n, chapter > 0 ? ", chapter set" : "");
    return 0;
}
