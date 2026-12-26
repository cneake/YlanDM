import ctypes
from ctypes import wintypes as wt
print('step1 import ctypes ok')
try:
    u = ctypes.windll.user32
    print('step2 windll.user32 ok', u)
    u.IsWindowVisible.argtypes = [wt.HWND]
    u.IsWindowVisible.restype = wt.BOOL
    print('step3 IsWindowVisible(0)=', u.IsWindowVisible(0))
    n = u.GetWindowTextLengthW(0)
    print('step4 GetWindowTextLengthW(0)=', n)
    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def cb(hwnd, lp):
        return True
    print('step5 WINFUNCTYPE ok')
    cnt = [0]
    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def cb2(hwnd, lp):
        cnt[0] += 1
        return True
    u.EnumWindows(cb2, 0)
    print('step6 EnumWindows count=', cnt[0])
except Exception as e:
    print('EXCEPTION:', type(e).__name__, str(e))
