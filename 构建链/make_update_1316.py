# -*- coding: utf-8 -*-
import json, io, os

src = r'G:\_从坏盘救回\_重建_1.3.15\构建链\YlanDM_update_线上1.3.15_1035.json'
raw = open(src, 'rb').read().decode('utf-8')
d = json.loads(raw[raw.index('{'):])

size = 548218610
md5 = '6f1f7bd75d2e8c44f9ececb7d4439ffd'
summary = '检查更新窗按钮不再显示不全；重启第一帧不再闪默认皮肤空界面。'
entry = {
    'version': '1.3.16',
    'date': '2026-12-15',
    'summary': summary,
    'items': [
        '检查更新窗口底部按钮改为按窗口宽度自适应居中，「下载更新 / 取消下载 / 打开文件 / 重新检查 / 关闭」都能完整显示，不再被窗口边缘裁掉。',
        '修复退出后再启动时第一帧闪回默认皮肤、收纳为空的问题：首屏占位帧会校验缓存是否属于当前皮肤与页面，不符合就跳过并重新渲染。',
        '右上角最大化按钮现在真正生效：点一下铺满屏幕（保留任务栏），再点还原原来的窗口大小。',
        '绿色/便携软件右键改为「打开软件文件夹」；有系统卸载器才调用卸载，卸载器不在本机时明确提示并保留图标。',
        '去掉窗口拉宽后「工作表」标签右侧的多余竖线；系统工具收纳进工具箱。三条底线不变：全新安装依旧空白干净，老用户已收纳的图标和软件一条不动，启动仍只读本地数据、不扫描。',
    ],
}
d['version'] = '1.3.16'
d['build'] = '2026-12-15'
d['published'] = '2026-12-15 10:35:00'
d['notes'] = summary
if d.get('changelog') and d['changelog'][0].get('version') == '1.3.16':
    d['changelog'][0] = entry
else:
    d['changelog'] = [entry] + d.get('changelog', [])
d['size'] = size
d['md5'] = md5

out = r'G:\_从坏盘救回\_重建_1.3.15\构建链\YlanDM_update_1.3.16.json'
with io.open(out, 'w', encoding='utf-8') as f:
    json.dump(d, f, ensure_ascii=False, indent=2)
    f.write('\n')
print('written', out, os.path.getsize(out))
print('version', d['version'], 'md5', d['md5'], 'size', d['size'])
print('changelog versions', [c.get('version') for c in d['changelog'][:4]])
