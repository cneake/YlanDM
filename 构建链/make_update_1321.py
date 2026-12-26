# -*- coding: utf-8 -*-
"""从 1.3.20 清单生成 1.3.21 更新清单。size/md5 填 1.3.21 安装版实测值。"""
import json, io, os

BASE = r'G:\_从坏盘救回\_重建_1.3.15\构建链'
src = os.path.join(BASE, 'YlanDM_update_1.3.20.json')
raw = open(src, 'rb').read().decode('utf-8')
d = json.loads(raw[raw.index('{'):])

# ★ 由编译产物实测填入（ISCC 编译完成后执行本脚本前确认）
SETUP = os.path.join(BASE, '..', 'YlanDM_Setup_1.3.21.exe')
size = os.path.getsize(SETUP)
import hashlib
md5 = hashlib.md5(open(SETUP, 'rb').read()).hexdigest()

summary = '修复收纳图标右键菜单在列表底部弹出时超出屏幕、底部选项看不到。'
entry = {
    'version': '1.3.21',
    'date': '2026-12-15',
    'summary': summary,
    'items': [
        '窗口右键菜单现在会自动避开屏幕边缘与任务栏：下方放不下就翻到图标上方，右方放不下就翻到图标左侧，确保「打开 / 属性 / 删除 / 访问目录」等全部选项完整可见。',
        '多显示器环境下按鼠标所在的那块屏幕计算可用区域，菜单不再跑到另一块屏或被任务栏遮挡。',
        '发布包继续排除全部用户状态文件，升级不覆盖老用户收纳数据，网址分类里的亚蓝官方入口照常保留。',
    ],
}
d['version'] = '1.3.21'
d['build'] = '2026-12-15'
d['published'] = '2026-12-15 22:18:00'
d['notes'] = summary
if d.get('changelog') and d['changelog'][0].get('version') == '1.3.21':
    d['changelog'][0] = entry
else:
    d['changelog'] = [entry] + d.get('changelog', [])
d['size'] = size
d['md5'] = md5
# url（百度网盘）保持旧值：1.3.21 绿色包待用户自行上传后替换；不改变线上下载入口。

out = os.path.join(BASE, 'YlanDM_update_1.3.21.json')
with io.open(out, 'w', encoding='utf-8') as f:
    json.dump(d, f, ensure_ascii=False, indent=2)
    f.write('\n')
print('written', out, os.path.getsize(out))
print('version', d['version'], 'md5', md5, 'size', size)
print('changelog versions', [c.get('version') for c in d['changelog'][:4]])
print('url (unchanged):', d.get('url'))
