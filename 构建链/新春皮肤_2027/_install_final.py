# -*- coding: utf-8 -*-
"""把定稿资源装进正式程序目录，并清掉会让启动第一帧变青蓝的旧缓存。"""
import os
import shutil
import json
import hashlib

B = r'G:\_从坏盘救回\_重建_1.3.15\构建链\新春皮肤_2027'
D = r'C:\Users\Administrator\YlanDM_app\_yal\skins_builtin'
os.makedirs(D, exist_ok=True)
mapping = {
    'spring_festival_2027.jpg': '新春_2027_最终.jpg',
    '14_spring.png': '14_spring.png',
    '14.png': '软件合成预览.png',
    '14_boot.png': '新春首屏帧.png',
}
for d, s in mapping.items():
    shutil.copy2(os.path.join(B, s), os.path.join(D, d))
    md5 = hashlib.md5(open(os.path.join(D, d), 'rb').read()).hexdigest()[:8].upper()
    print('refreshed %-30s %7d  %s' % (d, os.path.getsize(os.path.join(D, d)), md5))

sj = r'C:\Users\Administrator\YlanDM_app\_yal\skin.json'
json.dump({'index': 14}, open(sj, 'w', encoding='utf-8'),
          ensure_ascii=False, indent=1)
print('skin.json ->', json.load(open(sj, encoding='utf-8')))

C = r'C:\Users\Administrator\AppData\Local\DesktopManager\cache'
for n in ('last_frame_256x797.png', 'last_frame_256x797.txt'):
    p = os.path.join(C, n)
    if os.path.isfile(p):
        os.remove(p)
        print('removed stale cache', n)
shutil.copy2(os.path.join(B, '新春首屏帧.png'), os.path.join(C, 'last_frame.png'))
print('last_frame.png -> spring festival frame',
      os.path.getsize(os.path.join(C, 'last_frame.png')))
print('last_frame.txt exists =', os.path.isfile(os.path.join(C, 'last_frame.txt')))
