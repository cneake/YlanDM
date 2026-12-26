# -*- coding: utf-8 -*-
"""第一版（大灯笼）基础上定点修：① 去掉顶部挂绳与烟花竖线；② 图标区底色降红压灰，让第二排图标更清楚。"""
import os
import numpy as np
from PIL import Image

BASE = r'G:\_从坏盘救回\_重建_1.3.15\构建链\新春皮肤_2027'
a = np.array(Image.open(os.path.join(BASE, '新春_2027.jpg')).convert('RGB'), dtype=float)
H, W, _ = a.shape
yy, xx = np.mgrid[0:H, 0:W].astype(float)


def ss(e0, e1, v):
    u = np.clip((v - e0) / (e1 - e0), 0, 1)
    return u * u * (3 - 2 * u)


# ---- ② 先算图标区降红压灰后的目标图（只动红色背景，不动灯笼金纹）----
r, g, b = a[..., 0], a[..., 1], a[..., 2]
redbg = (r > g + 42) & (g < 110) & (b < 98)
w_y = ss(110, 210, yy) * (1 - ss(730, 815, yy))
w_x = ss(490, 575, xx) * (1 - ss(825, 910, xx))
w = (w_y * w_x * redbg * 0.48)[..., None]
neutral = np.array([152.0, 114.0, 106.0])
out = a * (1 - w) + neutral * w

# ---- ① 顶部挂绳与烟花射线：y<175 中央可见带用同高度两侧干净底补齐 ----
# 基准用「同高度两侧干净的当前 out」，这样顶部与中部自然衔接、无横断层
for y in range(0, 178):
    clean = np.median(out[y, (xx[y] < 460) | (xx[y] > 940)], axis=0)
    zone = (xx[y] > 500) & (xx[y] < 900)
    cap = (y > 158) & (xx[y] > 645) & (xx[y] < 755)  # 灯笼金帽保留
    wt = (1.0 - ss(140, 178, y))
    hit = zone & (~cap)
    out[y, hit] = out[y, hit] * (1 - wt) + clean * wt

# 挂绳残段（y 150..185, x 685..715）压平
rope = (yy < 185) & (yy > 140) & (xx > 682) & (xx < 718) & (out[..., 1] > 52)
out[rope] = out[rope] * 0.12 + np.array([150.0, 38.0, 34.0]) * 0.88

im = Image.fromarray(np.clip(out, 0, 255).astype('uint8'))
dst = os.path.join(BASE, '新春_2027_第一版修线版.jpg')
im.save(dst, quality=94)
print('saved', dst)

W0, H0 = 255, 796
s = max(W0 / W, H0 / H)
nw, nh = int(round(W * s)), int(round(H * s))
im2 = im.resize((nw, nh), Image.LANCZOS)
x0, y0 = (nw - W0) // 2, (nh - H0) // 2
strip = im2.crop((x0, y0, x0 + W0, y0 + H0))
strip.save(os.path.join(BASE, '侧栏裁切_第一版修线版.png'))
print('strip x=', round(x0 / s), '..', round((x0 + W0) / s))
