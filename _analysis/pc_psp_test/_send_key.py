import ctypes,time
u=ctypes.WinDLL('user32')
u.keybd_event(0x58,0,0,0); time.sleep(0.08); u.keybd_event(0x58,0,2,0); time.sleep(2.0)
