import ctypes,ctypes.wintypes as wt,sys
u=ctypes.WinDLL('user32')
EnumProc=ctypes.WINFUNCTYPE(ctypes.c_bool,wt.HWND,wt.LPARAM)
def cb(h,l):
 p=wt.DWORD(); u.GetWindowThreadProcessId(h,ctypes.byref(p))
 if p.value==32916 and u.IsWindowVisible(h):
  tb=ctypes.create_unicode_buffer(256); u.GetWindowTextW(h,tb,256)
  cl=ctypes.create_unicode_buffer(256); u.GetClassNameW(h,cl,256)
  print(hex(h),cl.value,'|',tb.value)
 return True
u.EnumWindows(EnumProc(cb),0)
