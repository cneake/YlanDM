# -*- coding: utf-8 -*-
"""用修好的 paint.py 真实渲染生成内置新春皮肤的四份资源。

14.png        = custom_skin_frame() 虚拟实拍帧（供运行时 skin_render 作基底）
14_boot.png   = draw_window() 完整帧（供启动第一帧，控件全金 + 金色顶部图标）
14_spring.png = 换肤面板缩略图
spring_festival_2027.jpg = 无顶部竖线的定稿壁纸
"""
import os
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

BASE = r'G:\_从坏盘救回\_重建_1.3.15\YlanDM\_internal'
sys.path.insert(0, r'G:\_从坏盘救回\wokBudyy\桌面管理\niuniu')
sys.path.insert(0, r'G:\_从坏盘救回\_重建_1.3.15\源码补丁')

import brand
# 用独立临时数据目录强制「新春态」判定，避免被运行中的程序写回的 skin.json=0 干扰
_TMP_YAL = os.path.join(os.path.dirname(os.path.abspath(__file__)), '_tmp_spring_yal')
os.makedirs(_TMP_YAL, exist_ok=True)
open(os.path.join(_TMP_YAL, 'skin.json'), 'w', encoding='utf-8').write('{"index": 14}')
brand.DATA_DIR = _TMP_YAL

import paint
paint.ASSETS_REAL = os.path.join(BASE, 'assets_real')
paint.ASSETS_T = os.path.join(BASE, 'assets_t')
paint.ASSETS = os.path.join(BASE, 'assets')
paint.ASSETS_ICONS = os.path.join(BASE, 'assets_icons')
paint.SKIN_FRAME_DIR = os.path.join(BASE, 'assets_real', 'skin_frames')
paint._SKIN_BG_SRC = os.path.join(BASE, 'real_skin', 'skinbackground')

WALL = os.path.abspath('新春_2027_最终.jpg')
paint.set_skin_bg(WALL)
print('skin.json=', open(brand.data_path('skin.json'), encoding='utf-8').read().strip())

# 1) 虚拟实拍帧（换肤合成基底）
fr = paint.custom_skin_frame()
if fr is None:
    raise SystemExit('custom_skin_frame returned None')
fr.convert('RGB').save('软件合成预览.png')
print('frame (14.png base) ok', fr.size)

# 2) 完整帧：真实 draw_window 出口（含已修复的 _spring_goldify 赋值）
paint.SKIN_FRAME_CACHE.clear()
full = paint.draw_window(tab='常用', size=(255, 796)).convert('RGBA')
# 模拟运行时 Qt 层画的金色登录卡片，让启动首帧与真实界面一致
try:
    d = ImageDraw.Draw(full)
    d.rounded_rectangle((134, 35, 221, 55), radius=3,
                        fill=(178, 120, 38, 255), outline=(255, 236, 186, 255))
    f = ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc', 8)
    d.text((177, 45), 'eakecn', font=f, fill=(255, 255, 255, 255), anchor='mm')
except Exception as e:
    print('badge skipped', e)
full.convert('RGB').save('新春首屏帧.png')
a = np.array(full.convert('RGB')).astype(int)

def blue(reg):
    r, g, b = reg[:, :, 0], reg[:, :, 1], reg[:, :, 2]
    return int(((b > r + 20) & (b > 80)).sum())
print('full frame blue px: top=%d side=%d footer=%d' %
      (blue(a[24:96]), blue(a[94:757, :35]), blue(a[757:796])))
print('boot frame ok', full.size)

# 3) 缩略图（方形中心裁切）
im = Image.open(WALL).convert('RGB')
w, h = im.size
side = 760
x0, y0 = (w - side) // 2, (h - side) // 2
im.crop((x0, y0, x0 + side, y0 + side)).resize((47, 46), Image.LANCZOS).save('14_spring.png')
print('thumb ok')

# 4) 顶部竖线自检：侧栏裁切顶部 0..70 行不应有贯穿的亮金细线
strip = np.array(Image.open('侧栏裁切_最终.png').convert('RGB')).astype(float)
col = strip[0:70].mean(axis=0)
med = np.median(col.mean(axis=1))
spike = int((col.mean(axis=1) > med + 30).sum())
print('top strip bright-column spikes =', spike)
