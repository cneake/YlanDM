# -*- coding: utf-8 -*-
import io
import json
import os

src = r'G:\_从坏盘救回\_重建_1.3.15\构建链\YlanDM_update_线上原版_0913.json'
raw = open(src, 'rb').read().decode('utf-8')
d = json.loads(raw[raw.index('{'):])

size = 548213755
md5 = '9d8f1640046ae402950c9f52754bc43a'
summary = '修复桌面软件右键卸载；系统工具收进工具箱；去掉工作表标签后的多余竖线；右上角 □ 现在能真正最大化/还原。'
entry = {
    'version': '1.3.15',
    'date': '2026-12-15',
    'summary': summary,
    'items': [
        '桌面软件右键「卸载程序」修好：有卸载器的软件照常调起卸载；绿色/便携软件改为「打开软件文件夹」，自己删除或备份，不再乱删也不再误报卸载成功；卸载器已不在本机（如移动盘断开）会明确提示，图标照常保留。',
        '控制面板、远程连接、Windows PowerShell 等系统工具收进工具箱/系统分类，桌面更干净；.msc 类工具改用系统管理单元正确打开，控制台工具不再被隐藏导致点了没反应。',
        '窗口拉宽后「工作表」标签右侧多出来的竖线已去掉。',
        '右上角 □ 现在真正生效：点一下铺满整个屏幕（保留任务栏），再点一下还原回原来的大小；最大化时不会被贴边吸附藏起，也不会把整屏尺寸记成下次启动大小。',
        '老用户已收纳的图标、软件、便签一条不动；全新安装仍然空白干净，启动仍只读本地数据、不扫描。'
    ]
}
d['version'] = '1.3.15'
d['build'] = '2026-12-15'
d['published'] = '2026-12-15 09:13:00'
d['notes'] = summary
d['changelog'] = [entry] + d['changelog']
d['size'] = size
d['md5'] = md5

out = r'G:\_从坏盘救回\_重建_1.3.15\构建链\YlanDM_update_1.3.15.json'
with io.open(out, 'w', encoding='utf-8') as f:
    json.dump(d, f, ensure_ascii=False, indent=2)
    f.write('\n')
print('written', out, os.path.getsize(out))
print('url kept', d['url'])
print('download kept', d['download'])
