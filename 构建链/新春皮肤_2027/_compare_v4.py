# -*- coding: utf-8 -*-
"""生成当前版 / V3 收敛 / V4 喜庆红 三版真实渲染对比。"""
import sys, os, numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, r'G:\_从坏盘救回\_重建_1.3.15\源码补丁')
sys.path.insert(0, r'G:\_从坏盘救回\wokBudyy\桌面管理\niuniu')
import paint
paint.ASSETS_REAL = r'G:\_从坏盘救回\_重建_1.3.15\YlanDM\_internal\assets_real'
paint.SKIN_FRAME_DIR = r'G:\_从坏盘救回\_重建_1.3.15\YlanDM\_internal\assets_real\skin_frames'
paint._SKIN_BG_SRC = r'G:\_从坏盘救回\_重建_1.3.15\YlanDM\_internal\real_skin\skinbackground'

B = os.path.dirname(os.path.abspath(__file__))


def frame(fn):
    paint.set_skin_bg(os.path.join(B, fn))
    arr = np.array(paint.custom_skin_frame().convert('RGB'), dtype=float)
    return Image.fromarray(np.clip(arr, 0, 255).astype('uint8'))


f_calm = frame('新春_2027_收敛版.jpg')
f_fest = frame('新春_2027_喜庆红版.jpg')
cur = Image.open(r'G:\xwechat_files\eakecn_645a\temp\InputTemp\8bc27729-e77a-4241-96ef-973ddf45d21d.png').convert('RGB').crop((0, 0, 255, 796))
gap = 10
canvas = Image.new('RGB', (255 * 3 + gap * 2, 796 + 34), (32, 32, 32))
for i, (im, lab) in enumerate([(cur, 'CURRENT (real, with icons)'),
                               (f_calm, 'V3 CALM (low-sat)'),
                               (f_fest, 'V4 FESTIVE RED (richer red)')]):
    canvas.paste(im, (i * (255 + gap), 34))
d = ImageDraw.Draw(canvas)
for i, lab in enumerate(['CURRENT (real, with icons)', 'V3 CALM (low-sat)', 'V4 FESTIVE RED']):
    d.text((i * (255 + gap) + 6, 10), lab, fill=(240, 240, 240))
canvas.save(os.path.join(B, 'v4_三版对比_真实渲染.png'))

c2 = Image.new('RGB', (255 * 2 + gap, 796 + 34), (32, 32, 32))
c2.paste(f_calm, (0, 34))
c2.paste(f_fest, (255 + gap, 34))
d2 = ImageDraw.Draw(c2)
d2.text((6, 10), 'V3 CALM', fill=(240, 240, 240))
d2.text((255 + gap + 6, 10), 'V4 FESTIVE RED', fill=(240, 240, 240))
c2.save(os.path.join(B, 'v4_收敛vs喜庆.png'))
a = np.array(f_fest)
print('fest frame center=', a[300:600, 80:180].mean(axis=(0, 1)).round().astype(int).tolist())
