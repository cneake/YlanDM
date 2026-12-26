# -*- coding: utf-8 -*-
"""改良方案：只让内容区壁纸透明，UI 框架（标题/工具栏/搜索/标签/侧栏/底栏）保持实心。"""
import numpy as np
from PIL import Image
import os

base = r'G:/_从坏盘救回/_重建_1.3.15/YlanDM/_internal/assets_real'
img = Image.open(os.path.join(base, 'live_real_software_changyong.png')).convert('RGBA')
m = np.load(os.path.join(base, '_solid',
           'live_real_software_changyong.2026-11-01a.npz'))['m']
H, W = m.shape

# UI 骨架区（行范围）：这些区域强制不透明，只让内容区壁纸透
# 真机布局：标题 0-23 / 工具栏 24-61 / 搜索 62-93 / 标签 94-129
# 内容区 130-757 / 底栏 758-795
solid_rows = np.zeros(H, dtype=bool)
solid_rows[0:130] = True       # 标题+工具栏+搜索+标签
solid_rows[758:] = True        # 底栏
# 侧栏 0-33 列保持实心（分类导航）
solid_cols = np.zeros(W, dtype=bool)
solid_cols[0:33] = True
ui_solid = solid_rows[:, None] | solid_cols[None, :]

# 前景（图标/文字）始终实心；UI 骨架实心；其余壁纸区按 opacity 降 alpha
keep = m | ui_solid


def apply(img, keep, opacity):
    if opacity >= 100:
        return img
    arr = np.array(img.convert('RGBA')).copy()
    bg_a = np.rint(arr[:, :, 3].astype(np.float32) * (opacity / 100.0))
    arr[:, :, 3] = np.where(keep, arr[:, :, 3], bg_a).astype(np.uint8)
    return Image.fromarray(arr, 'RGBA')

for op in (55, 70):
    out = apply(img, keep, op)
    out.save('G:/_从坏盘救回/_重建_1.3.15/构建链/region_opacity_%d.png' % op)
    a = np.array(out)[:, :, 3]
    print('opacity', op, 'transparent px%%=%.1f' %
          (100.0 * (a < 255).sum() / a.size),
          'opaque px%%=%.1f' % (100.0 * (a == 255).sum() / a.size))
print('done')
