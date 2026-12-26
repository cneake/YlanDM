# -*- coding: utf-8 -*-
"""A/B：仅用启动环境变量让 Chromium network service 在浏览器进程内运行，验证能否绕过子进程崩溃。"""
import hashlib
import os
import shutil
import subprocess
import time

APP = r'C:\Users\Administrator\YlanDM_app'
EXE = os.path.join(APP, 'YlanDM.exe')
GOOD = os.path.join(APP, 'YlanDM.exe.bak_before_about_20261218_075657')
TMP = r'C:\Users\Administrator\AppData\Local\Temp'
STDIO = os.path.join(TMP, 'qtweb_stdio_inproc.log')

expect = '9a11fca745438b97e10662336dc56f9f'
assert hashlib.md5(open(GOOD, 'rb').read()).hexdigest() == expect
if hashlib.md5(open(EXE, 'rb').read()).hexdigest() != expect:
    shutil.copyfile(GOOD, EXE)
assert hashlib.md5(open(EXE, 'rb').read()).hexdigest() == expect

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
    '--disable-gpu --no-sandbox --no-proxy-server '
    '--enable-features=NetworkServiceInProcess --enable-logging --v=0')
env.pop('PYTHONPATH', None)
logf = open(STDIO, 'wb')
p = subprocess.Popen([EXE], cwd=APP, env=env, stdout=logf,
                     stderr=subprocess.STDOUT,
                     creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
                     close_fds=True)
logf.close()
print('LAUNCHED PID=', p.pid, 'STDIO=', STDIO)
time.sleep(2)
print('LOG SIZE:', os.path.getsize(STDIO) if os.path.isfile(STDIO) else 0)
