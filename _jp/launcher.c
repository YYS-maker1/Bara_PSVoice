/* StartJP.exe - launches a 32-bit Japanese game with CP932 locale emulation.
 *
 *   StartJP.exe                  launch Bara_re.exe sitting next to this exe
 *   StartJP.exe <exe> [args]     launch the given exe (or a name in our dir)
 *   StartJP.exe -shortcut        create a desktop shortcut and exit
 *   StartJP.exe -log             also capture the game's stdout/stderr
 *   StartJP.exe -trace           full file-API trace to %TEMP%\JPShim_trace.log
 *   StartJP.exe -novoice         do not inject JPVoice.dll (voice module)
 *   StartJP.exe -nolocale        no CP932 emulation; capture hooks only
 *   StartJP.exe -locale          force CP932 emulation (overrides -nolocale)
 *   StartJP.exe -h               show help
 *
 * The same source builds a second, locale-free entry point
 * (compiled with -DLAUNCHER_NO_LOCALE): it defaults to -nolocale, for players
 * whose Windows already runs non-Unicode programs in Japanese.  Without the
 * emulation JPShim still hooks TextOutA and watches spt\*.spt, which is all
 * the voice patch needs.
 *
 * The target is created suspended, JPShim.dll is injected, then resumed, so
 * the locale hooks are in place before the game's first instruction runs.
 * JPVoice.dll (PS2 voice injection) is injected as well when it sits next to
 * this exe; it is optional, the game runs fine without it.
 */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <shlobj.h>
#include <shellapi.h>
#include <string.h>
#include <wchar.h>
#include <stdio.h>

/* 同一份源码编出两个入口：普通启动器 / 非转区启动器 */
#ifdef LAUNCHER_NO_LOCALE
#define APPNAME  L"StartJP 非转区"
#else
#define APPNAME  L"StartJP"
#endif
#define APPVER   L"v1.1"
#define SHORTLNK L"薔薇ノ木ニ薔薇ノ花咲ク 復刻版.lnk"

static void Info(const WCHAR* msg, UINT flags)
{
    MessageBoxW(NULL, msg, APPNAME L" " APPVER, flags | MB_TOPMOST);
}

static void Fail(const WCHAR* msg)
{
    Info(msg, MB_ICONERROR | MB_OK);
}

static BOOL GetSelfDir(WCHAR* dir, DWORD cap)
{
    DWORD n = GetModuleFileNameW(NULL, dir, cap);
    if (n == 0 || n >= cap) return FALSE;
    WCHAR* p = wcsrchr(dir, L'\\');
    if (!p) return FALSE;
    *p = 0;
    return TRUE;
}

static BOOL FileExists(const WCHAR* path)
{
    DWORD a = GetFileAttributesW(path);
    return a != INVALID_FILE_ATTRIBUTES && !(a & FILE_ATTRIBUTE_DIRECTORY);
}

/* 1 = x86, 0 = x64/other, -1 = unreadable */
static int ImageMachine(const WCHAR* path)
{
    int result = -1;
    HANDLE h = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE,
                           NULL, OPEN_EXISTING, 0, NULL);
    if (h == INVALID_HANDLE_VALUE) return -1;

    DWORD read = 0;
    IMAGE_DOS_HEADER dos;
    if (ReadFile(h, &dos, sizeof(dos), &read, NULL) && read == sizeof(dos) &&
        dos.e_magic == IMAGE_DOS_SIGNATURE) {
        if (SetFilePointer(h, dos.e_lfanew, NULL, FILE_BEGIN) != INVALID_SET_FILE_POINTER) {
            IMAGE_NT_HEADERS32 nt;
            if (ReadFile(h, &nt, sizeof(nt), &read, NULL) &&
                read >= 6 + sizeof(WORD) && nt.Signature == IMAGE_NT_SIGNATURE) {
                result = (nt.FileHeader.Machine == IMAGE_FILE_MACHINE_I386) ? 1 : 0;
            }
        }
    }
    CloseHandle(h);
    return result;
}

static BOOL InjectShim(HANDLE proc, const WCHAR* dllPath, WCHAR* why, DWORD whyCap)
{
    SIZE_T bytes = (wcslen(dllPath) + 1) * sizeof(WCHAR);

    void* remote = VirtualAllocEx(proc, NULL, bytes,
                                  MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE);
    if (!remote) {
        swprintf_s(why, whyCap, L"VirtualAllocEx failed (%lu)", GetLastError());
        return FALSE;
    }
    SIZE_T written = 0;
    if (!WriteProcessMemory(proc, remote, dllPath, bytes, &written)) {
        swprintf_s(why, whyCap, L"WriteProcessMemory failed (%lu)", GetLastError());
        VirtualFreeEx(proc, remote, 0, MEM_RELEASE);
        return FALSE;
    }

    HMODULE k32 = GetModuleHandleW(L"kernel32.dll");
    LPTHREAD_START_ROUTINE loadLib =
        (LPTHREAD_START_ROUTINE)GetProcAddress(k32, "LoadLibraryW");
    if (!loadLib) {
        swprintf_s(why, whyCap, L"LoadLibraryW not found");
        VirtualFreeEx(proc, remote, 0, MEM_RELEASE);
        return FALSE;
    }

    HANDLE th = CreateRemoteThread(proc, NULL, 0, loadLib, remote, 0, NULL);
    if (!th) {
        swprintf_s(why, whyCap, L"CreateRemoteThread failed (%lu)", GetLastError());
        VirtualFreeEx(proc, remote, 0, MEM_RELEASE);
        return FALSE;
    }

    BOOL ok = FALSE;
    if (WaitForSingleObject(th, 20000) == WAIT_OBJECT_0) {
        DWORD code = 0;
        GetExitCodeThread(th, &code);
        if (code != 0) ok = TRUE;
        else swprintf_s(why, whyCap, L"LoadLibraryW returned NULL in the target");
    } else {
        swprintf_s(why, whyCap, L"injection timed out");
    }
    CloseHandle(th);
    VirtualFreeEx(proc, remote, 0, MEM_RELEASE);
    return ok;
}

/* Bara_re.exe, otherwise the only other exe next to us */
static BOOL FindDefaultTarget(const WCHAR* selfDir, const WCHAR* selfName,
                              WCHAR* out, DWORD cap)
{
    swprintf_s(out, cap, L"%s\\Bara_re.exe", selfDir);
    if (FileExists(out)) return TRUE;

    WCHAR pattern[MAX_PATH];
    swprintf_s(pattern, MAX_PATH, L"%s\\*.exe", selfDir);
    WIN32_FIND_DATAW fd;
    HANDLE h = FindFirstFileW(pattern, &fd);
    if (h == INVALID_HANDLE_VALUE) return FALSE;

    int found = 0;
    WCHAR candidate[MAX_PATH];
    candidate[0] = 0;
    do {
        if (fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) continue;
        if (lstrcmpiW(fd.cFileName, selfName) == 0) continue;
        if (lstrcmpiW(fd.cFileName, L"unins000.exe") == 0) continue;
        if (lstrcmpiW(fd.cFileName, L"JPTest.exe") == 0) continue;
        swprintf_s(candidate, MAX_PATH, L"%s\\%s", selfDir, fd.cFileName);
        found++;
    } while (FindNextFileW(h, &fd));
    FindClose(h);

    if (found != 1) return FALSE;
    lstrcpynW(out, candidate, cap);
    return TRUE;
}

static BOOL MakeShortcut(const WCHAR* selfPath, const WCHAR* selfDir)
{
    HRESULT hr = CoInitializeEx(NULL, COINIT_APARTMENTTHREADED);
    if (FAILED(hr)) return FALSE;

    BOOL ok = FALSE;
    IShellLinkW* link = NULL;
    hr = CoCreateInstance(&CLSID_ShellLink, NULL, CLSCTX_INPROC_SERVER,
                          &IID_IShellLinkW, (void**)&link);
    if (SUCCEEDED(hr) && link) {
        WCHAR icon[MAX_PATH];
        swprintf_s(icon, MAX_PATH, L"%s\\Bara_re.exe", selfDir);

        link->lpVtbl->SetPath(link, selfPath);
        link->lpVtbl->SetWorkingDirectory(link, selfDir);
        link->lpVtbl->SetIconLocation(link, icon, 0);
        link->lpVtbl->SetDescription(link, L"薔薇ノ木ニ薔薇ノ花咲ク 復刻版 (転区起動)");

        IPersistFile* pf = NULL;
        hr = link->lpVtbl->QueryInterface(link, &IID_IPersistFile, (void**)&pf);
        if (SUCCEEDED(hr) && pf) {
            WCHAR desktop[MAX_PATH];
            if (SUCCEEDED(SHGetFolderPathW(NULL, CSIDL_DESKTOPDIRECTORY, NULL, 0, desktop))) {
                lstrcatW(desktop, L"\\");
                lstrcatW(desktop, SHORTLNK);
                ok = SUCCEEDED(pf->lpVtbl->Save(pf, desktop, TRUE));
                if (ok) {
                    WCHAR msg[MAX_PATH + 128];
                    swprintf_s(msg, MAX_PATH + 128,
                               L"已在桌面创建快捷方式：\n%s\n\n以后双击它就能转区启动。",
                               desktop);
                    Info(msg, MB_ICONINFORMATION | MB_OK);
                }
            }
            pf->lpVtbl->Release(pf);
        }
        link->lpVtbl->Release(link);
    }
    CoUninitialize();
    return ok;
}

static void ShowHelp(void)
{
    Info(L"用法：\n"
         L"  双击 StartJP.exe            → 启动同目录的 Bara_re.exe\n"
         L"  StartJP.exe <exe> [参数]    → 启动指定的 32 位程序\n"
         L"  StartJP.exe -shortcut       → 在桌面创建快捷方式\n"
         L"  StartJP.exe -log            → 同时记录游戏自己的错误输出\n"
         L"  StartJP.exe -trace          → 记录全部文件访问（排查用）\n"
         L"  StartJP.exe -novoice        → 不加载 JPVoice.dll（语音补丁）\n"
         L"  StartJP.exe -nolocale       → 非转区模式（系统本来就是日文区域时用）\n"
         L"  StartJP.exe -locale         → 强制转区模式（覆盖上面的默认值）\n"
         L"  StartJP.exe -y              → 跳过确认提示（脚本/测试用）\n"
         L"  StartJP.exe -h              → 显示本帮助\n\n"
         L"说明：\n"
         L"  本程序会把游戏的进程伪装成日文环境（CP932），从而解决\n"
         L"  「LOADDWQ ERROR / 缺少资源 / 文件名乱码」的问题。\n"
         L"  不要直接双击 Bara_re.exe，那样还是会缺资源。\n\n"
         L"  如果 Windows 的「非 Unicode 程序语言」本来就是日文，\n"
         L"  可以用 -nolocale（或直接双击本包里的非转区模式程序）：\n"
         L"  那时只注入「屏幕文字捕获」，不改代码页，语音照常工作。\n\n"
         L"  JPShim.dll 必须和 StartJP.exe 放在同一个目录。\n"
         L"  JPVoice.dll（PS2 语音补丁，可选）放同目录会自动加载；\n"
         L"  游戏内按 F9 重放 JPVoice.ini 里配置的语音。",
         MB_ICONINFORMATION | MB_OK);
}

int WINAPI wWinMain(HINSTANCE inst, HINSTANCE prev, LPWSTR cmdline, int show)
{
    (void)inst; (void)prev; (void)cmdline; (void)show;

    WCHAR selfDir[MAX_PATH];
    WCHAR selfPath[MAX_PATH];
    if (!GetModuleFileNameW(NULL, selfPath, MAX_PATH) ||
        !GetSelfDir(selfDir, MAX_PATH)) {
        Fail(L"无法获取自身路径。");
        return 1;
    }

    int argc = 0;
    LPWSTR* argv = CommandLineToArgvW(GetCommandLineW(), &argc);
    if (!argv) { Fail(L"CommandLineToArgvW failed"); return 1; }

    /* switches */
    BOOL wantLog = FALSE;
    BOOL wantTrace = FALSE;
    BOOL skipVoice = FALSE;
    BOOL assumeYes = FALSE;
    int firstTarget = -1;
    /* 非转区模式：不改造代码页/LCID/文件 API，只注入"屏幕文字捕获"那一层。
       给系统区域本来就是日文的玩家用。 */
#ifdef LAUNCHER_NO_LOCALE
    BOOL noLocale = TRUE;
#else
    BOOL noLocale = FALSE;
#endif

    for (int i = 1; i < argc; i++) {
        LPCWSTR a = argv[i];
        if (a[0] != L'-' && a[0] != L'/') {
            if (firstTarget < 0) firstTarget = i;
            continue;
        }
        if (!lstrcmpiW(a, L"-h") || !lstrcmpiW(a, L"--help") ||
            !lstrcmpiW(a, L"-?") || !lstrcmpiW(a, L"/?")) {
            ShowHelp();
            LocalFree(argv);
            return 0;
        }
        if (!lstrcmpiW(a, L"-shortcut") || !lstrcmpiW(a, L"--shortcut")) {
            BOOL ok = MakeShortcut(selfPath, selfDir);
            if (!ok) Fail(L"创建快捷方式失败。\n请检查桌面目录是否可写。");
            LocalFree(argv);
            return ok ? 0 : 1;
        }
        if (!lstrcmpiW(a, L"-log")) { wantLog = TRUE; continue; }
        if (!lstrcmpiW(a, L"-novoice")) { skipVoice = TRUE; continue; }
        if (!lstrcmpiW(a, L"-y") || !lstrcmpiW(a, L"-yes")) { assumeYes = TRUE; continue; }
        if (!lstrcmpiW(a, L"-nolocale")) { noLocale = TRUE; continue; }
        if (!lstrcmpiW(a, L"-locale")) { noLocale = FALSE; continue; }
        if (!lstrcmpiW(a, L"-trace")) { wantLog = TRUE; wantTrace = TRUE; continue; }
        /* unknown switch: ignore */
    }

    /* 非转区模式只在「非 Unicode 程序语言」本来就是日文的系统上成立；
       中文系统上用了会缺资源，先拦一下，别让人装错入口。 */
    if (noLocale && !assumeYes) {
        UINT acp = GetACP();
        if (acp != 932) {
            WCHAR m[700];
            wsprintfW(m,
                      L"这个启动器是「非转区模式」，它不会把游戏伪装成日文环境。\n\n"
                      L"但当前 Windows 的「非 Unicode 程序语言」代码页是 %u，不是日文(932)，\n"
                      L"所以游戏很可能报 LOADDWQ ERROR、文件名乱码，甚至进不去。\n\n"
                      L"中文系统请改用 StartJP.exe。\n\n仍要继续吗？", acp);
            if (MessageBoxW(NULL, m, APPNAME L" " APPVER,
                            MB_ICONWARNING | MB_YESNO | MB_DEFBUTTON2 | MB_TOPMOST) != IDYES) {
                LocalFree(argv);
                return 0;
            }
        }
    }

    WCHAR target[MAX_PATH * 2];
    target[0] = 0;

    if (firstTarget > 0) {
        LPCWSTR t = argv[firstTarget];
        if (wcsstr(t, L"\\") || t[0] == L'.')
            lstrcpynW(target, t, MAX_PATH * 2);
        else
            swprintf_s(target, MAX_PATH * 2, L"%s\\%s", selfDir, t);
    }

    if (!target[0]) {
        WCHAR selfName[MAX_PATH];
        lstrcpynW(selfName, wcsrchr(selfPath, L'\\') + 1, MAX_PATH);
        if (!FindDefaultTarget(selfDir, selfName, target, MAX_PATH * 2)) {
            Fail(L"在 StartJP.exe 所在目录里找不到要启动的游戏 exe。\n\n"
                 L"请把 StartJP.exe 和 JPShim.dll 解压到游戏安装目录\n"
                 L"（与 Bara_re.exe 同一个文件夹）。");
            LocalFree(argv);
            return 1;
        }
    }

    if (!FileExists(target)) {
        WCHAR msg[MAX_PATH * 2 + 128];
        swprintf_s(msg, MAX_PATH * 2 + 128, L"找不到目标文件：\n%s", target);
        Fail(msg);
        LocalFree(argv);
        return 1;
    }

    int mach = ImageMachine(target);
    if (mach == 0) {
        Fail(L"目标是 64 位程序，本启动器只支持 32 位游戏。");
        LocalFree(argv);
        return 1;
    }

    WCHAR shimPath[MAX_PATH];
    swprintf_s(shimPath, MAX_PATH, L"%s\\JPShim.dll", selfDir);
    if (!FileExists(shimPath)) {
        WCHAR msg[MAX_PATH + 160];
        swprintf_s(msg, MAX_PATH + 160,
                   L"缺少 JPShim.dll。\n\n它必须和 StartJP.exe 放在同一目录：\n%s",
                   shimPath);
        Fail(msg);
        LocalFree(argv);
        return 1;
    }

    /* command line: "target" [extra args] */
    WCHAR cmd[32768];
    lstrcpynW(cmd, L"\"", 32768);
    lstrcatW(cmd, target);
    lstrcatW(cmd, L"\"");
    for (int i = firstTarget + 1; i > 0 && i < argc; i++) {
        lstrcatW(cmd, L" ");
        lstrcatW(cmd, argv[i]);
    }
    LocalFree(argv);

    WCHAR workDir[MAX_PATH * 2];
    lstrcpynW(workDir, target, MAX_PATH * 2);
    WCHAR* slash = wcsrchr(workDir, L'\\');
    if (slash) *slash = 0; else lstrcpynW(workDir, selfDir, MAX_PATH * 2);

    /* optional diagnostics: capture the game's own stdout/stderr */
    HANDLE logFile = INVALID_HANDLE_VALUE;
    if (wantLog) {
        WCHAR logPath[MAX_PATH];
        if (GetTempPathW(MAX_PATH, logPath) > 0) {
            lstrcatW(logPath, L"Bara_re_child.log");
            SECURITY_ATTRIBUTES sa;
            sa.nLength = sizeof(sa);
            sa.lpSecurityDescriptor = NULL;
            sa.bInheritHandle = TRUE;
            logFile = CreateFileW(logPath, GENERIC_WRITE,
                                  FILE_SHARE_READ | FILE_SHARE_WRITE, &sa,
                                  CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
        }
    }
    if (wantTrace) SetEnvironmentVariableW(L"JPSHIM_TRACE", L"1");
    /* 子进程继承本进程的环境变量：JPSHIM_LOCALE=0 时 JPShim 只装捕获层 */
    if (noLocale) SetEnvironmentVariableW(L"JPSHIM_LOCALE", L"0");
    else SetEnvironmentVariableW(L"JPSHIM_LOCALE", NULL);

    STARTUPINFOW si;
    PROCESS_INFORMATION pi;
    ZeroMemory(&si, sizeof(si));
    si.cb = sizeof(si);
    if (wantLog) {
        si.dwFlags = STARTF_USESTDHANDLES;
        si.hStdOutput = logFile;
        si.hStdError = logFile;
        si.hStdInput = INVALID_HANDLE_VALUE;
    }
    ZeroMemory(&pi, sizeof(pi));

    BOOL started = CreateProcessW(target, cmd, NULL, NULL, wantLog,
                                  CREATE_SUSPENDED | CREATE_UNICODE_ENVIRONMENT,
                                  NULL, workDir, &si, &pi);
    DWORD lastErr = GetLastError();
    if (logFile != INVALID_HANDLE_VALUE) CloseHandle(logFile);

    if (!started) {
        WCHAR msg[MAX_PATH * 2 + 200];
        swprintf_s(msg, MAX_PATH * 2 + 200,
                   L"启动失败 (CreateProcessW 错误 %lu)：\n%s\n\n"
                   L"若游戏装在 Program Files 下，请右键以管理员身份运行。",
                   lastErr, target);
        Fail(msg);
        return 1;
    }

    WCHAR why[512];
    why[0] = 0;
    if (!InjectShim(pi.hProcess, shimPath, why, 512)) {
        TerminateProcess(pi.hProcess, 1);
        CloseHandle(pi.hThread);
        CloseHandle(pi.hProcess);
        WCHAR msg[900];
        swprintf_s(msg, 900,
                   noLocale
                   ? L"模块注入失败，已中止启动。\n\n原因：%s\n\n"
                     L"绝大多数情况是杀毒软件 / 安全卫士拦截了进程注入。\n"
                     L"请把本程序和 JPShim.dll 加入信任（白名单）后重试。"
                   : L"转区模块注入失败，已中止启动。\n\n原因：%s\n\n"
                     L"绝大多数情况是杀毒软件 / 安全卫士拦截了进程注入。\n"
                     L"请把 StartJP.exe 和 JPShim.dll 加入信任（白名单）后重试。",
                   why);
        Fail(msg);
        return 1;
    }

    /* optional module: PS2 voice injection (JPVoice.dll) */
    if (!skipVoice) {
        WCHAR voicePath[MAX_PATH];
        swprintf_s(voicePath, MAX_PATH, L"%s\\JPVoice.dll", selfDir);
        if (FileExists(voicePath)) {
            WCHAR why2[512];
            why2[0] = 0;
            if (!InjectShim(pi.hProcess, voicePath, why2, 512)) {
                WCHAR msg[1100];
                swprintf_s(msg, 1100,
                           L"JPVoice.dll 注入失败，游戏仍会以%s继续运行。\n\n"
                           L"文件：%s\n原因：%s\n\n"
                           L"可试着把 JPVoice.dll 加入杀毒软件信任，或用 -novoice 跳过。",
                           noLocale ? L"非转区模式" : L"转区模式",
                           voicePath, why2);
                Info(msg, MB_ICONWARNING | MB_OK);
            }
        }
    }

    ResumeThread(pi.hThread);
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    return 0;
}