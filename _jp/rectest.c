/* rectest.c - 离线跑 JPVoice.dll 的"记录号"识别（RecProbe）。
 *
 * 把一份 cp932 文本（一行 = 一段 compose 原文，顺序照运行时来）喂进去，
 * 结果落在 %TEMP%\JPVoice.log：REC2 一行一个 (章,条号,语音ID)。
 * 用来在开游戏之前先核对"前缀三道闸"的效果。
 *
 *   rectest.exe <cp932-lines.txt>
 */
#include <windows.h>
#include <stdio.h>

typedef int (__cdecl *RECTEST)(const char *path);

int main(int argc, char **argv)
{
    HMODULE dll;
    RECTEST fn;
    int n;
    char path[MAX_PATH];

    if (argc < 2) {
        printf("usage: rectest.exe <cp932-lines.txt>\n");
        return 2;
    }
    lstrcpynA(path, argv[1], MAX_PATH);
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
    n = fn(path);
    printf("RecTest fed %d lines\n", n);
    return 0;
}
