import sys
sys.path.insert(0, r'G:/_从坏盘救回/_重建_1.3.15/源码补丁')
import ad_popup, ctypes
from ctypes import wintypes as wt
u = ctypes.windll.user32
u.IsWindowVisible.argtypes=[wt.HWND]; u.IsWindowVisible.restype=wt.BOOL
u.GetWindowTextLengthW.argtypes=[wt.HWND]; u.GetWindowTextLengthW.restype=ctypes.c_int
# 用模块级持久回调
_KEEP=[]
cnt=[0]
def make():
    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def cb(hwnd, lp):
        cnt[0]+=1
        return True
    return cb
c=make(); _KEEP.append(c)
u.EnumWindows.argtypes=[ctypes.c_void_p, wt.LPARAM]; u.EnumWindows.restype=wt.BOOL
u.EnumWindows(c, 0)
print('GC-probe count:', cnt[0])
