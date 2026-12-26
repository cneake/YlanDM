# -*- coding: utf-8 -*-
"""第一版基础上只去顶部挂绳/烟花竖线，其余（含底色）完全不动。"""
import os
import numpy as np
from PIL import Image

BASE = r'G:\_从坏盘救回\_重建_1.3.15\构建链\新春皮肤_2027'
a = np.array(Image.open(os.path.join(BASE, '新春_2027.jpg')).convert('RGB'), dtype=float)
H, W, _ = a.shape
yy, xx = np.mgrid[0:H, 0:W].astype(float)
out = a.copy()


def ss(e0, e1, v):
    u = np.clip((v - e0) / (e1 - e0), 0, 1)
    return u * u * (3 - 2 * u)


for y in range(0, 178):
    clean = np.median(a[y, (xx[y] < 460) | (xx[y] > 940)], axis=0)
    zone = (xx[y] > 500) & (xx[y] < 900)
    cap = (y > 158) & (xx[y] > 645) & (xx[y] < 755)
    wt = (1.0 - ss(140, 178, y))
    hit = zone & (~cap)
    out[y, hit] = out[y, hit] * (1 - wt) + clean * wt

rope = (yy < 185) & (yy > 140) & (xx > 682) & (xx < 718) & (out[..., 1] > 52)
out[rope] = out[rope] * 0.12 + np.array([150.0, 38.0, 34.0]) * 0.88

im = Image.fromarray(np.clip(out, 0, 255).astype('uint8'))
dst = os.path.join(BASE, '新春_2027_仅去竖线版.jpg')
im.save(dst, quality=94)
print('saved', dst)
W0, H0 = 255, 796
s = max(W0 / W, H0 / H)
nw, nh = int(round(W * s)), int(round(H * s))
im2 = im.resize((nw, nh), Image.LANCZOS)
x0, y0 = (nw - W0) // 2, (nh - H0) // 2
im2.crop((x0, y0, x0 + W0, y0 + H0)).save(os.path.join(BASE, '侧栏裁切_仅去竖线版.png'))
