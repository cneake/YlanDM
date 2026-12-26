# -*- coding: utf-8 -*-
"""新春皮肤「配色收敛版」：沉红顶底 + 低饱和暖灰米中间 + 只留细金线，无烟花竖线、无大金波浪。"""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

BASE = r'G:\_从坏盘救回\_重建_1.3.15\构建链\新春皮肤_2027'
W, H = 1400, 900
yy, xx = np.mgrid[0:H, 0:W].astype(float)

# 1) 沉红渐变底（整张壁纸）
t = yy / H
red = np.stack([
    150 + 18 * np.sin(t * np.pi),
    30 + 10 * np.sin(t * np.pi),
    28 + 8 * np.sin(t * np.pi),
], axis=2)
# 轻微暗纹：细密回字/云纹质感（极淡）
wave = 2.5 * np.sin(xx / 22.0) * np.sin(yy / 22.0)
red += wave[..., None]
a = np.clip(red, 0, 255)

# 2) 中央暖灰米区（x 555..843 为侧栏可见带，稍放宽到 470..930 让整图完整）
#    壁纸中间取低饱和暖灰米，程序白化 k≈0.62 后实机约为柔和浅灰米
X0, X1 = 468.0, 932.0
Y0, Y1 = 142.0, 778.0
# 柔和边界（羽化 18px）
def smoothstep(edge0, edge1, v):
    u = np.clip((v - edge0) / (edge1 - edge0), 0, 1)
    return u * u * (3 - 2 * u)

fx = smoothstep(X0 - 18, X0 + 18, xx) * (1 - smoothstep(X1 - 18, X1 + 18, xx))
fy = smoothstep(Y0 - 14, Y0 + 14, yy) * (1 - smoothstep(Y1 - 14, Y1 + 14, yy))
mask = fx * fy

# 极淡的金色菱格暗纹（对比度很低，只做质感）
lat = np.abs(((xx - 700) + (yy - 460)) % 90 - 45)
lat2 = np.abs(((xx - 700) - (yy - 460)) % 90 - 45)
grid = ((lat < 0.9) | (lat2 < 0.9)).astype(float)
grid *= (1 - smoothstep(X0 + 40, X0 + 70, xx)) * 0  # 关闭粗线，只留极淡点
# 稀疏小菱形花点
gx = ((xx - 700) % 90 - 45)
gy = ((yy - 460) % 90 - 45)
diamond = (np.abs(gx) + np.abs(gy) < 5).astype(float)

cream = np.array([150.0, 124.0, 112.0])
panel = np.broadcast_to(cream, (H, W, 3)).copy()
panel += (grid[..., None] * 0) + diamond[..., None] * np.array([12.0, 9.0, 6.0])
a = a * (1 - mask[..., None]) + panel * mask[..., None]

im = Image.fromarray(np.clip(a, 0, 255).astype('uint8'))
d = ImageDraw.Draw(im, 'RGBA')

# 3) 细金线：只做边界与顶部/底部各一条，不抢戏
GOLD = (198, 160, 96, 165)
GOLD_SOFT = (198, 160, 96, 95)
# 内容区上下细金横线
for y in (int(Y0), int(Y1)):
    d.line([(int(X0) + 6, y), (int(X1) - 6, y)], fill=GOLD_SOFT, width=1)
# 内容区左右细金竖线
for x in (int(X0) + 6, int(X1) - 6):
    d.line([(x, int(Y0)), (x, int(Y1))], fill=GOLD_SOFT, width=1)
# 顶部与底部各一条细金横线（沉红区里）
for y in (34, H - 34):
    d.line([(int(X0) - 20, y), (int(X1) + 20, y)], fill=GOLD, width=1)

# 4) 底部低调暗红细波浪（低对比，仅贴底一小条）
for r in range(6, 30, 6):
    pts = []
    for x in range(int(X0) - 60, int(X1) + 60, 6):
        y = H - 6 - r + 4 * np.sin((x - X0) / 26.0)
        pts.append((x, y))
    d.line(pts, fill=(198, 160, 96, 45), width=1)

dst = os.path.join(BASE, '新春_2027_收敛版.jpg')
im.save(dst, quality=94)
print('saved wall', dst, im.size)

W0, H0 = 255, 796
s = max(W0 / W, H0 / H)
nw, nh = int(round(W * s)), int(round(H * s))
im2 = im.resize((nw, nh), Image.LANCZOS)
x0, y0 = (nw - W0) // 2, (nh - H0) // 2
strip = im2.crop((x0, y0, x0 + W0, y0 + H0))
strip.save(os.path.join(BASE, '侧栏裁切_收敛版.png'))
print('strip src x=', round(x0 / s), '..', round((x0 + W0) / s))
