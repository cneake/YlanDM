# -*- coding: utf-8 -*-
"""用真实真机帧 + 随包前景掩码，验证「背景透明、图标清晰」的真实效果。"""
import numpy as np
from PIL import Image
import os

base = r'G:/_从坏盘救回/_重建_1.3.15/YlanDM/_internal/assets_real'
frame = os.path.join(base, 'live_real_software_changyong.png')
maskf = os.path.join(base, '_solid', 'live_real_software_changyong.2026-11-01a.npz')

img = Image.open(frame).convert('RGBA')
m = np.load(maskf)['m']
print('frame', img.size, 'mask', m.shape, 'fg%%=%.1f' % (100.0 * m.sum() / m.size))

# 关键采样点（255x796 真机帧）：标题栏/工具栏/侧栏图标/内容图标/壁纸空白
pts = {
    'title_text': (30, 12), 'toolbar_icon': (30, 44),
    'sidebar_icon': (16, 105), 'content_icon': (60, 150),
    'content_icon2': (146, 150), 'wall_blank': (130, 400),
    'wall_blank2': (220, 500), 'footer': (30, 780),
}
px = img.load()
print('\n--- sample points (x,y) is_fg rgb ---')
for k, (x, y) in pts.items():
    print('%-16s (%3d,%3d) fg=%-5s rgb=%s' %
          (k, x, y, bool(m[y, x]), px[x, y][:3]))

# 应用透明度：背景 alpha 降低，前景保持 255
def apply_opacity(img, m, opacity):
    arr = np.array(img.convert('RGBA')).copy()
    bg_alpha = np.rint(arr[:, :, 3].astype(np.float32) * (opacity / 100.0))
    arr[:, :, 3] = np.where(m, arr[:, :, 3], bg_alpha).astype(np.uint8)
    return Image.fromarray(arr, 'RGBA')

out = apply_opacity(img, m, 55)
out.save('G:/_从坏盘救回/_重建_1.3.15/构建链/real_opacity_55.png')
arr = np.array(out)
print('\n--- after 55%% ---')
for k, (x, y) in pts.items():
    print('%-16s alpha=%d' % (k, arr[y, x, 3]))
fg_a = arr[:, :, 3][m]
bg_a = arr[:, :, 3][~m]
print('\nfg alpha: min=%d max=%d (should all 255)' % (fg_a.min(), fg_a.max()))
print('bg alpha: min=%d max=%d (should ~140)' % (bg_a.min(), bg_a.max()))
print('fg all opaque:', bool((fg_a == 255).all()))
print('bg all faded :', bool((bg_a <= 141).all()))
