# -*- coding: utf-8 -*-
"""验证「只降背景 alpha、前景图标保持不透明」算法（不依赖项目模块）。

算法契约：
  1) 输入 RGBA 整帧 + 前景掩码 fg(HxW bool) + opacity(20..100)
  2) 输出新 RGBA：前景像素 alpha=255；背景像素 alpha=原alpha*opacity/100
  3) opacity=100 原样返回（默认态零变化）
  4) 纯色/透明/边界安全
"""
import numpy as np
from PIL import Image


def apply_bg_opacity(canvas, fg, opacity):
    """canvas: RGBA Image；fg: HxW bool（True=不透明前景）；opacity: 20..100。"""
    try:
        opacity = int(opacity)
    except (TypeError, ValueError):
        return canvas
    if opacity >= 100:
        return canvas
    opacity = max(20, min(100, opacity))
    arr = np.array(canvas.convert('RGBA')).copy()
    h, w = arr.shape[:2]
    if fg is None:
        return canvas
    m = np.asarray(fg, dtype=bool)
    if m.shape != (h, w):
        return canvas
    bg_alpha = np.rint(arr[:, :, 3].astype(np.float32) * (opacity / 100.0))
    arr[:, :, 3] = np.where(m, arr[:, :, 3], bg_alpha).astype(np.uint8)
    return Image.fromarray(arr, 'RGBA')


def run():
    W, H = 200, 120
    # 背景：浅蓝渐变（模拟皮肤壁纸）；前景：3 个深色方块（模拟图标）+ 一行字
    bg = np.zeros((H, W, 4), dtype=np.uint8)
    for y in range(H):
        bg[y, :, 0] = 200 - y // 4
        bg[y, :, 1] = 225 - y // 6
        bg[y, :, 2] = 240
        bg[y, :, 3] = 255
    fg = np.zeros((H, W), dtype=bool)
    for cx in (30, 100, 170):
        bg[30:70, cx - 15:cx + 15, :3] = (30, 40, 50)
        fg[30:70, cx - 15:cx + 15] = True
    img = Image.fromarray(bg, 'RGBA')

    checks = []
    # 1 默认态不变
    out100 = apply_bg_opacity(img, fg, 100)
    checks.append(('default_100_same', np.array_equal(np.array(out100), bg)))
    # 2 50% 背景 alpha≈128，前景=255
    out50 = np.array(apply_bg_opacity(img, fg, 50))
    checks.append(('bg_alpha_50', abs(int(out50[10, 10, 3]) - 128) <= 1))
    checks.append(('fg_alpha_255', int(out50[50, 30, 3]) == 255))
    # 3 20% 下限
    out20 = np.array(apply_bg_opacity(img, fg, 20))
    checks.append(('bg_alpha_20', abs(int(out20[10, 10, 3]) - 51) <= 1))
    checks.append(('fg_still_255', int(out20[50, 30, 3]) == 255))
    # 4 RGB 不变（图标颜色不失真）
    checks.append(('rgb_preserved',
                   np.array_equal(out50[:, :, :3], bg[:, :, :3])))
    # 5 fg=None / 尺寸不符 回退原样
    checks.append(('none_fg_fallback',
                   np.array_equal(np.array(apply_bg_opacity(img, None, 50)), bg)))
    wrong = np.zeros((2, 2), bool)
    checks.append(('shape_fg_fallback',
                   np.array_equal(np.array(apply_bg_opacity(img, wrong, 50)), bg)))
    # 6 非法值回退
    checks.append(('bad_value_fallback',
                   np.array_equal(np.array(apply_bg_opacity(img, fg, 'x')), bg)))
    # 7 半透明输入背景按比例
    bg2 = bg.copy(); bg2[10, 10, 3] = 200
    img2 = Image.fromarray(bg2, 'RGBA')
    out2 = np.array(apply_bg_opacity(img2, fg, 50))
    checks.append(('partial_alpha_scaled', abs(int(out2[10, 10, 3]) - 100) <= 1))

    ok = True
    for name, r in checks:
        print('%-24s %s' % (name, 'PASS' if r else 'FAIL'))
        ok = ok and r
    # 导出效果预览
    apply_bg_opacity(img, fg, 50).save('G:/_从坏盘救回/_重建_1.3.15/构建链/opacity_preview.png')
    apply_bg_opacity(img, fg, 100).save('G:/_从坏盘救回/_重建_1.3.15/构建链/opacity_full.png')
    print('TEST', 'PASS' if ok else 'FAIL')
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(run())
