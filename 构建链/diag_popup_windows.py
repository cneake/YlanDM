# -*- coding: utf-8 -*-
"""弹窗诊断：列出当前所有顶层窗口，判断广告弹窗是「独立窗口」还是「内嵌气泡」。

用法：当搜狗/360/WeGame 的弹窗出现在屏幕上时，运行本脚本：
    python diag_popup_windows.py

它会打印每个窗口的：句柄、进程、标题、是否可见、是否工具窗(WS_EX_TOOLWINDOW)、
是否置顶、尺寸、是否被主程序的筛选器列为候选。

判断方法：
  · 如果目标弹窗出现在列表里 → 是独立窗口，主程序能枚举到；若标题带推广词
    或被本脚本标为候选，补词表后就能在「广告弹窗」工具里列出来并关掉。
  · 如果目标弹窗根本不在列表里 → 它是内嵌气泡/子窗口，EnumWindows 枚举不到，
    主程序层面无法列出，补词表也没用，只能去软件自身设置里关。
"""
import ctypes
from ctypes import wintypes as wt

u = ctypes.windll.user32
k = ctypes.windll.kernel32

u.IsWindowVisible.argtypes = [wt.HWND]; u.IsWindowVisible.restype = wt.BOOL
u.GetWindowTextLengthW.argtypes = [wt.HWND]; u.GetWindowTextLengthW.restype = ctypes.c_int
u.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]; u.GetWindowTextW.restype = ctypes.c_int
u.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]; u.GetWindowThreadProcessId.restype = wt.DWORD
u.GetWindowLongW.argtypes = [wt.HWND, ctypes.c_int]; u.GetWindowLongW.restype = ctypes.c_long
u.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]; u.GetWindowRect.restype = wt.BOOL
u.EnumWindows.argtypes = [ctypes.c_void_p, wt.LPARAM]; u.EnumWindows.restype = wt.BOOL

GWL_EXSTYLE = -20
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_TOPMOST = 0x00000008
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
k.OpenProcess.restype = wt.HANDLE
k.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
k.QueryFullProcessImageNameW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD)]


def proc_name(pid):
    try:
        h = k.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not h:
            return ''
        try:
            buf = ctypes.create_unicode_buffer(260)
            size = wt.DWORD(260)
            if k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                import os
                return os.path.basename(buf.value)
        finally:
            k.CloseHandle(h)
    except Exception:
        pass
    return ''


# 主程序筛选器（导入真实词表，保持判定一致）
import os
import sys
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # 构建链的上级 = 重建根
sys.path.insert(0, os.path.join(_ROOT, '源码补丁'))
import ad_popup

rows = []
_KEEP = []


@ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
def cb(hwnd, _lp):
    try:
        n = u.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(n + 2)
        u.GetWindowTextW(hwnd, buf, n + 2)
        title = buf.value
        pid = wt.DWORD()
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        ex = u.GetWindowLongW(hwnd, GWL_EXSTYLE)
        rc = wt.RECT()
        u.GetWindowRect(hwnd, ctypes.byref(rc))
        rows.append(dict(
            hwnd=int(hwnd), pid=int(pid.value), proc=proc_name(pid.value),
            title=title, visible=bool(u.IsWindowVisible(hwnd)),
            tool=bool(ex & WS_EX_TOOLWINDOW), topmost=bool(ex & WS_EX_TOPMOST),
            w=rc.right - rc.left, h=rc.bottom - rc.top,
        ))
    except Exception:
        pass
    return True


_KEEP.append(cb)
u.EnumWindows(cb, 0)

print('=' * 78)
print('全部顶层窗口 %d 个（含无标题/工具窗/隐藏窗）' % len(rows))
print('=' * 78)
for r in rows:
    cand = ad_popup.is_ad_candidate(r['title'], r['proc'])
    tag = '候选' if cand else '    '
    flags = []
    if r['visible']:
        flags.append('可见')
    if r['tool']:
        flags.append('工具窗')
    if r['topmost']:
        flags.append('置顶')
    flags.append('%dx%d' % (r['w'], r['h']))
    print('%s | hwnd=%-9s | %-22s | %-28s | %s' % (
        tag, r['hwnd'], r['proc'][:22], r['title'][:28][:28], ' '.join(flags)))
print('=' * 78)
print('说明：')
print('  · 标「候选」= 主程序「广告弹窗」工具会列出来，可勾选关闭。')
print('  · 你的目标弹窗若不在表中 = 内嵌气泡/子窗，列不出来，只能在软件设置里关。')
print('  · 你的目标弹窗在表中但没标「候选」= 把它的标题发我，我加进词表。')
