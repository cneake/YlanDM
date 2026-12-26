# -*- coding: utf-8 -*-
"""交付前复核：内嵌资源可定位、本机包一致、皮肤配置正确，并出一张前后对比图。"""
import os
import sys
import json
import hashlib
from PIL import Image, ImageDraw

sys.path.insert(0, r'G:\_从坏盘救回\wokBudyy\桌面管理\niuniu')
sys.path.insert(0, r'G:\_从坏盘救回\_重建_1.3.15\源码补丁')
import brand
brand.DATA_DIR = r'C:\Users\Administrator\YlanDM_app\_yal'
import spring_skin_asset

r = spring_skin_asset.ensure_files()
for k, p in r.items():
    ok = os.path.isfile(p) and os.path.getsize(p) > 1000
    print('%-6s %-32s exists=%s size=%d' %
          (k, os.path.basename(p), ok, os.path.getsize(p) if ok else 0))
    assert ok
print('boot_frame() =', spring_skin_asset.boot_frame())
assert os.path.isfile(spring_skin_asset.boot_frame())

exe = r'C:\Users\Administrator\YlanDM_app\YlanDM.exe'
pkg = r'G:\_从坏盘救回\_重建_1.3.15\构建链\YlanDM_1.3.25_springfinal.exe'
h = lambda p: hashlib.md5(open(p, 'rb').read()).hexdigest().upper()
print('exe md5  =', h(exe))
print('pkg md5  =', h(pkg))
assert h(exe) == h(pkg)
print('skin.json =', json.load(open(brand.data_path('skin.json'), encoding='utf-8')))
assert json.load(open(brand.data_path('skin.json'), encoding='utf-8'))['index'] == 14

# 前后对比：用户 11:06 实机截图 vs 定稿启动首屏帧
B = os.path.dirname(os.path.abspath(__file__))
cur = Image.open(r'G:\xwechat_files\eakecn_645a\temp\InputTemp\f7cc1ee4-0f05-4c13-9871-65ada539fa4d.png').convert('RGB').crop((0, 0, 255, 796))
new = Image.open(os.path.join(B, '新春首屏帧.png')).convert('RGB')
gap = 12
c = Image.new('RGB', (255 * 2 + gap, 796 + 34), (32, 32, 32))
c.paste(cur, (0, 34)); c.paste(new, (255 + gap, 34))
d = ImageDraw.Draw(c)
d.text((6, 10), 'BEFORE  (blue tiles / top lines)', fill=(240, 240, 240))
d.text((255 + gap + 6, 10), 'AFTER  (gold tiles / no lines / spring boot)', fill=(255, 224, 152))
out = os.path.join(B, 'v8_定稿_前后对比.png')
c.save(out)
print('saved', out)
print('VERIFY_INSTALL PASS')
