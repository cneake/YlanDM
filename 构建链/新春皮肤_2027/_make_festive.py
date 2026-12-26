# -*- coding: utf-8 -*-
"""新春皮肤「喜庆红版」：更红更喜庆，但无顶部竖线、无大片亮金，配色跟程序界面协调。"""
import os
import numpy as np
from PIL import Image, ImageDraw

BASE = r'G:\_从坏盘救回\_重建_1.3.15\构建链\新春皮肤_2027'
W, H = 1400, 900
yy, xx = np.mgrid[0:H, 0:W].astype(float)

# 1) 沉红渐变底（比收敛版更红更亮一档，仍压得住）
t = yy / H
red = np.stack([
    176 + 22 * np.sin(t * np.pi),
    32 + 12 * np.sin(t * np.pi),
    30 + 10 * np.sin(t * np.pi),
], axis=2)
red += (2.0 * np.sin(xx / 22.0) * np.sin(yy / 22.0))[..., None]
a = np.clip(red, 0, 255)

# 2) 中央绯红米区：明显带红调，但比亮肉粉沉，程序白化 k≈0.62 后实机约 [228,194,190]
X0, X1 = 468.0, 932.0
Y0, Y1 = 142.0, 778.0


def smoothstep(e0, e1, v):
    u = np.clip((v - e0) / (e1 - e0), 0, 1)
    return u * u * (3 - 2 * u)


fx = smoothstep(X0 - 18, X0 + 18, xx) * (1 - smoothstep(X1 - 18, X1 + 18, xx))
fy = smoothstep(Y0 - 14, Y0 + 14, yy) * (1 - smoothstep(Y1 - 14, Y1 + 14, yy))
mask = fx * fy

# 极淡的祥云暗纹 + 小菱点（低对比，只做质感，不遮图标）
gx = ((xx - 700) % 96 - 48)
gy = ((yy - 460) % 96 - 48)
diamond = (np.abs(gx) + np.abs(gy) < 5.5).astype(float)
cloud = (np.abs(np.sin((xx - 700) / 46.0) + np.cos((yy - 460) / 46.0)) < 0.06).astype(float)

body = np.array([184.0, 96.0, 86.0])
panel = np.broadcast_to(body, (H, W, 3)).copy()
panel += diamond[..., None] * np.array([16.0, 11.0, 8.0])
panel += (cloud * 0.35)[..., None] * np.array([12.0, 8.0, 6.0])
a = a * (1 - mask[..., None]) + panel * mask[..., None]

im = Image.fromarray(np.clip(a, 0, 255).astype('uint8'))
d = ImageDraw.Draw(im, 'RGBA')

# 3) 细金线：顶、底、内容区边界，稍亮但仍是线
GOLD = (222, 182, 108, 200)
GOLD_SOFT = (216, 174, 102, 125)
for y in (int(Y0), int(Y1)):
    d.line([(int(X0) + 6, y), (int(X1) - 6, y)], fill=GOLD_SOFT, width=1)
for x in (int(X0) + 6, int(X1) - 6):
    d.line([(x, int(Y0)), (x, int(Y1))], fill=GOLD_SOFT, width=1)
for y in (30, H - 30):
    d.line([(int(X0) - 30, y), (int(X1) + 30, y)], fill=GOLD, width=2)

# 4) 顶部两侧小中国结剪影（在侧栏可见带之外，避免挡图标，只给整图完整感）
# 5) 底部细金波浪，仅贴底 26px，低对比
for r in range(4, 28, 6):
    pts = []
    for x in range(int(X0) - 60, int(X1) + 60, 6):
        y = H - 4 - r + 3.5 * np.sin((x - X0) / 24.0)
        pts.append((x, y))
    d.line(pts, fill=(222, 182, 108, 70), width=1)

dst = os.path.join(BASE, '新春_2027_喜庆红版.jpg')
im.save(dst, quality=94)
print('saved', dst)

W0, H0 = 255, 796
s = max(W0 / W, H0 / H)
nw, nh = int(round(W * s)), int(round(H * s))
im2 = im.resize((nw, nh), Image.LANCZOS)
x0, y0 = (nw - W0) // 2, (nh - H0) // 2
strip = im2.crop((x0, y0, x0 + W0, y0 + H0))
strip.save(os.path.join(BASE, '侧栏裁切_喜庆红版.png'))
print('strip x=', round(x0 / s), '..', round((x0 + W0) / s))
