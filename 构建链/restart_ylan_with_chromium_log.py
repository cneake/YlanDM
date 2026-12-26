# -*- coding: utf-8 -*-
"""用 1.3.24 正式版备份重启亚蓝主窗，并开启 Chromium/WebEngine 日志用于白板诊断。"""
import hashlib
import os
import shutil
import subprocess
import sys
import time

APP = r'C:\Users\Administrator\YlanDM_app'
EXE = os.path.join(APP, 'YlanDM.exe')
GOOD = os.path.join(APP, 'YlanDM.exe.bak_before_about_20261218_075657')
LOGDIR = os.path.join(APP, '_yal', 'diagnostics')
LOGFILE = os.path.join(LOGDIR, 'chromium_probe.log')

assert os.path.isfile(GOOD), 'missing good exe backup'
expect = '9a11fca745438b97e10662336dc56f9f'
assert hashlib.md5(open(GOOD, 'rb').read()).hexdigest() == expect, 'backup md5 mismatch'
shutil.copyfile(GOOD, EXE)
assert hashlib.md5(open(EXE, 'rb').read()).hexdigest() == expect, 'copy verify failed'
print('RESTORED GOOD EXE md5=', expect)

os.makedirs(LOGDIR, exist_ok=True)
if os.path.isfile(LOGFILE):
    os.remove(LOGFILE)

env = dict(os.environ)
env['QTWEBENGINE_CHROMIUM_FLAGS'] = (
    '--disable-gpu --no-sandbox --no-proxy-server --enable-logging --v=0 '
    '--log-file=' + LOGFILE)
env['QT_LOGGING_RULES'] = '*.debug=true'
env.pop('PYTHONPATH', None)  # 避免 WorkBuddy shim 干扰内嵌解释器
p = subprocess.Popen([EXE], cwd=APP, env=env,
                     creationflags=subprocess.DETACHED_PROCESS
                     | subprocess.CREATE_NEW_PROCESS_GROUP,
                     close_fds=True)
print('LAUNCHED PID=', p.pid)
time.sleep(3)
out = subprocess.check_output(['tasklist', '/FO', 'CSV', '/NH'],
                              text=True, encoding='gbk', errors='replace')
for l in out.splitlines():
    if '"YlanDM.exe"' in l or '"QtWebEngineProcess.exe"' in l:
        print(' ', l.strip())
print('LOG EXISTS:', os.path.isfile(LOGFILE),
      os.path.getsize(LOGFILE) if os.path.isfile(LOGFILE) else 0)
