# -*- coding: utf-8 -*-
"""安装仅加 --single-process 的本机测试 exe（仍 1.3.24），并干净环境重启验证。"""
import hashlib
import os
import shutil
import subprocess
import sys
import time
import zlib

sys.path.insert(0, r'G:/_从坏盘救回/_重建_1.3.15/构建链')
import pyz_patch

BASE = r'G:/_从坏盘救回/_重建_1.3.15/构建链/YlanDM_1.3.24.exe'
NEW = r'G:/_从坏盘救回/_重建_1.3.15/构建链/YlanDM_test_singleprocess_20261218.exe'
APP = r'C:\Users\Administrator\YlanDM_app'
EXE = os.path.join(APP, 'YlanDM.exe')
BAK = r'G:/_从坏盘救回/_重建_1.3.15/构建链/YlanDM.exe.bak_before_singleprocess_20261218_0917'

def pyz_map(path):
    data = open(path, 'rb').read()
    arch = pyz_patch._carchive(data)
    blob = pyz_patch._entry_data(data, arch, next(e for e in arch['entries'] if e['typecode'] == 'z'))
    toc = pyz_patch._pyz(blob)['toc']
    return {n: hashlib.md5(blob[m[1]:m[1] + m[2]]).hexdigest() for n, m in toc}, blob, dict(toc)

mb, _, _ = pyz_map(BASE)
mn, blob, toc = pyz_map(NEW)
assert set(mb) == set(mn), 'PYZ module set changed'
diff = sorted(n for n in mb if mb[n] != mn[n])
print('DIFF MODULES:', diff)
assert diff == ['app'], 'unexpected module diff'
m = toc['app']
app_raw = zlib.decompress(blob[m[1]:m[1] + m[2]])
assert b'--single-process' in app_raw, 'flag not in patched app.pyc'
print('FLAG VERIFIED in app.pyc; exe md5=', hashlib.md5(open(NEW, 'rb').read()).hexdigest())

if not os.path.isfile(BAK):
    shutil.copy2(EXE, BAK)
    print('BACKUP:', BAK, hashlib.md5(open(BAK, 'rb').read()).hexdigest())

out = subprocess.check_output(['tasklist', '/FO', 'CSV', '/NH'],
                              text=True, encoding='gbk', errors='replace')
old = [int(l.split('","')[1]) for l in out.splitlines() if '"YlanDM.exe"' in l]
print('OLD PIDS:', old)
for pid in old:
    subprocess.run(['powershell', '-NoProfile', '-Command',
                    '$p=Get-Process -Id %d -ErrorAction SilentlyContinue; if($p){$null=$p.CloseMainWindow();Start-Sleep -Milliseconds 900;if(Get-Process -Id %d -ErrorAction SilentlyContinue){Stop-Process -Id %d -Force}}' % (pid, pid, pid)],
                   creationflags=0x08000000)
time.sleep(0.5)
shutil.copyfile(NEW, EXE)
assert hashlib.md5(open(EXE, 'rb').read()).hexdigest() == hashlib.md5(open(NEW, 'rb').read()).hexdigest()
print('INSTALLED EXE md5=', hashlib.md5(open(EXE, 'rb').read()).hexdigest())

env = dict(os.environ)
for k in ('QTWEBENGINE_CHROMIUM_FLAGS', 'QT_LOGGING_RULES', 'PYTHONPATH'):
    env.pop(k, None)
p = subprocess.Popen([EXE], cwd=APP, env=env,
                     creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
                     close_fds=True)
print('CLEAN LAUNCH PID=', p.pid)
time.sleep(2)
out2 = subprocess.check_output(['tasklist', '/FO', 'CSV', '/NH'],
                               text=True, encoding='gbk', errors='replace')
print('RUNNING:', [l.strip() for l in out2.splitlines() if '"YlanDM.exe"' in l])
