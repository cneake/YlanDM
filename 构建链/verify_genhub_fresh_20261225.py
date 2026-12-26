# -*- coding: utf-8 -*-
"""排除 WebView2 缓存污染：备份 EBWebView 后全新初始化，用官方生产版启动验证。"""
import os
import shutil
import subprocess
import time
from PIL import ImageGrab

APP = r'C:/Users/Administrator/YlanDM_app/_internal/genhub'
CMD = os.path.join(APP, 'GenHub-预装.cmd')
OFFICIAL = r'G:/_从坏盘救回/_重建_1.3.15/构建链/_genhub_official_probe/app.exe'
EB = r'C:/Users/Administrator/AppData/Local/com.genhub.app/EBWebView'
EB_BAK = EB + '.bak_20261225'
SHOT = r'G:/_从坏盘救回/_重建_1.3.15/构建链/genhub_fresh_20261225.png'

subprocess.run(['taskkill', '/F', '/IM', 'app.exe'], capture_output=True)
subprocess.run(['taskkill', '/F', '/IM', 'msedgewebview2.exe'], capture_output=True)
time.sleep(2.0)

shutil.copyfile(OFFICIAL, os.path.join(APP, 'app.exe'))
if os.path.isdir(EB) and not os.path.exists(EB_BAK):
    os.rename(EB, EB_BAK)
    print('EBWebView backed up', flush=True)

env = os.environ.copy()
env['GENHUB_TOOL_BUNDLE_URL'] = 'file:///' + APP.replace('\\', '/') + '/tool-bundles/manifest.local.json'
p = subprocess.Popen([os.path.join(APP, 'app.exe')], cwd=APP, env=env,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
print('STARTED', p.pid, flush=True)
time.sleep(12.0)
ImageGrab.grab().save(SHOT)
print('SHOT', SHOT, flush=True)
out = subprocess.run(['netstat', '-ano'], capture_output=True).stdout.decode('gbk', 'replace')
print('LISTEN_7899', [l.strip() for l in out.splitlines() if 'LISTENING' in l and '7899' in l], flush=True)
