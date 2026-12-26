# -*- coding: utf-8 -*-
"""把新壁纸套到用户实机截图上：只替换内容区背景，保留全部图标/文字/UI。"""
import sys, os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, r'G:\_从坏盘救回\_重建_1.3.15\源码补丁')
sys.path.insert(0, r'G:\_从坏盘救回\wokBudyy\桌面管理\niuniu')
import paint

paint.ASSETS_REAL = r'G:\_从坏盘救回\_重建_1.3.15\YlanDM\_internal\assets_real'
paint.SKIN_FRAME_DIR = r'G:\_从坏盘救回\_重建_1.3.15\YlanDM\_internal\assets_real\skin_frames'
paint._SKIN_BG_SRC = r'G:\_从坏盘救回\_重建_1.3.15\YlanDM\_internal\real_skin\skinbackground'

BASE = r'G:\_从坏盘救回\_重建_1.3.15\构建链\新春皮肤_2027'
OLD = os.path.join(BASE, '新春_2027.jpg')
NEW = os.path.join(BASE, '新春_2027_第一版修线版.jpg')
REAL = r'G:\xwechat_files\eakecn_645a\temp\InputTemp\8bc27729-e77a-4241-96ef-973ddf45d21d.png'


def compose(wall):
    paint.set_skin_bg(wall)
    return np.array(paint.custom_skin_frame().convert('RGB'), dtype=np.float32)


new_frame = compose(NEW)
real = np.array(Image.open(REAL).convert('RGB').crop((0, 0, 255, 796)),
                dtype=np.float32)

# 前景判据：高饱和彩色图标 / 深色文字 / 纯白图标；背景是低饱和浅粉
mx = real.max(axis=2)
mn = real.min(axis=2)
sat = (mx - mn) / np.maximum(mx, 1)
val = mx / 255.0
fg = ((sat > 0.42) | (val < 0.56) | ((val > 0.97) & (sat < 0.08)))
# 只替换内容区（y 132..754, x 35..254），UI 骨架/顶栏/底栏保持实机原像素
region = np.zeros((796, 255), dtype=bool)
region[132:755, 35:254] = True
fg = fg & region
# 膨胀 2px 覆盖抗锯齿边缘
m = Image.fromarray((fg * 255).astype('uint8')).filter(ImageFilter.MaxFilter(5))
mask = (np.array(m) > 0)[..., None]

# 只替换内容区的非前景（背景）像素；顶栏/标签/侧栏/底栏保持实机原样
swap = region[..., None] & (~mask)
out = np.where(swap, new_frame, real)
im = Image.fromarray(np.round(out).clip(0, 255).astype('uint8'))

real_im = Image.fromarray(real.astype('uint8'))
gap = 12
canvas = Image.new('RGB', (255 * 2 + gap, 796 + 34), (32, 32, 32))
canvas.paste(real_im, (0, 34))
canvas.paste(im, (255 + gap, 34))
d = ImageDraw.Draw(canvas)
d.text((8, 10), 'CURRENT (big lantern)', fill=(240, 240, 240))
d.text((255 + gap + 8, 10), 'CALM (deep red + warm grey-beige)', fill=(240, 240, 240))
canvas.save(os.path.join(BASE, 'v5_第一版修线_实机对比.png'))
im.save(os.path.join(BASE, 'v5_第一版修线_单侧.png'))
print('saved')
