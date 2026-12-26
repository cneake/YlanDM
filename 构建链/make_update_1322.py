# -*- coding: utf-8 -*-
"""从 1.3.21 清单生成 1.3.22 更新清单。size/md5 填 1.3.22 安装版实测值。"""
import json, io, os, hashlib
import build_paths as P

# 2026-12-16：路径统一取自 build_paths，不再写死盘符（工作区可整体搬盘）
BASE = P.CHAIN_DIR
src = os.path.join(BASE, 'YlanDM_update_1.3.21.json')
raw = open(src, 'rb').read().decode('utf-8')
d = json.loads(raw[raw.index('{'):])

SETUP = P.setup_path('1.3.22')
size = os.path.getsize(SETUP)
md5 = hashlib.md5(open(SETUP, 'rb').read()).hexdigest()

summary = '收纳图标可自由拖动排序（全局生效），空白处按住左键可框选多个图标一起移动。'
entry = {
    'version': '1.3.22',
    'date': '2026-12-16',
    'summary': summary,
    'items': [
        '在图标上按住左键拖动即可调整位置：把任意图标拖到另一个图标的左侧或右侧，松手即完成排序，橙色指示线告诉你会插在哪里。',
        '排序对每个分类 / 分组分别保存，重启后仍然保持；框选多个图标后一起拖动，可以整批调整顺序。',
        '在图标之间的空白处按住左键拖出选框可一次选中多个图标；右键菜单新增「恢复默认排列」，随时撤销手动排序。',
        '发布包继续排除全部用户状态文件，升级不覆盖老用户收纳数据，网址分类里的亚蓝官方入口照常保留。',
    ],
}
d['version'] = '1.3.22'
d['build'] = '2026-12-16'
d['published'] = '2026-12-16 07:40:00'
d['notes'] = summary
if d.get('changelog') and d['changelog'][0].get('version') == '1.3.22':
    d['changelog'][0] = entry
else:
    d['changelog'] = [entry] + d.get('changelog', [])
d['size'] = size
d['md5'] = md5
# url（百度网盘）保持旧值：绿色包待用户自行上传后替换；不改变线上下载入口。

out = os.path.join(BASE, 'YlanDM_update_1.3.22.json')
with io.open(out, 'w', encoding='utf-8') as f:
    json.dump(d, f, ensure_ascii=False, indent=2)
    f.write('\n')
print('written', out, os.path.getsize(out))
print('version', d['version'], 'md5', md5, 'size', size)
print('changelog versions', [c.get('version') for c in d['changelog'][:4]])
print('url (unchanged):', d.get('url'))
