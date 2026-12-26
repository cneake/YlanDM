# -*- coding: utf-8 -*-
"""按用户真实点击路径（GenHub-预装.cmd）验证修复后的启动效果。"""
import json
import os
import shutil
import subprocess
import time
from PIL import ImageGrab

APP = r'C:/Users/Administrator/YlanDM_app/_internal/genhub'
CMD = os.path.join(APP, 'GenHub-预装.cmd')
BAK = os.path.join(APP, 'app.exe.bak_pre_official_20261225')
MANIFEST = os.path.join(APP, 'tool-bundles', 'manifest.local.json')
SHOT = r'G:/_从坏盘救回/_重建_1.3.15/构建链/genhub_cmd_20261225.png'

# 1. 彻底结束 GenHub 及其 WebView2 进程
ps = subprocess.run(['powershell', '-NoProfile', '-Command',
                     "Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'app.exe' -or ($_.Name -eq 'msedgewebview2.exe' -and $_.CommandLine -like '*com.genhub.app*') } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"],
                    capture_output=True)
time.sleep(1.5)

# 2. 恢复原内置 app.exe（与正式打包一致）
if os.path.exists(BAK):
    shutil.copyfile(BAK, os.path.join(APP, 'app.exe'))
    print('RESTORED_BUILTIN_APP', os.path.getsize(os.path.join(APP, 'app.exe')), flush=True)

# 3. 修正 manifest.local.json 的 base_url 指向实际目录
m = json.load(open(MANIFEST, encoding='utf-8'))
m['base_url'] = 'file:///' + os.path.join(APP, 'tool-bundles').replace('\\', '/')
with open(MANIFEST, 'w', encoding='utf-8') as f:
    json.dump(m, f, indent=2, ensure_ascii=False)
print('MANIFEST', m['base_url'], flush=True)

# 4. 通过 cmd 启动（与用户点击完全一致）
p = subprocess.Popen(['cmd', '/c', CMD], cwd=APP)
print('CMD_STARTED', p.pid, flush=True)
time.sleep(10.0)
ImageGrab.grab().save(SHOT)
print('SHOT', SHOT, flush=True)
out = subprocess.run(['netstat', '-ano'], capture_output=True).stdout.decode('gbk', 'replace')
print('LISTEN_7899', [l.strip() for l in out.splitlines() if 'LISTENING' in l and '7899' in l], flush=True)
