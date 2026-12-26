# -*- coding: utf-8 -*-
"""生成 1.3.27 线上版本清单。

changelog 从 changelog.HISTORY（唯一真源）取全部已发布版本；
校验：HISTORY[0] 的 version/date 必须与 brand 一致，否则拒绝生成。
url（百度网盘）与 download（服务器安装包）沿用当前线上值，不改下载入口。
"""
import hashlib
import io
import json
import os
import sys
import time

import build_paths as P

sys.path.insert(0, P.PATCH_DIR)
import brand
import changelog

SRC = os.path.join(P.CHAIN_DIR, 'YlanDM_update_1.3.26_防复发_20261223.json')
OUT = os.path.join(P.CHAIN_DIR, 'YlanDM_update_1.3.27.json')
SETUP = P.setup_path('1.3.27')

head = changelog.HISTORY[0]
if head.get('version') != brand.APP_VERSION:
    raise SystemExit('版本不一致：HISTORY[0]=%s / brand=%s'
                     % (head.get('version'), brand.APP_VERSION))
if head.get('date') != brand.APP_BUILD:
    raise SystemExit('日期不一致：HISTORY[0]=%s / brand=%s'
                     % (head.get('date'), brand.APP_BUILD))

raw = open(SRC, 'rb').read().decode('utf-8')
d = json.loads(raw[raw.index('{'):])

h = hashlib.md5()
with open(SETUP, 'rb') as fp:
    for b in iter(lambda: fp.read(1 << 20), b''):
        h.update(b)

d['version'] = brand.APP_VERSION
d['build'] = head['date']
d['published'] = time.strftime('%Y-%m-%d %H:%M:%S')
d['notes'] = head['summary']
d['changelog'] = list(changelog.HISTORY)
d['size'] = os.path.getsize(SETUP)
d['md5'] = h.hexdigest()
# url / download / file 保持当前线上值

with io.open(OUT, 'w', encoding='utf-8') as f:
    json.dump(d, f, ensure_ascii=False, indent=2)
    f.write('\n')
print('written', OUT, os.path.getsize(OUT))
print('version', d['version'], 'date', d['build'])
print('size', d['size'], 'md5', d['md5'])
print('changelog 版本数', len(d['changelog']),
      '首尾', d['changelog'][0]['version'], d['changelog'][-1]['version'])
print('url (unchanged):', d.get('url'))
