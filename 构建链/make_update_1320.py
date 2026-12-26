# -*- coding: utf-8 -*-
import json, io, os

src = r'G:\_从坏盘救回\_重建_1.3.15\构建链\YlanDM_update_1.3.19.json'
raw = open(src, 'rb').read().decode('utf-8')
d = json.loads(raw[raw.index('{'):])

size = 548216317
md5 = '6faf533655ac4b2966833a468512e7a9'
summary = '全新安装保持空收纳，网址分类里的亚蓝官方网址照常保留。'
entry = {
    'version': '1.3.20',
    'date': '2026-12-15',
    'summary': summary,
    'items': [
        '发布包依旧不携带任何用户状态文件，全新安装由程序自建默认分类与空清单，用户自行收纳。',
        '「网址 / 推荐网站」里的亚蓝官方入口（亚蓝官网、智能体中心、产品中心、GenHub、精灵位置、桌面管家、调度系统）是产品自带内容，不是用户收纳：全新安装或未登录时也照常显示，不再整页留空。',
        '用户自己添加的网址收藏仍属账号数据，未登录时不显示；登录后的原有清单一条不动。',
        '升级流程继续备份并排除 user_items.json / cats_user.json 等用户数据，老用户收纳不受影响。',
    ],
}
d['version'] = '1.3.20'
d['build'] = '2026-12-15'
d['published'] = '2026-12-15 19:45:00'
d['notes'] = summary
if d.get('changelog') and d['changelog'][0].get('version') == '1.3.20':
    d['changelog'][0] = entry
else:
    d['changelog'] = [entry] + d.get('changelog', [])
d['size'] = size
d['md5'] = md5

out = r'G:\_从坏盘救回\_重建_1.3.15\构建链\YlanDM_update_1.3.20.json'
with io.open(out, 'w', encoding='utf-8') as f:
    json.dump(d, f, ensure_ascii=False, indent=2)
    f.write('\n')
print('written', out, os.path.getsize(out))
print('version', d['version'], 'md5', d['md5'], 'size', d['size'])
print('changelog versions', [c.get('version') for c in d['changelog'][:4]])
