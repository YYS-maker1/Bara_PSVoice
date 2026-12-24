@echo off
setlocal
set VCVARS="C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars32.bat"
if not exist %VCVARS% (
  echo [ERROR] vcvars32.bat not found
  exit /b 1
)
call %VCVARS% >nul 2>&1
cd /d "%~dp0"
if not exist out mkdir out

echo === resources ===
rc /nologo /fo out\app.res app.rc
if errorlevel 1 goto :fail

echo === JPShim.dll ===
cl /nologo /O2 /MT /W3 /utf-8 /LD shim.c /link /OUT:"out\JPShim.dll" /MACHINE:X86 /RELEASE kernel32.lib user32.lib gdi32.lib
if errorlevel 1 goto :fail

echo === JPVoice.dll ===
rc /nologo /fo out\jpvoice.res jpvoice.rc
if errorlevel 1 goto :fail
cl /nologo /O2 /MT /W3 /D_CRT_SECURE_NO_WARNINGS /c stb_vorbis.c /Fo:out\stb_vorbis.obj
if errorlevel 1 goto :fail
cl /nologo /O2 /MT /W0 /utf-8 /D_CRT_SECURE_NO_WARNINGS /c dr_flac_impl.c /Fo:out\dr_flac.obj
if errorlevel 1 goto :fail
cl /nologo /O2 /MT /W3 /utf-8 /LD jpvoice.c out\stb_vorbis.obj out\dr_flac.obj out\jpvoice.res /link /OUT:"out\JPVoice.dll" /MACHINE:X86 /RELEASE kernel32.lib user32.lib gdi32.lib winmm.lib
if errorlevel 1 goto :fail

echo === StartJP.exe ===
cl /nologo /O2 /MT /W3 /utf-8 launcher.c out\app.res /link /OUT:"out\StartJP.exe" /SUBSYSTEM:WINDOWS /MACHINE:X86 /RELEASE kernel32.lib user32.lib shell32.lib ole32.lib uuid.lib
if errorlevel 1 goto :fail

echo === StartJPNoLocale.exe (non-locale launcher) ===
cl /nologo /O2 /MT /W3 /utf-8 /DLAUNCHER_NO_LOCALE launcher.c out\app.res /link /OUT:"out\StartJPNoLocale.exe" /SUBSYSTEM:WINDOWS /MACHINE:X86 /RELEASE kernel32.lib user32.lib shell32.lib ole32.lib uuid.lib
if errorlevel 1 goto :fail

echo === JPTest.exe (self check tool) ===
cl /nologo /O2 /MT /W3 /utf-8 /D_CRT_SECURE_NO_WARNINGS test.c /link /OUT:"out\JPTest.exe" /SUBSYSTEM:CONSOLE /MACHINE:X86 kernel32.lib shell32.lib ole32.lib
if errorlevel 1 goto :fail

echo === JVTest.exe (voice map self test) ===
cl /nologo /O2 /MT /W3 /utf-8 /D_CRT_SECURE_NO_WARNINGS jvtest.c /link /OUT:"out\JVTest.exe" /SUBSYSTEM:CONSOLE /MACHINE:X86 kernel32.lib
if errorlevel 1 goto :fail

echo === PackDump.exe (voices.pak decode check) ===
cl /nologo /O2 /MT /W3 /utf-8 /D_CRT_SECURE_NO_WARNINGS packdump.c /link /OUT:"out\PackDump.exe" /SUBSYSTEM:CONSOLE /MACHINE:X86 kernel32.lib user32.lib
if errorlevel 1 goto :fail

echo === TxtPtrTest.exe (TextOutA pointer export check) ===
cl /nologo /O2 /MT /W3 /utf-8 /D_CRT_SECURE_NO_WARNINGS txtptr_test.c /link /OUT:"out\TxtPtrTest.exe" /SUBSYSTEM:CONSOLE /MACHINE:X86 kernel32.lib user32.lib gdi32.lib
if errorlevel 1 goto :fail

echo === Rectest.exe (record-number matcher offline check) ===
cl /nologo /O2 /MT /W3 /utf-8 /D_CRT_SECURE_NO_WARNINGS rectest.c /link /OUT:"out\Rectest.exe" /SUBSYSTEM:CONSOLE /MACHINE:X86 kernel32.lib
if errorlevel 1 goto :fail

echo === DONE ===
dir /b out
exit /b 0

:fail
echo.
echo [BUILD FAILED]
exit /b 1
