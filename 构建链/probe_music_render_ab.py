# -*- coding: utf-8 -*-
"""挂起 sandbox-center 前后截取云音乐窗口，验证页面是否从白板恢复绘制。"""
import ctypes
import os
import subprocess
import time
from ctypes import wintypes
from PIL import ImageGrab

u = ctypes.windll.user32
k32 = ctypes.windll.kernel32
ntdll = ctypes.windll.ntdll
k32.OpenProcess.restype = ctypes.c_void_p
k32.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
ntdll.NtSuspendProcess.argtypes = [ctypes.c_void_p]
ntdll.NtResumeProcess.argtypes = [ctypes.c_void_p]

OUT = r'G:/_从坏盘救回/_重建_1.3.15\构建链'

def music_rect():
    cb_t = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    found = []
    def _cb(h, _l):
        n = u.GetWindowTextLengthW(h)
        if n > 0:
            buf = ctypes.create_unicode_buffer(n + 1)
            u.GetWindowTextW(h, buf, n + 1)
            if '云音乐' in buf.value and u.IsWindowVisible(h):
                r = wintypes.RECT()
                u.GetWindowRect(h, ctypes.byref(r))
                found.append((buf.value, (r.left, r.top, r.right, r.bottom)))
        return True
    u.EnumWindows(cb_t(_cb), 0)
    return found

def grab(tag, bbox):
    im = ImageGrab.grab(bbox=bbox).convert('RGB')
    path = os.path.join(OUT, 'music_ab_%s.png' % tag)
    im.save(path)
    # 只看窗口中心区域，避开边框
    w, h = im.size
    crop = im.crop((w // 8, h // 8, w * 7 // 8, h * 7 // 8))
    colors = crop.getcolors(maxcolors=200000) or []
    dom = max(colors, key=lambda x: x[0]) if colors else (0, None)
    print('%-12s size=%s distinct=%d dominant=%d x %s -> %s'
          % (tag, im.size, len(colors), dom[0], dom[1], path), flush=True)
    return path

def sandbox_pids():
    out = subprocess.check_output(['tasklist', '/FO', 'CSV', '/NH'],
                                  text=True, encoding='gbk', errors='replace')
    return [int(l.split('","')[1]) for l in out.splitlines()
            if '"sandbox-center.exe"' in l]

def suspend(pid):
    h = k32.OpenProcess(0x1F0FFF, False, pid)
    st = ntdll.NtSuspendProcess(h)
    k32.CloseHandle(h)
    return st

def resume(pid):
    h = k32.OpenProcess(0x1F0FFF, False, pid)
    st = ntdll.NtResumeProcess(h)
    k32.CloseHandle(h)
    return st

wins = music_rect()
print('WINDOWS:', wins)
assert wins, 'music window not visible'
bbox = wins[0][1]
grab('before', bbox)
pids = sandbox_pids()
print('sandbox pids:', pids)
for pid in pids:
    print('suspend', pid, hex(suspend(pid) & 0xffffffff))
try:
    time.sleep(1.2)
    grab('suspended', bbox)
    time.sleep(0.8)
finally:
    for pid in pids:
        print('resume', pid, hex(resume(pid) & 0xffffffff))
time.sleep(1.0)
grab('after', bbox)
