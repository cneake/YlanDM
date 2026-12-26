# -*- coding: utf-8 -*-
"""用官方 0.2.1 生产版 app.exe 替换内置 dev/异常版并验证是否能打开界面。"""
import os
import shutil
import subprocess
import time

APP = r'C:/Users/Administrator/YlanDM_app/_internal/genhub'
OFFICIAL = r'G:/_从坏盘救回/_重建_1.3.15/构建链/_genhub_official_probe/app.exe'
CMD = os.path.join(APP, 'GenHub-预装.cmd')
BAK = os.path.join(APP, 'app.exe.bak_pre_official_20261225')
SHOT = r'G:/_从坏盘救回/_重建_1.3.15/构建链/genhub_official_20261225.png'

subprocess.run(['taskkill', '/F', '/IM', 'app.exe'], capture_output=True)
time.sleep(1.5)
if not os.path.exists(BAK):
    shutil.copyfile(os.path.join(APP, 'app.exe'), BAK)
shutil.copyfile(OFFICIAL, os.path.join(APP, 'app.exe'))
print('REPLACED', os.path.getsize(os.path.join(APP, 'app.exe')), flush=True)

env = os.environ.copy()
env['GENHUB_TOOL_BUNDLE_URL'] = 'file:///' + APP.replace('\\', '/') + '/tool-bundles/manifest.local.json'
subprocess.Popen([os.path.join(APP, 'app.exe')], cwd=APP, env=env)
time.sleep(7.0)

try:
    from PIL import ImageGrab
    ImageGrab.grab().save(SHOT)
    print('SHOT', SHOT, flush=True)
except Exception as e:
    print('SHOT_FAIL', repr(e), flush=True)

out = subprocess.run(['netstat', '-ano'], capture_output=True, text=True).stdout
print('APP_LISTEN', [l.strip() for l in out.splitlines() if 'LISTENING' in l and 'app.exe' not in l and ('127.0.0.1:7899' in l)], flush=True)
