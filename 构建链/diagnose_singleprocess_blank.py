# -*- coding: utf-8 -*-
"""带日志重启修复版 exe，自动点开云音乐并抓像素/报错，不修改任何文件。"""
import ctypes
import os
import re
import subprocess
import time
from ctypes import wintypes
from PIL import Image

APP = r'C:\Users\Administrator\YlanDM_app'
EXE = os.path.join(APP, 'YlanDM.exe')
STDIO = r'C:\Users\Administrator\AppData\Local\Temp\qtweb_stdio_sp2.log'
u = ctypes.windll.user32
g = ctypes.windll.gdi32
cb_t = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

def find(sub):
    out = []
    def _cb(h, _l):
        n = u.GetWindowTextLengthW(h)
        if n > 0:
            b = ctypes.create_unicode_buffer(n + 1)
            u.GetWindowTextW(h, b, n + 1)
            if sub in b.value and u.IsWindowVisible(h):
                out.append((h, b.value))
        return True
    u.EnumWindows(cb_t(_cb), 0)
    return out

def grab(tag):
    w = find('亚蓝云音乐')
    if not w:
        print('NO MUSIC WINDOW', flush=True)
        return
    h = w[0][0]
    r = wintypes.RECT(); u.GetWindowRect(h, ctypes.byref(r))
    cw, ch = r.right - r.left, r.bottom - r.top
    hdc = u.GetWindowDC(h); mdc = g.CreateCompatibleDC(hdc)
    bmp = g.CreateCompatibleBitmap(hdc, cw, ch); old = g.SelectObject(mdc, bmp)
    u.PrintWindow(h, mdc, 2)
    class BIH(ctypes.Structure):
        _fields_ = [('biSize', wintypes.DWORD), ('biWidth', wintypes.LONG),
                    ('biHeight', wintypes.LONG), ('biPlanes', wintypes.WORD),
                    ('biBitCount', wintypes.WORD), ('biCompression', wintypes.DWORD),
                    ('biSizeImage', wintypes.DWORD), ('biXPelsPerMeter', wintypes.LONG),
                    ('biYPelsPerMeter', wintypes.LONG), ('biClrUsed', wintypes.DWORD),
                    ('biClrImportant', wintypes.DWORD)]
    bi = BIH(); bi.biSize = ctypes.sizeof(bi); bi.biWidth = cw; bi.biHeight = -ch
    bi.biPlanes = 1; bi.biBitCount = 32
    buf = ctypes.create_string_buffer(cw * ch * 4)
    g.GetDIBits(mdc, bmp, 0, ch, buf, ctypes.byref(bi), 0)
    im = Image.frombuffer('RGB', (cw, ch), buf, 'raw', 'BGRX', 0, 1)
    p = r'G:/_从坏盘救回/_重建_1.3.15\构建链\%s.png' % tag
    im.save(p)
    crop = im.crop((cw // 8, ch // 8, cw * 7 // 8, ch * 7 // 8))
    cols = crop.getcolors(maxcolors=200000) or []
    dom = max(cols, key=lambda x: x[0]) if cols else (0, None)
    print('GRAB distinct=%d dominant=%sx%s -> %s' % (len(cols), dom[0], dom[1], p), flush=True)
    g.SelectObject(mdc, old); g.DeleteObject(bmp); g.DeleteDC(mdc); u.ReleaseDC(h, hdc)

out = subprocess.check_output(['tasklist', '/FO', 'CSV', '/NH'],
                              text=True, encoding='gbk', errors='replace')
old = [int(l.split('","')[1]) for l in out.splitlines() if '"YlanDM.exe"' in l]
print('OLD PIDS:', old)
for pid in old:
    subprocess.run(['powershell', '-NoProfile', '-Command',
                    '$p=Get-Process -Id %d -ErrorAction SilentlyContinue; if($p){$null=$p.CloseMainWindow();Start-Sleep -Milliseconds 900;if(Get-Process -Id %d -ErrorAction SilentlyContinue){Stop-Process -Id %d -Force}}' % (pid, pid, pid)],
                   creationflags=0x08000000)
if os.path.isfile(STDIO):
    os.remove(STDIO)
env = dict(os.environ)
env['QTWEBENGINE_CHROMIUM_FLAGS'] = (
    '--disable-gpu --no-sandbox --no-proxy-server --single-process --enable-logging --v=0')
env.pop('PYTHONPATH', None)
logf = open(STDIO, 'wb')
p = subprocess.Popen([EXE], cwd=APP, env=env, stdout=logf, stderr=subprocess.STDOUT,
                     creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
                     close_fds=True)
logf.close()
print('LAUNCHED PID=', p.pid)
time.sleep(3)
main = find('亚蓝桌面管家')
assert main, 'main not found'
hwnd = main[0][0]
r = wintypes.RECT(); u.GetWindowRect(hwnd, ctypes.byref(r))
lp = (45 << 16) | 59
u.SendMessageW(hwnd, 0x0201, 0x0001, lp)
u.SendMessageW(hwnd, 0x0202, 0, lp)
time.sleep(4)
grab('music_sp2')
lines = open(STDIO, encoding='utf-8', errors='replace').read().splitlines()
print('LOG LINES=', len(lines), 'SIZE=', os.path.getsize(STDIO))
import collections
c = collections.Counter(re.sub(r'^\[\d+:\d+:\d+/\d+\.\d+:', '[T:', l)
                        for l in lines if 'ERROR' in l or 'FATAL' in l)
for k, v in c.most_common(12):
    print(' ', v, k[:280])
for l in lines[:10]:
    print(' HEAD', l[:280])
