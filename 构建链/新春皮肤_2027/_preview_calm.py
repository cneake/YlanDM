# -*- coding: utf-8 -*-
"""把实机图标/文字/UI 原位保留，仅将内容区背景从旧大灯笼换成收敛版。"""
import sys, os, numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, r'G:\_从坏盘救回\_重建_1.3.15\源码补丁')
sys.path.insert(0, r'G:\_从坏盘救回\wokBudyy\桌面管理\niuniu')
import paint
paint.ASSETS_REAL = r'G:\_从坏盘救回\_重建_1.3.15\YlanDM\_internal\assets_real'
paint.SKIN_FRAME_DIR = r'G:\_从坏盘救回\_重建_1.3.15\YlanDM\_internal\assets_real\skin_frames'
paint._SKIN_BG_SRC = r'G:\_从坏盘救回\_重建_1.3.15\YlanDM\_internal\real_skin\skinbackground'

BASE = r'G:\_从坏盘救回\_重建_1.3.15\构建链\新春皮肤_2027'


def frame(fn):
    paint.set_skin_bg(os.path.join(BASE, fn))
    return np.array(paint.custom_skin_frame().convert('RGB'), dtype=float)


old = frame('新春_2027.jpg')
new = frame('新春_2027_收敛版.jpg')
real = np.array(Image.open(
    r'G:\xwechat_files\eakecn_645a\temp\InputTemp\8bc27729-e77a-4241-96ef-973ddf45d21d.png'
).convert('RGB').crop((0, 0, 255, 796)), dtype=float)

mx = real.max(axis=2); mn = real.min(axis=2)
sat = (mx - mn) / np.maximum(mx, 1)
r, g, b = real[..., 0], real[..., 1], real[..., 2]
res = np.abs(real - old).max(axis=2)

# 真前景：深色文字/图标、纯白 UI 块、冷色/彩色图标、以及与旧背景差异巨大者
cold = ((b > r + 18) | (g > r + 18) | ((r > b + 55) & (g > b + 30))) & (sat > 0.36)
fg = ((mx < 125) | cold | (res > 95))
# 旧壁纸的红金装饰（暖色、与旧帧接近）不算前景
warm_bg = (r >= b + 10) & (res < 85)
fg = fg & (~warm_bg)

region = np.zeros((796, 255), bool)
region[132:755, 28:254] = True
fg = fg & region
m = Image.fromarray((fg * 255).astype('uint8')).filter(ImageFilter.MaxFilter(3))
mask = np.array(m) > 0
out = np.where((region & ~mask)[..., None], new, real)
im = Image.fromarray(np.clip(out, 0, 255).astype('uint8'))
cur = Image.fromarray(real.astype('uint8'))

gap = 12
canvas = Image.new('RGB', (255 * 2 + gap, 796 + 34), (32, 32, 32))
canvas.paste(cur, (0, 34))
canvas.paste(im, (255 + gap, 34))
d = ImageDraw.Draw(canvas)
d.text((8, 10), 'CURRENT (big lantern)', fill=(240, 240, 240))
d.text((255 + gap + 8, 10), 'V3 CALM (deep red + warm grey-beige, fine gold only)', fill=(240, 240, 240))
canvas.save(os.path.join(BASE, 'v3_配色收敛_实机对比.png'))
im.save(os.path.join(BASE, 'v3_配色收敛_单侧.png'))
print('fg ratio=', round(fg[region].mean(), 3))
