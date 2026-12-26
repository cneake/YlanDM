# -*- coding: utf-8 -*-
"""重启 1.3.24 正式版并捕获 stdout/stderr + Chromium 日志（纯 ASCII 路径），用于白板定位。"""
import hashlib
import os
import shutil
import subprocess
import time

APP = r'C:\Users\Administrator\YlanDM_app'
EXE = os.path.join(APP, 'YlanDM.exe')
GOOD = os.path.join(APP, 'YlanDM.exe.bak_before_about_20261218_075657')
TMP = r'C:\Users\Administrator\AppData\Local\Temp'
CHROME_LOG = os.path.join(TMP, 'qtweb_probe.log')
STDIO_LOG = os.path.join(TMP, 'qtweb_stdio.log')

expect = '9a11fca745438b97e10662336dc56f9f'
assert hashlib.md5(open(GOOD, 'rb').read()).hexdigest() == expect, 'good exe md5 mismatch'
if hashlib.md5(open(EXE, 'rb').read()).hexdigest() != expect:
    shutil.copyfile(GOOD, EXE)
assert hashlib.md5(open(EXE, 'rb').read()).hexdigest() == expect

out = subprocess.check_output(['tasklist', '/FO', 'CSV', '/NH'],
                              text=True, encoding='gbk', errors='replace')
old_pids = [int(l.split('","')[1]) for l in out.splitlines() if '"YlanDM.exe"' in l]
print('OLD PIDS:', old_pids)
for pid in old_pids:
    subprocess.run(['powershell', '-NoProfile', '-Command',
                    '$p=Get-Process -Id %d -ErrorAction SilentlyContinue; if($p){$null=$p.CloseMainWindow();Start-Sleep -Milliseconds 900;if(Get-Process -Id %d -ErrorAction SilentlyContinue){Stop-Process -Id %d -Force}}' % (pid, pid, pid)],
                   creationflags=0x08000000)

for p in (CHROME_LOG, STDIO_LOG):
    if os.path.isfile(p):
        os.remove(p)

env = dict(os.environ)
env['QTWEBENGINE_CHROMIUM_FLAGS'] = (
    '--disable-gpu --no-sandbox --no-proxy-server '
    '--enable-logging --v=1 --log-file=' + CHROME_LOG)
env['QT_LOGGING_RULES'] = '*.debug=true'
env.pop('PYTHONPATH', None)

logf = open(STDIO_LOG, 'wb')
p = subprocess.Popen([EXE], cwd=APP, env=env,
                     stdout=logf, stderr=subprocess.STDOUT,
                     creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
                     close_fds=True)
logf.close()
print('LAUNCHED PID=', p.pid)
time.sleep(3)
for name in ('qtweb_probe.log', 'qtweb_stdio.log'):
    fp = os.path.join(TMP, name)
    print(' ', name, 'EXISTS', os.path.isfile(fp), os.path.getsize(fp) if os.path.isfile(fp) else 0)
