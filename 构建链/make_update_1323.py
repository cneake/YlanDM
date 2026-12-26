# -*- coding: utf-8 -*-
"""生成 1.3.23 线上版本清单。

★ 2026-12-16：changelog 不再继承上一版清单里被截断的最近 10 条，
  改为从 changelog.HISTORY（唯一真源）取**全部已发布版本**。
  这样每次更新都对应一份该版本的更新日志，出错时可按版本第一时间复盘。
  校验：HISTORY[0] 的 version/date 必须与 brand 一致，否则拒绝生成。
"""
import hashlib
import io
import json
import os
import sys

import build_paths as P

sys.path.insert(0, P.PATCH_DIR)
import brand
import changelog

SRC = os.path.join(P.CHAIN_DIR, 'YlanDM_update_1.3.22.json')
OUT = os.path.join(P.CHAIN_DIR, 'YlanDM_update_1.3.23.json')
SETUP = P.setup_path('1.3.23')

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
d['published'] = '2026-12-16 23:10:00'
d['notes'] = head['summary']
# 唯一真源全量下发：每个版本一条，含完整 items，可逐版复盘。
d['changelog'] = list(changelog.HISTORY)
d['size'] = os.path.getsize(SETUP)
d['md5'] = h.hexdigest()
# url（百度网盘）与 download（服务器安装包）保持原值，不改线上下载入口。

with io.open(OUT, 'w', encoding='utf-8') as f:
    json.dump(d, f, ensure_ascii=False, indent=2)
    f.write('\n')
print('written', OUT, os.path.getsize(OUT))
print('version', d['version'], 'date', d['build'])
print('size', d['size'], 'md5', d['md5'])
print('changelog 版本数', len(d['changelog']),
      '首尾', d['changelog'][0]['version'], d['changelog'][-1]['version'])
print('url (unchanged):', d.get('url'))
