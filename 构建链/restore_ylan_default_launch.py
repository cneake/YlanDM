# -*- coding: utf-8 -*-
"""切回 1.3.24 正式版默认启动方式（不带任何诊断环境变量），不改 exe/配置/版本号。"""
import hashlib
import os
import shutil
import subprocess
import time

APP = r'C:\Users\Administrator\YlanDM_app'
EXE = os.path.join(APP, 'YlanDM.exe')
GOOD = os.path.join(APP, 'YlanDM.exe.bak_before_about_20261218_075657')
expect = '9a11fca745438b97e10662336dc56f9f'
assert hashlib.md5(open(GOOD, 'rb').read()).hexdigest() == expect
out = subprocess.check_output(['tasklist', '/FO', 'CSV', '/NH'],
                              text=True, encoding='gbk', errors='replace')
old = [int(l.split('","')[1]) for l in out.splitlines() if '"YlanDM.exe"' in l]
print('OLD PIDS:', old)
for pid in old:
    subprocess.run(['powershell', '-NoProfile', '-Command',
                    '$p=Get-Process -Id %d -ErrorAction SilentlyContinue; if($p){$null=$p.CloseMainWindow();Start-Sleep -Milliseconds 900;if(Get-Process -Id %d -ErrorAction SilentlyContinue){Stop-Process -Id %d -Force}}' % (pid, pid, pid)],
                   creationflags=0x08000000)
time.sleep(0.5)
if hashlib.md5(open(EXE, 'rb').read()).hexdigest() != expect:
    shutil.copyfile(GOOD, EXE)
assert hashlib.md5(open(EXE, 'rb').read()).hexdigest() == expect

env = dict(os.environ)
for k in ('QTWEBENGINE_CHROMIUM_FLAGS', 'QT_LOGGING_RULES', 'PYTHONPATH'):
    env.pop(k, None)
p = subprocess.Popen([EXE], cwd=APP, env=env,
                     creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
                     close_fds=True)
print('RESTORED DEFAULT LAUNCH PID=', p.pid,
      'EXE md5=', hashlib.md5(open(EXE, 'rb').read()).hexdigest())
time.sleep(2)
out2 = subprocess.check_output(['tasklist', '/FO', 'CSV', '/NH'],
                               text=True, encoding='gbk', errors='replace')
print('RUNNING:', [l.strip() for l in out2.splitlines() if '"YlanDM.exe"' in l])
