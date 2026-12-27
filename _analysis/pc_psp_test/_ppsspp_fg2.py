import ctypes,time
u=ctypes.WinDLL('user32')
h=0xba10d8
u.ShowWindow(h,9); u.SwitchToThisWindow(h,True); u.BringWindowToTop(h); u.SetForegroundWindow(h); time.sleep(0.7)
print('fg',hex(u.GetForegroundWindow()))
