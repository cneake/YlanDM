# -*- coding: utf-8 -*-
"""用 exe 自带 python312 跑：验证 _solid_fg_mask 能否区分前景/背景。"""
import sys, os
sys.path.insert(0, r'G:/_从坏盘救回/_重建_1.3.15/源码补丁')
sys.path.insert(0, r'G:/_从坏盘救回/_重建_1.3.15/YlanDM/_internal')
sys.path.insert(0, r'C:/Users/Administrator/YlanDM_app/_internal')
import numpy as np
import paint, nn_data

cat = '软件'
tab = '常用'
fn = nn_data.real_frame_name(cat, tab)
real = paint.asset(fn).convert('RGBA')
print('fn', fn, 'size', real.size)

mask = paint._solid_fg_mask(real, fn, cat, tab)
print('mask', None if mask is None else (mask.shape, int(mask.sum()),
      'fg%%=%.1f' % (100.0 * mask.sum() / mask.size)))

# 看几个已知前景点（标题栏字、侧栏图标）与背景点（壁纸空白）
# 255x796 帧：标题栏 y<40，工具栏 y40..94，内容 y130..754
pts = {'title': (30, 20), 'toolbar': (30, 70), 'sidebar_icon': (16, 105),
       'content_icon': (60, 145), 'content_bg': (130, 300),
       'wall_blank': (200, 400)}
if mask is not None:
    for k, (x, y) in pts.items():
        print('  ', k, (x, y), 'is_fg=', bool(mask[y, x]),
              'rgb=', real.getpixel((x, y))[:3])
