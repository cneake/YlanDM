# -*- coding: utf-8 -*-
"""调前景判据：内容区里图标/文字/白卡保持不透明，壁纸透明。生成预览人工核对。"""
import numpy as np
from PIL import Image
import os

INT = r'G:/_从坏盘救回/_重建_1.3.15/YlanDM/_internal/assets_real'
img = Image.open(os.path.join(INT, 'live_real_software_changyong.png')).convert('RGBA')
arr = np.array(img)
rgb = arr[:, :, :3].astype(int)
H, W = rgb.shape[:2]

# UI 骨架
keep = np.zeros((H, W), bool)
keep[0:130, :] = True
keep[758:, :] = True
keep[:, 0:34] = True

# 内容区前景判据：暗色 / 高饱和 / 局部边缘（图标、文字、白卡边）
sub = rgb[130:758, 34:255]
s = sub.sum(axis=2)
sat = sub.max(axis=2) - sub.min(axis=2)
lum = sub.mean(axis=2)
gx = np.abs(np.diff(lum, axis=1, prepend=lum[:, 0:1]))
gy = np.abs(np.diff(lum, axis=0, prepend=lum[0:1, :]))
edge = np.maximum(gx, gy) > 16
fg = (s < 500) | (sat > 35) | edge

# 简单膨胀 2px（保住图标抗锯齿边缘）
def dilate(m, r=2):
    out = m.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            out |= np.roll(np.roll(m, dy, 0), dx, 1)
    return out

fg = dilate(fg, 2)
keep[130:758, 34:255] |= fg

print('keep pct=%.1f' % (100.0 * keep.sum() / keep.size))
opacity = 60
out = arr.copy()
bg_a = np.rint(out[:, :, 3].astype(np.float32) * opacity / 100.0)
out[:, :, 3] = np.where(keep, out[:, :, 3], bg_a).astype(np.uint8)
Image.fromarray(out, 'RGBA').save('G:/_从坏盘救回/_重建_1.3.15/构建链/tuned_opacity_60.png')

# 采样
for nm, (x, y) in {'firefox':(60,150),'baidu':(60,192),'folder':(60,270),
                   'wall':(130,400),'wall2':(200,500)}.items():
    print('%-8s keep=%s alpha=%d' % (nm, bool(keep[y,x]), out[y,x,3]))
