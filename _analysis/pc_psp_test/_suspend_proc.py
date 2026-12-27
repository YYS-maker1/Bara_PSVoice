import ctypes,ctypes.wintypes as wt,sys
sys.stdout.reconfigure(encoding='utf-8')
pid=int(sys.argv[1]); action=sys.argv[2].lower()
k=ctypes.WinDLL('kernel32'); n=ctypes.WinDLL('ntdll')
k.OpenProcess.restype=wt.HANDLE; k.OpenProcess.argtypes=[wt.DWORD,wt.BOOL,wt.DWORD]
h=k.OpenProcess(0x0800,False,pid)
if not h: print('open fail',ctypes.get_last_error()); sys.exit(1)
func=n.NtSuspendProcess if action=='suspend' else n.NtResumeProcess
print('status',func(h))
