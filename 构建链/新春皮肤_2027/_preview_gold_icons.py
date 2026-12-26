# -*- coding: utf-8 -*-
"""预览：新春 A 版（去顶部竖线）+ 顶部 6 图标换暖金。"""
import os
import sys
import numpy as np
from PIL import Image, ImageDraw

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, r'G:\_从坏盘救回\wokBudyy\桌面管理\niuniu')
sys.path.insert(0, r'G:\_从坏盘救回\_重建_1.3.15\源码补丁')
import paint
import toolbar_icons as ti
assert '源码补丁' in ti.__file__, ti.__file__

paint.ASSETS_REAL = r'G:\_从坏盘救回\_重建_1.3.15\YlanDM\_internal\assets_real'
paint.SKIN_FRAME_DIR = r'G:\_从坏盘救回\_重建_1.3.15\YlanDM\_internal\assets_real\skin_frames'
paint._SKIN_BG_SRC = r'G:\_从坏盘救回\_重建_1.3.15\YlanDM\_internal\real_skin\skinbackground'
# 让 _asset_icon 指向真实 tool2_*.png 所在目录
ti.__file__ = r'C:\Users\Administrator\YlanDM_app\_internal\toolbar_icons.py'


def frame(wall, gold=False):
    paint.set_skin_bg(os.path.join(BASE, wall))
    canvas = paint.custom_skin_frame().convert('RGBA')
    ti._skin_is_spring = (lambda: True) if gold else (lambda: False)
    ti._ICONS.clear()
    ti.draw(canvas)
    return canvas.convert('RGB')


old = frame('新春_2027.jpg', gold=False)          # 当前实装：大灯笼 + 深青蓝图标
a = frame('新春_2027_仅去竖线版.jpg', gold=False)  # A 版去竖线、图标原色
b = frame('新春_2027_仅去竖线版.jpg', gold=True)   # A 版去竖线 + 顶部图标暖金

gap = 12
c = Image.new('RGB', (255 * 3 + gap * 2, 796 + 34), (32, 32, 32))
for i, im in enumerate((old, a, b)):
    c.paste(im, (i * (255 + gap), 34))
d = ImageDraw.Draw(c)
for i, lab in enumerate(['CURRENT (blue icons + top lines)',
                         'A: no top lines (blue icons)',
                         'A + GOLD TOP ICONS']):
    d.text((i * (255 + gap) + 6, 10), lab, fill=(240, 240, 240))
c.save(os.path.join(BASE, 'v6_顶部图标换金_三版对比.png'))

# 顶部工具条放大对比
strip = Image.new('RGB', (255 * 2 + gap, 62), (32, 32, 32))
strip.paste(a.crop((0, 0, 255, 62)), (0, 0))
strip.paste(b.crop((0, 0, 255, 62)), (255 + gap, 0))
strip.resize((strip.width * 2, strip.height * 2), Image.LANCZOS).save(
    os.path.join(BASE, 'v6_顶部条放大对比.png'))

arr = np.array(b)
print('gold frame top icon region mean=', arr[35:55, 5:125].mean(axis=(0, 1)).round().astype(int).tolist())
print('OK')
