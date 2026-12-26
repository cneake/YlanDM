# -*- coding: utf-8 -*-
import json, io, os

src = r'G:\_从坏盘救回\_重建_1.3.15\构建链\YlanDM_update_1.3.16.json'
raw = open(src, 'rb').read().decode('utf-8')
d = json.loads(raw[raw.index('{'):])

size = 548227181
md5 = '9880a627155918bfddbb87411bc03f51'
summary = '启动不了的程序不再只报「用户取消」：说清是哪个盘没连/程序已不在，并可重新定位或从列表移除。'
entry = {
    'version': '1.3.17',
    'date': '2026-12-15',
    'summary': summary,
    'items': [
        '修复点开软件只看到「用户取消。: \'C:\\...Start Menu...\'」这类系统报错：现在会先解析快捷方式的真实目标，明确告诉你是「程序原在 E 盘、该磁盘当前未连接」还是「程序文件已不在这台电脑」。',
        '无法启动的软件会弹出说明窗，可一键「重新定位程序…」挑选它现在的 .exe（保存后立即启动），或「从列表移除」清掉这条失效记录；原有图标不会被自动删除。',
        '旧版留在清单里的程序自带工具路径（系统工具 5 个插件、桌面管家自身条目指向已断开的 E 盘）会自动映射到当前程序目录下的同位置文件，点开即可用。',
        '状态栏长提示改为自动换行并留边，不再因为比窗口宽而从左侧裁掉半句。',
        '检查更新窗按钮自适应、右上角最大化/还原、重启首帧缓存保护、右键卸载兜底与「打开软件文件夹」、工作表标签竖线等此前修复全部包含在本版内。',
    ],
}
d['version'] = '1.3.17'
d['build'] = '2026-12-15'
d['published'] = '2026-12-15 11:00:00'
d['notes'] = summary
if d.get('changelog') and d['changelog'][0].get('version') == '1.3.17':
    d['changelog'][0] = entry
else:
    d['changelog'] = [entry] + d.get('changelog', [])
d['size'] = size
d['md5'] = md5

out = r'G:\_从坏盘救回\_重建_1.3.15\构建链\YlanDM_update_1.3.17.json'
with io.open(out, 'w', encoding='utf-8') as f:
    json.dump(d, f, ensure_ascii=False, indent=2)
    f.write('\n')
print('written', out, os.path.getsize(out))
print('version', d['version'], 'md5', d['md5'], 'size', d['size'])
print('changelog versions', [c.get('version') for c in d['changelog'][:4]])
