# -*- coding: utf-8 -*-
"""build240：主窗顶部工具栏 6 个图标统一换成匹配的图标。

真机整帧把 OX 老版拟物图标（小房子 / 信封+播放键 / 耳机 / 金锁 /
T恤 / 黄色警示）烤在 y30..58。用户 2026-11-24 截图红框指出「图标和
软件不匹配」——这些是别的产品的图标，跟亚蓝桌面管家不是一套。

2026-11-24 用户追加要求「联网搜索，找匹配的图标替换」：改用 Lucide
官方图标（ISC 许可，可商用），6 个语义对应，统一线性风格、统一深青蓝
#0a5c8a，下载后渲染成 assets_real/tool2_*.png 随包。在线源：
  https://unpkg.com/lucide-static@1.79.0/icons/<slug>.svg
自绘 _draw_icon 保留为资源缺失时的兜底（不留白板）。

策略：
  · 不碰命中区（app.TOOLBAR 六个 QRect 原样），只换画上去的像素；
  · 先按每行左右参考列横向插值抹净旧图标整条 y30..58 / x2..127，
    再贴 6 个同风格图标；
  · env YLAN_TOOLBAR_ICONS=ox 整关，回到旧 OX 图标（留余地）。
"""
import os

from PIL import Image, ImageDraw

# 与 app.TOOLBAR 一一对应：官网首页 / 消息 / 音乐 / 锁屏 / 换肤 / 反馈
# 图标来自 Lucide（ISC 许可）官方静态包，见 assets_real/tool2_*.png
KINDS = ('home', 'msg', 'music', 'lock', 'skin', 'feedback')
LUCIDE_SLUGS = {'home': 'house', 'msg': 'message-circle', 'music': 'music',
                'lock': 'lock-keyhole', 'skin': 'palette',
                'feedback': 'message-square-warning'}
ASSET_NAMES = {k: 'tool2_' + k for k in KINDS}
BOXES = ((4, 30, 22, 26), (25, 30, 21, 27), (46, 30, 19, 27),
         (65, 30, 21, 27), (84, 30, 21, 27), (103, 30, 22, 27))
BAND = (2, 30, 127, 58)          # 抹净区 x0,y0,x1,y1（不碰标题栏/成员按钮）
INK = (10, 92, 138)              # 深青蓝，与软件主色一致
ACCENT = (28, 150, 190)
# 2026-12-22：新春默认皮肤（格 14）下顶部图标改暖金，与红金皮肤同色；
# 切回其它皮肤仍用深青蓝，互不干扰。
GOLD_INK = (255, 224, 152)       # 香槟金：沉红底上清晰、喜庆不刺眼
GOLD_ACCENT = (255, 244, 206)    # 亮金点缀

# build239：用户要求「调小图标 + 上下居中」。原先固定 20px 且 py=by+1
# 贴框上沿，图标几乎撑满整条 38px 工具栏、在窄框里还会横向溢出。
# 默认 16px 在框内水平+垂直双向居中；YLAN_TOOLBAR_ICON_SIZE 可覆盖（12~24）。
ICON_SIZE = 16
_SIZE_MIN, _SIZE_MAX = 12, 24
# build242：用户要求图标整体再往下 2px（视觉居中微调）。YLAN_TOOLBAR_ICON_DY
# 可覆盖，夹在 -6~6；设 0 回到 build241 的纯居中位置。
ICON_DY = 2
_DY_MIN, _DY_MAX = -6, 6


def enabled():
    """默认用新图标；YLAN_TOOLBAR_ICONS=ox|0 回退旧拟物图标。"""
    return os.environ.get('YLAN_TOOLBAR_ICONS', 'flat').lower() not in (
        '0', 'off', 'ox', 'old', 'legacy')


def icon_size():
    """图标边长（逻辑像素），YLAN_TOOLBAR_ICON_SIZE 可覆盖并夹在 12~24。"""
    try:
        v = int(os.environ.get('YLAN_TOOLBAR_ICON_SIZE', ICON_SIZE))
    except (TypeError, ValueError):
        v = ICON_SIZE
    return max(_SIZE_MIN, min(_SIZE_MAX, v))


def icon_dy():
    """图标相对命中框居中位置的纵向偏移像素，YLAN_TOOLBAR_ICON_DY 可覆盖。"""
    try:
        v = int(os.environ.get('YLAN_TOOLBAR_ICON_DY', ICON_DY))
    except (TypeError, ValueError):
        v = ICON_DY
    return max(_DY_MIN, min(_DY_MAX, v))


def _draw_icon(kind, size=20, scale=4):
    """画单个扁平图标，返回 RGBA 小图；坐标在 size 逻辑像素里。"""
    S = scale
    im = Image.new('RGBA', (size * S, size * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    def P(x, y):
        return (int(x * S), int(y * S))

    def line(points, fill=INK, width=2):
        d.line([P(x, y) for x, y in points], fill=fill,
               width=max(1, int(width * S)), joint='curve')

    def rect(box, fill=None, outline=INK, width=2, radius=3):
        b = [int(v * S) for v in box]
        d.rounded_rectangle(b, radius=int(radius * S), fill=fill,
                            outline=outline, width=max(1, int(width * S)))

    def ellipse(box, fill=None, outline=INK, width=2):
        d.ellipse([int(v * S) for v in box], fill=fill, outline=outline,
                  width=max(1, int(width * S)))

    if kind == 'home':
        line([(2, 9), (10, 2), (18, 9)])
        rect((4, 8, 16, 18), radius=1)
        rect((8, 13, 12, 18), fill=ACCENT, outline=ACCENT, radius=0)
    elif kind == 'msg':
        rect((2, 4, 18, 15), radius=3)
        line([(7, 15), (6, 19), (11, 15)])
        line([(6, 9), (14, 9)], fill=ACCENT)
    elif kind == 'music':
        ellipse((3, 12, 9, 17), fill=ACCENT, outline=INK)
        line([(9, 14), (9, 3), (17, 1)])
        ellipse((13, 10, 18, 15), fill=ACCENT, outline=INK)
    elif kind == 'lock':
        d.arc([int(v * S) for v in (5, 2, 15, 13)], 180, 360,
              fill=INK, width=max(1, 2 * S))
        rect((3, 10, 17, 19), radius=2)
        ellipse((9, 13, 11, 16), fill=INK, outline=INK)
    elif kind == 'skin':
        ellipse((2, 2, 18, 18), outline=INK)
        ellipse((5, 5, 7, 7), fill=ACCENT, outline=ACCENT)
        ellipse((10, 4, 12, 6), fill=ACCENT, outline=ACCENT)
        ellipse((14, 8, 16, 10), fill=ACCENT, outline=ACCENT)
        ellipse((7, 13, 10, 16), fill=INK, outline=INK)
    elif kind == 'feedback':
        rect((2, 3, 18, 14), radius=3)
        line([(7, 14), (5, 19), (11, 14)])
        line([(10, 6), (10, 10)], width=2)
        ellipse((9.3, 11, 10.7, 12.4), fill=INK, outline=INK)
    return im.resize((size, size), Image.BOX)


# 缓存：6 个图标只读一次盘（每帧重绘不该重复 I/O / 超采样）
_ICONS = {}


def _fit_ink(im, size):
    """按 alpha 墨迹外接框缩放并居中到 size×size 透明画布。

    build240：Lucide PNG 自身留白不对称（home 上4下8、feedback 上8下4），
    直接 resize 到 size 再按「贴图框」居中，墨迹仍然偏上/偏下——用户真机
    截图肉眼可见参差。这里裁到实际墨迹 bbox 后再等比缩放居中，保证视觉
    墨迹真正上下左右居中，与图标种类无关。
    """
    alpha = im.getchannel('A')
    bb = alpha.getbbox()
    if bb is None:
        return im.resize((size, size), Image.BOX)
    ink = im.crop(bb)
    # 等比缩放：最长边贴近 size（留 0 边距，居中由画布保证）
    iw, ih = ink.size
    scale = float(size) / max(iw, ih)
    nw = max(1, int(round(iw * scale)))
    nh = max(1, int(round(ih * scale)))
    ink = ink.resize((nw, nh), Image.BOX)
    out = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    out.paste(ink, ((size - nw) // 2, (size - nh) // 2))
    return out


def _skin_is_spring():
    """当前是否为新春默认皮肤（skin.json index==14）；缺省视为是。"""
    try:
        import json
        import brand
        with open(brand.data_path('skin.json'), encoding='utf-8') as f:
            return int(json.load(f).get('index', 14)) == 14
    except Exception:
        return False


def _tint_gold(im, ink=None):
    """按 alpha 原样重着色为暖金，保留抗锯齿边缘与透明区。"""
    ink = ink or GOLD_INK
    out = im.convert('RGBA').copy()
    solid = Image.new('RGBA', out.size, (ink[0], ink[1], ink[2], 0))
    solid.putalpha(out.getchannel('A'))
    return solid


def _asset_icon(kind, size=None, gold=False):
    """优先用随包的 Lucide 真图标 PNG；缺失返回 None（走自绘兜底）。"""
    size = size or icon_size()
    here = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(here, 'assets_real', ASSET_NAMES[kind] + '.png')
    try:
        if os.path.isfile(path):
            im = Image.open(path).convert('RGBA')
            if im.width >= 16 and im.height >= 16:
                ico = _fit_ink(im, size)
                return _tint_gold(ico) if gold else ico
    except Exception:
        pass
    return None


def draw(canvas):
    """把旧图标抹净并画上新图标；返回 canvas（原地修改）。"""
    if not enabled() or canvas is None:
        return canvas
    try:
        import numpy as np
        x0, y0, x1, y1 = BAND
        reg = np.asarray(canvas.crop((x0, y0, x1, y1)).convert('RGBA')).astype(float)
        left = reg[:, 0:2, :3].mean(axis=1)
        right = reg[:, -2:, :3].mean(axis=1)
        t = np.linspace(0.0, 1.0, reg.shape[1])[None, :, None]
        reg[:, :, :3] = left[:, None, :] * (1 - t) + right[:, None, :] * t
        canvas.paste(Image.fromarray(np.round(reg[:, :, :3]).astype('uint8')),
                     (x0, y0))
        size = icon_size()
        gold = _skin_is_spring()
        for kind, (bx, by, bw, bh) in zip(KINDS, BOXES):
            # 缓存键带 size 与 gold，换肤/env 改尺寸后不会拿到旧色图标
            key = (kind, size, gold)
            ico = _ICONS.get(key)
            if ico is None:
                ico = _asset_icon(kind, size, gold)
                if ico is None:
                    ico = _fit_ink(_draw_icon(kind, size=size * 2), size)
                    if gold:
                        ico = _tint_gold(ico)
                _ICONS[key] = ico
            # 命中框内水平 + 垂直双向居中（build239：原来 py=by+1 贴顶）
            # build242：居中后再整体下移 icon_dy()（默认 2px，env 可回退）
            px = bx + max(0, (bw - ico.width) // 2)
            py = by + max(0, (bh - ico.height) // 2) + icon_dy()
            canvas.paste(ico, (px, py), ico)
    except Exception:
        # 任何异常都不许把主窗画崩：退回旧图标就是可接受的降级
        pass
    return canvas
