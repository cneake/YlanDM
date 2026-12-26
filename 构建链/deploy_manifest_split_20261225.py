# -*- coding: utf-8 -*-
"""同步拆分后的 1.3.27 更新日志到线上清单（只换 YlanDM_update.json，不动安装包）。"""
import os
import deploy_1326 as D

CHAIN = r'G:/_从坏盘救回/_重建_1.3.15/构建链'
LOCAL = os.path.join(CHAIN, 'YlanDM_update_1.3.27.json')
R = D.REMOTE_DIR + '/YlanDM_update.json'
NEW = R + '.new'

size = os.path.getsize(LOCAL)
md5 = D.md5_local(LOCAL)[0]
print('本地清单 %d / %s' % (size, md5), flush=True)

pwd = D.load_pwd()
# 备份线上清单
D.ssh(pwd, 'cd %s && cp -f YlanDM_update.json YlanDM_update.json.bak_20261225_split'
      % D.REMOTE_DIR, timeout=60)

if not D.upload_resume(pwd, LOCAL, NEW, size, md5, '1.3.27 拆分清单'):
    raise SystemExit('UPLOAD FAIL')
rc, out, err = D.ssh(pwd, 'mv -f %s %s && chown www:www %s' % (NEW, R, R), timeout=60)
print('原子替换 rc=%s %s' % (rc, err.strip()[:200]), flush=True)

rc, out, err = D.ssh(pwd,
    'cd %s && echo "=== 线上清单 ===" && python3 -c "'
    "import json;d=json.load(open('YlanDM_update.json'));"
    "print(d['version'],d['size'],d['md5'],len(d['changelog']));"
    "t=json.dumps(d['changelog'][0],ensure_ascii=False);"
    "print('含自定义配置:', '自定义配置' in t, '含居中显示:', '居中显示' in t)\" "
    '&& echo "=== Setup 未动 ===" && md5sum YlanDM_Setup.exe '
    '&& echo "=== GenHub 清单未动 ===" && python3 -c "'
    "import json;d=json.load(open('latest.json'));print(d['version'])\" "
    '&& echo "=== HTTP ===" && curl -s -m 30 '
    'https://agent.eake.cn/wp-content/downloads/YlanDM_update.json | head -c 120'
    % D.REMOTE_DIR, timeout=180)
print(out.strip(), flush=True)
print('RESULT PASS' if 'cfccbaded745d5d4ff97c1c769ea169c' in out and 'False False' in out
      else 'RESULT CHECK', flush=True)
