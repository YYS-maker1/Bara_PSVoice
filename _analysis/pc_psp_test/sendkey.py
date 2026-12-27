import ctypes,time,sys
u=ctypes.WinDLL('user32')
vk=int(sys.argv[1],16); wait=float(sys.argv[2]) if len(sys.argv)>2 else 0.5; hold=float(sys.argv[3]) if len(sys.argv)>3 else 0.08
u.keybd_event(vk,0,0,0); time.sleep(hold); u.keybd_event(vk,0,2,0); time.sleep(wait)
print('sent',hex(vk))
