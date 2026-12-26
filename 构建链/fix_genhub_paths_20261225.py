# -*- coding: utf-8 -*-
"""修复 GenHub 预装的 E 盘残留路径：用户条目 + 动态清单启动器。"""
import json
import os
import shutil

ROOT = r'G:/_从坏盘救回/_重建_1.3.15'
APP = r'C:/Users/Administrator/YlanDM_app'
ITEMS = os.path.join(APP, 'user_items.json')
ITEMS_BAK = ITEMS + '.bak_pre_genhub_paths_20261225'
OLD = r'E:\wokBudyy\YlanDM_app'
NEW = r'C:\Users\Administrator\YlanDM_app'

# 1. 用户条目：只替换 GenHub 预装项的 path / icon_asset
if not os.path.exists(ITEMS_BAK):
    shutil.copyfile(ITEMS, ITEMS_BAK)
data = json.load(open(ITEMS, encoding='utf-8'))
changed = []
for cat, items in data.items():
    if not isinstance(items, list):
        continue
    for it in items:
        if not isinstance(it, dict):
            continue
        is_genhub = (it.get('kind') == 'genhub' or
                     'GenHub' in str(it.get('name', '')) or
                     'genhub' in str(it.get('path', '')).lower())
        if not is_genhub:
            continue
        for key in ('path', 'icon_asset'):
            v = it.get(key)
            if isinstance(v, str) and OLD.lower() in v.lower():
                it[key] = v.replace(OLD, NEW).replace(OLD.replace('\\', '/'), NEW.replace('\\', '/'))
                changed.append((cat, it.get('name'), key, it[key]))
with open(ITEMS, 'w', encoding='utf-8') as f:
    json.dump(data, f, ensure_ascii=False, indent=2)
print('ITEMS_CHANGED', len(changed))
for x in changed:
    print(' ', x)

# 2. 动态清单启动器同步到真机
src_cmd = os.path.join(ROOT, 'YlanDM', '_internal', 'genhub', 'GenHub-预装.cmd')
dst_cmd = os.path.join(APP, '_internal', 'genhub', 'GenHub-预装.cmd')
shutil.copyfile(src_cmd, dst_cmd)
print('CMD_SYNCED', os.path.getsize(dst_cmd))

# 3. 静态 manifest.local.json 也改为指向真机目录（启动器每次会按自身目录重写）
manifest = os.path.join(APP, '_internal', 'genhub', 'tool-bundles', 'manifest.local.json')
m = json.load(open(manifest, encoding='utf-8'))
m['base_url'] = 'file:///' + os.path.dirname(manifest).replace('\\', '/')
with open(manifest, 'w', encoding='utf-8') as f:
    json.dump(m, f, indent=2, ensure_ascii=False)
print('MANIFEST_BASE', m['base_url'])
