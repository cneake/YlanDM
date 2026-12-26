# -*- coding: utf-8 -*-
"""端到端验收：真实 paint._apply_bg_opacity 的纯像素磨砂合成。
2026-12-17 二次修正后不再依赖窗口 alpha，断言改为：
  · opacity=100 → 与不传参逐像素一致（老行为零回归）
  · opacity<100 → alpha 恒 255；UI 骨架/图标 RGB 逐像素不变；壁纸 RGB 朝磨砂底淡化
  · 值越小越淡；非法值回退
"""
import io, os, sys, types
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, '源码补丁')
INT = os.path.join(ROOT, 'YlanDM', '_internal')
sys.path.insert(0, SRC)
sys.path.insert(0, INT)

# ---- stub brand / nn_data（paint 顶层需要）----
brand = types.ModuleType('brand')
brand.APP_ROOT = r'C:\Program Files\YlanDM'
brand.DATA_DIR = r'C:\Program Files\YlanDM\_yal'
brand.NAME = '亚蓝桌面管家'
brand.NAME_SETTINGS = '亚蓝设置'
sys.modules['brand'] = brand
nn_data = types.ModuleType('nn_data')
nn_data.CATS = []
sys.modules['nn_data'] = nn_data

import paint

ok = fail = 0
def ck(name, cond):
    global ok, fail
    if cond: ok += 1; print('  OK  ', name)
    else: fail += 1; print('  FAIL', name)

print('=== paint 模块加载 ===')
ck('has _apply_bg_opacity', hasattr(paint, '_apply_bg_opacity'))
ck('draw_window accepts win_opacity',
   'win_opacity' in paint.draw_window.__code__.co_varnames)

# ---- 直接测 _apply_bg_opacity（真实函数）----
frame = Image.open(os.path.join(INT, 'assets_real',
                   'live_real_software_changyong.png')).convert('RGBA')
m = np.load(os.path.join(INT, 'assets_real', '_solid',
            'live_real_software_changyong.2026-11-01a.npz'))['m']
fn = 'live_real_software_changyong'
cat, tab = '软件', '常用'

out100 = paint._apply_bg_opacity(frame, 100, frame, fn, cat, tab, (255, 796))
ck('opacity100 identical', np.array_equal(np.array(out100), np.array(frame)))

out60 = paint._apply_bg_opacity(frame, 60, frame, fn, cat, tab, (255, 796))
a = np.array(out60)
orig = np.array(frame)
# 不碰 alpha：任何情况下窗口合成都不依赖像素透明度
ck('alpha_all_opaque', bool((a[:, :, 3] == 255).all()))
# UI 骨架点（标题栏 y10、工具栏 y50、标签行 y110、底栏 y780、侧栏 x10,y400）
for nm, (x, y) in {'title':(120,10),'toolbar':(120,50),'tab':(60,110),
                   'footer':(120,780),'sidebar':(10,400)}.items():
    ck('skeletal_rgb_unchanged_'+nm, np.array_equal(a[y, x, :3], orig[y, x, :3]))
# 内容区壁纸空白点：RGB 朝磨砂底 (238,244,248) 变化
wall = (200, 400)
ck('wallpaper_changed', not np.array_equal(a[wall[1], wall[0], :3],
                                            orig[wall[1], wall[0], :3]))
ck('wallpaper_lighter', float(a[wall[1], wall[0], :3].mean()) >
                         float(orig[wall[1], wall[0], :3].mean()))
# 前景图标点（彩色 Firefox / 白色百度网盘 / 黄色文件夹）RGB 逐像素不变
for nm, (x, y) in {'icon_color':(60,150),'icon_white':(60,192),
                   'icon_folder':(60,270)}.items():
    ck('fg_'+nm+'_rgb_unchanged', np.array_equal(a[y, x, :3], orig[y, x, :3]))
# 内容区图标整体：大部分图标像素 RGB 完全不变
reg = a[130:290, 34:150, :3]
rego = orig[130:290, 34:150, :3]
ck('icon_region_mostly_unchanged',
   float((reg == rego).all(axis=2).mean()) > 0.25)
# 值越小越淡：20 的壁纸亮度 > 60 的壁纸亮度
out20 = paint._apply_bg_opacity(frame, 20, frame, fn, cat, tab, (255, 796))
a20 = np.array(out20)
ck('20_fainter_than_60', float(a20[wall[1], wall[0], :3].mean()) >
                          float(a[wall[1], wall[0], :3].mean()))
# 骨架在 20 时仍不变
ck('skeletal_at_20_unchanged', np.array_equal(a20[10, 120, :3], orig[10, 120, :3]))

# 非法值回退
outbad = paint._apply_bg_opacity(frame, 'bad', frame, fn, cat, tab, (255,796))
ck('bad_value_identical', np.array_equal(np.array(outbad), np.array(frame)))

out60.save(os.path.join(os.path.dirname(__file__), 'e2e_bg_opacity_60.png'))

print('=== RESULT: %d PASS / %d FAIL ===' % (ok, fail))
raise SystemExit(0 if fail == 0 else 1)
