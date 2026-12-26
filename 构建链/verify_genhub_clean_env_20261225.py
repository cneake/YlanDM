# -*- coding: utf-8 -*-
"""用干净环境（去掉 WorkBuddy 注入的代理/NODE/ELECTRON 变量）启动 GenHub 验证。"""
import os
import subprocess
import time
from PIL import ImageGrab

APP = r'C:/Users/Administrator/YlanDM_app/_internal/genhub'
SHOT = r'G:/_从坏盘救回/_重建_1.3.15/构建链/genhub_clean_env_20261225.png'
subprocess.run(['taskkill', '/F', '/IM', 'app.exe'], capture_output=True)
time.sleep(1.5)

keep = ('SYSTEMROOT', 'WINDIR', 'PATH', 'USERPROFILE', 'APPDATA', 'LOCALAPPDATA',
        'TEMP', 'TMP', 'PROGRAMFILES', 'PROGRAMFILES(X86)', 'USERNAME', 'COMPUTERNAME',
        'COMSPEC', 'PATHEXT', 'NUMBER_OF_PROCESSORS', 'PROCESSOR_ARCHITECTURE',
        'LANG', 'LC_ALL', 'TZ')
env = {k: v for k, v in os.environ.items() if k.upper() in keep}
env['GENHUB_TOOL_BUNDLE_URL'] = 'file:///' + APP.replace('\\', '/') + '/tool-bundles/manifest.local.json'

p = subprocess.Popen([os.path.join(APP, 'app.exe')], cwd=APP, env=env)
print('STARTED_CLEAN', p.pid, flush=True)
time.sleep(9.0)
ImageGrab.grab().save(SHOT)
print('SHOT', SHOT, flush=True)
out = subprocess.run(['netstat', '-ano'], capture_output=True).stdout.decode('gbk', 'replace')
print('LISTEN_7899', [l.strip() for l in out.splitlines() if 'LISTENING' in l and '7899' in l], flush=True)
