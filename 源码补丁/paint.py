# -*- coding: utf-8 -*-
"""
桌面管理程序 —— 主窗绘制层（二期：原程序 逐像素）


坐标与配色全部来自活体原程序实测（见 shots/、assets/_match.txt）：
  · 窗口 255x796（原程序实测，非 618）
  · 元素位置由边缘投影检测得到（nn_blobs / nn_layout）
  · 图标资源为原程序截图裁剪并抠底（assets_t/），非手绘仿制

区域（原程序 y 坐标）：
  标题栏   0-23    横向渐变 #15BFEC → #21A6DD
  工具栏   24-61   青蓝 #62D4F3，6 个功能图标 + 右上网格按钮
  搜索框   62-93   白底输入框 + 右端深蓝放大镜按钮
  标签行   94-129  常用/桌面软件/可执行文件 + 右端绿色 +
  左栏     130-757 背景 #E6F4FD，4 个分类图标
  内容区   130-757 背景 #F5FBFE，快捷方式图标（tab 决定）
  底栏     758-795 背景渐变，牛头 / 官方孔雀 logo / 工具箱（淘宝、2345 已删除）
"""
import os
import json
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont, ImageFilter


class _LazyNumpy:
    """惰性 numpy 代理（2026-11-06 启动提速）。

    旧版顶层 `import numpy as np` 冷启动要 1.7s / 热启动 0.43s，而首屏
    已改为「贴缓存帧」，numpy 只在真正绘制时（后台渲染线程）才需要。
    用代理保留全局 `np` 这个名字：所有 `np.array / np.int16 / ...` 用法
    一字不改，首次取属性时才导入真模块 —— 既不会像「函数内逐个补 import」
    那样漏掉某条链路导致 NameError 白板，又把 1.7s 移出「窗口出现」路径。
    """
    _mod = None

    def __getattr__(self, name):
        if _LazyNumpy._mod is None:
            import numpy as _real_np
            _LazyNumpy._mod = _real_np
        return getattr(_LazyNumpy._mod, name)


np = _LazyNumpy()

import brand
import nn_data

W, H = 255, 796

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS_REAL = os.path.join(HERE, 'assets_real')  # 逐像素干净抠图（优先）
ASSETS_T = os.path.join(HERE, 'assets_t')      # 旧：已抠底透明资源（备用）
ASSETS = os.path.join(HERE, 'assets')          # 旧：未抠底原裁剪（备用）
FONT_DIR = 'C:/Windows/Fonts'

_FONT_CACHE = {}


def font(name='msyh', size=12):
    key = (name, size)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    files = {'msyh': 'msyh.ttc', 'yahei': 'msyh.ttc', 'msyhbd': 'msyhbd.ttc',
             'simsun': 'simsun.ttc',
             'youyuan': 'SIMYOU.TTF', 'arial': 'arial.ttf', 'courier': 'cour.ttf'}
    p = os.path.join(FONT_DIR, files.get(name, 'msyh.ttc'))
    try:
        f = ImageFont.truetype(p, size)
    except Exception:
        f = ImageFont.truetype(os.path.join(FONT_DIR, 'msyh.ttc'), size)
    _FONT_CACHE[key] = f
    return f


def asset(name, transparent=False):
    """取资源（带内存缓存，避免重复文件 I/O）。优先 assets_real（原程序 逐像素 实截图干净抠图）；
    其次 assets_t / assets（旧裁剪，备用）。"""
    key = name if name.lower().endswith('.png') else name + '.png'
    if key in _ASSET_CACHE:
        return _ASSET_CACHE[key]
    dirs = (ASSETS_REAL, ASSETS_T, ASSETS)
    for d in dirs:
        p = os.path.join(d, key)
        if os.path.exists(p):
            try:
                im = Image.open(p)
                im.load()
                im = im.convert('RGBA')
                _ASSET_CACHE[key] = im
                return im
            except Exception:
                pass
    return None


_ASSET_CACHE = {}


def rr(d, box, radius, fill=None, outline=None, width=1):
    """圆角矩形 (x,y,w,h)"""
    x, y, w, h = box
    d.rounded_rectangle([x, y, x + w, y + h], radius=radius,
                        fill=fill, outline=outline, width=width)


def hgrad(canvas, y0, y1, c0, c1):
    """横向线性渐变填充 y0..y1"""
    g = Image.new('RGB', (W, 1))
    row = []
    for x in range(W):
        t = x / max(1, W - 1)
        row.append(tuple(int(c0[i] + (c1[i] - c0[i]) * t) for i in range(3)))
    g.putdata(row)
    canvas.paste(g.resize((W, y1 - y0 + 1)), (0, y0))


def vgrad(canvas, x0, y0, x1, y1, c0, c1):
    """纵向线性渐变填充矩形"""
    w, h = x1 - x0 + 1, y1 - y0 + 1
    g = Image.new('RGB', (1, h))
    col = []
    for i in range(h):
        t = i / max(1, h - 1)
        col.append(tuple(int(c0[j] + (c1[j] - c0[j]) * t) for j in range(3)))
    g.putdata(col)
    canvas.paste(g.resize((w, h)), (x0, y0))


def _lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def interp2(x, y, xs, ys, grid):
    """非均匀网格双线性插值：grid[j][i] 对应 (xs[i], ys[j])"""
    i = 0
    while i < len(xs) - 2 and x > xs[i + 1]:
        i += 1
    j = 0
    while j < len(ys) - 2 and y > ys[j + 1]:
        j += 1
    tx = 0 if xs[i + 1] == xs[i] else (x - xs[i]) / (xs[i + 1] - xs[i])
    tx = min(1.0, max(0.0, tx))
    ty = 0 if ys[j + 1] == ys[j] else (y - ys[j]) / (ys[j + 1] - ys[j])
    ty = min(1.0, max(0.0, ty))
    top = _lerp(grid[j][i], grid[j][i + 1], tx)
    bot = _lerp(grid[j + 1][i], grid[j + 1][i + 1], tx)
    return _lerp(top, bot, ty)


def grid_grad(canvas, x0, y0, x1, y1, xs, ys, grid):
    """按原程序采样控制点重建二维渐变背景"""
    px = canvas.load()
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            px[x, y] = interp2(x, y, xs, ys, grid)


# ---- 原程序背景控制点（从活体截图纯背景区采样）----
# 标题栏文字块真实背景色（从原程序整帧 live_real_* 标题栏采样，2026-10-31 修正：
# 原值误采为亮青蓝 (138,225,244)，导致标题栏左半边比原程序亮、整体左亮右暗不一致；
# 现用原程序标题栏实测背景 (85,172,189) 系微弱渐变重建，与原程序整条标题栏统一）
CP_TITLE_X = [4, 40, 80, 116]
CP_TITLE_Y = [3, 10, 18]
CP_TITLE = [
    [(74, 165, 186), (82, 170, 188), (85, 172, 189), (88, 175, 191)],
    [(73, 164, 185), (82, 170, 188), (84, 171, 188), (87, 174, 190)],
    [(75, 166, 186), (83, 170, 188), (85, 172, 189), (86, 173, 190)],
]
# 换肤外框目标色：深灰绿（用户 2026-10-31 指定：换肤时外框也变深灰绿）
FRAME_SKIN = (60, 84, 76)
FRAME_SKIN_BORDER = (36, 52, 48)
CP_BAR_X = [4, 130, 160, 200, 250]
CP_BAR_Y = [25, 42, 60]
CP_BAR = [
    [(46, 198, 238), (58, 183, 232), (64, 186, 232), (48, 181, 235), (66, 187, 235)],
    [(88, 214, 242), (96, 195, 236), (89, 195, 235), (93, 202, 243), (98, 210, 244)],
    [(134, 228, 245), (131, 210, 240), (122, 204, 238), (139, 218, 249), (139, 226, 246)],
]
BORDER = (18, 94, 116)                  # 原程序外边框深青蓝 (y=0 实测)
# 原程序主色板（2026-10-29 活体 逐像素 像素实测，255x796，与 real_full.png 对齐）
# 标题栏：横向渐变（左深右浅）+ 顶缘高光 + 1px 深边框
TITLE_LO = (75, 166, 187)                # 标题栏左缘
TITLE_HI = (101, 183, 194)               # 标题栏右缘
TITLE_EDGE_HI = (150, 203, 214)          # 顶缘高光（y=1 实测）
# 工具栏：纵向渐变（上浅下略深）
TOOLBAR_HI = (90, 177, 191)              # 工具栏上沿
TOOLBAR_LO = (77, 163, 186)              # 工具栏下沿
# 搜索行：青蓝上下缘 + 中央白输入框
SEARCH_HI = (75, 161, 184)               # 搜索行上缘
SEARCH_LO = (82, 168, 188)               # 搜索行下缘
# 侧栏：横向渐变（左深右浅），纵向基本均匀
SIDEBAR_LO = (66, 163, 170)              # 侧栏左缘
SIDEBAR_HI = (80, 176, 184)              # 侧栏右缘
CONTENT_HI = (183, 220, 229)             # 内容区上沿 浅青蓝
CONTENT_LO = (197, 229, 235)             # 内容区下沿
FOOT_HI = (143, 204, 213)                # 底栏上沿
FOOT_LO = (190, 229, 234)                # 底栏下沿


# ---------------- 背景 ----------------
def _draw_bubbles(canvas, x0, y0, x1, y1):
    """内容区柔和气泡(原程序：浅青蓝底上的半透明白色圆形装饰，极淡)"""
    layer = Image.new('RGBA', canvas.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    bubbles = [
        (60, 300, 26), (110, 520, 18), (185, 420, 34), (140, 620, 22),
        (205, 250, 16), (80, 680, 30), (210, 560, 20), (45, 450, 14),
        (160, 200, 12), (120, 360, 24), (35, 600, 16), (225, 470, 18),
    ]
    for cx, cy, r in bubbles:
        if not (x0 <= cx <= x1 and y0 <= cy <= y1):
            continue
        for k in range(3):
            rr = r - k * 4
            if rr <= 1:
                continue
            ld.ellipse([cx - rr, cy - rr, cx + rr, cy + rr],
                      fill=(244, 250, 253, max(20 - k * 8, 5)))
    layer = layer.filter(ImageFilter.GaussianBlur(3))
    canvas.alpha_composite(layer, (0, 0))


def draw_background(canvas):
    d = ImageDraw.Draw(canvas)
    # 标题栏 (y0-23) 横向渐变（左深右浅）+ 顶缘高光
    hgrad(canvas, 0, 23, TITLE_LO, TITLE_HI)
    d.line([(0, 1), (W - 1, 1)], fill=TITLE_EDGE_HI)
    # 工具栏 (y24-61) 纵向渐变（上浅下略深）
    vgrad(canvas, 0, 24, W, 61, TOOLBAR_HI, TOOLBAR_LO)
    # 搜索行 (y62-93)：青蓝上下缘 + 中央白输入框
    vgrad(canvas, 0, 62, W, 93, SEARCH_HI, SEARCH_LO)
    d.rectangle([6, 64, W - 6, 92], fill=(255, 255, 255))
    # 侧栏 (x1-33, y94-757) 横向渐变（左深右浅）
    hgrad(canvas, 94, 757, SIDEBAR_LO, SIDEBAR_HI)
    # 内容区 (x34-253, y94-757) 浅青蓝 + 极淡气泡
    vgrad(canvas, 34, 94, 253, 757, CONTENT_HI, CONTENT_LO)
    _draw_bubbles(canvas, 34, 94, 253, 757)
    # 标签行背景带 (y94-129) 浅青蓝：上沿略深青、主体浅青蓝（原程序实测 上(100,178,195)→下(183,219,226)，横向均匀）
    vgrad(canvas, 0, 94, W, 129, (100, 178, 195), (183, 219, 226))
    # 底栏 (y758-795) 青蓝渐变
    vgrad(canvas, 0, 758, W, 795, FOOT_HI, FOOT_LO)
    # 侧栏/内容区交界：原程序**不画**分隔线，是侧栏青 → 内容浅青的直接色阶
    # （旧代码在这里画 (40,120,150) 深线，又被侧栏图标贴图按 y127/148/174/202/228
    #   一段段盖掉，肉眼即成「虚线」，与原程序不符，已删除）
    # 窗口 1px 边框（深青蓝）+ 顶缘更深的 1px
    d.rectangle([0, 0, W - 1, H - 1], outline=BORDER)


# ---------------- 各区域元素 ----------------
def paste(canvas, name, x, y, transparent=False):
    im = asset(name, transparent)
    if im:
        canvas.paste(im, (x, y), im)
        return True
    return False


def draw_title(canvas):
    paste(canvas, 'title_text', 2, 1)
    paste(canvas, 'title_min', 168, 1)
    paste(canvas, 'title_max', 196, 1)
    paste(canvas, 'title_close', 228, 1)


# ---------------- 品牌字与换肤背景（原程序帧之上的叠加层）----------------
# 原程序整帧贴图里标题栏写的是「桌面管理程序」。按用户要求产品改名「亚蓝桌面管家」，
# 故用原程序标题栏渐变控制点重建该字块底色，再写上品牌名（BRAND_OVERLAY=False 可还原）。
BRAND_TITLE_BOX = (2, 2, 120, 20)


def brand_title(canvas):
    """把标题栏左上的原程序应用名替换为品牌名。

    默认态（CP_TITLE 渐变重建背景）；换肤态（原程序实拍帧）：原程序标题栏
    x128-148 是无字无按钮的干净竖条（左右分别是旧字残迹和窗口按钮），
    将其水平镜像平铺覆盖旧字区（含残影 y2-24），保留壁纸淡化纹理后再
    写品牌名。浅色主题（皮肤00）标题为深色字，其余为白字。
    实测原程序窗口完全不透明（PrintWindow alpha 全 255），无半透明玻璃。"""
    if not brand.BRAND_OVERLAY:
        return
    x0, y0, x1, y1 = BRAND_TITLE_BOX
    if skin_frame_image() is not None or (
            SKIN_INDEX < 0 and custom_skin_frame() is not None):
        # 换肤态 + 自定义壁纸（虚拟实拍帧头部也是壁纸）：x128-148 竖条平铺
        y1 = 24                            # 覆盖旧字残影（旧字下缘到 y≈23）
        # ★ 2026-11-07「标题字有阴影」：原程序帧里的旧字「桌面管理程序」
        #   是白字带描边/发光，右缘可到 x≈125；旧代码只平铺到 x120，
        #   残留的几列亮边正好贴在新品牌字右侧，看起来像一层阴影/重影。
        #   把覆盖区一并扩到 x150（窗口按钮从 x168 起，不会碰到按钮）。
        x1 = 150
        strip = canvas.crop((128, y0, 148, y1))
        w, h = strip.size
        tile = Image.new('RGB', (x1 - x0, h))
        x, flip = 0, False
        while x < x1 - x0:                 # 镜像平铺，避免接缝
            s = strip.transpose(Image.FLIP_LEFT_RIGHT) if flip else strip
            tile.paste(s, (x, 0))
            x += w
            flip = not flip
        canvas.paste(tile, (x0, y0))
        dark = (SKIN_INDEX == 0)           # 浅色主题：深色标题字
        d = ImageDraw.Draw(canvas)
        f = font('msyh', 14)             # 常规体：离线对比确认 14px 清晰、字重适中（粗体过粗）
        d.text((x0 + 2, y0 + 1), brand.NAME, font=f,
               fill=(50, 62, 68) if dark else (255, 255, 255))
        return
    grid_grad(canvas, x0, y0, x1, y1, CP_TITLE_X, CP_TITLE_Y, CP_TITLE)
    d = ImageDraw.Draw(canvas)
    f = font('msyh', 14)
    d.text((x0 + 2, y0 + 1), brand.NAME, font=f, fill=(255, 255, 255))


# 当前皮肤：0=默认(原程序「浅色主题」实拍帧)，1..12=壁纸皮肤（原程序实拍帧），
# -1=自定义壁纸（无实拍帧，走 apply_skin 的壁纸铺底近似）。
# 2026-10-31 取证：原程序换肤 = 整窗换肤（壁纸淡化铺满全窗、外框也变），
# 故直接采用 PrintWindow 实拍的 13 张原程序整帧作换肤基底（像素级 逐像素）。
SKIN_INDEX = 0
SKIN_FRAME_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                              'assets_real', 'skin_frames')
SKIN_FRAME_CACHE = {}
# 取证时停在 软件/常用 的实拍帧（可直接作为该页整帧使用）。
# ★ 04 号帧 = live_real_software_changyong 的同款（2026-10-31 坐实：d01 就是
#   04 皮肤帧，两者逐像素相同；skin_render 中 wall 全 False → 返回 real_img，
#   即 04 皮肤整帧，正确）。切勿再以「wall=0」判定 04 帧取证失败。
_RAW_FRAME_OK = {0, 1, 2, 3, 4, 6, 7, 8, 9, 12}
# 兼容保留：自定义壁纸路径（index=-1 时生效）
SKIN_BG_PATH = None
SKIN_BG_CACHE = {}


def set_skin_index(i):
    """设置皮肤序号（0..12=原程序实拍帧；-1=自定义壁纸用 SKIN_BG_PATH）。"""
    global SKIN_INDEX
    SKIN_INDEX = int(i)


def _bg_token(skin=None):
    """自定义壁纸的缓存身份标识。

    自定义壁纸一律 skin=-1，若缓存 key 只含 skin，则「换另一张自定义图」
    会命中上一张的结果（实测 A→B 渲染差异 0 像素，必须重启才生效）。
    带上壁纸绝对路径即可区分不同自定义图；内置皮肤返回空串不影响原 key。
    """
    if skin is None:
        skin = SKIN_INDEX
    if skin < 0 and SKIN_BG_PATH:
        return SKIN_BG_PATH
    return ''


def set_skin_bg(path):
    """设置自定义壁纸（绝对路径；skin index 置 -1 生效）。"""
    global SKIN_BG_PATH, SKIN_INDEX
    SKIN_BG_PATH = path
    SKIN_INDEX = -1
    SKIN_BG_CACHE.clear()


def _cover_resize(im, w, h):
    """等比缩放裁剪铺满（CSS background-size:cover）——原程序壁纸铺法
    （05 帧与 2.jpg 并排比对坐实：构图放大而非拉伸变形）。"""
    iw, ih = im.size
    s = max(w / float(iw), h / float(ih))
    nw, nh = max(w, int(round(iw * s))), max(h, int(round(ih * s)))
    im2 = im.resize((nw, nh), Image.LANCZOS)
    x, y = (nw - w) // 2, (nh - h) // 2
    return im2.crop((x, y, x + w, y + h))


def skin_bg_image():
    """自定义壁纸 PIL 图（set_skin_bg 的路径）；未设置/文件缺失返回 None。

    原程序模型（2026-10-31 原程序目录比对坐实）：壁纸**不淡化**、等比缩放
    居中裁剪（cover）铺满整窗。小图（.ico 48px）放大到窗口尺寸。"""
    if not SKIN_BG_PATH:
        return None
    if 'img' in SKIN_BG_CACHE:
        return SKIN_BG_CACHE['img']
    im = None
    try:
        if os.path.exists(SKIN_BG_PATH):
            im = _cover_resize(Image.open(SKIN_BG_PATH).convert('RGB'), W, H)
    except Exception:
        im = None
    SKIN_BG_CACHE['img'] = im
    return im


# ---------------- 内容卡区「幽灵条目」清洗（2026-11-02） ----------------
# 原程序帧的内容区带着抓图机器桌面的 7 个条目（firefox/百度网盘/EditPlus/
# 项目/材料…），它们在所有帧里位置不变 → 学习产物（前景 alpha / K 白化图 /
# solid 恒定掩码）全都把它们固化成「背景」。这些像素看得见、无数据、
# 点击无反应（用户报「图标点击无效」「切到软件背景还有残留」）。
# 铁律改为：**内容区的每个图标必须来自数据**（内置项/用户条目/本机扫描），
# 学习产物在内容卡区一律清洗为「纯白化卡片」。
_CARD_X0, _CARD_Y0, _CARD_X1, _CARD_Y1 = 36, 128, 254, 753


def _card_slice():
    return (slice(_CARD_Y0, _CARD_Y1), slice(_CARD_X0, _CARD_X1))


_FG_ALPHA_CACHE = None


def _real_fg_alpha():
    """原程序前景 alpha 图（796x255，0..1），从 13 张原程序皮肤实拍帧学习。

    原程序换肤 = 壁纸铺满整窗 + 前景原样叠加（2026-10-31 原程序目录比对坐实：
    工具栏区域 45~49% 像素随皮肤变化=壁纸，其余为不变前景）。某像素在
    越多张皮肤帧下与默认帧 d01 同色（|diff|<=8）→ 越像前景；计数/13 即
    alpha（0=纯壁纸背景，1=不透明前景，中间=半透明边缘）。"""
    global _FG_ALPHA_CACHE
    if _FG_ALPHA_CACHE is not None:
        return _FG_ALPHA_CACHE
    import numpy as np
    d01 = np.array(asset('live_real_software_changyong').convert('RGB')).astype(np.int16)
    cnt = np.zeros(d01.shape[:2], np.float32)
    n = 0
    for i in range(14):
        if i == 4:
            continue                          # 04 帧 == d01 自身，跳过
        p = os.path.join(SKIN_FRAME_DIR, '%02d.png' % i)
        if not os.path.exists(p):
            continue
        a = np.array(Image.open(p).convert('RGB')).astype(np.int16)
        cnt += (np.abs(a - d01).max(axis=2) <= 8)
        n += 1
    _FG_ALPHA_CACHE = cnt / float(max(n, 1))
    # 内容卡区清零：条目图标绝不允许从帧里「透」出来（幽灵图标根因之一）
    _FG_ALPHA_CACHE[_card_slice()] = 0.0
    return _FG_ALPHA_CACHE


# 皮肤编号 → 官方壁纸文件名（缩略图 MSE=0 匹配坐实，2026-10-31）。
_SKIN_JPG = {1: '1.jpg', 2: '10.jpg', 3: '11.jpg', 4: '12.jpg', 5: '2.jpg',
             6: '3.jpg', 7: '4.jpg', 8: '5.jpg', 9: '6.jpg', 10: '7.jpg',
             11: '8.jpg', 12: '9.jpg',
             13: 'v2-61736466dfbd1c368e291d7506102595_r.jpg'}
_SKIN_BG_SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            'real_skin', 'skinbackground')
_BG_K_CACHE = None


def _real_bg_k():
    """原程序「背景分区白化」强度图 K（HxW，0..1）。

    用户反馈「菜单栏切换背景不干净 / 缺少分割线」的根因：原程序换肤**不是**
    壁纸原样铺满，而是**按窗口分区做不同强度的向白混合**——
        实拍背景 = 壁纸 + K * (255 - 壁纸)
    13 张实拍帧 vs 各自 cover 壁纸逐像素最小二乘拟合得到 K：
        侧栏/标题栏/工具栏  K≈0.05~0.10  → 几乎原壁纸
        内容区（x≥34, y132..753） K≈0.64 → 明显泛白
        底栏（y≥755）      K≈0.13→0.43 竖向渐变
    正是这个差异形成了用户手绘标注的两条分割线：
        * 竖线 x=34（侧栏↔内容）
        * 横线 y≈755（内容↔底栏）
    此前自定义壁纸把内容区直接铺原图 → 两条分割线全部消失。
    """
    global _BG_K_CACHE
    if _BG_K_CACHE is not None:
        return _BG_K_CACHE
    import numpy as np
    # ★ 2026-11-02 修复「背景幽灵图标」（用户报：内容区图标点击无效、
    #   切到软件背景还有残留）：旧实现是 13 帧逐像素**最小二乘**。
    #   「文件/桌面综合文件」的 7 个条目（firefox/百度网盘/EditPlus/项目/材料…）
    #   在 4 张文件类帧里位置完全相同 → 最小二乘把它们**拟合进了 K 图**，
    #   于是任何壁纸下背景层都浮现这批原程序残留图标 —— 看得见、无数据、
    #   点击无反应（_content_index_at 返回 None）。改成**逐像素取各帧 k 的
    #   中位数**：原程序条目只出现在 4/13 帧（少数），中位数直接归零；
    #   分区白化（内容 0.64 / 侧栏 0.05-0.10 / 底栏渐变）所有帧一致，完好保留。
    per = []
    for i, jf in sorted(_SKIN_JPG.items()):
        fp = os.path.join(SKIN_FRAME_DIR, '%02d.png' % i)
        jp = os.path.join(_SKIN_BG_SRC, jf)
        if not (os.path.exists(fp) and os.path.exists(jp)):
            continue
        try:
            a = np.array(Image.open(fp).convert('RGB')).astype(np.float64)
            w = np.array(_cover_resize(Image.open(jp).convert('RGB'), W, H)
                         ).astype(np.float64)
        except Exception:
            continue
        # 每帧独立的 k 估计：k_i = (帧 - 壁纸).均值 / (255 - 壁纸.均值)
        dB = 255.0 - w.mean(axis=2)
        per.append((a - w).mean(axis=2) / np.maximum(dB, 1e-6))
    if not per:
        _BG_K_CACHE = np.zeros((H, W), np.float64)
        return _BG_K_CACHE
    _BG_K_CACHE = np.clip(np.median(np.stack(per), axis=0), 0.0, 1.0)
    # 卡区列填充：原程序条目在所有帧同位 → 中位数分不开；卡是均匀白化，
    # 用无条目净行（y400..700）的逐列中位数填充整个卡区，条目结构归零，
    # 分区白化与两条分割线完整保留。
    sl = _card_slice()
    col = np.median(_BG_K_CACHE[400:700, _CARD_X0:_CARD_X1], axis=0)
    _BG_K_CACHE[sl] = col[None, :]
    return _BG_K_CACHE


def _bg_layer(wall_arr, k=None):
    """壁纸 → 原程序分区背景层（壁纸 + K*(255-壁纸)）。"""
    import numpy as np
    if k is None:
        k = _real_bg_k()
    return wall_arr + k[..., None] * (255.0 - wall_arr)


def _white_recompose(f, d01, wall, box, ref, dark_thr=560, sat_thr=45,
                     keep_dark=True):
    """把 d01 的半透明白块（侧栏高亮卡/tab 块）以原程序模型重组到新壁纸。

    块面 = α*white + (1-α)*壁纸（α 由 d01 块面相对参考壁纸色分解，
    同 v5 a_white 公式）；块内文字/图标（暗色/高饱和）保留 d01 前景色。
    keep_dark=False：整块重组（tab 块用——d01 块面本身是深色，会被 dark
    误判保留；块内文字由 _skin_tab_band 重画，无需保留）。"""
    import numpy as np
    y0, y1, x0, x1 = box
    c = d01[y0:y1, x0:x1]
    w01 = np.median(d01[ref[0]:ref[1], ref[2]:ref[3]].reshape(-1, 3), axis=0)
    a = np.clip(((c - w01[None, None, :]) /
                 np.maximum(255.0 - w01[None, None, :], 24.0)).mean(axis=2),
                0.0, 1.0)
    blk = a[..., None] * 255.0 + (1.0 - a[..., None]) * wall[y0:y1, x0:x1]
    if keep_dark:
        dark = (c.sum(axis=2) < dark_thr) | ((c.max(axis=2) - c.min(axis=2)) > sat_thr)
        blk[dark] = c[dark]
    f[y0:y1, x0:x1] = blk


def custom_skin_frame():
    """自定义壁纸的「虚拟实拍帧」——按原程序换肤模型构造（2026-10-31 v7）。

    原程序模型（原程序 14 张皮肤帧逐像素学习坐实，推翻早前「淡化 18%」误判）：
      换肤 = 壁纸等比缩放裁剪(cover)铺满整窗（含标题栏/工具栏/底栏，**不
      淡化**）+ 前景原样叠加；条目格/侧栏卡/tab 块是半透明白块（透壁纸）。
    构造三步：
      1) 壁纸 cover 铺满（skin_bg_image）；
      2) 前景/半透明边缘 alpha 取自原程序帧学习（_real_fg_alpha）：
         f = α*d01 + (1-α)*壁纸 —— 标题栏/工具栏/搜索框/底栏前景全部就位，
         头部不再残留旧底色（此前「头部像贴上去的一块」的根因）；
      3) d01 的半透明白块（侧栏高亮卡/tab 选中/未选中块）按 α_white 分解
         重组到新壁纸（_white_recompose），否则块隐形；内容区条目卡由
         skin_render 的 v5 白卡分解统一处理，不在此处。
    之后与原程序皮肤走 skin_render 同一套合成，修补逻辑全部复用。
    （缓存于 SKIN_BG_CACHE['fr'/'mix']，set_skin_bg 时随缓存一起清空。）"""
    if 'fr' in SKIN_BG_CACHE:
        return SKIN_BG_CACHE['fr']
    d01_img = asset('live_real_software_changyong')
    wall_img = skin_bg_image()
    if d01_img is None or wall_img is None:
        return None
    import numpy as np
    wall = np.array(wall_img, dtype=float)
    d01 = np.array(d01_img.convert('RGB'), dtype=float)
    alpha = _real_fg_alpha()
    # ★ 原程序分区白化：背景层 = 壁纸 + K*(255-壁纸)（内容区泛白 0.64、
    #   侧栏/标题栏几乎原色、底栏渐变）——这是用户标注的两条「分割线」
    #   （x=34 竖线 / y≈755 横线）的来源，此前用原壁纸故两条线全无。
    bg = _bg_layer(wall)
    SKIN_BG_CACHE['mix'] = bg      # 供 skin_render 自定义路径作内容区底
    f = bg * (1.0 - alpha[..., None]) + d01 * alpha[..., None]
    _white_recompose(f, d01, bg, (98, 126, 0, 34), (98, 126, 34, 37))
    # tab 块不在虚拟帧重组（d01 选中块比带底更暗，白块 α 分解不出）——
    # 由 _skin_tab_band 从原程序 05 帧学习块样式并重组到当前壁纸。
    # 4) 窗口 1px 外框线：原程序是皮肤的固定暗色（05 帧逐行恒为 [175,113,130]，
    #    不随壁纸纹理变化），13 张皮肤统计 ≈ 壁纸均色×0.55（G/B 通道稳定
    #    0.53~0.68）。此前沿用 d01 的青蓝框线，在深/暖色壁纸上显成一条
    #    突兀的「左右残淡线条」（用户反馈）。
    edge = np.clip(wall.reshape(-1, 3).mean(axis=0) * 0.55, 0, 255)
    f[:, 0] = edge
    f[:, 254] = edge
    f[0, :] = edge
    f[795, :] = edge
    fr = Image.fromarray(np.round(f).clip(0, 255).astype('uint8'))
    SKIN_BG_CACHE['fr'] = fr
    return fr


def skin_frame_image(i=None):
    """当前皮肤的原程序实拍整帧（255x796）；无实拍帧（自定义壁纸）返回 None。"""
    if i is None:
        i = SKIN_INDEX
    if i < 0:
        return None
    if i in SKIN_FRAME_CACHE:
        return SKIN_FRAME_CACHE[i]
    p = os.path.join(SKIN_FRAME_DIR, '%02d.png' % i)
    if not os.path.exists(p):
        # 2026-12-22：内置 2027 新春皮肤（index 14）的整帧随程序内嵌，
        # 无磁盘实拍帧时从 spring_skin_asset 释放并加载。
        if i == 14:
            try:
                import spring_skin_asset
                fp = spring_skin_asset.frame()
                if fp and os.path.isfile(fp):
                    im = Image.open(fp).convert('RGB')
                    SKIN_FRAME_CACHE[i] = im
                    return im
            except Exception:
                pass
        return None
    im = Image.open(p).convert('RGB')
    SKIN_FRAME_CACHE[i] = im
    return im


def apply_skin(canvas, wallpaper=None):
    """换肤（原程序行为 2026-10-31 PrintWindow 逐皮肤实拍坐实）：壁纸铺满整窗。

    wallpaper=None 用当前自定义壁纸（skin_bg_image）；custom_skin_frame 传
    淡化后的壁纸（原程序观感：壁纸约 18% 叠在浅底上）。

    原程序换肤 = 壁纸缩放铺满整个窗口 255x796——标题栏/工具栏/侧栏/tab带/
    内容区/底栏全部透出壁纸；只有前景元素（彩色图标、文字、白色搜索框、
    窗口按钮、底栏卡通角色）浮在壁纸上。旧实现只铺内容区 220x664 是错的。

    实现：把默认整帧中「背景色族」像素替换为对应位置的壁纸像素，
    前景（不属于背景色族）原样保留。无皮肤时不动。"""
    im = skin_bg_image() if wallpaper is None else wallpaper
    if im is None:
        return False
    if im.size != (W, H):        # 防御：壁纸必须与窗口同尺寸
        im = im.resize((W, H), Image.LANCZOS)
    import numpy as np
    arr = np.array(canvas.convert('RGB'), dtype=np.uint8)
    wall = np.array(im, dtype=np.uint8)
    r, g, b = (arr[:, :, 0].astype(int), arr[:, :, 1].astype(int),
               arr[:, :, 2].astype(int))
    # 青蓝外框族：标题栏 (85,172,189)、工具栏 (89,177,189)、侧栏 (94,182,192)
    # 及其渐变暗部 (50,144,163)、tab 带 (101,193,215)
    teal = ((r >= 40) & (r <= 118) &
            (g >= 118) & (g <= 208) &
            (b >= 148) & (b <= 226) &
            (b >= g - 16) & (g >= r + 28))
    # 内容区浅青蓝 (191,226,230) 系
    # b>=g-8：原程序帧右缘 x253 有 [177,213,210] 一列浅青（b=g-3），旧门槛
    # b>=g-2 盖不住 → 自定义壁纸下右缘残留 1px 青色竖线（用户截图坐实）
    pale = ((r >= 148) & (r <= 218) &
            (g >= 198) & (g <= 246) &
            (b >= 208) & (b <= 252) &
            (b >= g - 8) & (g >= r))
    # 深色 1px 边框 (19,95,116) 系
    border = ((r >= 5) & (r <= 48) &
              (g >= 72) & (g <= 132) &
              (b >= 92) & (b <= 152))
    bg = teal | pale | border
    arr[bg] = wall[bg]
    canvas.paste(Image.fromarray(arr, 'RGB'), (0, 0))
    return True


# ------------- 换肤（原程序实拍帧合成，2026-10-31 PrintWindow 取证方案）-------------
# 原程序换肤=整窗换肤：壁纸淡化铺满全窗（外框同变）、图标/文字/搜索框等前景不变。
# 合成策略：以 real 帧（按分类/tab 选对、结构逐像素正确）为基底，把
# 「背景色族 ∩ 实拍帧壁纸处」替换为实拍帧同位置像素；实拍帧前景在背景中
# 的残留（图标/选中块）用行内插值修补为壁纸；最后重建 tab 带选中块。
_SKIN_BLEND_CACHE = {}
# 2026-11-01 卡顿专项：此缓存原先无上限。预热一轮塞 27 项、每换一张自定义
# 壁纸再按 (skin,fn,cat,tab,token) 生成一批，长时间只增不减 → 内存持续涨、
# GC 压力回灌到主线程。加上限（一张 255x796 RGB ≈ 0.6MB，64 项 ≈ 38MB）。
_SKIN_BLEND_MAX = 64

# ---------------- 合成结果磁盘持久缓存（2026-11-02 启动/切页提速） ----------------
# 每个 (skin, fn, cat, tab) 首次合成 0.2~1.3s（_relax_laplace/_diffusion_fill），
# 重启后全部重来 → 「第一次启动慢、切页也慢」。把合成结果按 key 无损存盘
# （PNG ~100KB/张，上限 400 张 ≈ 60MB），重启后直接命中：启动首帧与切页
# 都是毫秒级。key 里带素材 mtime，资源更新自动失效。
_SKINDISK_DIR = os.path.join(
    os.environ.get('LOCALAPPDATA') or os.path.expanduser('~'),
    'DesktopManager', 'cache', 'skin')
_SKINDISK_MAX = 400
_SKINDISK_VER = {}       # (skin, fn) -> 素材版本串（mtime 指纹，进程内缓存）


def _skindisk_ver(skin, fn):
    """参与 key 的素材指纹：皮肤实拍帧 + 分类 real 帧的 mtime。"""
    k = (skin, fn)
    if k in _SKINDISK_VER:
        return _SKINDISK_VER[k]
    # ★ 2026-11-06 第 4 轮：撤掉 7px 大圆角、恢复原版整条带，
    #   必须 bump 版本号让「圆角卡片版」的持久 PNG 全部失效，
    #   否则重启后仍命中旧帧，表现为「改了没生效」。
    # 2026-11-08：侧栏 6 个固定图标换成青蓝磁贴，必须让持久 PNG 全部失效，
    # 否则重启后仍命中「旧原程序图标」的缓存帧，表现为改了没生效。
    # 2026-11-08 19:06：底栏设置齿轮换成青蓝磁贴（去掉白描边）。
    # 2026-11-08 20:40：底栏整排改为 28px 统一尺寸 + 8px 间隙、吸附左侧。
    # 这些图标资源都不在下面的 mtime 指纹里，改版必须 bump，否则磁盘皮肤
    # 缓存仍吐旧布局，表现为「改了没生效」。
    # ★ 2026-12-22 11:25：顶部竖线抹除补丁进包，必须让磁盘持久合成帧
    #   （旧帧里烙着挂绳与平铺竖带）全部失效，否则重启后仍命中旧 PNG。
    parts = ['v8-spring-no-vertical-lines-20261222']
    for p in (os.path.join(SKIN_FRAME_DIR, '%02d.png' % skin),
              os.path.join(ASSETS_REAL, fn + '.png')):
        try:
            parts.append(str(os.path.getmtime(p)))
        except OSError:
            parts.append('-')
    v = '|'.join(parts)
    _SKINDISK_VER[k] = v
    return v


def _skindisk_key(skin, fn, cat, tab, order=None):
    import hashlib
    if order is None:
        try:
            import nn_data as _nd
            order = (tuple(_nd.tabs_of(cat)),
                     tuple(c['name'] for c in _nd.CATS))
        except Exception:
            order = ()
    raw = '%s\x00%s' % (_skindisk_ver(skin, fn),
                        '\x00'.join(map(str, (skin, fn, cat, tab,
                                              _bg_token(skin), order))))
    return hashlib.md5(raw.encode('utf-8')).hexdigest()


def _skindisk_load(key):
    p = os.path.join(_SKINDISK_DIR, key + '.png')
    try:
        if os.path.isfile(p):
            im = Image.open(p)
            im.load()
            return im.convert('RGBA')
    except Exception:
        pass
    return None


def _skindisk_save(key, im):
    try:
        os.makedirs(_SKINDISK_DIR, exist_ok=True)
        p = os.path.join(_SKINDISK_DIR, key + '.png')
        tmp = '%s.tmp%d' % (p, os.getpid())
        im.convert('RGBA').save(tmp, 'PNG')
        os.replace(tmp, p)
        files = [os.path.join(_SKINDISK_DIR, f)
                 for f in os.listdir(_SKINDISK_DIR)
                 if f.endswith('.png')]
        if len(files) > _SKINDISK_MAX:
            for f in sorted(files, key=os.path.getmtime)[:-_SKINDISK_MAX]:
                try:
                    os.remove(f)
                except OSError:
                    pass
    except Exception:
        pass

# 2026-10-31 性能优化：换肤切换慢的三个来源——旧壁纸层 wall_old 的 Laplace
# 扩散（大洞帧 250 次迭代可达 6s+）、fr 前景掩膜 _fgpx 的 5x5 中位数滤波
# （0.3s/次）、合成结果本身。wall_old 只依赖 real 帧（fn，与皮肤无关），
# 按 fn 缓存后切皮肤不再重算；_fgpx 只依赖 fr（即皮肤号），按皮肤号缓存。
_WALL_OLD_CACHE = {}     # fn -> float64 旧壁纸层（LRU，见 _wall_old_of）
_WALL_OLD_MAX = 8
# 细层抹平迭代次数。原为硬编码 32；实测 10/16/20/24 次都会在壁纸区残留
# 最高 52~81 色阶的接缝（早期停止的容差骗不过肉眼），只有 32 次与旧版
# 逐像素一致（差 0~1，浮点舍入）→ 保持 32，不拿画质换速度。
_FINE_ITERS = 32
_WALLIMG_CACHE = {}      # (skin, 占用行, 壁纸token) -> 纯壁纸层
_WALLIMG_MAX = 6
_FGPX_CACHE = {}         # SKIN_INDEX -> bool 前景掩膜（LRU）
_FGPX_MAX = 16
_TAB_SPANS_CACHE = None


def _tab_spans(cat):
    """原程序各分类的 tab span（assets_real/_tab_spans.json：[[x0,w],...]）。"""
    global _TAB_SPANS_CACHE
    if _TAB_SPANS_CACHE is None:
        try:
            with open(os.path.join(HERE, 'assets_real', '_tab_spans.json'),
                      encoding='utf-8') as f:
                _TAB_SPANS_CACHE = json.load(f)
        except Exception:
            _TAB_SPANS_CACHE = {}
    return _TAB_SPANS_CACHE.get(cat)


def _bg_family_arr(a):
    """默认帧背景色族（青蓝外框/浅青蓝内容/深色边框）。"""
    import numpy as np
    r, g, b = a[..., 0].astype(int), a[..., 1].astype(int), a[..., 2].astype(int)
    teal = ((r >= 40) & (r <= 118) & (g >= 118) & (g <= 208) &
            (b >= 148) & (b <= 226) & (b >= g - 16) & (g >= r + 28))
    pale = ((r >= 148) & (r <= 218) & (g >= 198) & (g <= 246) &
            (b >= 208) & (b <= 252) & (b >= g - 2) & (g >= r))
    border = ((r >= 5) & (r <= 48) & (g >= 72) & (g <= 132) &
              (b >= 92) & (b <= 152))
    return teal | pale | border


def _local_fg(arr, thr=30):
    """局部对比度前景检测：与 5x5 中位数差值 > thr 视为前景（图标/文字）。
    壁纸平滑，中位数滤波后基本不变，前景（笔画/边缘）会被检出。"""
    import numpy as np
    H, W, _ = arr.shape
    pad = np.pad(arr.astype(float), ((2, 2), (2, 2), (0, 0)), mode='edge')
    stack = np.stack([pad[y:y + H, x:x + W]
                      for y in range(5) for x in range(5)])
    med = np.median(stack, axis=0)
    return np.abs(arr - med).sum(axis=2) > thr


def _dilate(m, r=2):
    import numpy as np
    out = m.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            out |= np.roll(np.roll(m, dy, 0), dx, 1)
    return out


def _relax_laplace(a, mask, n, tol=0.04):
    """Jacobi 松弛：洞像素 = 4 邻域均值（带早停）。

    2026-11-02 提速版：只在洞的包围盒内做切片运算，不再对整幅帧做 4 次
    np.roll。旧版每次迭代要复制 4 份 ~3.5MB 的数组，300 次迭代光内存搬运
    就是 GB 级——这是「切分类 / 切皮肤卡顿」的主因。
    切片版复用同一块内存，对洞内像素而言迭代序列完全相同，画面不变。
    """
    import numpy as np
    ys, xs = np.where(mask)
    if len(ys) == 0:
        return
    y0, y1 = max(0, ys.min() - 1), min(a.shape[0], ys.max() + 2)
    x0, x1 = max(0, xs.min() - 1), min(a.shape[1], xs.max() + 2)
    if y1 - y0 < 3 or x1 - x0 < 3:
        return
    sub = a[y0:y1, x0:x1]                    # view
    m = mask[y0:y1, x0:x1][1:-1, 1:-1]       # view
    if not m.any():
        return
    mid = sub[1:-1, 1:-1]                    # view，就地写回 a
    for i in range(n):
        avg = (sub[:-2, 1:-1] + sub[2:, 1:-1] +
               sub[1:-1, :-2] + sub[1:-1, 2:]) * 0.25
        d = avg - mid
        mid[m] += d[m]
        if i % 4 == 3 and np.abs(d[m]).max() < tol:
            break


def _shrink_hole(a, mask):
    """2x 降采样（多重网格用）：非洞像素取均值；块内多数为洞则标洞。"""
    import numpy as np
    H, W = mask.shape
    if H % 2:
        a = np.vstack([a, a[-1:]]); mask = np.vstack([mask, mask[-1:]]); H += 1
    if W % 2:
        a = np.hstack([a, a[:, -1:]]); mask = np.hstack([mask, mask[:, -1:]]); W += 1
    nh = (~mask).reshape(H // 2, 2, W // 2, 2)
    cnt = nh.sum(axis=(1, 3))                     # 块内非洞像素数 0..4
    vals = a.reshape(H // 2, 2, W // 2, 2, 3)
    s = (vals * nh[..., None]).sum(axis=(1, 3))
    mean_all = vals.mean(axis=(1, 3))
    out = np.where(cnt[..., None] > 0, s / np.maximum(cnt[..., None], 1), mean_all)
    return out.astype(np.float32), cnt < 2


def _grow_hole(coarse, shape):
    """粗层解上采样回细层（repeat + 一次 4 邻域平滑 ≈ 双线性）。"""
    import numpy as np
    H, W = shape[:2]
    up = np.repeat(np.repeat(coarse, 2, 0), 2, 1)[:H, :W].astype(np.float64)
    return (0.5 * up + 0.125 * (np.roll(up, 1, 0) + np.roll(up, -1, 0) +
                                np.roll(up, 1, 1) + np.roll(up, -1, 1)))


def _diffusion_fill(img, holes, iters=250):
    """对 holes 像素做 Laplace 扩散填充（消除水平插值条纹）。

    img: HxWx3 float 数组（原地修改）；holes: bool 掩膜。

    2026-10-31 性能版（cascadic 多重网格）：原实现在洞的包围盒里做 iters 次
    全分辨率 Jacobi 松弛，收敛速率 O(1/N^2)，250~300 次需 1.8~6.4 s（换肤
    切换肉眼可见卡顿）。新版先把洞区域逐级 2x 降采样（面积 /4），在最粗层
    用同样的松弛迭代（粗层一次迭代的传播距离 = 细层 2 倍、代价仅 1/4），
    再逐级上采样 + 少量松弛抹平插值高频。收敛到同一个离散调和解，
    实测与旧版逐像素差 <=2、耗时降约 10 倍。
    设 NN_NOMG=1 可回退旧的单层迭代（排查用）。"""
    import numpy as np
    if not holes.any():
        return
    ys, xs = np.where(holes)
    y0, y1 = max(0, ys.min() - 4), min(img.shape[0], ys.max() + 5)
    x0, x1 = max(0, xs.min() - 4), min(img.shape[1], xs.max() + 5)
    sub = img[y0:y1, x0:x1]
    m = holes[y0:y1, x0:x1]
    if os.environ.get('NN_NOMG') or int(m.sum()) < 2000:
        # 小洞：直接单层迭代（开销低于多网格搭建成本）
        _relax_laplace(sub, m, iters)
        return
    chain = [(sub, m)]
    while len(chain) < 5 and min(chain[-1][1].shape) > 10:
        a2, m2 = _shrink_hole(chain[-1][0], chain[-1][1])
        if not m2.any():
            break
        chain.append((a2, m2))
    cur, cm = chain[-1]
    if cm.any():
        _relax_laplace(cur, cm, iters)          # 最粗层：充分收敛（成本极低）
    for lvl in range(len(chain) - 2, -1, -1):
        fi, fm = chain[lvl]
        up = _grow_hole(cur, fi.shape)
        fi[fm] = up[fm]
        _relax_laplace(fi, fm, _FINE_ITERS)     # 细层：抹平上采样高频
        cur, cm = fi, fm


def _inpaint_rows(out, frx, need, wall):
    """need 像素用 frx 同行的壁纸锚点做水平线性插值修补。"""
    import numpy as np
    H, W = need.shape
    for y in range(H):
        xs = np.where(need[y])[0]
        if len(xs) == 0:
            continue
        segs = np.split(xs, np.where(np.diff(xs) > 1)[0] + 1)
        for seg in segs:
            lx = seg[0] - 1
            while lx >= 0 and not wall[y, lx]:
                lx -= 1
            rx = seg[-1] + 1
            while rx < W and not wall[y, rx]:
                rx += 1
            if lx >= 0 and rx < W:
                t = (seg - lx) / float(rx - lx)
                out[y, seg] = (frx[y, lx] * (1 - t[:, None]) +
                               frx[y, rx] * t[:, None]).astype(np.int64)
            elif lx >= 0:
                out[y, seg] = frx[y, lx]
            elif rx < W:
                out[y, seg] = frx[y, rx]


# ★ 2026-11-06 第 4 轮：第 3 轮「7px 独立圆角卡片」被用户否决。
#   原程序 / 原程序原版（assets_real/tab_band_ox.png 原程序 逐像素 像素）是
#   **连成一整条的扁平青蓝直角带**：三个块直角、块间 1px 亮缝、
#   上下细线、右侧浅色区与绿+，是一个整体而不是三个浮起的按钮。
#   这里完整恢复 逐像素 原版整条带，只在**整条带最外圈的四个角**削
#   2px 极轻微圆角：块面 / 文字 / 1px 亮缝 / 上下细线一律不动，
#   不产生白缝、不把整条带切碎。
BAND_CORNER_RADIUS = 3


def _tab_band_box(img):
    """整条标签带（含上下细线）在画布上的矩形；宽窗时横跨全宽。"""
    W = img.size[0]
    return (0 if W > 255 else 34, 92, W, 127)


def _soft_band_corners(out_img, box, radius=BAND_CORNER_RADIUS):
    """只削整条带最外圈的四个角（默认 2px，4x 超采样抗锯齿）。

    削掉的角像素与「带外相邻行同列像素」混合：上角取 y0-1 行、
    下角取 y1 行，因此沿用该处本来的框线/壁纸颜色，不引入白缝、
    不新增配色；带内其它像素逐字节保持不变。
    """
    x0, y0, x1, y1 = box
    W, H = out_img.size
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(W, x1), min(H, y1)
    w, h = x1 - x0, y1 - y0
    if w < 8 or h < 8:
        return
    S = 4
    m = Image.new('L', (w * S, h * S), 0)
    ImageDraw.Draw(m).rounded_rectangle(
        [0, 0, w * S - 1, h * S - 1], radius=radius * S, fill=255)
    alpha = m.resize((w, h), Image.LANCZOS).load()
    px = out_img.load()
    edge = radius + 2
    cols = list(range(0, min(edge, w))) + list(range(max(edge, w - edge), w))
    rows = list(range(0, min(edge, h))) + list(range(max(edge, h - edge), h))
    for j in rows:
        src_y = max(0, min(H - 1, (y0 - 1) if j < h // 2 else y1))
        for i in cols:
            a = alpha[i, j] / 255.0
            if a >= 1.0:
                continue
            gx, gy = x0 + i, y0 + j
            cb, co = px[gx, gy], px[gx, src_y]
            if not isinstance(cb, tuple) or not isinstance(co, tuple):
                return
            px[gx, gy] = tuple(int(round(b * a + o * (1 - a)))
                               for b, o in zip(cb, co))


_OX_TAB_BAND_CACHE = None
_OX_BAND_PROBE = False


def _paste_ox_tab_band(out_img, size=None):
    """默认皮肤「软件/常用」：直接贴内置 tab 带像素。

    2026-11-05 用户红框对比坐实：旧逻辑用 PIL 绘制块+文字+缩放模板，
    会在「桌面软件」右侧留下多余青色块、字体与原版不一致（看得见的覆盖），
    而点击热区仍是原程序几何。按用户要求「不绘制」，改为 逐像素 贴原版像素。

    2026-11-05 19:40 二次修正（用户：「这一行的背景和原程序不一样，有溢出」）：
      资源改为从 原版窗口 y84..124 / x34..255 精确裁出（221x40），
      包含搜索框下沿灰边、深青细带、三个块、右侧浅色区、绿+、底线、
      内容区浅色首行；贴到 (34,91)。Δy=7 由两窗口搜索框灰边
      原程序 y84 / YlanDM y91 实测得出。旧资源只裁 y87..125 且贴到 y94，
      少了上方灰边+横带、下方浅色收尾，导致右侧/下方多出深青色「溢出」。
    """
    global _OX_TAB_BAND_CACHE
    if _OX_TAB_BAND_CACHE is None:
        # 2026-11-05 20:20：必须走 asset()（原程序帧用的同一条已验证通道）。
        # 旧版自己拼 os.path.join(HERE, ...) 在冻编环境里可能落空，异常被
        # try/except 吞掉后函数静默返回 False —— 这正是「改了但没生效」的元凶。
        im = asset('tab_band_ox.png')
        try:
            _OX_TAB_BAND_CACHE = im.convert('RGB') if im is not None else False
        except Exception:
            _OX_TAB_BAND_CACHE = False
    band = _OX_TAB_BAND_CACHE
    # 一次性探针：确认冻编运行时确实走到这里、资源确实加载成功。
    # 只写一次，不产生逐帧 IO；排查完可保留（内容是纯诊断文本）。
    global _OX_BAND_PROBE
    if not _OX_BAND_PROBE:
        _OX_BAND_PROBE = True
        try:
            import tempfile
            with open(os.path.join(tempfile.gettempdir(),
                                   'ylandm_oxband_probe.txt'), 'w') as _f:
                _f.write('band=%s size=%s mode=%s\n' %
                         (None if band is False else band.size,
                          size, out_img.mode))
        except Exception:
            pass
    if not band or band.size != (221, 40):
        return False
    if size and tuple(size) != (255, 796):
        # 窗口被拖大：绝不整块缩放（会把 原版标签文字横向拉变形、右侧溢出，
        # 用户 2026-11-05 明确指认过）。改为按 reframe 同一套分带规则重排：
        # 先把 原版像素贴回「标准 255 宽」的 y91..131 条带，再逐行水平重排
        # 到 W —— 左段标签块 逐像素 原样、右缘 ◄►/绿+ 贴右、中间平铺该带纹理。
        W = max(255, int(size[0]))
        std = Image.new('RGB', (255, 40))
        try:
            # 各带左段宽都 > 34，故当前帧 x0..34 本就是未被重排的原版像素
            std.paste(out_img.crop((0, 91, 255, 131)).convert('RGB'), (0, 0))
        except Exception:
            pass
        std.paste(band, (34, 0))          # x34..255 换成 原版像素
        wide = Image.new('RGB', (W, 40))
        # 标签带逐行平铺时，x218..222 的 4px 里有些行只含一小段深色
        # （标签块下沿细线），直接平铺会变成一排虚线；整块换成固定浅色
        # 又会把那条横线弄断。这里让每个平铺单元「行内取中位色」：
        # 横向均匀无虚线，纵向仍逐行保留渐变与连续底线。
        _b0, _b1, _lw, tmx0, tmx1, _rw = frame_band_for_y(110)
        for j in range(40):
            tile = None
            if 98 <= 91 + j < 130:
                px = list(std.crop((tmx0, j, tmx1, j + 1)).getdata())
                col = tuple(sorted(p[c] for p in px)[len(px) // 2]
                            for c in range(3))
                tile = Image.new('RGB', (tmx1 - tmx0, 1), col)
            wide.paste(reframe_strip_x(std.crop((0, j, 255, j + 1)),
                                       91 + j, W, tile_row=tile), (0, j))
        b = wide
        x0, y0 = 0, 91
    else:
        b, x0, y0 = band, 34, 91
    if out_img.mode == 'RGBA':
        out_img.paste(b.convert('RGBA'), (x0, y0))
    else:
        out_img.paste(b, (x0, y0))
    # ★ 第 4 轮：整条带 逐像素 原样贴回（直角块、1px 亮缝、上下细线全部保留），
    #   只在整条带最外圈四角削 2px 极轻微圆角，不留白缝、不切成独立按钮。
    try:
        _soft_band_corners(out_img, _tab_band_box(out_img))
    except Exception:
        pass
    return True


def _frame_main_rgb(im):
    """整帧主色（与 skin_follow.main_rgb 同口径）：缩到 64px 后取中等亮度
    像素均值。用于「换肤统一展示」的色偏基准，不依赖全局 SKIN_INDEX。"""
    try:
        from PIL import Image
        src = im.convert('RGB')
        src.thumbnail((64, 64))
        px = list(src.getdata())
        cand = [q for q in px if 35 < sum(q) / 3.0 < 220] or px
        n = len(cand)
        if not n:
            return None
        return (sum(q[0] for q in cand) // n,
                sum(q[1] for q in cand) // n,
                sum(q[2] for q in cand) // n)
    except Exception:
        return None


def _skin_tab_tint(frx_img, skin=None):
    """换肤统一展示（build410）：标签块跟随当前皮肤色系。

    ★ 病根：原程序换肤只换壁纸，标签栏是软件自绘的**固定青蓝**，于是
      `_skin_tab_band` 从任何皮肤实拍帧裁出的块模板都是同一个青蓝
      (101,193,215)——实测 0/1/2/4/7/13 六皮肤标签栏色差 **0**，换到
      纯黑皮肤 13 时顶栏/侧栏/底栏全黑，唯独标签栏还是一块青蓝，
      就是用户说的「更换皮肤没有统一展示」。
    ★ 修法：直接从**当前皮肤实拍帧**采样主色，与默认皮肤帧(00.png)主色
      求差，把差值整体加到块面（保持原程序块的明暗/渐变关系，只做色系迁移）。
      取色只依赖传入的 frx_img，不读全局 SKIN_INDEX —— 预热线程显式传
      skin 号却不该改全局时也不会串色。
    ★ 默认皮肤：frx 就是 00.png，色差恒为 0 → 返回 None，走原 逐像素
      像素逻辑，逐像素零变化（长期铁律）。关闭跟随同样返回 None。
    """
    try:
        import skin_follow
        if not skin_follow.enabled():
            return None
        base_im = skin_frame_image(0)
        cur = _frame_main_rgb(frx_img)
        base = _frame_main_rgb(base_im) if base_im is not None else None
        if not cur or not base:
            return None
        delta = (cur[0] - base[0], cur[1] - base[1], cur[2] - base[2])
        # 默认皮肤（同一张帧）或色差可忽略：保持原像素，不做任何迁移
        if max(abs(v) for v in delta) < 6:
            return None
        return delta
    except Exception:
        return None


def _skin_tab_band(out_img, frx_img, cat, tab, skin=None):
    """换肤态 tab 带（可滚动模型，2026-10-31 原程序实测）：
    - 背景已由 skin_render 逐列铺壁纸；本函数画块 + 文字 + 块间亮缝；
    - 块样式取自实拍帧 offset0（第一格=选中 42px、第二格=未选中 77px），
      目标块宽 ≠ 模板宽时 LANCZOS 缩放，被窗口截断时裁剪不缩放；
    - ◄►/绿+ 在 x202 右侧，skin_render 未擦，保持实拍帧原样。"""
    import numpy as np
    import nn_data
    if skin is None:
        skin = SKIN_INDEX
    tabs = nn_data.tabs_of(cat)
    if tab not in tabs:
        return
    y0, y1 = 99, 129
    fr_arr = np.array(frx_img.convert('RGB'))

    def _strip(block):
        """去字。2026-11-02 15:40 修正：原程序块面是**纯色无渐变**（选中块面恒
        (115,203,236)、未选块面恒 (145,233,255)，竖直逐行采样坐实），旧版
        「上下边缘行插值」的下行取到块底过渡带（y124+ 已混入带底色），画出
        假的渐白下摆——与原程序抓帧逐像素对比选中块 y108 起 +12..+39 偏白。
        改为：字区 y5..h-6 用块面众数色填充（面色占比>55% 时），
        近纯色判定不满足（异形皮肤）再退回旧插值。"""
        h, w = block.shape[:2]
        flat = block[5:h - 6].reshape(-1, 3)
        q = (flat // 8).astype(np.int64)
        keys, cnt = np.unique(q[:, 0] * 1024 + q[:, 1] * 32 + q[:, 2],
                              return_counts=True)
        k = keys[cnt.argmax()]
        face = np.array([k >> 10, (k >> 5) & 31, k & 31], dtype=float) * 8 + 4
        if (np.abs(flat - face).sum(axis=1) < 24).mean() > 0.55:
            block[5:h - 6] = face
            return block
        top = block[2:5].mean(axis=0)
        bot = block[h - 4:h - 1].mean(axis=0)
        for i in range(5, h - 4):
            t = (i - 4) / float(h - 8)
            block[i] = top * (1 - t) + bot * t
        return block

    sel_tpl = _strip(np.array(frx_img.crop((35, y0, 77, y1))).astype(float))
    untpl_raw = np.array(frx_img.crop((78, y0, 155, y1))).astype(float)
    untpl = _strip(untpl_raw.copy())
    sel_txt = un_txt = None
    # ★ build410 换肤统一展示：内置皮肤（非默认）把标签块从「固定青蓝」
    #   迁移到当前皮肤色系。默认皮肤 / 关闭跟随 / 自定义壁纸分支返回
    #   None，走下面原有逻辑，逐像素零变化。
    _tab_dv = _skin_tab_tint(frx_img, skin) if (skin is not None and skin >= 1) else None
    if skin is not None and skin < 0:
        # 自定义壁纸：tab 块样式从原程序 05 帧实测规律生成（逐皮肤统计）——
        #   选中块 ≈ 壁纸原色（几乎无块）+ 白字；未选块 = 壁纸白化 0.39 +
        #   深字（壁纸×0.75，跟随壁纸色调）。d01 的选中块比带底更暗，
        #   α 分解不适用，直接按规律构造均匀色块。
        wref = np.median(np.array(
            frx_img.crop((35, 94, 238, 97))).astype(float).reshape(-1, 3),
            axis=0)
        sel_face = np.clip(wref * 0.98, 0, 255)
        un_face = np.clip(wref * 0.61 + 255.0 * 0.39, 0, 255)
        sel_tpl = np.tile(sel_face, (y1 - y0, 77 - 35, 1))
        untpl = np.tile(un_face, (y1 - y0, 155 - 78, 1))
        sel_txt = (255, 255, 255)
        un_txt = tuple(int(v) for v in np.clip(wref * 0.75, 0, 255))
    # ★ build410：把「固定青蓝块」整体迁移到当前皮肤色系。整块（含上下
    #   边缘渐变）一起加色偏，避免出现「中间变了、上下边还是青蓝」的两截；
    #   块间 1px 亮缝同步迁移；文字色按迁移后块面亮度自动选白字/深字，
    #   保证纯黑皮肤(13)与米色皮肤(7)下都可读。默认皮肤不进本分支。
    if _tab_dv is not None:
        _dv = np.array(_tab_dv, dtype=float)
        for _b in (sel_tpl, untpl):
            _b[...] = np.clip(_b + _dv, 0, 255)
        fr_arr = np.clip(fr_arr.astype(float) + _dv, 0, 255).astype(np.uint8)

        def _ink(block):
            face = np.median(
                block[5:block.shape[0] - 6].reshape(-1, 3), axis=0)
            lum = 0.299 * face[0] + 0.587 * face[1] + 0.114 * face[2]
            return ((255, 255, 255) if lum < 150 else (28, 58, 72))

        sel_txt = _ink(sel_tpl)
        un_txt = _ink(untpl)
    # 未选中块文字色：内置皮肤从**原始模板**（未 strip）暗像素取——
    #   2026-11-02 修复：strip 后模板字区已被浅色渐变重建，暗像素取到的是
    #   块面浅色 → 未选中标签画出近白文字，浅色皮肤下白字浅底不可读
    #   （0 号蓝天雪山皮肤用户截图坐实）。原始模板的暗像素才是真文字色。
    flat = untpl_raw.reshape(-1, 3)
    dark = flat[flat.sum(axis=1).argsort()[:max(1, len(flat) // 20)]]
    if un_txt is None:
        txt_col = tuple(int(v) for v in dark.mean(axis=0))
    else:
        txt_col = un_txt

    vis = tab_layout(tabs, cat=cat, tab=tab)
    d = ImageDraw.Draw(out_img)
    f = font('msyh', 12)
    for bi, (name, vx, vw, fw) in enumerate(vis):
        tpl = sel_tpl if name == tab else untpl
        if vw < fw:                       # 窗口截断：模板裁前 vw 列，不缩放
            if tpl.shape[1] != fw:        # 先缩到完整宽再裁
                tpl = np.array(Image.fromarray(tpl.astype(np.uint8)).resize(
                    (fw, y1 - y0), Image.LANCZOS)).astype(float)
            blk = tpl[:, :vw]
        else:                             # 整块可见：模板缩放到块宽
            blk = np.array(Image.fromarray(tpl.astype(np.uint8)).resize(
                (vw, y1 - y0), Image.LANCZOS)).astype(float)
        out_img.paste(Image.fromarray(blk.astype('uint8')), (vx, y0))
        if bi:                            # 块间 1px 亮缝（实拍帧 x77 缝列）
            out_img.paste(Image.fromarray(fr_arr[99:129, 77:78]), (vx - 1, y0))
        if name == tab:
            col = sel_txt if sel_txt else (255, 255, 255)
        else:
            col = txt_col
        tw = d.textlength(name, font=f)
        if tw <= vw - 8:
            d.text((vx + (vw - tw) / 2, y0 + 6), name, font=f, fill=col)
        else:
            # 超宽/截断：RGBA 层画字后裁到可见宽（原程序「可执行文…」样式）
            tmp = Image.new('RGBA', (int(tw) + 8, y1 - y0), (0, 0, 0, 0))
            ImageDraw.Draw(tmp).text((4, 6), name, font=f, fill=col + (255,))
            tmp = tmp.crop((0, 0, min(int(tw) + 8, vw), y1 - y0))
            out_img.paste(tmp, (vx, y0), tmp)
    # ★ 第 4 轮：整条带保持原版连续扁平形态，只削最外圈四角 2px。
    try:
        _soft_band_corners(out_img, _tab_band_box(out_img))
    except Exception:
        pass


_SOLID_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          'assets_real', '_solid')
# ★ 掩码由「14 张内置皮肤的合成结果」导出，一旦皮肤0..13 的合成逻辑或美术
#   素材变更，旧 npz 就是错的 → 版本号进文件名，变更时 bump 即可整体失效。
_SOLID_VERSION = '2026-11-01a'
_SOLID_CACHE = {}


def _solid_fg_mask(real_img, fn, cat, tab):
    """跨皮肤恒定的「不透明前景」掩码（全窗 HxW bool）。

    原程序换肤 = 壁纸铺满整窗 + 前景原样叠加（2026-10-31 原程序目录比对坐实），
    因此「14 张内置皮肤下颜色都不变」的像素必然是不透明前景，换成**任何**
    用户自定义壁纸时都必须保持同一颜色。

    为什么不能用颜色判据：图标内部的浅灰/浅蓝像素与半透明白卡（图标盘/格底）
    在默认壁纸下几乎无法区分——实测两者向白分解的 alpha 三通道离散度
    0.057 vs 0.074，完全重叠。此前自定义路径把 opaque 门槛从内置路径的
    adist>90 抬到 >150，导致 adist 90~150 的图标像素掉进「白卡分解」，
    壁纸从图标里透出来（雪山壁纸下 1848 个像素，100% 落在 unmix 分支，
    用户红框截图坐实）。

    结果按 fn 存盘 assets_real/_solid/<fn>.npz（随包发布）；缺失时现算一次。
    """
    import numpy as np
    key = fn or ('%s|%s' % (cat, tab))
    if key in _SOLID_CACHE:
        return _SOLID_CACHE[key]
    fp = os.path.join(_SOLID_DIR, '%s.%s.npz' % (key, _SOLID_VERSION))
    if os.path.exists(fp):
        try:
            m = np.load(fp)['m'].copy()
            m[_card_slice()] = False      # 幽灵条目清洗：卡区不贴帧像素
            _SOLID_CACHE[key] = m
            return m
        except Exception:
            pass
    if cat is None or real_img is None:
        return None
    acc_max = acc_min = None
    for i in range(14):
        im = skin_render(real_img, fn, cat, tab, skin=i)
        a = np.array(im.convert('RGB')).astype(np.int16)
        if acc_max is None:
            acc_max, acc_min = a.copy(), a.copy()
        else:
            np.maximum(acc_max, a, out=acc_max)
            np.minimum(acc_min, a, out=acc_min)
    if acc_max is None:
        return None
    m = (acc_max - acc_min).max(axis=2) <= 2
    try:
        os.makedirs(_SOLID_DIR, exist_ok=True)
        np.savez_compressed(fp, m=m, ver=_SOLID_VERSION)
    except Exception:
        pass
    m = m.copy()
    m[_card_slice()] = False          # 幽灵条目清洗
    _SOLID_CACHE[key] = m
    return m


def _wall_of_skin(fr, fg_fr, wall_anchor, skin, real_rows):
    """皮肤帧 → 「纯壁纸层」：擦掉本分类占用的条目格，再泊松扩散补成壁纸。

    2026-11-02：抽成函数并按 (皮肤号, 占用行, 壁纸token) 缓存。
    这段输出的**只**取决于皮肤帧与「哪些格被占用」，与格内是哪个软件、
    哪个文件毫无关系。原来它挂在 skin_render 的 key（含 cat/tab）下，
    于是每切一次分类就重算一次 300 次扩散 —— 实测单次 0.36s，
    占一次切分类总耗时 76%。缓存后同皮肤下来回切 6 个分类只算一次。
    """
    import numpy as np
    key = (skin, tuple(real_rows), _bg_token(skin))
    hit = _WALLIMG_CACHE.get(key)
    if hit is not None:
        return hit.copy()                    # 调用方会就地改写 out
    wallimg = fr.astype(float)
    # 右缘 x254 是 1px 深色窗口边框线（skin12 实测 [75,84,158]）：
    #   _diffusion_fill 的锚点含该列，擦除 fr 自带条目时暗色会被拖进格内
    #   （实测右列三道暗色涂抹痕）。填充前用 x253 浅色顶替，补完再恢复。
    _bd_y0, _bd_y1 = 126, 758
    _border_save = wallimg[_bd_y0:_bd_y1, 254].copy()
    wallimg[_bd_y0:_bd_y1, 254] = wallimg[_bd_y0:_bd_y1, 253]
    _inpaint_rows(wallimg, fr, fg_fr, wall_anchor)
    _diffusion_fill(wallimg, fg_fr, iters=300)
    wallimg[_bd_y0:_bd_y1, 254] = _border_save
    if os.environ.get('NN_DUMP_WALL'):
        np.save(os.environ['NN_DUMP_WALL'], wallimg)
    out = np.round(wallimg).astype(np.int64)
    if len(_WALLIMG_CACHE) >= _WALLIMG_MAX:
        _WALLIMG_CACHE.pop(next(iter(_WALLIMG_CACHE)))
    _WALLIMG_CACHE[key] = out
    return out.copy()


def skin_render(real_img, fn, cat, tab, skin=None, sel_override=None):
    """换肤态主窗合成（结果缓存）。real_img=按分类/tab 选对的原程序整帧。

    skin=None 时用当前 SKIN_INDEX；预热线程传显式 skin 号（避免改全局）。
    """
    import nn_data  # 顶层已导入，但本函数内另有同名 import 会造成局部遮蔽，统一在此引入
    if skin is None:
        skin = SKIN_INDEX
    frx = skin_frame_image(skin)
    if frx is None:
        # 自定义壁纸（skin=-1）：构造虚拟实拍帧，与原程序皮肤走同一套合成，
        # 图标盘/白卡/右缘/tab 带全部按换肤效果呈现（此前只做色族近似，
        # 残留严重，用户截图坐实）
        if skin < 0:
            frx = custom_skin_frame()
        if frx is None:
            return real_img
    # ★ 2026-11-06 修复「左移/右移分组无效」：标签/分类顺序必须进缓存指纹，
    # 否则重排后 (skin,fn,cat,tab) 不变 → 命中旧缓存 → 返回旧顺序标签带。
    try:
        _order_fp = (tuple(nn_data.tabs_of(cat)),
                     tuple(c['name'] for c in nn_data.CATS))
    except Exception:
        _order_fp = ()
    # ★ 2026-11-15 build107「◄► 完全无效、就是占位摆设」的真正根因：
    #   _render_key 已把 tab_off 并进指纹，但下游 skin_render 的**帧缓存**
    #   （内存 + 磁盘）key 里没有滚动档位。点箭头改了 _TAB_SCROLL 后确实触发
    #   重绘，却命中同一张旧帧直接返回 → 标签行纹丝不动，看着就是死按钮。
    #   档位必须同时进内存 key 与磁盘 dkey，重启后也不会读到旧档位的帧。
    try:
        _tab_off = tab_offset(cat, tab)
    except Exception:
        _tab_off = 0
    # ★ build411：便签面板在场时侧栏高亮改画到「便签」，必须进帧缓存指纹，
    #   否则同一 (skin,cat,tab) 命中旧帧、高亮卡不跟着变。
    key = (skin, fn, cat, tab, _bg_token(skin), _order_fp, _tab_off,
           sel_override)
    if key in _SKIN_BLEND_CACHE:
        return _SKIN_BLEND_CACHE[key]
    dkey = _skindisk_key(skin, fn, cat, tab,
                         order=(_order_fp, _tab_off,
                                sel_override))  # 磁盘持久缓存（含便签高亮态）
    d = _skindisk_load(dkey)
    if d is not None:
        _SKIN_BLEND_CACHE[key] = d
        return d
    # 实拍帧的原始上下文（原程序取证时主窗停在 软件/常用）：直接用实拍帧，
    # 像素级 逐像素（除品牌字），不走合成。
    # 2026-10-31 补充：04/05/10/11/13 五帧因原程序重启后停在其它分类，
    # 必须走合成路径（壁纸层 + tab 带重建），否则会带出异分类的标签行。
    if fn == 'live_real_software_changyong' and skin in _RAW_FRAME_OK:
        # 2026-11-02 15:30 原程序改版跟进：软件分类 3 tab（常用/可执行文件/桌面软件，
        # SendInput 逐标签点击 + 选中块像素量取坐实）。「应该用软件」已被原程序改名。
        # 旧实拍帧烙着旧布局（常用/应该用软件/可执行文件»» + ◄►按钮），直贴前重建：
        #   1) 擦掉旧 ◄► 段 x202..238（新布局 3 块总宽 183 ≤ 203，原程序已无按钮）
        #   2) 按新 tab 布局重画全部块（块样式取实拍帧自身，与合成路径同款）
        #   3) 绿+ x239..251 与右缘保持实拍帧原样
        out = frx.copy()
        import numpy as _np
        _arr = _np.array(out.convert('RGB'))
        _colbg = _arr[94:97, 202:239].mean(axis=0)
        _arr[94:132, 202:239] = _colbg[None, :, :].astype(_arr.dtype)
        out = Image.fromarray(_arr)
        # 默认皮肤「软件/常用」：贴 原版原程序 tab 带像素（逐像素），不用代码绘制。
        # ★ 2026-11-06 修复「左移/右移分组无效」：顺序被改动后 原版像素仍是
        #   旧顺序 → 屏幕不动。故仅当实时顺序仍是默认 3 项时才用 原程序 静态带，
        #   否则回落到 _tab_band_rebuild（按 tabs_of 实时重画，含绿+还原）。
        _canon_order = tuple(nn_data.tabs_of(cat)) == (
            '常用', '可执行文件', '桌面软件')
        if skin == 0 and cat == '软件' and tab == '常用' and _canon_order \
                and _paste_ox_tab_band(out):
            pass
        else:
            _tab_band_rebuild(out, frx, cat, tab, skin=skin)
        # ★ 侧栏 6 图标重建（2026-11-05 用户报「网址图标被覆盖但按钮还在」）：
        #   实拍帧只烙抓机当时的 5 个侧栏图标（y97..222，无网址），而点击热区
        #   是 6 分类几何（网址中心 y239）→ 网址「点得着却看不见」。直贴帧也
        #   统一重画侧栏图标带（与合成路径 _rebuild_sidebar 同一几何）。
        try:
            import numpy as _np2
            _sarr = _np2.array(out.convert('RGB')).astype(_np2.int64)
            _fr = _np2.array(frx.convert('RGB')).astype(_np2.int64)
            _rebuild_sidebar(_sarr, _fr, skin, cat, sel_override=sel_override)
            out = Image.fromarray(_sarr.astype(_np2.uint8))
        except Exception:
            pass
        _SKIN_BLEND_CACHE[key] = out
        _skindisk_save(dkey, out)
        return out
    import numpy as np
    real = np.array(real_img.convert('RGB')).astype(int)
    fr = np.array(frx.convert('RGB')).astype(int)
    d01 = np.array(asset('live_real_software_changyong').convert('RGB')).astype(int)
    wall = np.abs(fr - d01).sum(axis=2) > 40      # 实拍帧的壁纸处
    if not wall.any():
        _SKIN_BLEND_CACHE[key] = real_img          # 实拍帧=默认帧（如皮肤01）
        _skindisk_save(dkey, real_img)
        return real_img
    pbg = _bg_family_arr(real)
    # ★ 合成策略（2026-10-31 v3）：实拍帧与 real 帧的 标题栏/工具栏/搜索框/底栏
    #   前景完全相同（同一程序），这些区域**直接保留实拍帧**（壁纸色调 + 图标，
    #   与原程序换肤态一致）；只有 内容区图标 和 侧栏图标 两处因分类不同需要替换。
    # 1) 修补实拍帧的：内容区占用的网格单元格（图标盘平坦区局部对比度检不到，
    #    按单元格边缘密度判定占用）+ 侧栏图标带（分类数可能不同）。
    # 1) 修补实拍帧：内容区占用的网格单元格 + 侧栏图标带。
    #    ★ fr 的图标盘是原程序在换肤壁纸上绘制的半透明块（自带壁纸色调），
    #    real 同格也有条目时保留盘、只擦图标+文字（原程序换肤效果）；
    #    real 该行无条目（如空态分类）时整格擦除，否则盘残影（实测）。
    #    条目行判据：格内有暗色文字像素（s<300，条目行 88-694，纹理格 0），
    #    且自第一行起连续填充，遇首个空行即停（edge/strong 判据在樱花
    #    纹理壁纸上会误判，已弃用）。
    _fkey = (skin, _bg_token(skin))       # 自定义壁纸须带 token，见 _bg_token
    if _fkey in _FGPX_CACHE:
        _fgpx = _FGPX_CACHE[_fkey]        # 只依赖 fr（皮肤号+壁纸），跨分类复用
    else:
        _sat = fr.max(axis=2) - fr.min(axis=2)
        _dark = fr.sum(axis=2) < 300
        _fgpx = _dilate(_local_fg(fr), 2) | (_sat > 50) | _dark
        if len(_FGPX_CACHE) >= _FGPX_MAX:
            _FGPX_CACHE.pop(next(iter(_FGPX_CACHE)))
        _FGPX_CACHE[_fkey] = _fgpx

    def _item_rows(img):
        rows, cy = [], 130
        while cy < 745:
            hit = False
            for cx in (37, 146):
                blk = img[cy:cy + 36, cx:cx + 108]
                if (blk.sum(axis=2) < 300).sum() > 40:
                    hit = True
            if not hit:
                break
            rows.append(cy)
            cy += 41
        return rows

    real_rows = set(_item_rows(real))
    if skin < 0:
        # ★ 自定义壁纸路径（原程序模型 v7）：frx=虚拟实拍帧（custom_skin_frame
        #   构造：cover 壁纸铺满整窗 + 原程序学习前景 + 白块重组），头部/工具栏/
        #   侧栏/底栏前景已就位。内容区整片重铺纯壁纸（虚拟帧内容区的 d01
        #   旧条目 fg 不能用），当前分类条目由下方 v5/v6 差分贴回重建。
        _mix_arr = SKIN_BG_CACHE.get('mix')
        if _mix_arr is None:
            custom_skin_frame()
            _mix_arr = SKIN_BG_CACHE.get('mix')
        out = np.array(frx.convert('RGB')).astype(np.int64).copy()
        if _mix_arr is not None:
            out[132:754, 34:255] = _mix_arr[132:754, 34:255]
            out[132:754, 254] = fr[132:754, 254]   # 右缘框线（mix 铺满时抹掉）
    else:
        fg_fr = np.zeros(fr.shape[:2], bool)
        for cy in _item_rows(fr):
            keep = cy in real_rows
            for cx in (37, 146):
                if keep:
                    fg_fr[cy:cy + 36, cx:cx + 108] = _fgpx[cy:cy + 36, cx:cx + 108]
                else:
                    fg_fr[cy:cy + 36, cx:cx + 108] = True
        fg_fr[98:126, 0:34] = True              # 只擦高亮卡区（侧栏其余保留实拍帧）
        # 锚点只允许落在内容区壁纸内：窗口右缘边框（fr 黑/d01 深青）和左侧
        # 侧栏若成为锚点，会把黑色/侧栏色拖进条目格（skin13 实测右缘灰黑渐变斑）
        wall_anchor = wall.copy()
        wall_anchor[:, :36] = False
        wall_anchor[:, 252:] = False
        # 右缘边框线上下界（下方第 2) 步恢复边框线时还要用，勿删）
        _bd_y0, _bd_y1 = 126, 758
        # 右缘边框线修补 + 泊松补洞 + 按 (皮肤, 占用行) 缓存，见 _wall_of_skin()
        out = _wall_of_skin(fr, fg_fr, wall_anchor, skin, real_rows)
    # 2) 贴回本分类前景（内容区）：v5 差分抠像（详见下方 v5 注释块）。
    y0c, y1c, x0c, x1c = 131, 754, 34, 255
    # ★ 占用格判据（2026-10-31 v4）：与 _item_rows 完全一致的
    #   「暗色文字像素>40 + 自首行连续、遇空行停」。旧判据（edge 密度/strong）
    #   会把 real 默认帧下半部的城市剪影轮廓误判为占用格（7/8/10/11/13 实测）。
    # ★ 2026-10-31 v5：占用格差分抠像（修复「条目格旧壁纸脏矩形」）。
    #   旧做法 occ 格整体 alpha=1 拷贝，格内旧壁纸像素被原封搬到新壁纸上
    #   （图片/文件分类实测：文字周围一圈青灰旧底、右侧米黄色块）。
    #   新做法：
    #     1) 先求「旧壁纸层」wall_old = real 抹掉条目格后插值+扩散；
    #     2) 格内逐像素与 wall_old 差分：
    #        · adist<=18            → 是旧壁纸，露出新壁纸（不贴）；
    #        · 全通道不暗且 adist<=90 → 半透明白卡/盘：白叠加分解，
    #          out = pix + (1-a)*(wall_new - wall_old)，a=白叠加透明度；
    #        · 其余（文字/不透明图标，颜色绝对）→ 逐像素直贴。
    #   bg_real 色族仍不贴（软件盘底 [211,233,234] 用 fr 的盘，原程序换肤效果）。
    real_fg_old = np.zeros(real.shape[:2], bool)
    for cy in real_rows:
        for cx in (37, 146):
            real_fg_old[cy:cy + 36, cx:cx + 108] = True
    real_fg_old[98:126, 0:34] = True
    old_anchor = ~real_fg_old
    old_anchor[:, :36] = False
    old_anchor[:, 252:] = False
    # wall_old 只依赖 real 帧（fn 唯一决定 real_rows 与内容），与皮肤无关：
    # 按 fn 缓存（LRU 8 帧）后，同分类下切换 14 张皮肤只算一次（原来每次
    # 切皮肤都要 250 次扩散，大洞帧实测 6s+，是「换肤很慢」的最大头）。
    if fn in _WALL_OLD_CACHE:
        wall_old = _WALL_OLD_CACHE[fn]
    else:
        wall_old = real.astype(float).copy()
        _inpaint_rows(wall_old, real, real_fg_old, old_anchor)
        _diffusion_fill(wall_old, real_fg_old, iters=250)
        if len(_WALL_OLD_CACHE) >= _WALL_OLD_MAX:
            _WALL_OLD_CACHE.pop(next(iter(_WALL_OLD_CACHE)))
        _WALL_OLD_CACHE[fn] = wall_old
    # real 的默认壁纸背景族（青蓝/暗浅青/深边框）不贴——占用格内图标盘
    # 周围的青蓝空隙若贴回会在壁纸显形（skin13/04 实测灰壁纸上出青块）。
    # 亮浅青（图标盘底 r>=200）与文字/图标保留。
    _r, _g, _b = real[..., 0], real[..., 1], real[..., 2]
    if skin < 0:
        # 自定义路径：real 的图标盘/浅青格底 [211,233,234] 不是「背景」而是
        # 半透明白卡（原程序模型：卡=α白+壁纸，默认壁纸下显浅青）→ 必须参与
        # v5 白卡分解（unmix）重组到新壁纸；只排除 内容区壁纸族 + 深边框族
        # （防格间壁纸/边框贴入）。
        bg_real = (((_r >= 148) & (_r < 200) & (_g >= 198) & (_g <= 246) &
                    (_b >= 208) & (_b <= 252) & (_b >= _g - 2)) |
                   ((_r >= 5) & (_r <= 48) & (_g >= 72) & (_g <= 132) &
                    (_b >= 92) & (_b <= 152)))
    else:
        bg_real = (((_r >= 40) & (_r <= 118) & (_g >= 118) & (_g <= 208) &
                    (_b >= 148) & (_b <= 226) & (_b >= _g - 16)) |
                   ((_r >= 148) & (_r < 200) & (_g >= 198) & (_g <= 246) &
                    (_b >= 208) & (_b <= 252) & (_b >= _g - 2)) |
                   ((_r >= 5) & (_r <= 48) & (_g >= 72) & (_g <= 132) &
                    (_b >= 92) & (_b <= 152)) |
                   ((_r >= 195) & (_r <= 225) & (_g >= 220) & (_g <= 245) &
                    (_b >= 225) & (_b <= 245) & ((_g - _r) <= 30)))
    # 最后一支=图标盘底色（real 半透明盘 [211,233,234]）：不贴，
    # fr 保留的盘（壁纸色调）才是原程序换肤效果
    # ★ 2026-10-31 v6：逐格贴回 + 文字区内容门（修复「旧壁纸气泡圆斑」）。
    #   real(d01) 的壁纸自带半透明气泡/光斑装饰，wall_old 平滑插值重建不出
    #   它们 → 差分残差把气泡误判为前景整块贴到新壁纸上（皮肤10 实测右缘
    #   三四个灰圆斑，用户截图坐实）。且旧 occ 按「行」覆盖两列，原程序右列
    #   空格的气泡也被处理。修法：
    #     a) 逐格判定：该格文字区（x cx+41..cx+107）确有暗色文字才贴；
    #     b) 图标区（x cx..cx+40）保留 v5 白卡分解 + 不透明直贴（卡片/图标）；
    #     c) 文字区只贴「内容像素」：暗色(sum<580) 或 高饱和(sat>45)。
    #        气泡亮度 600-660、低饱和(<40)，正好被排除；路径文字 [178³]=534 保留。
    occ = np.zeros((y1c - y0c, x1c - x0c), bool)
    icon_zone = np.zeros((y1c - y0c, x1c - x0c), bool)
    _sat_r = real.max(axis=2) - real.min(axis=2)
    _content_r = ((real.sum(axis=2) < 580) | (_sat_r > 45))
    for cy in sorted(real_rows):
        if cy >= y1c:
            continue
        by0, by1 = max(cy, y0c), min(cy + 36, y1c)
        if by1 <= by0:
            continue
        for cx in (37, 146):
            # 该列确有条目？条目名/路径文字为暗色，位于文字区
            tx = real[cy:cy + 36, cx + 41:min(cx + 107, 255)]
            if (tx.sum(axis=2) < 560).sum() <= 8:
                continue
            bx0, bx1 = max(cx, x0c), min(cx + 108, x1c)
            if bx1 <= bx0:
                continue
            occ[by0 - y0c:by1 - y0c, bx0 - x0c:bx1 - x0c] = True
            iz1 = min(cx + 40, bx1)
            if iz1 > bx0:
                icon_zone[by0 - y0c:by1 - y0c, bx0 - x0c:iz1 - x0c] = True
    wold_c = wall_old[y0c:y1c, x0c:x1c]
    real_c = real[y0c:y1c, x0c:x1c]
    d_old = real_c - wold_c
    adist = np.abs(d_old).sum(axis=2)
    bright = (d_old > -6).all(axis=2)          # 全通道不暗于旧壁纸（容差6）
    a_white = np.clip(((real_c - wold_c) /
                       np.maximum(255.0 - wold_c, 24.0)).mean(axis=2), 0.0, 1.0)
    bgc = bg_real[y0c:y1c, x0c:x1c]
    _content_c = _content_r[y0c:y1c, x0c:x1c]
    if skin < 0:
        # 自定义路径：原程序白卡覆盖**整格**（图标+文字区），不再限于 icon_zone；
        # 卡像素与旧壁纸差随壁纸深度可达 150（雪山深色区），上限放宽。
        unmix = (occ & bright & (adist > 18) & (adist <= 150) & (~bgc))
        # ★ 2026-11-01 修复「自定义壁纸下右缘三个带颜色气泡」：
        #   real(d01) 的壁纸自带半透明气泡/光斑装饰，wall_old 是平滑插值重建的，
        #   重建不出它们 → 差分 adist 可达 157，被下面的 adist>150 判成
        #   「不透明前景」直贴原程序像素，于是在新壁纸上显成彩色圆斑
        #   （用户截图坐实：软件/常用 文字区 1372 个此类像素，x234,y140 处
        #   原程序 (226,223,191) 土黄 直接盖住新壁纸 (197,225,245)）。
        #   v6 的内容门（只贴 暗色 sum<580 / 高饱和 sat>45 的内容像素）本已解决
        #   该问题，但**自定义分支此前漏掉了它**：文字区整片用 adist 判定。
        #   现与内置分支同口径 —— 文字区（非 icon_zone）只贴内容像素，
        #   图标区仍按 adist 判定（真图标不能被门误杀）。
        opaque = (occ & ~bgc &
                  ((icon_zone & ((adist > 150) | ((adist > 40) & (~bright)))) |
                   (~icon_zone & _content_c)))
        # ★ 不透明前景兜底（2026-11-01）：adist 90~150 的图标内部像素会被上面的
        #   白卡(unmix)分支误吞——雪山壁纸实测 1848 个偏离像素 100% 落在 unmix、
        #   0 个落在 opaque，用户红框截图坐实。颜色判据不可靠（向白分解的 alpha
        #   三通道离散度 0.057 vs 0.074 完全重叠），改用「跨皮肤恒定性」：
        #   14 张内置皮肤下都不变的像素必然是前景，任何自定义壁纸下都要保持原色。
        #   opaque 在 unmix 之后写入，天然覆盖 unmix 的结果。
        _solid = _solid_fg_mask(real_img, fn, cat, tab)
        if _solid is not None:
            opaque = opaque | (occ & _solid[y0c:y1c, x0c:x1c])
    else:
        unmix = (occ & icon_zone & bright & (adist > 18) & (adist <= 90) & (~bgc))
        opaque = (occ & ~bgc &
                  ((icon_zone & ((adist > 90) | ((adist > 40) & (~bright)))) |
                   (~icon_zone & _content_c)))
    tgt = out[y0c:y1c, x0c:x1c]
    dw = tgt - wold_c                          # wall_new - wall_old
    if os.environ.get('NN_DUMP_PASTE'):        # 调试：导出贴回判定掩码
        np.savez(os.environ['NN_DUMP_PASTE'], unmix=unmix, opaque=opaque,
                 occ=occ, bgc=bgc, icon_zone=icon_zone,
                 a_white=a_white, adist=adist, bright=bright,
                 real_c=real_c, wold_c=wold_c, out_c=tgt.copy())
    tgt[unmix] = np.clip(np.round(real_c[unmix] +
                          (1 - a_white[unmix])[:, None] * dw[unmix]),
                         0, 255).astype(np.int64)
    tgt[opaque] = real_c[opaque]
    # ★ 2026-11-02 侧栏图标带统一重建：擦净皮肤帧旧图标 → 贴默认几何 6 图标
    #   （软件/文件/视频/图片/系统/网址）→ 高亮卡平移到选中分类正中。
    #   旧 dy/oth 缝合逻辑会造成「图标少一个网址、图标和背景卡错位」（用户截图）。
    _rebuild_sidebar(out, fr, skin, cat, sel_override=sel_override)
    # tab 带背景：擦掉实拍帧旧标签块（x34..238），逐列取实拍帧带顶壁纸行
    # y94..96 平铺（y98 起即块顶；带下方 y133+ 是内容图标行，不能取）。
    # 条带溢出的分类（软件）恢复 ◄►按钮前景；x239..255（绿+）保持实拍帧。
    colbg = fr[94:97, 34:239].mean(axis=0)
    out[94:132, 34:239] = colbg[None, :, :].astype(np.int64)
    if tab_has_buttons(cat):
        out[94:132, 203:239] = fr[94:132, 203:239]
    # 恢复右缘 1px 窗口边框线（贴回/擦除过程中 x254 可能被 real 旧壁纸像素覆盖）
    # （自定义壁纸路径无深色边框线可恢复，且 _bd_y0 未定义 → 跳过）
    if skin >= 0:
        out[_bd_y0:_bd_y1, 254] = fr[_bd_y0:_bd_y1, 254]
    img = Image.fromarray(out.astype(np.uint8))
    _skin_tab_band(img, frx, cat, tab, skin=skin)
    if len(_SKIN_BLEND_CACHE) >= _SKIN_BLEND_MAX:      # LRU：淘汰最老
        _SKIN_BLEND_CACHE.pop(next(iter(_SKIN_BLEND_CACHE)))
    _SKIN_BLEND_CACHE[key] = img
    _skindisk_save(dkey, img)
    return img


_CARD_TPL_CACHE = {'key': None, 'tpl': None, 'alpha': None}


def _side_card_tpl(fr, skin=None):
    """侧栏高亮卡模板：实拍帧卡块 (98:126,0:34) 去掉 软件 logo 后的纯卡底。

    用于目标分类 != 软件 时把卡平移到目标位（logo 由目标分类图标替换）。
    2026-11-02 清理加强：logo 像素残留（tpl 行 1..25、x3..27）全部用卡面
    白色逐列平铺覆盖（旧版只填 2..23，底部留了 logo 残影）；右缘指针
    （x28..33，卡行 12..25）保留原样。"""
    if skin is None:
        skin = SKIN_INDEX
    key = skin
    if _CARD_TPL_CACHE['key'] == key:
        return _CARD_TPL_CACHE['tpl'], _CARD_TPL_CACHE['alpha']
    tpl = fr[98:126, 0:34].astype(float).copy()
    # logo 区直接用卡面干净行（上缘 y0..1）的逐列色平铺，
    # 扩散填充会从 logo 顶部边界渗色（实测 tpl 变粉）
    top = tpl[0:2, 3:28].mean(axis=0)      # 卡面白色（y98..99）
    tpl[1:26, 3:28] = top[None, :]
    tpl = np.round(tpl).astype(np.int64)
    # ★ 2026-11-02 锯齿修复：卡从「RGB 直贴」改为「alpha 混合」。卡外区域
    #   （上下边缘阴影、右侧间隙）带的是原帧 chrome 像素，直贴到平移位置会
    #   覆盖目标处的皮肤/壁纸（浅色皮肤下显形为白块/青块）。白卡本体
    #   (minc>=210) 全不透明，阴影与边缘按亮度渐变，左缘边线列清零。
    minc = tpl.min(axis=2).astype(float)
    alpha = np.clip((minc - 150.0) / 60.0, 0.0, 1.0)
    alpha[:, :3] = 0.0
    _CARD_TPL_CACHE['key'] = key
    _CARD_TPL_CACHE['tpl'] = tpl
    _CARD_TPL_CACHE['alpha'] = alpha
    return tpl, alpha


# ---------------- 侧栏图标带统一重建（2026-11-02）----------------
# 原程序侧栏固定 6 个图标，默认帧几何（模板匹配 score=1.0 实测）：
#   软件(四色)@97..126 / 文件(文档)@127..147 / 视频@148..173 /
#   图片@174..199 / 系统(文件夹)@202..225 / 网址(e球)@228..250
# 皮肤实拍帧的图标来自「抓机当时的分类排布」（如 10 号帧只有 5 个且无网址），
# 与当前 CATS 不一致 → 用户报「少一个网址图标、图标和背景卡错位」。
# 故皮肤态/自定义壁纸态一律重建：擦净旧图标带 → 贴默认几何 6 图标 →
# 高亮卡平移到选中分类正中。
_SIDE_GEOM = [
    # (分类, 素材名, top, bottom)。
    # 素材名 'side*' = assets_real 里带青底的紧裁切（原位像素）；
    # 'live_real_*' = 从该默认帧原位裁切（side1 是「文件选中」帧裁的、自带
    # 白卡，未选中态的文档图标必须从 live_real_video 取——2026-11-02 实测）。
    ('软件', 'live_real_file', 97, 126),     # 未选中四色图标（live_real_file 里软件未选中）
    ('文件', 'live_real_video', 127, 148),   # 未选中文档图标
    ('视频', 'side2', 148, 173),
    ('图片', 'side3', 174, 199),
    # 2026-12-02 用户要求：便签入口插在「系统」正上方，系统/网址各下移 26px。
    # 便签是动作按钮（不占 CATS 分类索引），图标为 assets_icons/notes.png
    # （蓝渐变方块+白便签纸，与 6 类同款风格）。
    ('便签', '', 202, 225),
    ('系统', 'side4', 228, 251),
    ('网址', 'side5', 254, 277),
]
_SIDE_CENTERS = {'软件': 111, '文件': 137, '视频': 160,
                 '图片': 186, '便签': 213, '系统': 239, '网址': 265}
# ---- 自定义选项卡（2026-11-14「左侧新建选项卡无效」修复）----
# 原程序侧栏固定 6 个图标占到 y250，下面 y254 起还有两行空间。自定义分类
# 追加在这里；绘制与命中都读 extra_cat_rects()，杜绝两套坐标。
EXTRA_CAT_Y0 = 280   # 2026-12-02：网址下移到 y277，自定义分类从 280 起
# 2026-11-15 build108（用户原程序截图）：自定义了图标的分类**不再显示文字**，
# 只显示一枚与上面默认 6 类完全同款同尺寸的图标磁贴；行高回到默认 6 类的
# 26px 节奏（DOCK 每行 26~27），视觉上就是 6+2 一列等大图标。没有自定义
# 图标的分类仍保留文字胶囊，避免变成无标签的空白按钮。
# 绘制/命中同源 extra_cat_rects()；图标尺寸、居中列、缩放方式全部由
# _icon_tile_image() 单点给出，_side_tile 也读同一常量。
EXTRA_CAT_ROW_H = 26
EXTRA_CAT_MAX = 2
EXTRA_CAT_ICON = 22                # 固定 6 类与自定义分类共用的唯一尺寸真源
# 选中卡顶相对 sprite 顶的偏移（原程序各选中帧连续白行实测，卡高恒 25 行）
_CARD_TOP_OFF = {'软件': 1, '文件': -4, '视频': 0, '图片': 0, '系统': 0, '网址': -1}
_SIDE_SPRITES = {}


def _side_sprite(srcname, top, bottom):
    """取侧栏图标 sprite（RGB + alpha）。alpha 由「逐行青底差分」键出。

    默认帧侧栏底是纯青色 (101,140,142)，x0=深色边线、x1=浅色渐变（实测），
    采样列必须避开。图标本体饱和/暗色，与青底差异大，阈值 45/70 实测干净。"""
    key = (srcname, top, bottom)
    if key in _SIDE_SPRITES:
        return _SIDE_SPRITES[key]
    src = np.array(asset(srcname).convert('RGB')).astype(float)
    if srcname.startswith('side'):
        reg = src[:bottom - top]          # side*.png 已是紧裁切
    else:
        reg = src[top:bottom, 0:34]       # 帧素材按原位裁切
    # 背景模型：默认帧侧栏底是纯青色 (101,140,142)，但 x0=深色边线、x1=浅色
    # 渐变（实测），绝不能进采样；取 x2..4 与 x(w-4)..x(w-2) 两列带平均
    w = reg.shape[1]
    bg = (reg[:, 2:5].mean(axis=1)[:, None, :] +
          reg[:, w - 4:w - 1].mean(axis=1)[:, None, :]) * 0.5
    dist = np.abs(reg - bg).sum(axis=2)
    alpha = np.clip((dist - 45.0) / 70.0, 0.0, 1.0)
    # ★ 2026-11-02 锯齿修复（用户截图「左侧菜单区域有锯齿」）：
    #   x0..2 列在所有 sprite 上都是满实心——那是默认帧的窗口左缘深色边线，
    #   不是图标。贴到皮肤/壁纸上就是 6 段深色竖线。图标本体实测在 x4..26，
    #   边缘 3 列直接清零。
    alpha[:, :3] = 0.0
    alpha[:, 28:] = 0.0
    _SIDE_SPRITES[key] = (reg, alpha)
    return reg, alpha


def _alpha_paste(out, reg, alpha, top):
    """out 的 (top..top+h, 0..w) 区域按 alpha 混合贴 sprite（w=sprite 宽）。"""
    h, w = reg.shape[0], reg.shape[1]
    seg = out[top:top + h, 0:w].astype(float)
    a = alpha[:, :, None]
    out[top:top + h, 0:w] = np.round(reg * a + seg * (1 - a)).astype(np.int64)


# ---- 侧栏固定图标美化（2026-11-08，Remix Icon 填充 / Apache-2.0）----
# 旧 _SIDE_GEOM 图标来自原程序帧像素：四色方块 / 白文档 / "video" 纯文字牌 /
# 叠放风景图 / 黄色文件夹 / IE e 球 —— 风格杂乱、大小不齐（用户 02:33 截图指认）。
# 现统一为「青蓝渐变圆角磁贴 + 白色 Remix 图标」，6 类等大对齐；
# 原程序帧的侧栏背景/选中卡几何仍沿用，只替换图标本体。
ASSETS_ICONS = os.path.join(HERE, 'assets_icons')
_SIDE_ICON_MAP = {
    '软件': 'software', '文件': 'file', '视频': 'video', '图片': 'pic',
    '系统': 'system', '网址': 'web',
    # 2026-12-02：便签图标改用与 6 类同款风格 PNG（蓝渐变方块+白便签纸），
    # 替换原「青底白字方砖」——用户反馈与主体不搭配。
    '便签': 'notes',
    # 用户自定义分类（cats_user.json）常见命名，一并支持
    '收藏': 'favorite', '游戏': 'game', '音乐': 'music',
    '我的': 'mine', '文件夹': 'folder',
}
_SIDE_TILE_CACHE = {}


def _icon_tile_image(eng, h):
    """★ 侧栏 22px 磁贴唯一真源（2026-11-15 build108）。

    固定 6 类（_side_tile）与用户自定义图标（draw_extra_cats）共用同一份
    「64px 母版 → EXTRA_CAT_ICON 缩放 → 居中于 34 宽列」规则，杜绝用户
    反复指出的「自定义图标和上面 6 个大小不一致」。返回 34×h RGBA 图，
    资源缺失时返回 None 由调用方回落旧 sprite / 文字胶囊。
    """
    p = os.path.join(ASSETS_ICONS, eng + '.png')
    if not os.path.isfile(p):
        return None
    sz = max(1, min(EXTRA_CAT_ICON, h))
    try:
        src = Image.open(p).convert('RGBA').resize((sz, sz), Image.LANCZOS)
    except Exception:
        return None
    tile = Image.new('RGBA', (34, h), (0, 0, 0, 0))
    tile.alpha_composite(src, ((34 - sz) // 2, (h - sz) // 2))
    return tile


def _side_tile(name, srcname, top, bottom):
    """返回 (reg, alpha)：青蓝磁贴替换旧原程序 sprite，尺寸统一 22px、居中于 34 宽列。

    磁贴圆角内为完全不透明像素 → 重复 alpha 合成幂等（供出口补贴安全重贴）。
    资源缺失时回落旧 _side_sprite，保证没有资源也不至于不显示图标。
    """
    import numpy as np
    h = max(1, bottom - top)
    sz = min(EXTRA_CAT_ICON, h)
    key = (name, sz)
    if key in _SIDE_TILE_CACHE:
        return _SIDE_TILE_CACHE[key]
    eng = _SIDE_ICON_MAP.get(name, 'file')
    p = os.path.join(ASSETS_ICONS, eng + '.png')
    if not os.path.isfile(p):
        return _side_sprite(srcname or name, top, bottom)
    try:
        src = Image.open(p).convert('RGBA').resize((sz, sz), Image.LANCZOS)
    except Exception:
        return _side_sprite(srcname or name, top, bottom)
    arr = np.asarray(src).astype(np.int64)
    reg = np.zeros((h, 34, 3), dtype=np.int64)
    alpha = np.zeros((h, 34), dtype=float)
    y0, x0 = (h - sz) // 2, (34 - sz) // 2
    reg[y0:y0 + sz, x0:x0 + sz] = arr[:, :, :3]
    alpha[y0:y0 + sz, x0:x0 + sz] = arr[:, :, 3] / 255.0
    _SIDE_TILE_CACHE[key] = (reg, alpha)
    return reg, alpha


def _apply_sidebar_tiles(canvas, cat=None):
    """draw_window 出口幂等补贴：重贴 6 个分类磁贴。

    宽窗 (W>255) 时 _paste_ox_tab_band 从 x0 起贴，会盖住 y92..127 的首个
    侧栏图标；其它后置补丁也可能覆盖图标带。磁贴不透明 → 重贴幂等。
    不触碰选中卡（卡在选中类自身区间内，选中类图标本就叠在卡上）。
    """
    import numpy as np
    try:
        # 资源不齐时直接跳过：回落的旧 sprite alpha 是渐变的，重贴会叠加加深。
        for name, _s, _a, _b in _SIDE_GEOM:
            p = os.path.join(ASSETS_ICONS, _SIDE_ICON_MAP.get(name, 'file') + '.png')
            if not os.path.isfile(p):
                return canvas
        orig = canvas.convert('RGBA')
        arr = np.asarray(orig.convert('RGB')).astype(np.int64)
        for name, srcname, a, b in _SIDE_GEOM:
            reg, alpha = _side_tile(name, srcname, a, b)
            _alpha_paste(arr, reg, alpha, a)
        out = Image.fromarray(arr.astype(np.uint8)).convert('RGBA')
        out.putalpha(orig.getchannel('A'))
        return out
    except Exception:
        return canvas


def _rebuild_sidebar(out, fr, skin, cat, sel_override=None):
    """皮肤态/自定义壁纸态的侧栏图标带重建（原程序 6 图标 + 选中卡对齐）。

    旧逻辑（dy 平移卡 + oth 帧部分行补贴）是「缝合怪」：卡上方图标来自默认
    帧、下方还是皮肤帧抓机旧图标 → 错位 + 缺网址（用户 2026-11-02 截图）。"""
    import numpy as np
    Y0, Y1 = 92, 304
    if skin >= 0:
        # 皮肤 chrome 即壁纸层（K≈0.05~0.10，近原壁纸），纵向渐变实测平滑：
        # 上源 y92..96（卡顶 97 之上）、下源 y300..306（抓机图标 295 之下）
        top = fr[92:96, 0:34].mean(axis=0)
        bot = fr[300:306, 0:34].mean(axis=0)
        t = np.linspace(0.0, 1.0, Y1 - Y0)[:, None, None]
        out[Y0:Y1, 0:34] = np.round(
            (1 - t) * top[None, :, :] + t * bot[None, :, :]).astype(np.int64)
    else:
        wall = skin_bg_image()
        if wall is not None:
            # ★ 不能直接用 _bg_layer：K 图在侧栏 98..126 处烙着「软件选中卡」
            #   （多数实拍帧停在 软件/常用，中位数分不掉），直接用会浮现白卡ghost。
            #   改用净行（y310..700，无图标无卡）的逐列 K 重建侧栏壁纸层。
            warr = np.asarray(wall.convert('RGB')).astype(np.float64)
            kcol = np.median(_real_bg_k()[310:700, 0:34], axis=0)
            seg = warr[Y0:Y1, 0:34]
            out[Y0:Y1, 0:34] = np.round(
                seg + kcol[None, :, None] * (255.0 - seg)).astype(np.int64)
        else:
            # ★ 默认态（无皮肤帧、无壁纸）：原程序帧侧栏只烙着抓机当时的 5 个
            #   图标（y97..222，无网址——2026-11-05 用户报「网址图标被覆盖但
            #   按钮还在」）。用带内净行（y296..304 无图标）逐列色平铺重刷
            #   擦掉旧图标带，再统一贴 6 图标 + 选中卡（下方共用逻辑）。
            col = out[296:304, 0:34].mean(axis=0)
            out[Y0:Y1, 0:34] = np.round(
                np.repeat(col[None, :, :], Y1 - Y0, axis=0)).astype(np.int64)
    # ★ build411：便签面板在场时，高亮卡画到「便签」按钮（y202..225），
    #   不再留在底图分类（用户截图：内容区是便签、左侧高亮却是「图片」，
    #   双击几次后两套菜单叠在一起分不清）。便签是动作按钮，不占 CATS，
    #   sel_override 由 app 传 '便签'。默认 None 时行为逐像素不变。
    sel_cat = sel_override or cat
    sel = _SIDE_CENTERS.get(sel_cat)
    sel_top = None
    for name, srcname, a, b in _SIDE_GEOM:
        if name == sel_cat:
            sel_top = a
            continue                      # 选中类最后贴（叠在卡上）
        reg, alpha = _side_tile(name, srcname, a, b)
        _alpha_paste(out, reg, alpha, a)
    if sel_top is not None:
        # ★ 2026-11-02 卡几何校准：原程序实测各选中帧（连续白行判定）——
        #   卡高恒 25 行，卡顶≈sprite顶（文件-4 / 视频、图片 0 / 网址-1）。
        #   旧「28 行按中心贴」底部多出 3~4 行白（并排对比坐实）。
        t0 = sel_top + _CARD_TOP_OFF.get(sel_cat, 0)
        if skin >= 0:
            tpl, cal = _side_card_tpl(fr, skin)    # 28 行白卡 + alpha（含右缘指针）
            _alpha_paste(out, tpl[:25].astype(float), cal[:25], t0)
        else:
            # 自定义壁纸：卡=α白+当前壁纸。α 从 d01(软件选中帧)卡区对青底分解；
            # 卡面去软件 logo（内域 α=1），右缘指针保留 d01 的 α。
            # （虚拟帧 rows 98:126 的右缘是青色残留，直接贴会出青色竖带——实测）
            d01 = np.array(asset('live_real_software_changyong')
                           .convert('RGB')).astype(float)[98:126, 0:34]
            teal = np.array([101.0, 140.0, 142.0])
            al = np.clip(((d01 - teal) / np.maximum(255.0 - teal, 24.0))
                         .mean(axis=2), 0.0, 1.0)
            al[1:26, 3:28] = 1.0
            al[:, :3] = 0.0
            seg = out[t0:t0 + 25, 0:34].astype(float)
            out[t0:t0 + 25, 0:34] = np.round(
                al[:25][..., None] * 255.0 + (1 - al[:25][..., None]) * seg).astype(np.int64)
        for name, srcname, a, b in _SIDE_GEOM:
            if name == sel_cat:
                reg, alpha = _side_tile(name, srcname, a, b)
                _alpha_paste(out, reg, alpha, a)


def extra_cat_rects():
    """自定义选项卡的侧栏几何 [(name, y0, y1)]，app.dock_rects() 同源取用。

    nn_data.CATS 前 6 项是原程序固定图标；第 7 项起才有几何。超过
    EXTRA_CAT_MAX 的不返回（新建时已有 toast 上限提示），保证绘制与命中
    永远一一对应，不会出现「数据里存在但点不到」的幽灵分类。
    """
    import nn_data
    names = [c.get('name', '') for c in nn_data.CATS]
    out = []
    for i, nm in enumerate(names[6:]):
        if i >= EXTRA_CAT_MAX:
            break
        y0 = EXTRA_CAT_Y0 + i * EXTRA_CAT_ROW_H
        out.append((nm, y0, y0 + EXTRA_CAT_ROW_H - 2))
    return out


def draw_extra_cats(canvas, cat=None):
    """在固定 6 图标下方画自定义选项卡。

    2026-11-15 build108（用户原程序截图）：**用户自定义了图标就不该再显示
    文字**——只显示一枚与上面默认 6 类同款同尺寸的 EXTRA_CAT_ICON 磁贴，
    垂直居中于本行；无自定义图标的分类仍显示文字胶囊（否则无法辨识）。
    选中态沿用默认 6 类的整行白卡，只做高亮、不改变图标尺寸。

    几何只来自 extra_cat_rects()，命中侧 dock_rects() 同源；图标尺寸/居中/
    缩放由 _icon_tile_image() 单点给出，与 _side_tile 共用 EXTRA_CAT_ICON。
    """
    rects = extra_cat_rects()
    if not rects:
        return canvas
    import nn_data
    if canvas.mode != 'RGBA':
        canvas = canvas.convert('RGBA')
    try:
        d = ImageDraw.Draw(canvas)
        f = font('msyh', 10)
        for nm, y0, y1 in rects:
            sel = (nm == cat)
            rec = next((c for c in nn_data.CATS if c.get('name') == nm), None)
            icon_key = rec.get('icon') if rec else None
            row_h = y1 - y0 + 1
            tile = _icon_tile_image(icon_key, row_h) if icon_key else None
            has_icon = tile is not None
            # 有自定义图标且未选中时不画胶囊底（与默认 6 类一样是裸磁贴）；
            # 选中时画整行白卡；无图标时始终画文字胶囊。
            if sel or not has_icon:
                d.rounded_rectangle(
                    [2, y0, 32, y1], radius=4,
                    fill=(255, 255, 255) if sel else (86, 124, 128),
                    outline=(220, 240, 240), width=1)
            if has_icon:
                canvas.alpha_composite(tile, (0, y0))
                continue                 # ★ 自定义图标：不再画任何文字
            label = nm
            while label and d.textlength(label, font=f) > 30:
                label = label[:-1]
            if label != nm:
                label = label.rstrip() + '…'
            tw = d.textlength(label, font=f)
            d.text((2 + (30 - tw) / 2.0, y0 + (row_h - 12) // 2), label,
                   font=f, fill=(30, 70, 75) if sel else (235, 245, 245))
    except Exception:
        pass
    return canvas


def skin_clear_frame():
    """换肤态的空态背景（壁纸化空态帧），供 _clear_content 擦除条目用。

    2026-11-01：原先先判 skin_frame_image() 是否为 None，自定义壁纸下恒为
    None → 只能贴「默认皮肤的空态帧」再靠 apply_skin 二次染色（造成斑驳，
    见 _clear_content）。skin_render 内部对 skin<0 会走 custom_skin_frame，
    与本管线完全同源，故直接交给它即可；无任何皮肤时返回原帧（旧行为）。
    """
    import nn_data
    fn = nn_data.real_frame_name('文件', '桌面文件')
    real = asset(fn)
    if real is None:
        return None
    return skin_render(real, fn, '文件', '桌面文件')
def draw_toolbar(canvas):
    # 6 个功能图标（原程序 逐像素 实截图抠图）+ 右端网格按钮
    pos = [('bar_home', 5, 34), ('bar2', 27, 27), ('bar3', 48, 27),
           ('bar4', 67, 27), ('bar5', 86, 27), ('bar6', 105, 27),
           ('bar_grid', 230, 27)]
    for name, x, y in pos:
        if not paste(canvas, name, x, y):
            # 资源缺失时的降级占位（不应发生）
            d = ImageDraw.Draw(canvas)
            d.rectangle([x, y + 6, x + 14, y + 20], outline=(255, 255, 255))


# ---- 音乐图标 → 耳机（2026-11-04 用户要求）----
# 原程序整帧把蓝色音符烤在 (50..58, 39..52)。主路径直接贴整帧、不走
# draw_toolbar（那只是资源缺失的兜底），所以对整帧按行横向插值抹掉原
# 音符，再贴新耳机贴图（assets_real/bar3.png，同位 (48,27)）。换肤/自
# 定义壁纸合成后的画布同样适用（参考列取自当前画布，随背景自适应）。
_NOTE_BOX = (47, 34, 61, 56)   # 抹除区 x0,y0,x1,y1（含抗锯齿边缘余量）


def toolbar_music_icon(canvas):
    hp = asset('bar3')
    if hp is None:
        return
    x0, y0, x1, y1 = _NOTE_BOX
    reg = np.asarray(canvas.crop((x0 - 2, y0, x1 + 3, y1 + 1))).astype(float)
    left = reg[:, 0:2].mean(axis=1)      # 左参考列（干净背景）
    right = reg[:, -2:].mean(axis=1)     # 右参考列（干净背景）
    t = np.linspace(0.0, 1.0, reg.shape[1])[None, :, None]
    reg[:] = left[:, None, :] * (1 - t) + right[:, None, :] * t
    canvas.paste(Image.fromarray(np.round(reg).astype(np.uint8)), (x0 - 2, y0))
    canvas.paste(hp, (48, 27), hp)


# ---- 工具栏第 1 图标 → 小房子（2026-11-06 用户要求）----
# 图标位图直接取 原版 原程序目录\Skin\home.png（逐像素 拷到
# assets_real/bar_home.png），不是自绘。原程序整帧把旧图标烤在 (4..25, 30..56)，
# 沿用 music 图标同一手法：先按左右参考列横向插值抹净旧图标，再贴一次小房子，
# 不叠加、不留残影。点击行为在 app 侧改为官网首页 www.eake.cn。
_HOME_BOX = (2, 31, 27, 58)     # 抹除区（y0=31 起，不碰标题栏 0..30）


def toolbar_home_icon(canvas):
    home = asset('bar_home')
    if home is None:
        return
    x0, y0, x1, y1 = _HOME_BOX
    reg = np.asarray(canvas.crop((x0, y0, x1, y1))).astype(float)
    left = reg[:, 0:2].mean(axis=1)
    right = reg[:, -2:].mean(axis=1)
    t = np.linspace(0.0, 1.0, reg.shape[1])[None, :, None]
    reg[:] = left[:, None, :] * (1 - t) + right[:, None, :] * t
    canvas.paste(Image.fromarray(np.round(reg).astype(np.uint8)), (x0, y0))
    canvas.alpha_composite(home, (5, 34))


def draw_search(canvas):
    """资源缺失降级路径也走同一套美化，避免两套外观不一致。"""
    beautify_search(canvas, '', False)


# 标签行（原程序当前壁纸实测，2026-10-29）
TAB_Y, TAB_H = 98, 31
TAB_X0 = 35
TAB_GAP = 2
TAB_PAD = 20
TAB_RADIUS = 3
TAB_SEL_BG = (71, 163, 185)     # 选中态（原程序实测 (71,163,185) 深青蓝）
TAB_UNSEL_BG = (101, 193, 215)  # 未选中（原程序实测 (101,193,215) 中青蓝）
TAB_TXT_SEL = (255, 255, 255)    # 选中文字：白
TAB_TXT_UNSEL = (21, 113, 135)   # 未选中文字：深青蓝
TAB_BAND = (183, 220, 226)       # 标签行背景带（原程序实测 (183,220,226) 浅青蓝）


# 原程序实测标签跨度 (2026-10-31)：{(分类, 当前tab): [(x, w), ...]}
# 从 13 张原程序整帧直接量取（选中标签无胶囊，布局会随选中项位移，故按状态分别记录）。
# 仅用于命中测试；绘制走原程序整帧，不再按文字宽度估算。
TAB_SPANS = {
    # 2026-11-02 15:12 原程序活体再实测（选中块像素量取）：3 tab 布局
    # 常用 35..77 / 可执行文件 78..155 / 桌面软件 156..218（宽 62，未截断）
    ('软件', '常用'): [(35, 42), (78, 77), (156, 62)],
    ('软件', '应该用软件'): [(35, 42), (78, 77), (156, 62)],
    ('软件', '可执行文件'): [(35, 42), (78, 77), (156, 62)],
    ('软件', '桌面软件'): [(35, 42), (78, 77), (156, 62)],
    ('文件', '桌面文件'): [(35, 62), (98, 62), (161, 47)],
    ('文件', '压缩文件'): [(35, 62), (98, 62), (161, 47)],
    ('文件', '文件夹'): [(35, 62), (98, 62), (161, 47)],
    ('视频', '视频'): [(35, 42), (78, 42)],
    ('视频', '音频'): [(35, 42), (78, 42)],
    ('图片', '桌面综合文件'): [(35, 92)],
    ('系统', '系统工具'): [(35, 62), (98, 62)],
    ('系统', '系统目录'): [(35, 62), (98, 62)],
}


# ---------- 标签条滚动模型（2026-10-31 原程序实测） ----------
# 软件分类 4 个 tab 总宽 241 > 窗口 167 → 条带可滚动：整块滚动（◄►一次一块），
# 点选后面的标签 → 选中块成为第一个可见块（钳位到最大档）；◄/► 只滚不动选中，
# 选中块允许滚出视野（原程序 t5 帧实测）。
TAB_STRIP_X0 = 35        # 条带起点
TAB_WIN_X1 = 202         # 窗口右缘（offset0 时「可执行文件」截到 46px 实测）
TAB_BTN_L_RECT = (203, 98, 219, 130)    # ◄ 点击区
TAB_BTN_R_RECT = (221, 98, 238, 130)    # ► 点击区
_TAB_SCROLL = {'offset': {}}      # cat -> 绝对滚动档位


def tab_strip(cat):
    """完整条带 [(name, x, w)]（块间 1px 缝）。"""
    out = []
    x = TAB_STRIP_X0
    for name in nn_data.tabs_of(cat):
        w = nn_data.TAB_WIDTHS.get(name, 60)
        out.append((name, x, w))
        x += w + 1
    return out


def tab_has_buttons(cat):
    """条带总宽超过「绿+左侧空间」(x238 右缘) 时显示 ◄► 按钮（原程序：文件/视频/
    图片/系统不显示按钮，软件显示）。"""
    strip = tab_strip(cat)
    return strip[-1][1] + strip[-1][2] - TAB_STRIP_X0 > 203


def set_tab_scroll(v, cat=None):
    """v=None 清除该分类的滚动状态（切分类用）；否则设为绝对档位。"""
    if cat is None:
        _TAB_SCROLL['offset'].clear()
    elif v is None:
        _TAB_SCROLL['offset'].pop(cat, None)
    else:
        _TAB_SCROLL['offset'][cat] = int(v)


def tab_offset_to_show(cat, tab, off=0):
    """让 tab 块可见所需的**最小**滚动档；已可见则原档不动。

    2026-11-15 build107：点「可执行文件」→ 点「测试」会逐级把前面的块全
    滚出视野，用户再也回不到第一个「桌面软件」（原程序报「这里混乱」）。
    旧语义一律把选中块推成首块，现改为「看不见才滚，且只滚到刚好看见」。
    """
    strip = tab_strip(cat)
    names = [t[0] for t in strip]
    mx = tab_max_offset(cat)
    off = max(0, min(mx, int(off)))
    if tab not in names or len(strip) < 2:
        return off
    i = names.index(tab)
    win = TAB_WIN_X1 if tab_has_buttons(cat) else 238

    def _visible(k):
        vx = strip[i][1] - (strip[k][1] - TAB_STRIP_X0)
        return TAB_STRIP_X0 <= vx < win

    if _visible(off):
        return off
    for k in range(mx + 1):
        if _visible(k):
            return k
    return mx


def tab_on_select(cat, tab):
    """点选标签：只做最小必要滚动（build107），不再把选中块顶成首块。"""
    off = _TAB_SCROLL['offset'].get(cat)
    _TAB_SCROLL['offset'][cat] = tab_offset_to_show(
        cat, tab, 0 if off is None else off)


def tab_scroll_by(n, cat):
    """◄► 翻页：绝对档位 ±1，钳位 [0, max]，不动选中。"""
    off = tab_offset(cat) + int(n)
    _TAB_SCROLL['offset'][cat] = max(0, min(tab_max_offset(cat), off))


def tab_max_offset(cat):
    """最大滚动档：最后一块完整可见的最小整块档；全部可见 → 0。"""
    strip = tab_strip(cat)
    if len(strip) < 2:
        return 0
    last = strip[-1]
    win = TAB_WIN_X1 if tab_has_buttons(cat) else 238
    k = 0
    while (last[1] + last[2] - 1 - (strip[k][1] - TAB_STRIP_X0) > win
           and k < len(strip) - 1):
        k += 1
    return k


def tab_offset(cat, tab=None):
    """当前绝对滚动档位；无存储时从 0 起、只滚到让选中块可见（build107）。"""
    mx = tab_max_offset(cat)
    off = _TAB_SCROLL['offset'].get(cat)
    if off is None:
        off = tab_offset_to_show(cat, tab, 0)
    return max(0, min(mx, off))


def tab_layout(tabs, cat=None, tab=None):
    """可见标签 [(name, x0, 可见宽, 完整宽)]；被窗口截断的块可见宽 < 完整宽。"""
    if cat is None:
        f = font('msyh', 12)
        d = ImageDraw.Draw(Image.new('RGB', (1, 1)))
        out = []
        x = TAB_STRIP_X0
        for t in tabs:
            w = int(d.textlength(t, font=f)) + 14
            out.append((t, x, w, w))
            x += w + 1
        return out
    strip = tab_strip(cat)
    if not strip:
        return []
    names = [t[0] for t in strip]
    if tab not in names:
        tab = names[0]
    win = TAB_WIN_X1 if tab_has_buttons(cat) else 238
    k = tab_offset(cat, tab)
    shift = strip[k][1] - TAB_STRIP_X0
    out = []
    for name, x, w in strip:
        vx = x - shift
        if vx >= win or vx + w - 1 < TAB_STRIP_X0:
            continue
        out.append((name, vx, min(w, win - vx), w))
    return out


def _tab_arrow(d, x0, x1, direction, active):
    """降级路径的 ◄► 小三角；坐标与 app 的 TAB_BTN_L/R_RECT 命中区对齐。"""
    col = (21, 113, 135) if active else (150, 190, 200)
    cx = (x0 + x1) / 2.0
    cy = TAB_Y + TAB_H / 2.0
    a = 4
    if direction < 0:
        pts = [(cx + a, cy - a), (cx + a, cy + a), (cx - a, cy)]
    else:
        pts = [(cx - a, cy - a), (cx - a, cy + a), (cx + a, cy)]
    d.polygon(pts, fill=col)


def draw_tabs(canvas, tabs, selected, cat=None):
    """标签行（原程序 逐像素）：青蓝背景带 + 圆角标签按钮 + 右端绿色加号。

    ★ 2026-11-14：cat 非空（资源缺失降级路径）时必须与命中框同源，按
      tab_layout 的可见块绘制（含截断宽）并画 ◄► 翻页箭头。旧实现从 x35
      一路把**所有**组画到画布外，第 4 个被窗口右缘硬裁、也没有箭头，
      表现为「新建公共组只显示三个，实际上是有四个」（用户原程序截图）。
    """
    d = ImageDraw.Draw(canvas)
    f = font('msyh', 12)
    if cat is not None:
        for name, vx, vw, _fw in tab_layout(tabs, cat=cat, tab=selected):
            sel = (name == selected)
            rr(d, (vx, TAB_Y, vw, TAB_H - 1), TAB_RADIUS,
               fill=TAB_SEL_BG if sel else TAB_UNSEL_BG)
            col = TAB_TXT_SEL if sel else TAB_TXT_UNSEL
            tw = d.textlength(name, font=f)
            if tw <= vw - 6:
                d.text((vx + (vw - tw) / 2, TAB_Y + 10), name,
                       font=f, fill=col)
            else:
                # 被窗口截断：文字画到透明层再裁，不越界压到下一块
                tmp = Image.new('RGBA', (max(1, int(tw) + 8), TAB_H),
                                (0, 0, 0, 0))
                ImageDraw.Draw(tmp).text((4, 10), name, font=f,
                                         fill=col + (255,))
                sl = tmp.crop((0, 0, max(1, vw), TAB_H))
                canvas.paste(sl, (vx, TAB_Y), sl)
        if tab_has_buttons(cat):
            off = tab_offset(cat, selected)
            mx = tab_max_offset(cat)
            _tab_arrow(d, 203, 215, -1, off > 0)
            _tab_arrow(d, 219, 227, 1, off < mx)
        paste(canvas, 'tab_logo', 0, 90)
        paste(canvas, 'tab_plus', 228, 90)
        return
    # 兼容旧调用（无 cat）：按文字宽度逐个画，不改原有行为
    x = TAB_X0
    for name in tabs:
        w = int(d.textlength(name, font=f)) + TAB_PAD
        sel = (name == selected)
        bg = TAB_SEL_BG if sel else TAB_UNSEL_BG
        rr(d, (x, TAB_Y, w, TAB_H - 1), TAB_RADIUS, fill=bg)
        tw = d.textlength(name, font=f)
        col = TAB_TXT_SEL if sel else TAB_TXT_UNSEL
        d.text((x + (w - tw) / 2, TAB_Y + 10), name, font=f, fill=col)
        x += w + TAB_GAP
    # 左端 logo（原程序：白底+四色logo）
    paste(canvas, 'tab_logo', 0, 90)
    # 右端绿色“+”（原程序实测 (130,235,31)）
    paste(canvas, 'tab_plus', 228, 90)


def draw_side(canvas):
    # 原程序 逐像素 实截图侧栏 5 个分类图标（y130 以下；标签 logo 在 y99-130 单独画）
    # 图标裁切 top=a-3，故贴图 y = a-3
    for name, y in [('side1', 127), ('side2', 148), ('side3', 174),
                   ('side4', 202), ('side5', 228)]:
        paste(canvas, name, 0, y)


# ---------------- 显示方式（系统工具/系统目录 内容区三态） ----------------
# 原程序弹层 COXRecordArrangementModeChooseWnd 三个选项：网格 / 大网格 / 列表
# 仅作用于「系统工具」(sys) 内容；常用/视频/图片/网址 不受影响（固定布局）。
# 顺序与 assets_t/items_sys/00..15 一一对应。
DISPLAY_MODE = '大网格'      # 原程序默认态即大网格(4x4 文字在下)

SYS_NAMES = [
    '我的电脑', '记事本', '注册表编辑器', '画图', '控制台', '计算器',
    '字符映射表', '显卡诊断工具', '造字程序', '创建共享文件夹向导',
    '写字板', '任务管理器', '同步中心', '远程桌面连接', '域名查询工具', '磁盘清理',
]
SYS_PATHS = [
    '', 'C:\\WINDOWS\\system32\\notepad.exe', 'C:\\WINDOWS\\regedit.exe',
    'C:\\WINDOWS\\system32\\mspaint.exe', 'C:\\WINDOWS\\system32\\control.exe',
    'C:\\WINDOWS\\system32\\calc.exe', 'C:\\WINDOWS\\system32\\charmap.exe',
    'C:\\WINDOWS\\system32\\dxdiag.exe', 'C:\\WINDOWS\\system32\\eudcedit.exe',
    'C:\\WINDOWS\\system32\\shrpubw.exe', 'C:\\WINDOWS\\system32\\write.exe',
    'C:\\WINDOWS\\system32\\taskmgr.exe', 'C:\\WINDOWS\\system32\\mobsync.exe',
    'C:\\WINDOWS\\system32\\mstsc.exe', 'C:\\WINDOWS\\system32\\nslookup.exe',
    'C:\\WINDOWS\\system32\\cleanmgr.exe',
]
SYS_ICON_CROP = (6, 2, 36, 34)   # 单元格上部图标区(30x32)


def _fit(text, d, f, maxw):
    """超宽则截断加省略号（与原程序一致）"""
    if d.textlength(text, font=f) <= maxw:
        return text
    t = text
    while t and d.textlength(t + '…', font=f) > maxw:
        t = t[:-1]
    return t + '…' if t else text


def _sys_cell_files():
    import glob
    fs = sorted(glob.glob(os.path.join(ASSETS_T, 'items_sys', '*.png')))
    return fs


def _local_bg(canvas, x0=239, x1=243, y0=131, y1=755):
    """取滚动条左侧窄带的当前背景色（换肤后即该处壁纸色）。

    用中位数而不是均值：该带里可能混入条目像素，中位数可把主体背景取出来。
    """
    try:
        import numpy as np
        a = np.asarray(canvas.convert('RGB').crop((x0, y0, x1, y1))).astype(float)
        c = np.median(a.reshape(-1, 3), axis=0)
        return tuple(int(round(v)) for v in c)
    except Exception:
        return (183, 220, 226)


def _mix_bg(bg, target, k):
    return tuple(int(round(bg[i] * (1 - k) + target[i] * k)) for i in range(3))


def draw_scrollbar(canvas, total_rows=None, scroll=0, vis_rows=15, W=255, H=796):
    """右侧细滚动条（上/下箭头 + 滑块），列表超出可视区时显示。

    2026-11-01：颜色改为从当前画布背景（换肤后=该处壁纸色）派生。
    2026-11-02：total_rows 给出时滑块按 scroll 比例定位；
    2026-11-02 resize：滚动条贴右缘 x=W-9，轨道到 H-45。
    """
    d = ImageDraw.Draw(canvas)
    # 2026-12-07 build403：用户两张原程序图坐实「右边溢出」真凶 = 滚动条滑块在
    # 壁纸皮肤下显深带：图2（255宽标准态/壁纸/22图标）x247-253 实测 a1b6c0，
    # 与旧滑块 _mix_bg(bg=c2d2d1,(90,120,150),0.30)=(163,183,191) 完全吻合。
    # 图1（351宽/默认皮肤/空白无图标）不触发滚动条 → 右缘纯底色，所以看着干净。
    # 修法：整条带左移2px（x=W-9→W-11）让右边留白；滑块混色 0.30→0.10，
    # 壁纸下从 a1b6c0 淡到 b8c9cb（184,201,203），只比底色深一点点、不再显带。
    # 滚动功能（箭头+滑块拖动定位）全保留。
    x = W - 11
    bg = _local_bg(canvas)
    track = bg
    thumb = _mix_bg(bg, (90, 120, 150), 0.10)
    # 统一几何契约：轨道右缘止于 W-2，绝不进入 x=W-1 边框线列
    _xr = min(x + 8, W - 2)
    d.rectangle([x, 131, _xr, H - 41], fill=track)
    # 上箭头
    d.polygon([(x + 4, 135), (x + 1, 142), (x + 7, 142)], fill=thumb)
    # 下箭头
    d.polygon([(x + 4, H - 45), (x + 1, H - 52), (x + 7, H - 52)], fill=thumb)
    # 滑块：默认位置（无总行数信息时保持旧样式），给出 total_rows 则按比例
    t0, t1 = 205, 380
    if total_rows and total_rows > vis_rows > 0:
        track0, track1 = 148, H - 58         # 上下箭头之间的可用轨道
        span = track1 - track0
        th = max(24, int(span * vis_rows / float(total_rows)))
        max_off = max(1, total_rows - vis_rows)
        off = min(max(scroll, 0), max_off)
        t0 = track0 + int((span - th) * off / float(max_off))
        t1 = t0 + th
    d.rounded_rectangle([x + 1, t0, min(x + 7, W - 3), t1],
                        radius=2, fill=thumb)


def draw_sys_content(canvas, mode):
    d = ImageDraw.Draw(canvas)
    files = _sys_cell_files()
    n = len(files)

    if mode == '大网格':
        # 4x4 网格，整单元格(图标+文字在下)贴图——与原程序默认态一致
        x0, y0 = 37, 131
        sx, sy, cols = 54, 73, 4
        for i, f in enumerate(files):
            r, c = i // cols, i % cols
            paste(canvas, 'items_sys/' + os.path.splitext(os.path.basename(f))[0], x0 + c * sx, y0 + r * sy)
        return

    if mode == '网格':
        # 2 列，图标(左)+名称(右, 竖直居中)，文字在下模式之外的紧凑排布
        x0, y0 = 44, 172
        pitch_x, pitch_y = 108, 40
        f = font('msyh', 11)
        for i, fp in enumerate(files):
            r, c = i // 2, i % 2
            x = x0 + c * pitch_x
            y = y0 + r * pitch_y
            icon = Image.open(fp).convert('RGBA').crop(SYS_ICON_CROP)
            canvas.alpha_composite(icon, (x, y))
            name = SYS_NAMES[i] if i < len(SYS_NAMES) else ''
            name = _fit(name, d, f, 252 - (x + 34))
            d.text((x + 34, y + 7), name, font=f, fill=(50, 55, 60))
        return

    # 列表：1 列，图标 + 名称 + 灰色路径，行高 ~40，右侧滚动条
    x0, y0 = 44, 150
    pitch_y = 40
    f = font('msyh', 11)
    fp2 = font('msyh', 9)
    for i, fp in enumerate(files):
        y = y0 + i * pitch_y
        if y + 36 > 755:
            break
        icon = Image.open(fp).convert('RGBA').crop(SYS_ICON_CROP)
        canvas.alpha_composite(icon, (x0, y))
        name = SYS_NAMES[i] if i < len(SYS_NAMES) else ''
        name = _fit(name, d, f, 240 - (x0 + 34))
        d.text((x0 + 34, y + 3), name, font=f, fill=(50, 55, 60))
        path = SYS_PATHS[i] if i < len(SYS_PATHS) else ''
        if path:
            d.text((x0 + 34, y + 19), _fit(path, d, fp2, 240 - (x0 + 34)), font=fp2, fill=(150, 160, 170))
    draw_scrollbar(canvas)


def _grid(kind):
    """按内容类型贴原程序格图：shortcut=4 快捷方式（2x2 整格），sys=16 系统工具"""
    if kind == 'shortcut':
        # 原程序 逐像素：整块默认 2x2 内容（图标+标题+网址，含背景）从 real_full 同位置抠回，
        # 一整块贴回保证逐像素相等（此前 80x45 分格抠图把整列文字裁没了，导致间隙差异）。
        return [('content_shortcut', 20, 128)]
    if kind == 'sys':
        import nn_data
        files = nn_data.sys_items()
        return [(os.path.join('items_sys', os.path.basename(p)),
                 nn_data.GRID_X0 + (i % nn_data.GRID_COLS) * nn_data.GRID_STEP_X,
                 nn_data.GRID_Y0 + (i // nn_data.GRID_COLS) * nn_data.GRID_STEP_Y)
                for i, p in enumerate(files)]
    return []


def _sort_items(items, sort_key):
    """按原程序右键「排序」方式排序。sort_key ∈
    None/'name'/'type'/'time'/'usage'。无数据项排末尾。"""
    if not items or not sort_key:
        return items
    import os as _os
    def keyf(it):
        if not isinstance(it, dict):
            return ('', '', 0, 0)
        if sort_key == 'name':
            return (0, (it.get('name') or '').lower(), 0, 0)
        if sort_key == 'type':
            ext = _os.path.splitext(it.get('name') or '')[1].lower()
            return (0, ext, 0, 0)
        if sort_key == 'time':
            return (0, '', -(it.get('mtime') or 0), 0)
        if sort_key == 'usage':
            return (0, '', 0, -(it.get('usage') or 0))
        return (0, '', 0, 0)
    return sorted(items, key=keyf)


def draw_content(canvas, cat='常用', tab='常用', items=None, display_mode=None,
                 sort_key=None, selected=None, scroll=0, W=255, H=796,
                 hide_sub=False, name_blue=False):
    """内容区：按 分类/子组 数据驱动；无内容时画原程序空态提示。
    sort_key 排序；selected 为选中项 path 集合（高亮）。
    scroll 为滚动起始行（×2 项，2026-11-02 滚轮滚动）。
    ★ build413：网址分类 hide_sub=隐藏网址行；name_blue=仅亚蓝内置入口蓝色常规字重，
       用户自添网址沿用原深灰字体。"""
    if items:
        _draw_items(canvas, _sort_items(items, sort_key), selected,
                    start=scroll * content_cols(W), W=W, H=H,
                    hide_sub=hide_sub, name_blue=name_blue)
        return
    import nn_data
    kind = nn_data.grid_kind(cat, tab)
    if kind == 'sys':
        draw_sys_content(canvas, display_mode or DISPLAY_MODE)
        return
    tiles = _grid(kind or '')
    if tiles:
        for name, x, y in tiles:
            paste(canvas, name, x, y)
        return
    # 空态：原程序为云形底 + "＋ 拖入或右键添加图标"
    d = ImageDraw.Draw(canvas)
    cx, cy = (37 + 241) // 2, 200
    for bx, by, br in ((cx - 26, cy + 6, 20), (cx, cy - 4, 26), (cx + 26, cy + 6, 20)):
        d.ellipse((bx - br, by - br, bx + br, by + br), fill=(232, 242, 250))
    d.rectangle([cx - 44, cy + 4, cx + 44, cy + 26], fill=(232, 242, 250))
    d.text((cx - 9, cy - 12), '+', font=font('msyh', 22), fill=(120, 175, 205))
    tip = '拖入或右键添加图标'
    f = font('msyh', 12)
    d.text((cx - d.textlength(tip, font=f) / 2, cy + 40), tip,
           font=f, fill=(150, 165, 175))


# ---------------- 底栏改造（2026-11-04 用户要求）----------------
# · 删除淘宝 / 2345 的 logo：底栏 x40..86 用同一帧紧邻右侧等宽干净块 逐像素 拷贝覆盖。
#   不取色、不平铺、不重绘（原程序整帧重制铁律）；换肤态自动跟随当前壁纸。
# · 底栏左下角（原原程序 logo 牛头 x7..38）= 设置齿轮：assets_real/footer_gear.png。
# · 亚蓝官方 logo（孔雀）保留在 x40..205 区：assets_real/footer_peacock.png。
#   二者均为原图拷贝、不重绘；文件缺席时对应区域保持干净。
# 2026-11-08 20:50 用户拍板 B：五个图标全部统一 28px、间隙 8px、整排从
# x7 起吸附左侧（末端 x179）；官方孔雀也套同款青蓝圆角磁贴底，五个方块
# 完全同族。**窗口/托盘图标仍用无底的 footer_peacock.png，不改资源文件**。
# ★ 坐标必须与 app.FOOTER 的 QRect 一一对应，改动要同步两处。
FOOTER_BAR_H = 41
FOOTER_ICON_SIZE = 28
FOOTER_ICON_GAP = 8
FOOTER_ICON_X0 = 7
FOOTER_ICON_ORDER = (
    ('gear',    'footer_gear'),      # 牛头位置 → 主菜单
    ('peacock', 'footer_peacock'),   # 亚蓝官方 logo
    ('genhub',  'footer_genhub'),
    ('ghost',   'footer_ghost'),
    ('artwork', 'footer_artwork'),
    ('chat',    'footer_chat'),      # 免费版「本机助手」聊天（内嵌面板）
)
# 清理区右界 206 → 215 → 250（build133）：215 只盖到第 6 枚 chat 磁贴；
#   帧里烙的**橙色工具箱**（原版贴在 x217..235）2026-11-17 用户拍板换统一
#   青蓝磁贴，清理区随之扩到整条图标带右缘。宽窗口（W>255）时清理区按
#   (7, W-5) 派生：右侧 4px 不动 —— 里面含下一轮取样列 W-4..W-2 和右边框。
# 标准帧（255 宽）的静态写法，deploy 闸门 / 回归直接读这一份。
FOOTER_CLEAR_X = (7, 250)

# ★ 取样列必须同时满足：① 不在清理区 (7,215) 内 —— 否则第一次重贴把取样源
#   改写，第二次读到新值，逐次漂移（原版 x200..211 就有 ±1 色阶漂移）；
#   ② 不在任何图标区 —— 否则取到图标颜色染整条底栏。
# build133 起清理区右界扩到 W-5、工具箱磁贴画到 W-33..W-5，旧取样列
#   240..247 会被磁贴盖住（读到蓝色染整条底栏）。改贴 W-4..W-2：
#   永远在清理区右缘之外、磁贴右缘之外、右边框（W-1）之左，三重安全。
# 标准帧（255 宽）= 列 251..253，与动态公式 range(W-4, W-1) 完全一致。
_FOOTER_CLEAN_SAMPLES = (251, 254)


def _footer_right_samples(W):
    """清理条带右侧净列：W-4..W-2（3 列中位，抗个别边框像素）。"""
    return range(W - 4, W - 1)


@lru_cache(maxsize=8)
def chat_tile_icon(size):
    """免费版聊天按钮：与其余磁贴同族的青蓝圆角块 + 白色对话气泡。

    纯绘制，不新增 png 资源（避免 spec 打包遗漏 / 深浅皮肤贴旧帧）。
    4 倍超采样后 LANCZOS 缩回，避免 逐像素 画圆角的硬台阶。
    """
    S = size * 4
    im = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, S - 1, S - 1), radius=int(S * 0.23),
                        fill=(45, 145, 215, 255))
    # 圆角对话气泡：主体 + 左下小尾巴
    bx0, by0, bx1, by1 = (int(S * .22), int(S * .27),
                          int(S * .78), int(S * .65))
    d.rounded_rectangle((bx0, by0, bx1, by1), radius=int(S * .12),
                        fill=(255, 255, 255, 255))
    d.polygon([(int(S * .30), int(S * .62)), (int(S * .30), int(S * .78)),
               (int(S * .46), int(S * .62))], fill=(255, 255, 255, 255))
    for cx in (.36, .50, .64):
        d.ellipse((int(S * (cx - .035)), int(S * .42),
                   int(S * (cx + .035)), int(S * .49)),
                  fill=(45, 145, 215, 255))
    out = im.resize((size, size), Image.LANCZOS)
    # LANCZOS 缩回会在圆角外留下 alpha=1~2 的淡边（实测角落 alpha=1），
    # 重贴时会与旧图标叠加变深。阈值清掉近乎全透明的像素，保留正常抗锯齿。
    r, g, b, a = out.split()
    a = a.point(lambda v: 0 if v < 8 else v)
    return Image.merge('RGBA', (r, g, b, a))


@lru_cache(maxsize=8)
def toolbox_tile_icon(size):
    """底栏工具箱按钮：统一青蓝圆角磁贴 + 白色工具箱（2026-11-17 用户拍板）。

    原版帧里烙的橙色箱子是全底栏唯一异色；换成与 chat/peacock 同族磁贴。
    纯绘制、4 倍超采样、淡边阈值清理 —— 与 chat_tile_icon 同一工艺。
    """
    S = size * 4
    im = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, S - 1, S - 1), radius=int(S * 0.23),
                        fill=(45, 145, 215, 255))
    W = lambda v: int(S * v)
    wh = (255, 255, 255, 255)
    # 提手（拱形把手）
    d.rounded_rectangle((W(.36), W(.13), W(.64), W(.32)),
                        radius=W(.06), outline=wh, width=max(2, W(.055)))
    # 箱体
    d.rounded_rectangle((W(.16), W(.32), W(.84), W(.80)),
                        radius=W(.07), fill=wh)
    # 中带（青蓝横条）+ 中央锁扣
    d.rectangle((W(.16), W(.50), W(.84), W(.58)), fill=(45, 145, 215, 255))
    d.rounded_rectangle((W(.44), W(.45), W(.56), W(.63)),
                        radius=W(.03), fill=wh)
    out = im.resize((size, size), Image.LANCZOS)
    r, g, b, a = out.split()
    a = a.point(lambda v: 0 if v < 8 else v)
    return Image.merge('RGBA', (r, g, b, a))


def footer_icon_boxes():
    """[(key, 资源名, 左沿 x)]；app.FOOTER 的点击热区必须与此一致。"""
    step = FOOTER_ICON_SIZE + FOOTER_ICON_GAP
    return [(k, n, FOOTER_ICON_X0 + i * step)
            for i, (k, n) in enumerate(FOOTER_ICON_ORDER)]


# 工具箱磁贴：贴底栏右缘（继承原版「黄工具箱贴右」的 resize 语义），
# 左端与第 6 枚 chat 磁贴（标准帧 x187..215）保持 FOOTER_ICON_GAP 级间距。
FOOTER_TOOLS_RIGHT = 33      # 磁贴右缘距窗口右边框 W-33..W-5


def footer_tools_tile_x(W):
    """工具箱磁贴左沿 x（标准帧 255 宽 → 222，与 chat 磁贴留 7px 间距）。"""
    return W - FOOTER_TOOLS_RIGHT


def _footer_clean_strip(canvas):
    """重建底栏图标区的干净背景（41 行 × (W-12) 列，覆盖 7..W-5）。

    逐行取同行左净列 x1..6 与右净列 W-4..W-2 的中位色，再做水平线性插值。
    与用户拍板的预览 make_footer_layout_preview.py::clean_bar 同一算法：
    保留底栏本身的纵向渐变和浅/深色皮肤，**不按亮度判断**（build49 曾因
    按亮度清「暗残留」把深色侧栏刷黑）。
    build133 起连原版烙的橙色工具箱（标准帧 x217..235）一起清掉，换成
    统一磁贴；右侧 4px（取样列 + 边框）不在清除范围内，保证幂等。
    """
    W, H = canvas.size
    y0 = H - FOOTER_BAR_H
    # 清理区右界按画布宽派生：W-5。右侧 4px 含取样列（W-4..W-2）与边框
    # （W-1），绝不清理 → 幂等。标准帧 255 宽时等价于 FOOTER_CLEAR_X。
    x0 = 7
    x1 = W - 5
    src = canvas.convert('RGB')
    strip = Image.new('RGBA', (x1 - x0, FOOTER_BAR_H), (0, 0, 0, 255))
    data = []
    for dy in range(FOOTER_BAR_H):
        y = y0 + dy
        left = [src.getpixel((x, y)) for x in (1, 2, 3, 4, 5, 6)]
        right = [src.getpixel((x, y))
                 for x in _footer_right_samples(W)]
        L = tuple(sorted(c[i] for c in left)[len(left) // 2] for i in range(3))
        R = tuple(sorted(c[i] for c in right)[len(right) // 2] for i in range(3))
        # 分母随清理区右界派生（原来硬编码 205 = 旧右界 206-1），
        # 否则右端渐变会被压平。
        for x in range(x0, x1):
            t = (x - 6) / float(x1 - 1 - 6)
            t = 0.0 if t < 0 else (1.0 if t > 1 else t)
            data.append(tuple(int(round(L[i] + (R[i] - L[i]) * t))
                              for i in range(3)) + (255,))
    strip.putdata(data)
    return strip


@lru_cache(maxsize=8)
def _peacock_tile_icon(size):
    """官方孔雀 + 同款青蓝圆角磁贴（方案 B），超采样后 LANCZOS 缩到目标尺寸。

    与用户拍板的预览 make_footer_layout_preview.py::peacock_tiled 同一算法：
    256px 圆角底 (45,145,215) radius=58，孔雀等比缩到 0.82 居中。
    ★ 绝不覆盖 assets_real/footer_peacock.png —— 那个资源还用于窗口/托盘
    图标，必须保持无底飘带的样子；这里只生成底栏专用的合成图。
    """
    S = 256
    tile = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(tile).rounded_rectangle(
        (0, 0, S - 1, S - 1), radius=58, fill=(45, 145, 215, 255))
    p = asset('footer_peacock')
    if p is not None:
        n = int(S * 0.82)
        tile.alpha_composite(p.convert('RGBA').resize((n, n), Image.LANCZOS),
                             ((S - n) // 2, (S - n) // 2))
    return tile.resize((size, size), Image.LANCZOS)


def _spring_kill_vertical_lines(canvas):
    """新春皮肤（index 14）专用：抹掉顶部标题栏/工具栏的金色竖线。

    ★ 2026-12-22 11:25 实机取证（用户反复标注「顶部几条竖线」的真正根因）：
      壁纸/实拍帧在窗口 x≈128~130 有一条金色挂绳（灯笼吊绳）。
      brand_title() 取 canvas 的 x=128..148 竖条**镜像平铺**到标题字区，
      于是这一条挂绳被复制成 x≈3/43/80/83/120/123 一排等距金色竖带；
      工具栏里 x≈128~130 那条是挂绳本体。此前几轮只改壁纸文件、没碰
      平铺链路和磁盘合成缓存帧，所以「改了看不到」反复出现。
      这里在最终出口按像素判据兜底抹除：只认「暖金/浅橙、细、竖直连续」
      的亮列，逐行用左右红底均值填平。品牌白字（R≈G≈B）、窗口按钮
      （x≥168）、金色工具图标（R-G≈31）、eakecn 金按钮（x≥133）、
      日历图标（x≥230）都不在命中范围，零误伤。
    """
    spring = (SKIN_INDEX == 14)
    if not spring:
        try:
            import json, brand
            with open(brand.data_path('skin.json'), encoding='utf-8') as _f:
                spring = int(json.load(_f).get('index', 0)) == 14
        except Exception:
            spring = False
    if not spring:
        return canvas
    try:
        import numpy as np
        arr = np.asarray(canvas.convert('RGBA')).astype(float)
        H, W = arr.shape[:2]
        # (y0, y1, x0, x1, kx0, kx1)：x0..x1 为基线取样窗，
        # kx0..kx1 为允许替换的全局 x 范围。
        # 标题栏取样 2..160（不含窗口按钮 x>=168），全部可替换；
        # 工具栏取样 116..142（跨过挂绳两侧），但只替换 124..132，
        # 金色工具图标 x<=123、eakecn 按钮 x>=133、日历 x>=230 一律不碰。
        changed = False
        for y0, y1, x0, x1, kx0, kx1, ref in (
                (0, 24, 2, 160, 2, 160, (88, 114)),   # 标题栏：字右净红底逐行基线
                (25, 64, 100, 160, 124, 132, None)):  # 工具栏：左右局部中位数
            y1, x1 = min(y1, H), min(x1, W)
            if y1 <= y0 or x1 - x0 < 18:
                continue
            sub = arr[y0:y1, x0:x1, :3].copy()
            # 标题栏左右邻域里混着品牌白字与相邻竖带，局部中位数会被拉亮
            # （实测抹完仍亮 26 级）。改用 gx=90..116 这段「无字无带」的
            # 净红底逐行中位数，竖带填进去后与周围逐像素同色系。
            row_base = (np.median(sub[:, ref[0]:ref[1]], axis=1)
                        if ref else None)
            for x in range(0, sub.shape[1]):
                gx = x0 + x
                if not (kx0 <= gx <= kx1):
                    continue
                # 逐行取左右各 12 列共 24 列的**中位数**作红底基线：竖带仅
                # 6px 宽只占 1/4，中位数稳落背景红底；取样窗太窄会被竖带
                # 自身污染（实测 12 列窗抹完仍亮 30 级）。
                if row_base is not None:
                    base = row_base
                else:
                    band = np.concatenate([sub[:, x - 14:x - 2],
                                           sub[:, x + 3:x + 15]], axis=1)
                    base = np.median(band, axis=1)
                c = sub[:, x]
                warm = ((c[:, 0] > 170) & (c[:, 0] - c[:, 1] > 25) &
                        (c[:, 1] - c[:, 2] > 15))
                hit = warm & (c.mean(axis=1) - base.mean(axis=1) > 20)
                if hit.sum() < 6:      # 必须竖直连续，排除图标亮笔画
                    continue
                sub[hit, x] = base[hit]
                changed = True
            arr[y0:y1, x0:x1, :3] = sub
        if not changed:
            return canvas
        return Image.fromarray(np.round(arr).clip(0, 255).astype('uint8'), 'RGBA')
    except Exception:
        return canvas


def _spring_goldify(canvas):
    """新春默认皮肤（index 14）专用：把 UI 骨架里的青蓝色控件染成香槟金。

    仅处理顶部条（含搜索按钮）、左侧分类列、底部栏三块；白色图标与红金
    背景保持原样，内容区用户快捷方式图标绝不触碰。非新春皮肤直接返回。
    """
    # ★ 11:10 运行时 SKIN_INDEX 可能被 _apply_skin 的自定义壁纸分支置成 -1
    #   （index 14 走 wallpaper_of → set_skin_bg），此时全局量不等于 14 但
    #   skin.json 里仍是 14。统一以 skin.json 为准，与 toolbar_icons /
    #   _draw_member_badge 同一口径，杜绝「顶部图标金了、控件还是蓝」。
    spring = (SKIN_INDEX == 14)
    if not spring:
        try:
            import json, brand
            with open(brand.data_path('skin.json'), encoding='utf-8') as _f:
                spring = int(json.load(_f).get('index', 0)) == 14
        except Exception:
            spring = False
    if not spring:
        return canvas
    try:
        import numpy as np
        W, H = canvas.size
        arr = np.asarray(canvas.convert('RGBA')).astype(np.float32)
        mask = np.zeros((H, W), bool)
        mask[24:min(96, H), :] = True              # 顶部工具条 + 搜索按钮
        mask[94:min(757, H), :35] = True           # 左侧分类磁贴列
        mask[max(0, H - 40):H, :] = True           # 底部磁贴栏
        r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
        cyan = (b > r + 16) & (b > 70) & (g > r + 6) & (arr[:, :, 3] > 0)
        sel = cyan & mask
        if not sel.any():
            return canvas
        lum = (0.299 * r + 0.587 * g + 0.114 * b)[sel]
        t = np.clip((lum - 55.0) / 155.0, 0.0, 1.0)
        arr[:, :, 0][sel] = 152.0 + t * (255.0 - 152.0)
        arr[:, :, 1][sel] = 98.0 + t * (224.0 - 98.0)
        arr[:, :, 2][sel] = 30.0 + t * (152.0 - 30.0)
        return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), 'RGBA')
    except Exception:
        return canvas


def footer_rebrand(canvas):
    """底栏：重建干净背景 + 左侧磁贴组 + 右缘工具箱磁贴（全族青蓝）。"""
    W, H = canvas.size
    y0 = H - FOOTER_BAR_H
    canvas.paste(_footer_clean_strip(canvas), (7, y0))
    y = y0 + (FOOTER_BAR_H - FOOTER_ICON_SIZE) // 2
    for key, name, x in footer_icon_boxes():
        # B 方案：官方 logo 与其余四枚一样是青蓝圆角磁贴，完全同族。
        # chat 是纯绘制磁贴（无 png 资源），与第 6 枚共用同一份布局表。
        if key == 'peacock':
            ic = _peacock_tile_icon(FOOTER_ICON_SIZE)
        elif key == 'chat':
            ic = chat_tile_icon(FOOTER_ICON_SIZE)
        else:
            ic = asset(name)
        if ic is None:
            continue
        if ic.size != (FOOTER_ICON_SIZE, FOOTER_ICON_SIZE):
            ic = ic.resize((FOOTER_ICON_SIZE, FOOTER_ICON_SIZE), Image.LANCZOS)
        canvas.alpha_composite(ic, (x, y))
    # 工具箱磁贴：贴右缘（继承原版「黄工具箱贴右」resize 语义），
    # 与 chat 磁贴（左组末枚 x187..215）保持 ~7px 间距，不再粘连。
    canvas.alpha_composite(toolbox_tile_icon(FOOTER_ICON_SIZE),
                           (footer_tools_tile_x(W), y))


def repatch_footer_icons(canvas):
    """就地重贴整条底栏图标（已渲染好的静态首屏帧 / 用户缓存帧）。

    与正常渲染共用 footer_rebrand，保证逐像素一致；背景净列取自 x1..6 与
    x200..210，旧图标烙在 x7..188 不影响取样 → 幂等，浅/深色皮肤都安全。
    """
    out = canvas.convert('RGBA')
    footer_rebrand(out)
    return out


# 兼容 build54 时期的旧调用名（静态帧修补脚本 / 离线验证脚本）。
repatch_footer_gear = repatch_footer_icons


def draw_footer(canvas):
    # 整条底栏贴图（原程序 逐像素 裁切，含牛头/箱子）；淘/2345 由 footer_rebrand 清除
    im = asset('footer_strip')
    if im:
        canvas.alpha_composite(im, (0, 757))
    else:
        paste(canvas, 'foot_ox', 7, 758)   # 工具箱由 footer_rebrand 贴磁贴
    footer_rebrand(canvas)


def _contain_icon(ic, box=30):
    """等比缩放居中到 32x32 透明底，避免非方图标被拉伸/裁切。"""
    w, h = ic.size
    if w == 0 or h == 0:
        return ic
    s = min(box / w, box / h)
    nw, nh = max(1, int(round(w * s))), max(1, int(round(h * s)))
    ic = ic.resize((nw, nh), Image.LANCZOS)
    cv = Image.new('RGBA', (32, 32), (0, 0, 0, 0))
    cv.alpha_composite(ic, ((32 - nw) // 2, (32 - nh) // 2))
    return cv


def _v_gradient(top, bottom, size=32):
    """竖直渐变 RGBA 图（top/bottom 为 (r,g,b)），用于同色系图标底片。"""
    g = Image.new('RGBA', (size, size))
    tr, tg, tb = top
    br, bg, bb = bottom
    px = g.load()
    for y in range(size):
        t = y / max(1, size - 1)
        r = int(tr + (br - tr) * t)
        gg = int(tg + (bg - tg) * t)
        b = int(tb + (bb - tb) * t)
        for x in range(size):
            px[x, y] = (r, gg, b, 255)
    return g


def _folder_blue(size=32):
    """清爽蓝文件夹（同色系，替代系统默认黄/旧色）。"""
    img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([3, 9, size - 3, size - 4], radius=4, fill=(36, 118, 168, 255))
    d.polygon([(7, 9), (13, 4), (20, 4), (16, 9)], fill=(36, 118, 168, 255))
    d.rounded_rectangle([6, 12, size - 6, size - 7], radius=3,
                        outline=(150, 205, 232, 220), width=1)
    return img


def _item_fallback(name, size=32):
    """缺图标兜底：青蓝渐变圆角方片 + 白色首字（现代 app 图标风，替代旧灰盒）。"""
    img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    grad = _v_gradient((46, 139, 192), (120, 200, 224), size)
    mask = Image.new('L', (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [2, 2, size - 2, size - 2], radius=7, fill=255)
    grad.putalpha(mask)
    img.alpha_composite(grad)
    ch = (name or '?')[0] if name else '?'
    f = font('msyh', 17)
    d = ImageDraw.Draw(img)
    d.text((size // 2, size // 2 + 1), ch, font=f,
           fill=(255, 255, 255, 255), anchor='mm')
    return img


def _item_fallback_flat(name, size=32):
    """缺图标兜底：扁平青蓝圆角方片 + 白色首字（参考办公图标扁平风）。"""
    img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([2, 2, size - 2, size - 2], radius=7, fill=(38, 124, 176, 255))
    d.rounded_rectangle([5, 5, size - 5, size - 5], radius=5,
                        outline=(120, 195, 224, 170), width=1)
    ch = (name or '?')[0] if name else '?'
    f = font('msyh', 17)
    d.text((size // 2, size // 2 + 1), ch, font=f,
           fill=(255, 255, 255, 255), anchor='mm')
    return img


def _draw_items(canvas, items, selected=None, start=0, W=255, H=796,
                hide_sub=False, name_blue=False):
    """真实桌面文件网格（原程序活体基准：2 列大项）。

    每项结构（原程序实测 2026-10-29 投影复核）：
      · 左侧 32x32 真实系统图标（浏览器/程序图标，非彩色方块）
      · 右侧第一行：名称（黑，微软雅黑 12），相对图标 (+36, +4)
      · 右侧第二行：.url 的 URL / .lnk 的目标路径（灰，宋体 10），相对图标 (+36, +22)
    布局：列起点 x=37，列步距 108（2 列：37 / 145）；首行 y=131，行步距 42。
    （此前为猜测值 40/145/104/75，与原程序不符，已按实测修正）
    selected 为选中项 path 集合，命中则画浅蓝高亮底。
    start 为滚动起始序号（2026-11-02 内容区滚轮滚动，1 行=2 项）。
    W/H 为窗口尺寸（2026-11-02 resize 自适应：行数随内容区高度）。
    """
    import icon_util
    d = ImageDraw.Draw(canvas)
    # 原程序实测几何（2026-10-31 用「空态帧 vs 有条目帧」差分定位）：
    #   列起点 x=37/146（列宽 108），首行 y=130，行距 41，单元格 108x36。
    # 2026-11-06：列数随窗口宽度增加（原程序拉宽后把条目并进同一行），
    #   255 宽仍为 2 列，逐像素不变；见 content_cols()。
    x0, y0, cw, ch = CONTENT_X0, CONTENT_Y0, CONTENT_CW, CONTENT_CH
    cols = content_cols(W)
    max_rows = ((H - 41) - y0) // ch
    f_name = font('msyh', 12)
    f_sub = font('simsun', 10)
    sel_set = selected or set()
    for i, it in enumerate(items[start:start + cols * max_rows]):
        c, r = i % cols, i // cols
        x, y = x0 + c * cw, y0 + r * ch
        name = (it.get('name') if isinstance(it, dict) else None) or str(it)
        # build432 / 1.3.9：卡片显示名统一隐藏 .lnk 后缀（兜底覆盖历史数据与
        # 内置项）；只影响显示文字，数据里的 name / path 均不改，图标缓存不变。
        if len(name) > 4 and name.lower().endswith('.lnk'):
            name = name[:-4]
        sub = ''
        path = ''
        target = ''
        ic_file = ''
        if isinstance(it, dict):
            sub = it.get('url') or it.get('target') or ''
            path = it.get('path') or ''
            target = it.get('target') or ''
            ic_file = it.get('icon') or ''
        # ---- 原程序单元格像素（逐像素 铁律：直接拷贝，不重绘）----
        # 原程序内置项（软件/常用、网址/推荐网站）在原程序帧里就是这些像素，
        # 已从原程序帧逐格抠出 assets_real/items/*.png，直接贴回网格原位。
        cell = it.get('cell') if isinstance(it, dict) else None
        cell_icon = None
        if hide_sub and cell and os.path.isfile(cell):
            # ★ build412/413：网址内置项的 cell 整格烙着**粗体名称 + https 网址**。
            #   只取左侧 32x32 图标交回通用路径，名称由通用路径绘制（亚蓝内置项
            #   蓝色、用户自添项原深灰，均常规字重），第二行网址不再出现。
            try:
                _cm = Image.open(cell).convert('RGBA')
                if _cm.width >= 32 and _cm.height >= 32:
                    cell_icon = _cm.crop((0, 0, 32, 32))
                    cell = None
            except Exception:
                pass
        if cell and os.path.isfile(cell):
            try:
                im_cell = Image.open(cell).convert('RGBA')
                if path and path in sel_set:
                    # 选中态：原程序选中为整格浅蓝底，此处把单元格与浅蓝按 0.35 混合
                    tint = Image.new('RGBA', im_cell.size, (190, 226, 248, 255))
                    im_cell = Image.blend(im_cell, tint, 0.35)
                # ★ build406（2026-12-07 用户「红框内的条目背景不能删除，
                #   一定要有是吗？」）：cell 是 108x36 整格 PNG，整块烙着均匀
                #   浅青底 (182,220,223)，图标/名称/URL 画在上面；一排排底块
                #   连成一片＝用户说的「内容区像贴上去一层、下面还有一层图」。
                #   把这块底色抠成透明，只留图标与文字，露出 _clear_content
                #   铺的干净壁纸。用户自添条目本来就没底块，这样整列才一致。
                #   抗锯齿柔边与底色差大，自动保留，不会留白边。
                try:
                    import numpy as _np
                    _a = _np.asarray(im_cell).copy()
                    _d = _np.abs(_a[:, :, :3].astype(_np.int16)
                                 - _np.array([182, 220, 223],
                                             dtype=_np.int16)).sum(2)
                    _a[_d < 26, 3] = 0
                    im_cell = Image.fromarray(_a)
                except Exception:
                    pass
                canvas.alpha_composite(im_cell, (x, y))
                continue
            except Exception:
                pass
        # 选中高亮底（原程序实测：浅蓝圆角块）
        if path and path in sel_set:
            rr(d, (x - 3, y - 3, cw - 6, ch - 5), 4, fill=(190, 226, 248, 255))
        # 真实系统图标（原程序显示浏览器/程序真实图标，非彩色方块）
        ic = cell_icon  # build412：网址内置项从 cell 只取图标，不贴整格
        ic_asset = it.get('icon_asset') if isinstance(it, dict) else None
        if ic_asset and os.path.isfile(ic_asset):
            try:
                ic = Image.open(ic_asset).convert('RGBA')
            except Exception:
                ic = None
        if ic is None and ic_file and os.path.isfile(ic_file):
            try:
                ic = Image.open(ic_file).convert('RGBA').resize((32, 32), Image.LANCZOS)
            except Exception:
                ic = None
        # ★ build306：网址条目用真实站点 favicon（不再统一地球占位）。
        #   未命中时 web_favicon 后台抓取并立即返回 None，这里落回原地球图标，
        #   抓好后由 app 的图标轮询低频重绘，用户看到的是逐个换上真 logo。
        is_url_item = (isinstance(it, dict)
                       and (str(it.get('kind') or '') == 'url'
                            or str(path or '').startswith('url:')))
        if ic is None and is_url_item:
            try:
                ic = icon_util.web_favicon(sub or path, 32)
            except Exception:
                ic = None
        if ic is None and path:
            ic = icon_util.file_icon(path, 32)
        # ★ 2026-11-23：快捷方式本体取不到图标时，退回目标 exe 再取一次。
        #   厂商 logo 挂在 exe/程序资源上，.lnk 只是壳；路径失效或壳图标异常
        #   时仍优先显示原厂图标，不落到首字方块。单元格顺序/贴片语义不动。
        if ic is None and target:
            ic = icon_util.file_icon(target, 32)
        if ic is not None:
            if ic.size != (32, 32):
                if os.path.isdir(path or ''):
                    # 文件夹：沿用当前系统图标（不替换，保持用户所见）
                    ic = ic.resize((32, 32), Image.LANCZOS)
                else:
                    # 程序/exe 等：等比居中，避免直接拉伸变形
                    ic = _contain_icon(ic)
            canvas.alpha_composite(ic, (x, y))
        else:
            # 缺图标：柔和圆角片 + 名称首字（替代旧灰盒占位）
            canvas.alpha_composite(_item_fallback(name), (x, y))
        # 名称（过长截断）
        # 默认 255 宽沿用原程序硬截断（9 字符）；扩展宽度时按可用宽截断：
        # 非末列限在本列内（不得穿入下一列），末列延伸到内容区右缘。
        if W > 255:
            # 拉宽后每一列都独立截断（原程序实拍：宽窗口下文字只在本列内），
            # 不再把末列文字一路拉到窗口右缘。
            col_right = x0 + (c + 1) * cw - 6
            maxw = col_right - (x + 36) - 4
            label = _fit(name, d, f_name, maxw)
        else:
            label = name if len(name) <= 9 else name[:8] + '…'
        # build413：只有亚蓝自家内置入口（nn: 虚拟路径）名称用蓝色常规字重，
        # 用户自己收藏的网址沿用原深灰字体；两者都不再加粗、都不显示网址行。
        _blue = bool(name_blue and str(path or '').startswith('nn:'))
        d.text((x + 36, y + 4), label, font=f_name,
               fill=(45, 145, 215) if _blue else (45, 50, 55))
        # 第二行：URL / 目标路径（原程序硬截断约 10 字符，无省略号，如 http://www / C:\Program）
        # build412：网址分类隐藏网址行，只显示名称。
        draw_sub = '' if hide_sub else sub
        if draw_sub:
            if W > 255:
                col_right = x0 + (c + 1) * cw - 6
                sub2 = _fit(sub, d, f_sub, col_right - (x + 36) - 4)
            else:
                sub2 = sub[:10] if len(sub) > 10 else sub
            d.text((x + 36, y + 22), sub2, font=f_sub, fill=(140, 150, 160))


def _clear_left_bevel(canvas, y0=0, y1=None, width=0):
    """抹掉窗口最左侧贯穿的浅色竖带（x=1..width ← x=0 边框色）。

    ★ build247（2026-11-25 用户怒斥「画蛇添足整一条蓝色外框」）：
      撤销默认抹除。build244 抹 x=1,2、build245 抹 x=3，把原生 1px 边框
      加粗成 3~4px；浅色皮肤下 x=0 是亮蓝 #0766ad，这条被加粗的带子就是
      用户看到的「蓝色外框」，越抹越糟。而用户反复说的「白条/白丝」其实
      在搜索框那一栏、根本不是窗口最左边框（那是 build246 的
      beautify_search 描边修正负责的）。故默认 width=0（不抹任何列），
      保留函数 + env 机制供回退：YLAN_LEFT_BEVEL=0 且
      YLAN_LEFT_BEVEL_WIDTH=1..4 时才抹。别再默认抹左边框！

    build244 修正：build243 曾把 x=1 抹成邻列 x=2 色，但原程序 x=1/x=2
    本就同色浅青（boot 帧烤死），等于没抹，用户仍见白条。原程序逐像素
    确认浅带是 x=1,x=2 两列、x=0 才是深蓝外边框，故整列并入 x=0，
    让边框全程一条深蓝、无横向断层。env `YLAN_LEFT_BEVEL=1` 回退；
    `YLAN_LEFT_BEVEL_WIDTH` 调抹除列数（0~4，默认 2）。

    ★ build246（2026-11-25 用户二次回报「白丝没去掉，边框反而更明显」）：
      拿 build245 原程序截图逐像素对齐（窗口外有 5px 系统阴影，程序 x=原程序 x-5）
      查明用户反复说的「搜索左边白条/白丝」根本不是窗口最左浅青带，而是
      `beautify_search` 画搜索框时自身左边缘那条 #bac6ce 灰描边（程序 x=8）；
      build244 抹 x=1,2、build245 再抹 x=3 都改错了对象，且抹 x=3 把边框从
      3px 加粗成 4px，用户明确抱怨「多了一条更明显边框线」。故默认宽度
      3 → 2（退回 build244），白丝改在 beautify_search 内消除。
      x=4 起是壁纸本体，不抹。env `YLAN_LEFT_BEVEL_WIDTH`（0~4）仍可调。
    """
    try:
        import numpy as _np
        a = _np.asarray(canvas.convert('RGBA')).copy()
        h, w = a.shape[:2]
        y1 = h if y1 is None else min(h, y1)
        ys = slice(max(0, y0), y1)
        for x in range(1, max(0, min(4, int(width))) + 1):
            if x < w:
                a[ys, x, :3] = a[ys, 0, :3]
        p = Image.fromarray(a, 'RGBA')
        canvas.paste(p)
    except Exception:
        pass
    return canvas


def _inner_bevel(canvas, alpha=0.39):
    """原程序 逐像素：窗口内缘 1px 高光（局部背景 + 39% 白），画在所有内容之上。

    原程序实测（shots/real_full.png 逐列/逐行采样）：
      · 左 x=1、右 x=253、上 y=1 三边各有一条**贯通实线**的高光，
        颜色 = 该处局部背景与白色按 ~0.39 混合（y40/300/700 三处算得 0.39/0.36/0.36）。
      · 此前重制完全没画这三条线，于是侧栏图标贴图边缘只在 x=2 留下
        断续（y62-249 共 5 段）的暗痕 —— 肉眼即「虚线」。原程序是实线。
    """
    rgb = canvas.convert('RGB')
    w, h = rgb.size
    hi = Image.blend(rgb, Image.new('RGB', (w, h), (255, 255, 255)),
                     alpha).convert('RGBA')
    canvas.paste(hi.crop((2, 0, 3, h)), (1, 0))              # 左 x=1  ← x=2
    canvas.paste(hi.crop((w - 3, 0, w - 2, h)), (w - 2, 0))  # 右 x=253 ← x=252
    canvas.paste(hi.crop((0, 2, w, 3)), (0, 1))              # 上 y=1  ← y=2


# ---------------- 活体 6 分类布局（软件/文件/视频/图片/系统/网址） ----------------
# 对齐「活体现役原程序」（2026-10-30 原程序逐类抓图实测）：直接贴各分类原程序整帧，
# 侧栏高亮 + 标签行 + 内容区 全部来自原程序像素，逐像素 100%。
# 各分类整帧：assets_real/live_real_<eng>.png
LIVE_DEFAULT = '软件'     # 活体默认选中顶部（逐像素 100%）


def _cat_eng(cat):
    import nn_data
    # ★ 2026-11-14：CAT_ENG 里自定义分类可能是空串（历史数据），必须当成
    #   缺失处理，否则 real_frame_name 拼出的帧名取不到资源，整窗掉进
    #   draw_window 的降级分支（原程序标题 + 默认浅蓝皮肤）。
    return nn_data.CAT_ENG.get(cat) or 'software'


_CONTENT_BG_ROWS = None
_CLEAN_CACHE = None


def content_clean():
    """默认皮肤的「内容区干净底」（assets_real/content_clean.png）。

    ★ 为什么不能拿原程序整帧当擦除源（2026-11-03 用户报「桌面图标又出现、
      内容重叠」的根因）：live_real_*.png 的内容区**烙着抓图那台机器的桌面
      条目**（香蕉/项目/材料/us.e…）和空态云朵。用它擦除 ≠ 擦干净，
      而是把另一页的幽灵图标原样贴回来 —— 切到「常用」也能看见桌面文件夹。

    这张底由 _mk_clean_content.py 生成：19 张整帧跨帧中位数（条目被其他帧的
    空白压掉）+ 只信「无条目行」的行主色曲线重建纵向渐变，最后抹掉烙印在
    右缘的橙色滚动条。内容区内部是纯色，边缘高光/分隔线直接取中位数原值。
    """
    global _CLEAN_CACHE
    if _CLEAN_CACHE is None:
        try:
            _CLEAN_CACHE = Image.open(
                os.path.join(HERE, 'assets_real',
                             'content_clean.png')).convert('RGBA')
        except Exception:
            _CLEAN_CACHE = False
    return _CLEAN_CACHE or None


def _content_bg_rows():
    """空态帧内容区「逐行主色」（用于擦除旧条目、保留纵向渐变）。

    原程序内容区背景带细纹理（众数占比仅 0.2，不能填纯色），但纵向色值变化极小
    (182-191, 220-226, 223-230)，故按行取主色即可近似还原。
    取主色时排除纯白像素——空态帧 y≈371-430 有「拖入或右键添加图标」白色提示，
    不排除会把那几行算成白色。
    """
    global _CONTENT_BG_ROWS
    if _CONTENT_BG_ROWS is not None:
        return _CONTENT_BG_ROWS
    import numpy as np
    import nn_data
    rows = []
    try:
        p = os.path.join(HERE, 'assets_real',
                         nn_data.real_frame_name('文件', '桌面文件') + '.png')
        a = np.asarray(Image.open(p).convert('RGB')).astype(int)
        for y in range(130, 757):
            row = a[y, 40:250]
            keep = row[(row.sum(1) < 700)]        # 排除近白像素
            src = keep if len(keep) else row
            v, c = np.unique(src, axis=0, return_counts=True)
            rows.append(tuple(int(x) for x in v[c.argmax()]))
    except Exception:
        rows = [(186, 222, 228)] * (757 - 130)
    _CONTENT_BG_ROWS = rows
    return rows


_FLAT_PATCH_CACHE = {}


def _clear_content(canvas, W=255, H=796):
    """内容卡清理：只擦掉原程序帧烙印的旧条目，且必须与下方壁纸无缝连续。

    ★ 2026-11-06 用户报「为什么一个界面两个背景色」（原程序截图 255x796）：
      旧实现从下半挑「最平坦的一块壁纸」**重复贴满 y130..376**，于是
      y=376 处出现硬接缝——上半是均匀纯色 (175,184,186)（离线复现已逐
      像素吻合用户截图），下半是原程序连续壁纸 (195,209,209) 带气泡/山形/
      竖向光影。原程序的 skinbackground 是**一整张连续壁纸**，内容卡
      不该被抹平成一整块色板。
      更早的「整片擦成纯色 / 平铺渐变」又造出 y620 平铺接缝（2026-11-04
      两次报修）。两头都不能再犯：上半要盖住烙印，但不能丢失壁纸纹理；
      下半一个像素都不能动。

    现在逐行处理前 6 行（y130..376，原程序帧烙印条目最多 4 行、动态条目
    首屏 6 行）：
      · 源像素取下半干净壁纸段的同一偏移行 y' = 376 + (y-130)，保留壁纸
        本身的横向纹理（不是一块纯色重复 6 次）；
      · 再按「该行左侧未被烙印污染的内容卡边缘 x34..37 的真实色」逐行
        校正整行色值，使纵向色曲线与 y>=376 的原帧自然接续；
      · 只 paste 这一矩形，y>=376 与窗口其它区域逐像素不变。
    """
    # ★ 主路径：逐行背景主色整片重建（2026-12-07 build405）。
    #   build404 误把「当前原程序帧自身 y310..450 段」当干净壁纸纵向拉伸铺满：
    #   该段只在 software/desksoft 等少数帧干净，在「网址/推荐网站」里明明
    #   烙着新浪微博/当当网/http:// 旧条目（逐行暗像素 93/88），被拉成一条条
    #   重复条纹；新条目再叠上去 → 用户报「内容区一层层堆起来、行间黑条码、
    #   橙蓝色块、半透明网址、左边错位」。这正是 content_clean() 注释里
    #   「不能拿原程序整帧当擦除源」警告过的错误；且横向覆盖 x34..253 擦掉了
    #   左边缘高光、纵向拉伸把那条竖线也拉花，于是「左边错位」。
    #   修法：不裁带子、不拉伸、不平铺、不引外部模板。逐行从「当前帧」取
    #   背景主色（掩掉深色文字/条码与彩色图标），整片铺满 x34..253 /
    #   y130..H-41：色系 100% 跟随当前皮肤（不会「一个界面两个背景色」）、
    #   纵向渐变保留、零烙印、零接缝、零条纹。8 张原程序帧离屏自检
    #   「网址/推荐网站」暗像素 OLD 11488 → NEW 0。
    try:
        import numpy as np
        import warnings as _warnings
        Wc, Hc = canvas.size
        x0, x1 = 34, min(Wc - 2, 253)
        y0, y1 = 130, min(Hc - 41, 810)
        if y1 <= y0 or x1 <= x0:
            return
        c = np.asarray(canvas.convert('RGB')).astype(np.float64)
        sub = c[y0:y1, x0 + 4:x1 - 4]
        sm = sub.sum(2)
        sat = sub.max(2) - sub.min(2)
        keep = (sm > 500) & (sat < 50)      # 排除深色文字/条码、彩色图标
        with np.errstate(all='ignore'), _warnings.catch_warnings():
            _warnings.simplefilter('ignore', RuntimeWarning)
            cur = np.nanmedian(np.where(keep[..., None], sub, np.nan), axis=1)
        bad = ~np.isfinite(cur).all(1)
        if bad.any():
            # 整行被烙印占满：按原程序内容区纵向渐变兜底
            ks = np.where(bad)[0] / float(max(1, y1 - y0 - 1))
            cur[bad] = np.stack([183 + 14 * ks, 220 + 9 * ks,
                                 229 + 6 * ks], axis=1)
        # ★ build409（2026-12-07 用户「更换皮肤又出现老毛病」）：上半的
        #   灰白/浅青烙印底块同样满足 keep 的「亮 + 低饱和」判据，逐行取
        #   本行主色会把整片内容区刷成烙印色，与下半真实壁纸形成
        #   「上半灰白底块 + 下半浅青」两层接缝（皮肤 4/7/13/-1 实测）。
        #   修法：背景色只从下半 y>=376 干净区取逐行主色做参考曲线，轻微
        #   平滑后铺满下半；上半统一用参考首行色，y376 处上下颜色完全相等
        #   → 零接缝、零烙印、零外部模板，色系 100% 跟随当前皮肤。
        #   绝不从上半任何一行取样（防回退，见 deploy.py B4）。
        n = y1 - y0
        # ★ build412：窗口可拉高（用户实机 255x851），reframe 在原生帧
        #   796 以下补的是白色；若把 y>=796 纳入参考曲线，整片内容区会被
        #   刷成白色（本机复现）。参考色只取原生帧以内的 y376..795。
        #   标准 796 高度下 ref_end==n，逐像素行为与 build411 完全一致。
        ref_end = min(y1, 796) - y0
        cs = max(1, min(ref_end - 2, 376 - y0))
        ref = cur[cs:ref_end].copy()
        k = 11
        kpad = np.pad(ref, ((k // 2, k // 2), (0, 0)), mode='edge')
        ker = np.ones(k, dtype=np.float64) / k
        ref_s = np.stack([np.convolve(kpad[:, ch], ker, mode='valid')
                          for ch in range(3)], axis=1)
        bg = np.empty((n, 3), dtype=np.float64)
        bg[:cs] = ref_s[0]
        if ref_s.shape[0] >= n - cs:
            bg[cs:] = ref_s[:n - cs]
        else:
            bg[cs:cs + ref_s.shape[0]] = ref_s
            bg[cs + ref_s.shape[0]:] = ref_s[-1]  # 超出原生帧沿用末行色
        c[y0:y1, x0:x1] = bg[:, None, :]
        canvas.paste(Image.fromarray(
            np.clip(c, 0, 255).astype(np.uint8)).convert('RGBA'), (0, 0))
        return
    except Exception:
        pass

    # ---- 无 numpy 兜底：整片纵向渐变（CONTENT_HI→CONTENT_LO），绝不留烙印 ----
    try:
        Wc, Hc = canvas.size
        x0, x1 = 34, min(Wc - 2, 253)
        y0, y1 = 130, min(Hc - 41, 810)
        if y1 > y0 and x1 > x0:
            d = ImageDraw.Draw(canvas)
            for yy in range(y0, y1):
                k = (yy - y0) / float(max(1, y1 - y0 - 1))
                col = tuple(int(CONTENT_HI[i] + (CONTENT_LO[i] - CONTENT_HI[i]) * k)
                            for i in range(3)) + (255,)
                d.line((x0, yy, x1, yy), fill=col)
        return
    except Exception:
        pass

    # ---- 历史兜底（numpy 不可用时）：旧的「最平坦块」擦除 ----
    # 这里**故意保持 2 列**：只负责盖掉标准帧左段 x37..243 里烙印的旧条目。
    # 拉宽后 x243 以右由 reframe 铺成纯净壁纸，本就无烙印，若按新列数把同一块
    # patch 平铺到整行，反而会制造重复纹理（2026-11-06 已修过同类瑕疵）。
    x0, y0, cw, ch, cols = 37, 130, 108, 41, 2
    bottom = H - 41
    if bottom <= y0:
        return
    # 从当前整帧内容卡里挑一块最平坦、且尽量贴近条目区下沿的干净壁纸。
    # 评分 = 局部对比度 + 距离惩罚；按皮肤/尺寸缓存，一次渲染只算一次。
    key = (SKIN_INDEX, W, H, _bg_token())
    py = _FLAT_PATCH_CACHE.get(key)
    if py is None:
        py = max(y0 + 6 * ch, 380)
        try:
            import numpy as _np
            _a = _np.asarray(canvas.convert('RGB'))
            _lo = max(y0 + 6 * ch, 380)
            _hi = max(_lo + 1, bottom - ch)
            _best = None
            for _y in range(_lo, _hi, 6):
                _blk = _a[_y:_y + ch, x0:x0 + cw].astype(_np.float32)
                _std = float(_blk.std(axis=(0, 1)).mean())
                _score = _std + 0.01 * abs(_y - (_lo + 40))
                if _best is None or _score < _best[0]:
                    _best = (_score, _y)
            if _best:
                py = _best[1]
        except Exception:
            pass
        _FLAT_PATCH_CACHE[key] = py
    py = max(y0, min(py, bottom - ch))
    # 每列各取一块（保留该列的横向渐变），逐格贴回，盖掉烙印条目。
    patches = []
    for c in range(cols):
        _x = x0 + c * cw
        patches.append(
            canvas.crop((_x, py, min(_x + cw, W - 2), py + ch)).convert('RGBA'))
    # 只清前 6 行：原程序帧烙印条目最多 4 行，动态条目首屏 6 行；
    # y376 以下保持整帧原样，连续壁纸的气泡与云朵完整保留。
    last = min(bottom, y0 + 6 * ch)
    for y in range(y0, last, ch):
        for c in range(cols):
            p = patches[c]
            if not p.width or not p.height:
                continue
            hh = min(ch, bottom - y)
            canvas.alpha_composite(
                p if hh == ch else p.crop((0, 0, p.width, hh)),
                (x0 + c * cw, y))
    return
    # 旧版「擦除整卡 + 平铺 / 拉伸 / 纯色填充」逻辑已废弃：那些都是在
    # 重画原程序已经给好的整张壁纸，会制造分界与接缝。以下保留为历史注释，
    # 永不执行。
    # ★ 自定义壁纸：原程序帧里带的是「抓图当时的条目图标/文字」，必须整片换成
    #   当前壁纸的分区背景层，直接贴 bg_layer（全尺寸），最干净。
    pass


def _is_pristine(cat, tab, items, sort_key, selected):
    """是否为「原程序原样」：条目与原程序帧内置项同名同序、未排序、无选中。

    是则直接沿用原程序整帧像素（逐像素 100%），不做任何覆盖绘制。
    """
    # 2026-11-02：恒 False。原程序帧内容区烙着抓图机器的 7 个条目，与内置数据
    # （网址导航等 4 项）不一致，「原样直通」会让画面出现看得见点不着的幽灵
    # 图标。默认态也走「清空 + 按数据重绘」，保证所见即可点。
    return False


_CLOUD_CACHE = None


def _cloud_img():
    """原程序空态提示云朵（assets_real/cloud_empty.png，从 live_real_file 干净帧抠出）。
    原程序行为：任何分类/标签内容为空时，内容卡中央显示
    「＋ 拖入或右键添加图标」云朵气泡（用户 2026-11-02 截图指定）。"""
    global _CLOUD_CACHE
    if _CLOUD_CACHE is None:
        try:
            _CLOUD_CACHE = Image.open(
                os.path.join(HERE, 'assets_real', 'cloud_empty.png')).convert('RGBA')
        except Exception:
            _CLOUD_CACHE = False
    return _CLOUD_CACHE or None


# ★ 统一几何契约（build408，2026-12-07 用户明确给的方向）：
#   「右边的外框始终有一条边框线，我们的所有内容分类等都应该在这个框内，
#    包括滚动条，不能覆盖到边框黑色外面整体。」
#   窗口最右一列 x=W-1 是 1px 深色窗口边框线（原程序像素实测：默认皮肤
#   (6,88,150)、米黄大理石皮肤 (90,80,52)），x=W-2 是内侧浅高光。
#   此前各面板各写各的 right：聊天面板让 5px、便签面板直接铺到 self.width()
#   （build391「盖住底图假滚动条」），于是便签把整条边框线盖掉 → 用户看到
#   「内容区像堆了一层、右边溢出、整体突兀」。滚动条又贴到窗口边，越出框。
#   今后所有内嵌面板 / 滚动条的右边界一律用 panel_right_exclusive(W)，
#   底图层由 _ensure_frame_edge() 在最终出口把那一列补回来，双保险。
FRAME_EDGE_W = 1


def panel_right_exclusive(W):
    """内嵌面板 QRect 的右边界（exclusive）：留出 W-1 那列边框线。"""
    return W - FRAME_EDGE_W


def _ensure_frame_edge(canvas):
    """底图最终出口：把 x=W-1 那 1px 边框线补成连续的同色线。

    Qt 子控件在父窗 paintEvent 之后绘制，底图层补线救不了被面板盖住的情况
    （那由 panel_right_exclusive 的几何约束解决）；本函数负责的是条目网格、
    手绘滚动条、标签带、侧栏补贴这些**底图绘制**把边框线压花/压断的情况。
    取该列亮度最低 40% 的中位色，任何皮肤下都能还原出原本的深线。
    """
    try:
        W, H = canvas.size
        if W < 8 or H < 8:
            return
        px = canvas.load()
        vals = []
        for y in range(H):
            p = px[W - 1, y]
            r, g, b = p[0], p[1], p[2]
            vals.append((r + g + b, (r, g, b)))
        vals.sort(key=lambda t: t[0])
        n = max(1, int(len(vals) * 0.4))
        dark = vals[:n]
        r, g, b = dark[len(dark) // 2][1]
        for y in range(H):
            px[W - 1, y] = (int(r), int(g), int(b), 255)
    except Exception:
        pass


def _draw_live_content(canvas, cat, tab, items, display_mode, sort_key, selected,
                       scroll=0, size=None, force_redraw=False):
    """内容区：有条目→按已有逻辑绘制；无→原程序整帧已含正确内容（空态/真实条目），不动。
    仅当确实存在动态条目时才覆盖绘制，默认态保持原程序像素 100%。"""
    import nn_data
    W, H = _win_wh(size)
    if not items:
        # 空态必须整卡擦掉：原程序帧里烙着抓图机器的条目，任何皮肤下都不允许
        # 原样露出（2026-11-02 前只在自定义壁纸时擦，内置皮肤下幽灵图标
        # 全数保留 —— 用户报「图标点击无效」的根因）。
        _clear_content(canvas, W, H)
        cloud = _cloud_img()
        if cloud is not None:
            # 原程序空态提示云朵（196x146），内容区内居中（原程序 resize 取证：
            # 拉高/拉宽后云朵随内容区居中）
            cx = 34 + (W - 10 - 34 - cloud.width) // 2
            cy = 130 + (H - 41 - 130 - cloud.height) // 2
            canvas.alpha_composite(cloud, (cx, cy))
        return
    # 原程序原样（内置项、未排序、未选中）→ 整帧像素已正确，不动，保证 100%。
    # ★ build408：换肤/合成态（skin_render / custom_skin_frame）会把原程序帧
    #   里的旧图标盘、白卡、半透明网址重组到新壁纸上，残留一层旧内容压在
    #   新条目之间 —— 用户「内容展示区域是一层层堆起来的」「整体突兀不忍
    #   直视」。换肤态一律先擦净内容区、再按同一套几何重绘所有条目，
    #   上半内置项与下半用户项不再两套排版；默认态仍保持 逐像素 像素铁律。
    if _is_pristine(cat, tab, items, sort_key, selected) and not force_redraw:
        return
    # 有条目且状态已变（排序/选中/增删）→ 先用原程序空态背景清掉旧条目，再重绘
    # 擦除行数取「原程序原始条目行数」与「当前条目行数」的较大者，避免残留
    _clear_content(canvas, W, H)    # 固定整卡擦除：帧内烙印条目行数不可信
    kind = nn_data.grid_kind(cat, tab)
    if kind == 'sys':
        # 先清内容区再画系统工具网格
        draw_sys_content(canvas, display_mode or DISPLAY_MODE)
        return
    # build412：网址分类默认态也必须走重绘，否则原程序帧里烙着的粗体名称 +
    #   https 网址会原样露出（_is_pristine 早退），隐藏网址的需求落不了地。
    # build414：用户反馈「图标下面的路径看着乱」——全部分类统一隐藏第二行
    #   （.lnk 目标路径 / .url 网址），只保留图标 + 名称。name_blue 仍只给网址。
    _web = (cat == '网址')
    draw_content(canvas, cat, tab, items, display_mode, sort_key, selected,
                 scroll=scroll, W=W, H=H, hide_sub=True, name_blue=_web)
    # 原程序行为（2026-11-02 对比实证）：条目超出可视区时右缘出现细滚动条
    vis_rows = (H - 41 - 130) // 41
    _cols = content_cols(W)
    if len(items) > vis_rows * _cols:
        total_rows = (len(items) + _cols - 1) // _cols
        draw_scrollbar(canvas, total_rows=total_rows, scroll=scroll,
                       vis_rows=vis_rows, W=W, H=H)


# ---------------- 窗口尺寸自适应（2026-11-02 原程序 resize 取证） ----------------
# 原程序窗口可拖动大小：拉高时内容区垂直扩展、底栏贴底；拉宽时搜索框变宽、
# 绿+/◄►/黄工具箱等右缘控件贴右缘、内容区水平扩展。原程序实拍
# shots/rz_real_tall150.png (255x940) / rz_real_wide120.png (375x790)。
# 实现策略：内部仍按 255x796 标准几何绘制（逐像素 帧拷贝不动），输出前用
# 主窗水平分带参数：reframe 重排、原程序 标签带重排、app 侧命中反映射共用这一份，
# 三者几何必须永远一致，否则窗口一放大点击就错位（2026-11-03 真实故障）。
# ---- 内容区条目网格 ----------------------------------------------------
# 原程序 255 宽：2 列（图标左缘 x37 / x145，列宽 108，行距 41）。
# 原程序 931 宽（2026-11-06 实拍对照）：窗口拉宽后**列数增加**，原本占
# 2 行的 3 个条目被并进第 1 行 3 列，图标横向铺开、文字按各列宽度截断。
# 这里按同一行为让列数随窗口宽度增加；单元格仍用 108 宽的原程序 逐像素 贴图，
# 不缩放、不自绘。255 宽时 cols==2，整帧逐像素保持不变。
CONTENT_X0, CONTENT_Y0 = 37, 130
CONTENT_CW, CONTENT_CH = 108, 41
CONTENT_RIGHT_PAD = 10
# 内嵌面板（聊天/助手）几何真源：内容区真实左右缘，与「条目网格」分开。
# 内容区绘制范围 x34..253（侧栏 x1..33 之后、右边框 x254 之前），
# 而 CONTENT_X0=37 是条目网格起点（留了内边距）。build126 前面板误用 37
# 当左缘 → 换肤后左侧露 3px 壁纸缝、右侧盖住边框（用户截图定位）。
# build127：右留白 1→5px。聊天条目多了内部出滚动条时，1px 会让滚动条
# 紧贴窗口边框显拥挤；留 5px 给滚动条呼吸空间（用户原程序反馈）。
CONTENT_AREA_X0 = 34
CONTENT_AREA_RIGHT_PAD = 5

# 内嵌面板（助手/聊天）背景色真源：取当前皮肤内容区壁纸主色→提亮到近白，
# 与皮肤同色系但不透出主窗条目（build128，用户拍板方案③）。
# 纯白 #ffffff 在粉/蓝皮肤下像贴上去的白膏药；玻璃透明会透出下面的桌面
# 条目文字；壁纸切片带插画太花。只有「主色提亮的不透明纯色」既融入又干净。
_PANEL_BG_CACHE = {}


def panel_bg_color(skin=None):
    """返回当前皮肤内容区主色提亮后的 (r,g,b)，供内嵌面板背景跟随皮肤。

    缓存按 _bg_token 区分（自定义壁纸换图即时生效）。采样实拍帧内容区
    (40,150)-(248,740)，16 级量化取众数，再向白提亮 60%——保留色相、
    压低饱和度， readability 优先。默认皮肤回退近白。
    """
    if skin is None:
        skin = SKIN_INDEX
    # key 必须含皮肤号：内置皮肤 _bg_token 恒为 ''，只用它会全体命中同一缓存
    key = (skin, _bg_token(skin))
    if key in _PANEL_BG_CACHE:
        return _PANEL_BG_CACHE[key]
    base = None
    try:
        frame = None
        if 0 <= skin <= 12:
            fp = os.path.join(SKIN_FRAME_DIR, '%02d.png' % skin)
            if os.path.exists(fp):
                frame = Image.open(fp).convert('RGB')
        elif skin < 0:
            frame = skin_bg_image()
        if frame is not None:
            crop = frame.crop((40, 150, min(248, frame.width),
                               min(740, frame.height)))
            from collections import Counter
            px = list(crop.getdata())[::29]
            base = Counter(tuple(v // 16 * 16 for v in q)
                           for q in px).most_common(1)[0][0]
    except Exception:
        base = None
    if base is None:
        base = (240, 244, 248)          # 默认近白
    # 向白提亮 60%：保留色相，去饱和，保证深字可读
    rgb = tuple(int(v + (255 - v) * 0.6) for v in base)
    _PANEL_BG_CACHE[key] = rgb
    return rgb


def panel_bg_hex(skin=None):
    """panel_bg_color 的 #rrggbb 形式，直接拼进 stylesheet。"""
    return '#%02x%02x%02x' % panel_bg_color(skin)


def content_cols(W=255):
    """当前窗口宽度下内容区的列数（至少 2 列，与原程序默认态一致）。"""
    W = int(W or 255)
    if W <= 255:
        return 2
    return max(2, (W - CONTENT_X0 - CONTENT_RIGHT_PAD) // CONTENT_CW)


# (y0, y1, 左段宽, 平铺源 x0, 平铺源 x1, 右缘段宽)
FRAME_BANDS = (
    # 标题栏 rw 必须是 85：原程序帧 y12-13 的「最小化」白线在 x174..183，
    # 旧值 lw=180/rw=75 把它从中间劈开，且平铺源 x176..180 正好整段压在
    # 白线上 —— 窗口一拉宽就复制出一条无限长的白线（2026-11-06 用户报）。
    # 改成 lw=170/rw=85 后，三个窗口按钮作为完整的一组贴到右缘，中间
    # 平铺区取纯背景色，不再重制任何按钮像素。lw+rw 仍等于 255。
    (0,   31,  170, 165, 169, 85),   # 标题栏：- □ × 整组贴右
    (31,  62,  205, 200, 205, 50),   # 工具栏：网格按钮贴右
    (62,  98,  225, 195, 199, 30),   # 搜索框：白底平铺(避开提示文字)、放大镜贴右
    (98,  130, 222, 218, 222, 33),   # 标签行：◄ ► 绿+ 贴右
    # 2026-12-07 build402：用户「中间内容区域右边整体缩进才对」——内容带
    # 左段 lw 243→241、右缘带 rw 12→14，内容区整体右缘往左收 2px（lw+rw
    # 仍=255，各带右缘贴窗不变）。所有分类页共用此带，一次覆盖全部分类。
    # 命中映射 app.py 同一份 FRAME_BANDS，无需另改。
    (130, 755, 241, 235, 241, 14),   # 内容区：右缘含内缘高光/边框（收2px）
    (755, 796, 200, 195, 200, 55),   # 底栏：黄工具箱贴右
)


def frame_band_for_y(y):
    """返回标准帧 y 行所在的分带参数；越界归到最后一带。"""
    for b in FRAME_BANDS:
        if b[0] <= y < b[1]:
            return b
    return FRAME_BANDS[-1]


def reframe_strip_x(row, y, W, tile_row=None):
    """把标准帧 y 行的 0..255 像素按 reframe 的水平规则重排为 W 宽的一行。

    用于「先贴 原版像素、再随窗口放大重排」：左段 逐像素 不动、右缘控件贴右、
    中间用该带的纹理平铺。row 必须是 255x1；tile_row 可指定中间平铺用的
    干净 4px 纹理（避开标签块下沿细线被平铺成一排虚线）。
    """
    _y0, _y1, lw, mx0, mx1, rw = frame_band_for_y(y)
    out = Image.new(row.mode, (W, 1))
    out.paste(row.crop((0, 0, lw, 1)), (0, 0))
    if W > lw + rw:
        mid = tile_row if tile_row is not None else row.crop((mx0, 0, mx1, 1))
        mw = mid.width
        x = lw
        while x < W - rw:
            w = min(mw, W - rw - x)
            out.paste(mid.crop((0, 0, w, 1)), (x, 0))
            x += w
    out.paste(row.crop((255 - rw, 0, 255, 1)), (W - rw, 0))
    return out


# reframe() 把整帧重排到目标尺寸；命中判定在 app 侧把窗口坐标映射回标准坐标。
def reframe(base, W, H):
    """把 255x796 标准帧重排为 W×H（W>=255, H>=796）。

    水平分带：每带 = 左段原样 + 中间平铺 + 右缘段贴右缘。
    垂直分段：顶部 y0..130 原样；内容区 y130..370 原样 + y505..755 平铺到
    H-41；底栏 y755..796 贴到 H-41..H。
    """
    W0, H0 = base.size
    if (W, H) == (W0, H0):
        return base.copy()
    out = Image.new('RGBA', (W, H0))
    for y0, y1, lw, mx0, mx1, rw in FRAME_BANDS:
        band = base.crop((0, y0, W0, y1))
        h = y1 - y0
        out.paste(band.crop((0, 0, lw, h)), (0, y0))
        clean_mid = None
        if W > lw + rw:
            mid = band.crop((mx0, 0, mx1, h))
            if y0 == 0:
                # 标题栏：逐行取紧邻左段右边界 x166..170 的纯背景色做平铺
                # 单元 —— 与左段末列同色，放大后不出现竖向接缝；保留原程序
                # 的垂直渐变、横向不出现任何条纹/白线/按钮残影。
                # 默认 255 宽时 W==lw+rw，本分支不执行，原版像素不变。
                _a = np.asarray(band.convert('RGB'))
                _colors = _a[:, 166:170, :].mean(axis=1).round().astype(np.uint8)
                _tile = Image.new('RGBA', (mx1 - mx0, h))
                _px = _tile.load()
                for _j in range(h):
                    _c = tuple(int(_v) for _v in _colors[_j]) + (255,)
                    for _i in range(mx1 - mx0):
                        _px[_i, _j] = _c
                mid = _tile
            elif y0 == 98:
                # 标签行：平铺源 x218..222 只有 4px，里面夹着标签右边缘的
                # 1px 深色细线；原样横向平铺会在「工作表」右侧复制出一整排
                # 竖线（用户 2026-12-15 红框指认）。逐行取该 4px 的中位色，
                # 横向纯色、纵向仍保留原本的渐变/上下细线，竖线即消失。
                _a = np.asarray(band.convert('RGB'))
                _colors = np.median(_a[:, mx0:mx1, :].astype(np.int16),
                                    axis=1).round().astype(np.uint8)
                _tile = Image.new('RGBA', (mx1 - mx0, h))
                _px = _tile.load()
                for _j in range(h):
                    _c = tuple(int(_v) for _v in _colors[_j]) + (255,)
                    for _i in range(mx1 - mx0):
                        _px[_i, _j] = _c
                mid = _tile
            elif y0 == 130:
                # 原程序帧 x235..243 在 y130..370 压着第 2 列条目文字，直接平铺
                # 会在拉宽后的右侧复制出一排排小字。改用同一列 y370..750 的
                # 纯壁纸段纵向拉伸作平铺源（crop+resize，不生成新图案）。
                # 默认 255 宽时 W==lw+rw，本分支根本不执行，原版像素不变。
                clean = band.crop((mx0, min(240, h - 2), mx1, min(620, h)))
                if clean.height > 8:
                    clean_mid = clean.resize((mx1 - mx0, h), Image.BILINEAR)
                    mid = clean_mid
            mw = mid.width
            x = lw
            while x < W - rw:
                w = min(mw, W - rw - x)
                out.paste(mid.crop((0, 0, w, h)), (x, y0))
                x += w
        # 内容带右缘 12px 在原程序帧里同样带着第 2 列文字的尾巴，拉宽后会
        # 在右边缘留下几个孤立的小字符；放大态一并换成同一块纯壁纸。
        right = (clean_mid.resize((rw, h), Image.BILINEAR)
                 if clean_mid is not None
                 else band.crop((W0 - rw, 0, W0, h)))
        out.paste(right, (W - rw, y0))
    # 垂直重排
    out2 = Image.new('RGBA', (W, H))
    out2.paste(out.crop((0, 0, W, 130)), (0, 0))
    th = (H - 41) - 130                     # 内容区目标高度
    out2.paste(out.crop((0, 130, W, 370)), (0, 130))   # 条目区 y130..370
    # 延伸区 y370..H-41（2026-11-04 用户报「拉高窗口下半截变壁纸/有接缝」）：
    # 旧法平铺 y505..755 —— 该段含原程序卡面的气泡壁纸纹理，平铺后气泡重复
    # 出现、且 y755 底栏分界暗色被带进 tile 形成横向接缝线。
    # 新法：把 y370..750 的整段渐变（上沿与 y369 行同色、下沿贴近底栏色、
    # 气泡纹理极弱）**整体拉伸**填满延伸区 —— 无缝、无重复纹理、边缘列
    # （侧栏/右缘高光）随行自然延续。各帧该段已验证无烙印条目。
    ext_h = th - 240
    if ext_h > 0:
        seg = out.crop((0, 370, W, 750))
        if (ext_h, W) != (seg.height, W):
            seg = seg.resize((W, ext_h), Image.BILINEAR)
        out2.paste(seg, (0, 370))
    out2.paste(out.crop((0, 755, W, 796)), (0, H - 41))   # 底栏贴底
    return out2


def _win_wh(size):
    if size is None:
        return 255, 796
    return int(size[0]), int(size[1])


def _tab_band_rebuild(canvas, tpl_frame, cat, tab, skin=None):
    """默认皮肤下按当前 tab 重画标签行的高亮块。

    ★ 2026-11-03 用户报「切换无效」的真因：三个 tab 的原程序帧标签带**逐像素
      完全相同**（实测差异 0 像素）—— 抓图时原程序都停在「常用」，所以不管
      切到哪一页，高亮块永远在「常用」上。内容其实换了，但眼睛看不到反馈。
      这里清掉整段带底色，再用原程序块模板（选中 42px / 未选 77px）按
      tab_layout 重画，与换肤态走同一套（_skin_tab_band）。
    """
    import numpy as np
    mode = canvas.mode
    work = canvas.convert('RGBA')
    fr = np.asarray(tpl_frame.convert('RGB')).astype(np.uint8)
    bgc = np.median(fr[95:98, 40:230].reshape(-1, 3), axis=0)
    a = np.asarray(work).copy()
    # 只清标签块区域（x35-228）：保留左端 logo(x0-35) 与右端绿色「+」(x228-238)。
    # 旧代码清到 x238，会把「+」一起抹掉且 _skin_tab_band 不重画「+」→ 切页时「+」消失。
    a[99:129, 35:228, :3] = bgc.astype(a.dtype)
    work.paste(Image.fromarray(a, 'RGBA'), (0, 0))
    _skin_tab_band(work, tpl_frame, cat, tab, skin=skin)
    # 还原右端绿色「+」：若某标签块宽到 x228+，_skin_tab_band 会盖住「+」，这里从静态帧顶层补回。
    try:
        plus = tpl_frame.crop((228, 99, 238, 129))
        work.paste(plus, (228, 99))
    except Exception:
        pass
    canvas.paste(work.convert(mode))


def _erase_tab_plus(canvas, W, H):
    """便签面板在场时，把底图标签行右端的绿「+」从像素上抹掉。

    ★ 用户 12-04 定稿：「管理旁边的绿色+号删除」＝删除，不是拿色块遮盖，
      也不是给让位带补色。build379 起便签面板右缘恢复让位 9px（露出底图
      手绘滚动条 x=W-9..W-1），标签行右端 y96..129 也随之露出；原程序帧里
      烙着的绿+（255 宽实测 x239..250 / y102..118）不能出现在这一带。

    做法：逐行把「绿色像素」换成该行同一列带里的奶白底色（非绿像素中位
    数），保留 x=W-2 的边缘高光和左侧橄榄色标签块，因此不会产生独立色块
    或白色超格。严格限定 y96..129，绝不触碰 y90..94（蓝放大镜按钮下沿）。
    """
    try:
        import numpy as np
    except Exception:
        return
    x0, x1 = max(0, W - 16), W - 1          # 绿+ 所在列带（含右侧 1px 高光）
    y0, y1 = 96, 130
    if x1 - x0 < 4:
        return
    a = np.asarray(canvas.convert('RGB')).astype(np.int16)
    sub = a[y0:y1, x0:x1 + 1]
    r, g, b = sub[:, :, 0], sub[:, :, 1], sub[:, :, 2]
    # 绿+ 实测 (147,240,55)；标签块橄榄色 (199,186,108) 的 g-b≈78 但 g-r≈-13
    green = (g >= 185) & ((g - b) >= 45) & ((g - r) >= 25)
    if not green.any():
        return
    out = a.copy()
    tgt = out[y0:y1, x0:x1 + 1]
    fill = np.array([231, 224, 189], dtype=np.int16)   # 兜底：奶白标签行底色
    for i in range(y1 - y0):
        m = green[i]
        keep = ~m
        if keep.any():
            fill = np.median(sub[i][keep], axis=0).astype(np.int16)
        if m.any():
            tgt[i][m] = fill
    patch = Image.fromarray(out.astype(np.uint8), 'RGB').crop(
        (x0, y0, x1 + 1, y1))
    canvas.paste(patch, (x0, y0))


def draw_window(canvas=None, tab=None, items=None, cat=None, display_mode=None,
                sort_key=None, selected=None, search_text=None,
                search_active=False, skin=None, scroll=0, size=None,
                hide_tab_plus=False, sel_override=None):
    """绘制完整主窗（活体 6 分类布局），返回 RGBA 图。

    skin=None 用当前 SKIN_INDEX；预热线程传显式皮肤号（只读预热，不改全局）。
    size=(W,H) 目标窗口尺寸（默认 255x796）；W/H 大于默认时按原程序 resize
    行为重排（底栏贴底、右缘控件贴右、内容区平铺扩展）。

    逐像素 拷贝策略（铁律：直接拷贝，禁止拟合）：
      · 主路径直接贴该分类的原程序整帧 live_real_<eng>.png（标题/工具栏/搜索/底栏/
        侧栏+高亮卡/标签行/内容区全为 2026-10-30 活体逐类抓图像素）。
      · 动态条目：仅当 items 非空时叠加绘制（默认态用原程序整帧，逐像素 100%）。
    每个分类整窗与对应活体抓图逐像素 100% 相等。"""
    import nn_data
    W, H = _win_wh(size)
    if cat is None:
        cat = nn_data.CATS[nn_data.DEFAULT_CAT]['name']
    tabs = nn_data.tabs_of(cat)
    if tab is None or tab not in tabs:
        tab = tabs[0]
    eng = _cat_eng(cat)
    # 逐像素 拷贝：优先贴「该分类+该 tab」的原程序整帧（逐 tab 100%）；
    # 不存在则回退到分类默认帧；都缺则降级手绘框架。
    fn = None
    real = None
    try:
        fn = nn_data.real_frame_name(cat, tab)
        real = asset(fn)
    except Exception:
        real = None
    if real is None:
        # ★ 2026-11-14 修复「新建自定义选项卡/组后整帧崩溃（UnboundLocalError: fn）」：
        #   自定义分类没有原程序整帧，real_frame_name 抛异常使 fn 未绑定，但回退帧
        #   live_real_* 可能仍存在并让 real 非 None，后续 skin_render(real, fn, ...)
        #   引用未绑定的 fn → 整帧绘制崩溃，表现为「建了看不见 / 新建无效」。
        #   这里显式把 fn 绑到回退帧名，保证任何路径 fn 都已定义。
        fn = 'live_real_%s' % eng
        real = asset(fn)
    # 换肤/合成态标志：先初始化，供最终出口 force_redraw / 契约判定使用
    _has_frame = _is_custom = False
    if real is not None:
        cur_skin = SKIN_INDEX if skin is None else skin
        _has_frame = skin_frame_image(skin) is not None
        _is_custom = (not _has_frame and cur_skin < 0 and
                      skin_bg_image() is not None)
        if _has_frame or _is_custom:
            # 换肤态：以 real 帧为结构基底 + 实拍帧壁纸层合成（整窗换肤）
            # （自定义壁纸用虚拟实拍帧走同一套合成，见 custom_skin_frame）
            canvas = skin_render(real, fn, cat, tab, skin=skin,
                                 sel_override=sel_override).convert('RGBA')
        else:
            canvas = real.convert('RGBA')
            apply_skin(canvas)   # 自定义壁纸：背景族替换（无实拍帧时的近似）
            # ★ 默认态侧栏重建：原程序帧只烙抓机当时的 5 个图标（缺网址，
            #   2026-11-05 用户报「网址图标被覆盖但按钮还在」）。与换肤态
            #   同一几何重画 6 图标 + 选中卡，保证看得见也点得着。
            try:
                import numpy as _np
                _arr = _np.asarray(canvas.convert('RGB')).astype(_np.int64).copy()
                _fr = _np.asarray(real.convert('RGB')).astype(_np.int64)
                _rebuild_sidebar(_arr, _fr, -1, cat, sel_override=sel_override)
                canvas = Image.fromarray(_arr.astype(_np.uint8)).convert('RGBA')
            except Exception:
                pass
        if (W, H) != (255, 796):
            canvas = reframe(canvas, W, H)
        brand_title(canvas)      # 品牌名（换肤态：竖条修补 + 品牌字）
        toolbar_home_icon(canvas)    # 第 1 图标 → 原版小房子（2026-11-06）
        toolbar_music_icon(canvas)   # 音乐图标：音符 → 耳机（2026-11-04）
        # build237：6 个图标统一换亚蓝扁平风格（用户红框「和软件不匹配」）。
        # 放在两个旧贴图之后：env YLAN_TOOLBAR_ICONS=ox 时本行不生效，
        # 旧图标原样保留，可回退。命中区由 app.TOOLBAR 提供，不动。
        try:
            import toolbar_icons
            toolbar_icons.draw(canvas)
        except Exception:
            pass
        footer_rebrand(canvas)       # 底栏：删淘宝/2345 + 左下角牛头→齿轮 + 官方 logo 靠左 + 三个产品入口
        # 标签行高亮：原程序帧恒停在「常用」，切到别的 tab 必须自己重画，
        # 否则「切换无效」（换肤态 skin_render 内部已画过，不重复）
        try:
            # ★ 2026-11-06 修复「左移/右移分组无效」：标签条是从静态截帧里取的，
            # 旧代码只在 tab!=tabs[0]（切非首标签）时才用实时数据重画标签带，
            # 于是停在首标签（常用）下做左移/右移时标签带仍是旧顺序的截帧→屏幕不动。
            # 改为默认皮肤下每次都按 nn_data.tabs_of 实时重画标签带，重排立即可见。
            if not (_has_frame or _is_custom):
                _tab_band_rebuild(canvas, real, cat, tab)
        except Exception:
            pass
    else:
        # 资源缺失降级：手绘渐变 + 固定框架（非 逐像素，仅保功能）
        if canvas is None:
            canvas = Image.new('RGBA', (W, H), (255, 255, 255, 255))
        draw_background(canvas)
        draw_title(canvas)
        # ★ 2026-11-14：降级分支也必须盖品牌名、应用当前皮肤。否则一旦
        #   某分类取不到整帧资源，就会露出原程序「桌面管理程序」标题图
        #   和默认浅蓝底（用户原程序截图：新建选项卡后标题/皮肤自动回退）。
        brand_title(canvas)
        draw_toolbar(canvas)
        draw_search(canvas)
        draw_tabs(canvas, tabs, tab, cat=cat)
        draw_side(canvas)
        draw_footer(canvas)
        try:
            apply_skin(canvas)
        except Exception:
            pass
    _draw_live_content(canvas, cat, tab, items, display_mode, sort_key, selected,
                       scroll=scroll, size=(W, H),
                       force_redraw=(_has_frame or _is_custom or cat == '网址'))
    # 搜索框美化挪到本函数最终出口：下面的标签带 / 侧栏补丁会覆盖 y91..94，
    # 必须等它们贴完再重画，否则框底会被切掉一条（见 beautify_search）。
    # ★ 2026-11-05 19:40 用户指认「常用/可执行文件/桌面软件」这一行背景与
    #   原程序(原版) 不一致、有溢出。旧的 原程序 贴图补丁只挂在 skin_render 的
    #   换肤态单分支，默认皮肤走 draw_window 直贴原程序帧时根本没执行，所以
    #   用户看到的仍是代码重绘的标签行（下移 7px、上方多白线、右侧多一块
    #   深青、下方多一条细线）。这里放在整帧最终出口，覆盖所有渲染路径：
    #   默认态直贴帧 / 换肤态合成 / tab 重建，且晚于内容绘制。
    #   20:20 二次定案：反汇编确认补丁已进 PYZ，但运行时整帧与旧帧逐像素
    #   相同（diff 0.0）→ 条件太严（皮肤号 / 尺寸在运行时会变），补丁被跳过。
    #   改为只按「软件 / 常用」判定，并传窗口尺寸做比例映射；资源改走 asset()。
    #   仅「软件/常用」生效，避免影响其它分类与 tab 切换高亮反馈。
    try:
        # ★ build410 换肤统一展示：换肤态（含自定义壁纸）的标签带已由
        #   skin_render → _skin_tab_band 用当前皮肤色系画好（含 tint 色偏），
        #   这里若再贴 原版 2011 抓图机器的固定青蓝像素带，就会整条覆盖，
        #   表现为「换肤后顶栏/侧栏/底栏都变了，唯独标签栏还是青蓝」。
        #   默认皮肤（skin<=0，直贴原程序帧）仍走原补丁，逐像素零变化。
        if (real is not None and cur_skin == 0
                and tab == tabs[0]
                and tuple(tabs[:3]) == ('常用', '可执行文件', '桌面软件')):
            _paste_ox_tab_band(canvas, size=(W, H))
    except Exception:
        pass
    # ★ 侧栏固定图标补贴（2026-11-08）：宽窗时 _paste_ox_tab_band 从 x0 起贴，
    #   会盖住 y92..127 的首个侧栏图标；磁贴不透明 → 重贴幂等，在此统一补回，
    #   同时兜住 _rebuild_sidebar 被 try/except 跳过时残留的旧原程序图标。
    if real is not None:
        canvas = _apply_sidebar_tiles(canvas, cat)
    # ★ 2026-11-14：自定义选项卡挂在最终出口（晚于 _rebuild_sidebar 的整列
    #   重刷与 6 图标补贴），否则会被它们擦掉，表现为「新建了看不见」。
    canvas = draw_extra_cats(canvas, cat)
    beautify_search(canvas, search_text, search_active)
    # ★ build247：撤销左边框抹除。build244/245 抹 x=1,2(,3) 把原生 1px 边框
    #   加粗成 3~4px，浅色皮肤下成了一条刺眼亮蓝带＝用户骂的「画蛇添足蓝色
    #   外框」。用户说的「白条/白丝」在搜索框栏、不在这里（由 beautify_search
    #   负责），故默认不再抹左边框。仅当 env 显式 YLAN_LEFT_BEVEL=1/2/3/4
    #   指定宽度时才抹，默认（0/未设）完全跳过，保留原生边框。
    _bevel_env = os.environ.get('YLAN_LEFT_BEVEL', '0').lower()
    if _bevel_env in ('1', '2', '3', '4', 'on'):
        try:
            _bw = int(_bevel_env) if _bevel_env in ('1', '2', '3', '4') else \
                  max(1, min(4, int(os.environ.get('YLAN_LEFT_BEVEL_WIDTH', '2'))))
        except Exception:
            _bw = 2
        _clear_left_bevel(canvas, width=_bw)
    # ★ build379：便签面板在场 → 标签行右端绿+ 从底图像素上删除（面板让位
    #   9px 后这一带会露出来）。放在最终出口，任何渲染路径都覆盖到。
    if hide_tab_plus:
        try:
            _erase_tab_plus(canvas, W, H)
        except Exception:
            pass
    # ★ 统一几何契约：所有分类/皮肤下，右缘 x=W-1 的 1px 边框线必须连续
    #   （条目网格 / 滚动条 / 标签带 / 侧栏补贴都不能压断它）。
    _ensure_frame_edge(canvas)
    # ★ 2026-12-22 新春皮肤（index 14）：把顶部登录框/搜索按钮、左侧分类磁贴、
    #   底部磁贴等原生青蓝控件统一重染成香槟金；只处理 UI 骨架三块，
    #   绝不动内容区用户应用图标。其它皮肤完全不受影响。
    # ★ 11:10 修复「改了看不到」：_spring_goldify 返回的是**新 Image**，
    #   早期写成 `_spring_goldify(canvas)` 丢弃返回值，出口补丁完全没生效
    #   （左侧磁贴/底栏图标/搜索按钮仍是青蓝）。必须接返回值。
    canvas = _spring_goldify(canvas)
    # ★ 2026-12-22 11:25：新春态顶部竖线（挂绳 + brand_title 平铺复制出的
    #   等距竖带）在此兜底抹除。放在最末出口，任何皮肤/分类/缓存帧路径都覆盖。
    canvas = _spring_kill_vertical_lines(canvas)
    return canvas


# ---------------- 搜索框输入态（原程序实测 2026-10-31）----------------
# ★ build249（2026-11-25 用户「搜索这一排，|白条还在」）：旧注释「本体 x8」
#   是错量（把已去掉系统阴影的 assets_real 帧又减了 5px）。assets_real 原程序
#   帧逐像素实测：搜索框左缘在 x=3（灰 #cccccc），x=4 起白底，y64..91。
#   build246/248 把新框从 x=8 开始画，旧框左缘 x=3..7 露在新框外面，肉眼就是
#   搜索框左边那根独立白条。新框左缘对齐 x=3 整块覆盖，旧边不再露出。
SEARCH_BOX = (3, 64, 250, 94)
SEARCH_TEXT_X = 14
SEARCH_TEXT_Y = 74
SEARCH_HINT = '搜索软件、文档、网址和图片'


def _draw_search_text(canvas, text, active=False):
    """搜索框文字：空且未聚焦时不画（原程序帧已含灰字提示）；否则覆盖为黑字。

    build420：原生竖线由 _NoCaretStyle 隐藏（避免与自绘光标重复），可见光标
    改由本函数按同一套 PIL 文字度量紧贴文字末尾绘制，与主路径
    beautify_search 口径一致。
    """
    if not text and not active:
        return                      # 原程序原样：灰字提示
    d = ImageDraw.Draw(canvas)
    x0, y0, x1, y1 = SEARCH_BOX
    # 清掉提示文字所在行（框内白底），避免与输入文字叠字
    d.rectangle([x0 + 4, y0 + 8, x1 - 16, y1 - 8], fill=(255, 255, 255, 255))
    f = font('msyh', 12)
    if not text:
        # build421：空且聚焦 → 画起点光标 + 右移提示；空且未聚焦 → 灰字提示原样
        d.text((SEARCH_HINT_FOCUS_X, 71), SEARCH_HINT_CN,
               font=font('msyh', 11), fill=(150, 162, 172, 255))
        d.line([(SEARCH_EMPTY_CARET_X, 71), (SEARCH_EMPTY_CARET_X, 87)],
               fill=(45, 55, 65, 255), width=1)
        return
    if text:
        s = text.rstrip()
        d.text((SEARCH_TEXT_X, SEARCH_TEXT_Y), s, font=f, fill=(25, 30, 35))
        # build420：与主路径一致，用 PIL 度量紧贴文字末尾画自绘光标。
        caret_x = int(d.textbbox((SEARCH_TEXT_X, SEARCH_TEXT_Y), s, font=f)[2])
        d.line([(caret_x, 71), (caret_x, 87)], fill=(45, 55, 65), width=1)


# ---------------- 搜索框美化（A 方案，2026-11-10） ----------------
# 原程序整帧里烙着旧搜索框：白底硬边 + 右端黑底放大镜 + 淡灰提示字。
# draw_window 主路径是「直贴整帧」，所以必须在最终出口按实际画布宽度覆盖重绘；
# 改 draw_search() 只影响资源缺失时的降级路径。
# 用户拍板的 A 方案 = 只修丑点、不加任何新元素：
#   ① 黑底方块 → 青蓝；② 提示字加深；③ 边框收 4px 圆角。
# 不加徽标 / 清除按钮 / 结果浮层——全盘结果并进现有图标网格（见 app._display_items）。
SEARCH_CLEAR_Y0, SEARCH_CLEAR_Y1 = 63, 95
SEARCH_BTN_W = 24                 # 与 app.SEARCH_BTN_RECT 宽度一致
SEARCH_RIGHT_PAD = 6              # 框右缘留白，宽窗时按钮随 reframe 右缘贴右
SEARCH_HINT_CN = '问一句，帮你找文件…'
# ★ build421（用户反馈「点击搜索框时候要有光标，不然用户无感知」）：
#   build420 只画「有文字时」的自绘光标，空输入点进去看不到竖线，像没点中。
#   空态聚焦也画起点光标，提示字右移 6px 让位（未聚焦时提示仍在 x14 原位）。
SEARCH_EMPTY_CARET_X = SEARCH_TEXT_X      # 14：与输入文字起点一致
SEARCH_HINT_FOCUS_X = SEARCH_TEXT_X + 6   # 20：聚焦空态提示让开光标
CARET_BLINK_MS = 500                     # build422：500ms 亮/灭交替


def search_caret_x(text='', width=255):
    """build422：返回自绘光标所在列，口径与 beautify_search 完全一致。

    供 app.paintEvent 的闪烁叠加层在「灭相」时用白块盖住竖线。必须复用
    同一套 PIL 度量 + 尾部空格剥离 + 超宽截断，否则遮罩会偏离光标/压到字。
    """
    s = (text or '').rstrip()
    if not s:
        return SEARCH_EMPTY_CARET_X
    f = font('msyh', 12)
    d = ImageDraw.Draw(Image.new('RGBA', (4, 4)))
    btn_x0 = width - SEARCH_RIGHT_PAD - SEARCH_BTN_W
    maxw = max(20, btn_x0 - 4 - SEARCH_TEXT_X)
    while s and d.textlength(s, font=f) > maxw:
        s = s[:-1]
    return int(d.textbbox((SEARCH_TEXT_X, SEARCH_TEXT_Y), s, font=f)[2])
# ★ 2026-11-10 用户实拍：左右两端圆角出现硬像素阶梯（锯齿）。
#   PIL 的 rounded_rectangle 不抗锯齿，逐像素 画 4px 圆角就是 3~4 级台阶。
#   改为 4 倍超采样画形状、面积平均缩回，文字仍在原尺寸画以保持清晰。
SEARCH_AA = 4


def beautify_search(canvas, text='', active=False):
    """覆盖重绘搜索行；同时负责输入态文字（替代 _draw_search_text 的职责）。"""
    W = canvas.width
    if W < 60:
        return
    src = canvas if canvas.mode == 'RGBA' else canvas.convert('RGBA')
    px = src.load()
    # build249：左缘对齐 assets_real 原程序帧的 x=3（详见 SEARCH_BOX 注释），
    # 覆盖旧框灰边+白条；不要再回到 x=8，那会让旧边露出来。
    x0, y0, y1 = 3, 64, 94
    x1 = W - SEARCH_RIGHT_PAD
    btn_x0 = x1 - SEARCH_BTN_W
    # ★ paint.rr 的参数是 (x, y, 宽, 高)，不是 (左, 上, 右, 下)！
    #   2026-11-10 曾误传 (x0,y0,x1,y1)，白框与按钮被画成 249x94 的巨块，
    #   一路盖到标签行和第一行图标。这里改用 PIL 原生
    #   rounded_rectangle([左,上,右,下])，语义明确，别再踩坐标坑。
    # 聚焦反馈改由青蓝描边承担：提示文字不再因为「点了一下」就整条消失。
    focus = bool(active)
    S = SEARCH_AA
    sy0 = SEARCH_CLEAR_Y0
    sy1 = SEARCH_CLEAR_Y1
    sh = sy1 - sy0
    # ★ 2026-11-11 修复「搜索框两端色带溢出」（用户原程序红箭头标注）：
    #   旧实现逐行取 px[2,y]（左缘「单点」色）铺满整行，抹掉原程序帧
    #   「左青蓝 → 右黄褐」的横向渐变，窗口最左列 x=0 / 最右列 x=W-1
    #   在搜索行出现青蓝色带硬切断层（实测列跳变 120 / 134）。
    #   新实现：框外按上下未被 strip 覆盖的真实背景行（y=sy0-1 / y=sy1）
    #   逐列垂直插值重建，保留每列自身横向色；白框本体照旧覆盖。
    #   纯色皮肤 / 降级帧下上下行横向无色差 → 自动退化为原单色逻辑，零回归。
    #   （旧注释称「原程序帧横向本无渐变」是拿被本函数抹平后的帧做的错误测量；
    #     用户 2026-11-11 截图逐像素证明横向确有强渐变，勿再据此回退。）
    H = canvas.height
    if H <= sy1:
        return
    ref_top, ref_bot = sy0 - 1, min(sy1, H - 1)
    try:
        span = max(abs(px[2, ref_top][k] - px[W - 3, ref_top][k])
                   for k in range(3))
    except IndexError:
        span = 0
    if span > 12 and ref_bot > ref_top:
        # 上下参考行各自垂直铺满，再用逐行灰度蒙版插值（纯 PIL/C 实现，
        # 避免 Python 逐像素循环拖慢每帧）。mask=0 取上行、255 取下行。
        top_band = (src.crop((0, ref_top, W, ref_top + 1))
                    .convert('RGB').resize((W, sh), Image.NEAREST))
        bot_band = (src.crop((0, ref_bot, W, ref_bot + 1))
                    .convert('RGB').resize((W, sh), Image.NEAREST))
        mask = Image.new('L', (1, sh))
        mask.putdata([
            int(255.0 * (sy0 + yy - ref_top) / (ref_bot - ref_top) + 0.5)
            for yy in range(sh)])
        bg = Image.composite(bot_band, top_band,
                             mask.resize((W, sh), Image.NEAREST))
        # 整数倍放大：NEAREST 放大 + 末尾 BOX 缩回 == 背景原值（恒等），
        # 圆角框仍在超采样层画，抗锯齿不变。
        strip = bg.resize((W * S, sh * S), Image.NEAREST)
    else:
        strip = Image.new('RGB', (W * S, sh * S))
        _sd = ImageDraw.Draw(strip)
        for y in range(sy0, sy1):
            yy = (y - sy0) * S
            _sd.rectangle([0, yy, W * S, yy + S - 1],
                          fill=tuple(px[2, y][:3]))
    sd = ImageDraw.Draw(strip)

    def box(left, top, right, bottom):
        return [left * S, (top - sy0) * S, right * S, (bottom - sy0) * S]

    # 描边改为「外框填描边色 + 内框填白」：outline 完全落在白框内部，
    # 不会在左右两端圆角外侧留一圈浅色像素（原程序看着像溢出）。
    # ★ build246（2026-11-25 用户二次回报）：非聚焦态左缘那条 #bac6ce 描边
    #   就是用户反复说的「搜索左边白丝」。原程序截图对齐（窗口外 5px 系统阴影，
    #   程序 x = 原程序 x - 5）：箭头尖端原程序 x=13 → 程序 x=8，正是本函数画出的
    #   #bac6ce 外框描边；它夹在白底 x4..6 与白底 x9+ 之间，看着像一条多余
    #   竖线。抹窗口最左 x=1/2/3（build244/245）根本改错对象、还把边框加粗。
    #   这里把非聚焦态描边直接改白，并把左缘圆角过渡列 x0-1..x0 压白，
    #   使白框左端与两侧白底连成一片；聚焦态青蓝描边（点击反馈）保留不变。
    #   env YLAN_SEARCH_LEFT_CLEAN=0 回退旧灰描边。
    # ★ build249 再纠正：上段「原程序 x13→程序 x8」的换算错了——assets_real
    #   帧本身已无 5px 系统阴影，旧框左缘就是程序 x=3。build246/248 从 x=8
    #   重画新框，旧边 x=3..7 露在框外＝用户说的「|白条」。本版把 x0 改回 3
    #   整块覆盖；下面压白列也从 x0（而非 x0-1）起，保住窗口高光 x=2。
    clean_left = os.environ.get('YLAN_SEARCH_LEFT_CLEAN', '1') != '0'
    ow = 2 if focus else 1
    sd.rounded_rectangle(box(x0, y0, x1, y1 - 1), radius=4 * S,
                         fill=(46, 150, 200) if focus else
                         ((255, 255, 255) if clean_left else (186, 198, 206)))
    sd.rounded_rectangle(box(x0 + ow, y0 + ow, x1 - ow, y1 - 1 - ow),
                         radius=max(S, (4 - ow) * S), fill=(255, 255, 255))
    if clean_left and not focus:
        # 把左缘圆角抗锯齿残留的浅青过渡列压白（保留上下 4px 圆角不涂）
        sd.rectangle([x0 * S, (y0 + 4 - sy0) * S,
                      (x0 + ow) * S, (y1 - 1 - 4 - sy0) * S],
                     fill=(255, 255, 255))
    # 右端按钮：右缘与白框右缘齐平，去掉按钮外侧那条 1px 白缝
    sd.rounded_rectangle(box(btn_x0, y0 + 2, x1, y1 - 3),
                         radius=4 * S, fill=(28, 128, 178))
    hy = (y0 + 3 - sy0) * S
    sd.line([((btn_x0 + 3) * S, hy), ((x1 - 4) * S, hy)],
            fill=(74, 168, 210), width=S)
    cx, cy = btn_x0 + SEARCH_BTN_W // 2, (y0 + y1) // 2
    sd.ellipse(box(cx - 6, cy - 6, cx + 4, cy + 4),
               outline=(255, 255, 255), width=2 * S)
    sd.line([((cx + 4) * S, (cy + 4 - sy0) * S),
             ((cx + 9) * S, (cy + 9 - sy0) * S)],
            fill=(255, 255, 255), width=2 * S)
    # BOX = 整数倍面积平均，圆角台阶变成灰度过渡，且不会像 LANCZOS 那样
    # 在白框边缘产生振铃光晕。
    strip = strip.resize((W, sh), Image.BOX)
    # ★ build237 用户红框「搜索框超出边界」真因：旧实现把整条 strip 从
    #   x=0 贴到 x=W-1，浅蓝色带盖掉窗口左右两条深蓝边框（实测 x0/x254
    #   从 #0766ad 变 #8ee5f5）。现在只贴白框本体 x0..x1（两端各多留
    #   1px 抗锯齿），窗口边框列保留原帧像素。env YLAN_SEARCH_EDGE=1
    #   切回旧整行铺满（留余地）。
    if os.environ.get('YLAN_SEARCH_EDGE', '0') == '1':
        canvas.paste(strip, (0, sy0))
    else:
        ex0, ex1 = max(0, x0 - 1), min(W, x1 + 2)
        canvas.paste(strip.crop((ex0, 0, ex1, sh)), (ex0, sy0))
    d = ImageDraw.Draw(canvas)
    if not text:
        # 空输入（含聚焦态）始终保留中文提示：聚焦时略淡。
        # ★ build421：聚焦时空态也必须画起点竖线光标——build420 只在有文字时
        #   画，用户点进空搜索框没有「点中了」的感知。提示字右移 6px 让位；
        #   未聚焦态提示字仍在 x14 原位，像素基线不变。
        hint_x = SEARCH_HINT_FOCUS_X if focus else 14
        d.text((hint_x, 71), SEARCH_HINT_CN,
               font=font('msyh', 11),
               fill=(150, 162, 172, 255) if focus else (112, 128, 140, 255))
        if focus:
            d.line([(SEARCH_EMPTY_CARET_X, 71), (SEARCH_EMPTY_CARET_X, 87)],
                   fill=(45, 55, 65, 255), width=1)
        return
    f = font('msyh', 12)
    maxw = max(20, btn_x0 - 4 - 14)
    # ★ build418：搜索词尾部空格不画（输入法/空格键偶发残留 → 光标前一段空白）。
    #   与 app 侧 _render 的全局规范化互为双保险；中间空格保留。
    s = (text or '').rstrip()
    while s and d.textlength(s, font=f) > maxw:
        s = s[:-1]
    d.text((14, 74), s, font=f, fill=(25, 30, 35, 255))
    # ★ build420：光标改为「自绘」，紧贴自绘文字墨迹右边界。
    #   根因复盘：原生 QLineEdit 的字体度量与 PIL 自绘根本对不齐——离屏实测
    #   "139"：PIL msyh 12px = 21px，Qt setPixelSize(12) = 36px，Qt 12pt = 51px。
    #   build419 以为「统一成 12px 就能让原生光标贴回来」并不成立，且原生竖线
    #   已被 _NoCaretStyle 隐藏，用户重开后发现光标整个没了。
    #   这里用**与画字同一套 PIL 度量**算末尾坐标画竖线，无论 Qt 怎么算光标，
    #   可见光标都紧跟文字，用户标注的那段「空格」彻底消失。
    if focus:
        # textlength 是字体步进宽，比实际墨迹宽约 2px（"139" 步进 21 / 墨迹
        # 到 33），直接用会让光标又离文字一小截。textbbox[2] 是真实墨迹右
        # 边界，用它画竖线既紧贴又不压字，且对中文/英文/宽字符自适应。
        caret_x = int(d.textbbox((14, 74), s, font=f)[2])
        d.line([(caret_x, 71), (caret_x, 87)],
               fill=(45, 55, 65, 255), width=1)


# ---------------- 亚蓝云音乐窗口 968x552（原程序实测 2026-10-29） ----------------
# 原程序结构：VB6 窗体(ThunderRT6FormDC) 内嵌 WebBrowser(Shell Embedding, 相对窗口 (2,30)-(965,549))。
# 网页在原程序上显示为纯浅绿空白页（老 IE 控件加载失效页的实况），以此为 逐像素 基准。
MUSIC_W, MUSIC_H = 968, 552
MUSIC_BODY = (204, 232, 207)      # 网页区实测纯色
MUSIC_TITLE_TXT = (12, 78, 124)   # 标题文字实测最深色


def _music_title_palette():
    """音乐窗标题栏配色：默认皮肤保留原程序原版青蓝；换肤态跟随系统皮肤主色。

    2026-11-25 用户反馈「顶部没有跟随系统皮肤走」：网页三栏已随壁纸换色，
    但标题栏写死青蓝渐变 (88,207,239)->(10,178,234)、按钮也写死蓝，换肤后
    变成一条突兀的蓝条。这里按当前皮肤取色：
      · SKIN_INDEX==0（默认原程序态）→ 原版常量，逐像素不动；
      · 换肤态 → 读 skin_follow.palette()['main']（与工具箱/助手同口径的
        皮肤本色），派生标题栏两端渐变、标题文字色（按亮度挑白/深）、
        按钮底色/描边/高光/图标色。
    返回 dict：top/bottom/txt/btn_fill/btn_edge/btn_hi/btn_icon/border。
    env YLAN_MUSIC_TITLE_SKIN=0 可在换肤态也强制回退原版蓝（排查用）。
    """
    orig = {
        'top': (88, 207, 239), 'bottom': (10, 178, 234),
        'txt': MUSIC_TITLE_TXT,
        'btn_fill': (80, 200, 238), 'btn_edge': (70, 150, 220),
        'btn_hi': (174, 230, 247), 'btn_icon': (255, 255, 255),
        'border': (8, 102, 172), 'skinned': False,
    }
    try:
        force_orig = os.environ.get('YLAN_MUSIC_TITLE_SKIN', '1') == '0'
    except Exception:
        force_orig = False
    if SKIN_INDEX == 0 or force_orig:
        return orig
    try:
        import skin_follow
        pal = skin_follow.palette()
        main = tuple(pal['main'])
        if not main:
            return orig
    except Exception:
        return orig

    def _mix(a, b, f):
        return tuple(max(0, min(255, int(a[i] + (b[i] - a[i]) * f)))
                     for i in range(3))

    WHITE = (255, 255, 255)
    DARK = (23, 43, 52)
    lum = 0.299 * main[0] + 0.587 * main[1] + 0.114 * main[2]
    # 标题栏：上浅下深，保留原程序「顶亮底深」的纵向渐变手感，色相跟随皮肤
    top = _mix(main, WHITE, 0.30)
    bottom = _mix(main, DARK, 0.12)
    icon = WHITE if lum < 175 else DARK
    return {
        'top': top, 'bottom': bottom,
        'txt': pal.get('fg_title', icon),
        'btn_fill': _mix(main, WHITE, 0.18),
        'btn_edge': _mix(main, DARK, 0.28),
        'btn_hi': _mix(main, WHITE, 0.58),
        'btn_icon': icon,
        'border': _mix(main, DARK, 0.38), 'skinned': True,
    }


def _music_title_btn(d, bx, icon, pal=None):
    """标题栏右侧方形按钮：换肤时按皮肤配色，默认态保持原程序浅蓝。bx=左缘，占 (33x27)。"""
    p = pal or _music_title_palette()
    d.rectangle([bx, 1, bx + 32, 27], fill=p['btn_fill'], outline=p['btn_edge'])
    d.rectangle([bx + 1, 2, bx + 31, 26], outline=p['btn_hi'])
    cx, cy = bx + 16, 14
    if icon == 'min':
        d.rectangle([cx - 6, cy - 1, cx + 5, cy + 1], fill=p['btn_icon'])
    else:
        d.line([(cx - 5, cy - 5), (cx + 5, cy + 5)], fill=p['btn_icon'], width=3)
        d.line([(cx - 5, cy + 5), (cx + 5, cy - 5)], fill=p['btn_icon'], width=3)


def draw_music_window(canvas=None, size=None):
    """亚蓝云音乐窗口（默认 968x552）：青蓝渐变标题栏 + 网页客户区。

    size=(w,h) 时按目标窗口尺寸绘制：标题栏渐变/客户区/边框随尺寸延展，
    最小化/关闭按钮按右缘偏移贴右（887=968-81、923=968-45）。这是纯位图框架
    重绘，不缩放任何原版像素，窗口拖大后按钮仍是 逐像素。
    """
    w, h = (int(size[0]), int(size[1])) if size else (MUSIC_W, MUSIC_H)
    c = canvas or Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(c)
    pal = _music_title_palette()
    # 客户区（WebBrowser 空白页）：相对窗口 (2,30)-(965,549)
    d.rectangle([1, 30, w - 2, h - 2], fill=MUSIC_BODY)
    # 标题栏：默认皮肤=原程序青蓝渐变；换肤态=皮肤本色渐变（跟随系统皮肤）
    vgrad(c, 0, 0, w, 30, pal['top'], pal['bottom'])
    # 标题文字（宋体 12，左上 (8,8)；换肤态按底色明度挑白/深字）
    f = font('simsun', 12)
    d.text((8, 8), brand.NAME_MUSIC, font=f, fill=pal['txt'])
    # 右侧按钮：最小化 (w-81) / 关闭 (w-45)，实测中心 y=14
    _music_title_btn(d, w - 81, 'min', pal)
    _music_title_btn(d, w - 45, 'close', pal)
    # 窗口 1px 边框：默认态原程序深蓝；换肤态取皮肤深色
    d.rectangle([0, 0, w - 1, h - 1], outline=pal['border'])
    return c


# ==================== 意见反馈窗口（原程序 675x477，IE 错误页实况） ====================
FB_W, FB_H = 675, 477
FB_BORDER = (7, 100, 170)
FB_TITLE_TXT = (12, 78, 124)          # 标题文字实测最深色
FB_IE_TITLE = (68, 101, 162)          # IE 错误页主标题蓝
FB_IE_LINK = (19, 112, 171)           # IE 链接蓝
FB_HLINE = (182, 188, 198)            # 错误页分隔线
FB_STATUS = (205, 205, 205)           # 底部状态栏灰


def _fb_title_btn(d, bx, icon, cy=16):
    """Aero 风格标题栏按钮：与标题栏渐变融合 + 白色图标。bx=按钮左缘。"""
    top = (150, 224, 246)
    bot = (60, 190, 236)
    h = 22
    for i in range(h):
        t = i / (h - 1)
        col = tuple(int(top[j] + (bot[j] - top[j]) * t) for j in range(3))
        d.line([(bx, cy - 11 + i), (bx + 19, cy - 11 + i)], fill=col)
    d.rectangle([bx, cy - 11, bx + 19, cy + 10], outline=(110, 200, 235))
    if icon == 'min':
        d.rectangle([bx + 4, cy - 1, bx + 15, cy + 2], fill=(255, 255, 255))
    else:
        for k in range(4):
            d.line([(bx + 5 + k, cy - 6 + k), (bx + 14 - k, cy + 5 - k)],
                   fill=(255, 255, 255))
            d.line([(bx + 14 - k, cy - 6 + k), (bx + 5 + k, cy + 5 - k)],
                   fill=(255, 255, 255))


def _fb_info_icon(c, x0, y0):
    """IE 风格蓝色圆形 i 图标（约 26px）"""
    d = ImageDraw.Draw(c)
    r = 13
    cx, cy = x0 + r, y0 + r
    # 径向渐变蓝圆（外深浅内亮）
    for k in range(r, 0, -1):
        t = 1 - k / r
        col = (int(20 + 90 * t), int(80 + 110 * t), int(160 + 60 * t))
        d.ellipse([cx - k, cy - k, cx + k, cy + k], fill=col)
    # 白色「i」：圆点 + 竖条
    d.ellipse([cx - 2, cy - 9, cx + 2, cy - 5], fill=(255, 255, 255))
    d.rectangle([cx - 2, cy - 2, cx + 2, cy + 8], fill=(255, 255, 255))


def draw_feedback_window(canvas=None):
    """意见反馈窗口 675x477：IE 风格窗（标题栏 + '已取消网页导航' 错误页 + 状态栏）。
    原程序实测：内嵌 WebBrowser 反馈页失效后的活体基准（shots/feedback_real.png）。"""
    w, h = FB_W, FB_H
    c = canvas or Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(c)
    # 内容区：IE 错误页，白→浅灰竖向渐变（实测 y=45 (254,254,254) → y=465 (243,244,248)）
    vgrad(c, 1, 30, w - 2, 459, (254, 254, 254), (243, 244, 248))
    # IE 错误页元素
    _fb_info_icon(c, 40, 50)                                   # 蓝色 i 图标
    d.text((72, 52), '已取消网页导航', font=font('msyh', 16), fill=FB_IE_TITLE)
    d.line([(84, 103), (652, 103)], fill=FB_HLINE)             # 分隔线
    d.text((72, 126), '你可以尝试以下操作:', font=font('msyh', 12), fill=(20, 20, 20))
    # 「● 刷新该页面。」（蓝色圆点 + 链接文字）
    d.ellipse([82, 167, 90, 175], fill=(30, 110, 190))
    d.text((98, 164), '刷新该页面。', font=font('msyh', 12), fill=FB_IE_LINK)
    # 状态栏：浅灰带 + 上亮线 + 右下白块（IE 缩放/调整手柄位）
    d.rectangle([1, 460, w - 2, h - 2], fill=FB_STATUS)
    d.line([(1, 460), (w - 2, 460)], fill=(232, 232, 232))
    d.rectangle([w - 36, 462, w - 4, h - 4], fill=(250, 250, 250))
    # 标题栏：三段渐变（实测 y=0 (13,105,175) → y=5 (80,192,235) → y=29 (18,170,229)）
    vgrad(c, 0, 0, w, 5, (13, 105, 175), (80, 192, 235))
    vgrad(c, 0, 6, w, 15, (72, 190, 235), (51, 184, 235))
    vgrad(c, 0, 16, w, 29, (44, 181, 234), (18, 170, 229))
    # 标题文字（宋体 12，深青蓝，左上 (9,12)）
    d.text((9, 12), '意见反馈', font=font('simsun', 12), fill=FB_TITLE_TXT)
    # 右侧按钮：最小化 (601) / 关闭 (638)，实测中心 y≈15
    _fb_title_btn(d, 601, 'min')
    _fb_title_btn(d, 638, 'close')
    # 窗口 1px 深蓝边框
    d.rectangle([0, 0, w - 1, h - 1], outline=FB_BORDER)
    return c


# ================= 原程序设置中心 479x364（原程序 COXSettingWnd/OXSettingWnd）=================
SET_W, SET_H = 479, 364
SET_BORDER = (6, 88, 150)
SET_TITLE_TXT = (0, 0, 0)                 # 标题文字实测纯黑
SET_BG = (249, 252, 255)                  # 导航/内容区底
SET_NAV_STRIP = (229, 243, 253)           # 导航左缘浅蓝条
SET_SEL_BG = (231, 244, 253)              # 选中导航项高亮
SET_PANEL = (229, 243, 253)               # 底部按钮面板
SET_INPUT_BD = (78, 160, 209)             # 输入框边框
SET_CB_BD = (97, 163, 179)                # 勾选框边框
SET_CB_OK = (68, 178, 73)                 # 勾选标记绿
SET_RD_BD = (44, 101, 152)                # 单选外圈深蓝
SET_BTN_FILL = (240, 240, 240)            # 确定/取消按钮底
SET_BTN_BD = (193, 193, 193)
SET_BTN_TXT = (0, 28, 48)

SET_NAVS = ['常规设置', '界面设置', brand.NAME[:2] + '信息']   # 文字居中于 x≈61，y 45/69/93

# 常规设置页数据
SET_GEN_INPUT1 = ('无', (233, 42, 100, 20))     # 主窗口快捷键
SET_GEN_INPUT2 = ('', (233, 67, 100, 20))       # 设置所在城市
SET_GEN_CHECKS = [                               # (文字, 选中?) x=134 y=103/123/143/163
    ('启用自动检测桌面快捷方式的更新', False),
    ('启用自动检查更新', True),
    ('开机自动运行', True),
    ('启动单个软件,亚蓝最小化', False),
]
SET_GEN_RADIOS = [                              # (组标签, [项...])
    ('关闭设置:', ['隐藏到右下角的系统托盘', '关闭' + brand.NAME[:2]], 0),
    ('打开文件方式:', ['双击打开', '单击打开'], 0),
]
# 界面设置页数据
SET_UI_CHECKS = [('预览记录', True), ('显示图片缩略图', True)]
SET_UI_INPUTS = [('记录宽度:', '80', (195, 87, 88, 20)),
                 ('记录高度:', '40', (195, 112, 88, 20))]
SET_UI_CHECK2 = ('多行文字显示', False)          # y=138
SET_UI_RADIOS = [
    ('查看类型:', ['图标类型', '列表类型'], 0),
    ('记录显示方式', ['水平方式', '垂直方式'], 0),
]
# 窗口透明度滑块（2026-12-17 新增）：范围 20~100%，留 20% 下限防止窗口
# 全透明后找不到。坐标窗内，settings_window.py 命中区直接引用这几个常量。
SET_OPACITY_MIN = 20
SET_OPACITY_LABEL = (134, 311)          # 标签墨迹基线
SET_OPACITY_TRACK = (206, 316, 150, 6)  # 轨道 x, y, w, h
SET_OPACITY_KNOB_R = 7                   # 滑块圆点半径
SET_OPACITY_DEFAULT = 100

# 亚蓝信息页按钮命中区（2026-12-18：隐藏真实路径，改为复制/打开目录）
SET_ABOUT_BTNS = {
    'copy_app':  (140, 166, 130, 24),
    'open_app':  (282, 166, 130, 24),
    'copy_data': (140, 236, 130, 24),
    'open_data': (282, 236, 130, 24),
}


def _set_title_btn(d, bx):
    """标题栏右侧关闭钮：白叉直接画在渐变上（实测无方块底，x 455..463 y 6..12）。"""
    d.line([(bx, 6), (bx + 8, 12)], fill=(255, 255, 255), width=2)
    d.line([(bx + 8, 6), (bx, 12)], fill=(255, 255, 255), width=2)


def _mgrad_v(canvas, x0, y0, x1, y1, stops):
    """多段纵向渐变。stops=[(y,(r,g,b)),...] 需按 y 升序。"""
    d = ImageDraw.Draw(canvas)
    for row in range(y0, y1 + 1):
        col = stops[-1][1]
        for i in range(len(stops) - 1):
            ya, ca = stops[i]
            yb, cb = stops[i + 1]
            if ya <= row <= yb:
                t = (row - ya) / float(max(yb - ya, 1))
                col = _lerp(ca, cb, t)
                break
        d.rectangle([x0, row, x1, row], fill=col)


def _set_gear(d, x, y):
    """标题栏左侧齿轮图标（实测 13x15：四齿 + 灰环 + 深灰中心孔）。"""
    tooth = (140, 148, 150)
    d.rectangle([x + 8, y + 0, x + 12, y + 5], fill=tooth)      # 上齿
    d.rectangle([x + 8, y + 13, x + 12, y + 18], fill=tooth)    # 下齿
    d.rectangle([x + 0, y + 6, x + 5, y + 12], fill=tooth)      # 左齿
    d.rectangle([x + 13, y + 6, x + 18, y + 12], fill=tooth)    # 右齿
    d.ellipse([x + 2, y + 4, x + 15, y + 16], fill=(89, 87, 87))       # 外圈
    d.ellipse([x + 4, y + 6, x + 13, y + 14], fill=(199, 199, 199))    # 亮灰环
    d.ellipse([x + 6, y + 8, x + 11, y + 12], fill=(89, 87, 87))       # 中心孔


def _set_checkbox(d, x, y, checked):
    """13px 勾选框：青蓝边框 + 白底 + 绿色对勾。"""
    d.rectangle([x, y, x + 13, y + 13], fill=(255, 255, 255), outline=SET_CB_BD)
    if checked:
        d.line([(x + 3, y + 7), (x + 6, y + 10)], fill=SET_CB_OK, width=2)
        d.line([(x + 6, y + 10), (x + 11, y + 4)], fill=SET_CB_OK, width=2)


def _set_radio(d, x, y, selected):
    """单选框：深蓝外圈 + 选中绿点。

    2026-12-17 用户要求「要正圆」：旧版画 10x13 的竖椭圆，改成 13x13
    正方形外接框 → 视觉正圆；选中内点同步做成居中正圆。命中区在
    settings_window.py 的 GEN_RADIO / UI_RADIO，需同步改成 13x13。
    """
    d.ellipse([x, y, x + 12, y + 12], outline=SET_RD_BD)
    if selected:
        d.ellipse([x + 3, y + 3, x + 9, y + 9], fill=SET_CB_OK)


def _set_opacity_slider(d, value):
    """窗口透明度滑块：深蓝轨道 + 已填充段 + 圆形滑块 + 百分比数字。

    value 为 20~100 的整数；函数内部做钳制，外部传入非法值也不画出界。
    """
    try:
        v = int(value)
    except (TypeError, ValueError):
        v = SET_OPACITY_DEFAULT
    v = max(SET_OPACITY_MIN, min(100, v))
    f = font('simsun', 11)
    tx, ty, tw, th = SET_OPACITY_TRACK
    d.text((SET_OPACITY_LABEL[0], SET_OPACITY_LABEL[1]), '窗口透明度:', font=f, fill=(0, 0, 0))
    # 轨道底 + 已填充段
    d.rounded_rectangle([tx, ty, tx + tw, ty + th], radius=3,
                        fill=(228, 232, 236), outline=SET_INPUT_BD)
    filled = int(round(tw * (v - SET_OPACITY_MIN) / float(100 - SET_OPACITY_MIN)))
    if filled > 0:
        d.rounded_rectangle([tx, ty, tx + filled, ty + th], radius=3, fill=SET_RD_BD)
    # 圆形滑块（正圆）
    kx = tx + filled
    ky = ty + th / 2
    r = SET_OPACITY_KNOB_R
    d.ellipse([kx - r, ky - r, kx + r, ky + r], fill=(255, 255, 255),
              outline=SET_RD_BD, width=2)
    # 百分比数字
    d.text((tx + tw + 10, ty - 2), '%d%%' % v, font=f, fill=(0, 0, 0))


def _set_input(d, box, text):
    """输入框：白底 + 青蓝边框 + 左对齐文字。box=(x,y,w,h)，边框含在尺寸内。"""
    x0, y0, bw, bh = box
    d.rectangle([x0, y0, x0 + bw - 1, y0 + bh - 1], fill=(255, 255, 255),
                outline=SET_INPUT_BD)
    if text:
        f = font('simsun', 12)
        d.text((x0 + 4, y0 + 4), text, font=f, fill=(0, 0, 0))


def _set_btn(d, x, y, w, h, text):
    """确定/取消：灰底细框黑字。"""
    d.rectangle([x, y, x + w - 1, y + h - 1], fill=SET_BTN_FILL, outline=SET_BTN_BD)
    f = font('simsun', 12)
    tw = d.textlength(text, font=f)
    d.text((x + (w - tw) / 2, y + 2), text, font=f, fill=SET_BTN_TXT)


def _draw_set_general(d, st=None):
    st = st or {}
    checks = st.get('gen_checks', [c[1] for c in SET_GEN_CHECKS])
    mid = st.get('gen_mid', False)
    radios = st.get('gen_radio', [r[2] for r in SET_GEN_RADIOS])
    inputs = st.get('gen_inputs', [SET_GEN_INPUT1[0], SET_GEN_INPUT2[0]])
    f = font('simsun', 12)
    # 行1：主窗口快捷键 + 输入框 + 启用鼠标中键（实测文字墨迹 y46..57）
    d.text((134, 45), '主窗口快捷键:', font=f, fill=(0, 0, 0))
    _set_input(d, SET_GEN_INPUT1[1], inputs[0])
    _set_checkbox(d, 354, 45, mid)
    d.text((375, 46), '启用鼠标中键', font=f, fill=(0, 0, 0))
    # 行2：设置所在城市 + 空输入框（实测文字墨迹 y71..82）
    d.text((134, 70), '设置所在城市:', font=f, fill=(0, 0, 0))
    _set_input(d, SET_GEN_INPUT2[1], inputs[1])
    # 四个勾选项（框 y 103/123/143/163，标签墨迹 y105..116 → 画 y+1，x=158）
    for i, (txt, _ok) in enumerate(SET_GEN_CHECKS):
        y = 103 + i * 20
        _set_checkbox(d, 134, y, checks[i])
        d.text((158, y + 1), txt, font=f, fill=(0, 0, 0))
    # 两组单选（组标签墨迹 y201/261 → 画 200/260；单选圈 y219/239、279/299）
    y = 200
    for gi, (glabel, items, _sel) in enumerate(SET_GEN_RADIOS):
        d.text((135, y), glabel, font=f, fill=(0, 0, 0))
        for j, it in enumerate(items):
            ry = y + 19 + j * 20
            _set_radio(d, 142, ry, j == radios[gi])
            d.text((160, ry + 1), it, font=f, fill=(0, 0, 0))
        y += 60


def _draw_set_ui(d, st=None):
    st = st or {}
    checks = st.get('ui_checks', [c[1] for c in SET_UI_CHECKS])
    check2 = st.get('ui_check2', SET_UI_CHECK2[1])
    radios = st.get('ui_radio', [r[2] for r in SET_UI_RADIOS])
    inputs = st.get('ui_inputs', [i[1] for i in SET_UI_INPUTS])
    f = font('simsun', 12)
    # 两个勾选项（框 y 43/63，标签墨迹 y45..56 → 画 y+1，x=158）
    for i, (txt, _ok) in enumerate(SET_UI_CHECKS):
        y = 43 + i * 20
        _set_checkbox(d, 134, y, checks[i])
        d.text((158, y + 1), txt, font=f, fill=(0, 0, 0))
    # 记录宽度/高度（标签墨迹 y91..102/116..127 → 画 90/115；输入框 x=195）
    for i, (label, _val, box) in enumerate(SET_UI_INPUTS):
        d.text((134, box[1] + 3), label, font=f, fill=(0, 0, 0))
        _set_input(d, box, inputs[i])
    # 多行文字显示（框 y=138，标签墨迹 y141..152 → 画 140）
    _set_checkbox(d, 134, 138, check2)
    d.text((158, 140), SET_UI_CHECK2[0], font=f, fill=(0, 0, 0))
    # 两组单选（组标签画 170/234；单选圈 y191/213、255/277；标签画 圈y+1）
    for gi, (glabel, items, _sel) in enumerate(SET_UI_RADIOS):
        gy = 170 if gi == 0 else 234
        d.text((138 if gi == 0 else 134, gy), glabel, font=f, fill=(0, 0, 0))
        for j, it in enumerate(items):
            ry = gy + 21 + j * 22
            _set_radio(d, 144, ry, j == radios[gi])
            d.text((162, ry + 1), it, font=f, fill=(0, 0, 0))
    # 窗口透明度滑块（2026-12-17）：y≈311/316，落在两组单选(y≤289)与底栏(y=332)之间
    _set_opacity_slider(d, st.get('win_opacity', SET_OPACITY_DEFAULT))


def _fit_path(text, max_w, f, d):
    """路径太长时从尾部截断并加省略号，保证不越出窗口。

    2026-12-17「信息路径丢失」：旧版直接整串画，路径超过窗口宽就被裁掉、
    看不到尾部的目录名。这里按像素测量，放不下就逐字符砍到放得下再补 '…'。
    """
    text = str(text)
    if d.textlength(text, font=f) <= max_w:
        return text
    ell = '…'
    ell_w = d.textlength(ell, font=f)
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if d.textlength(text[:mid], font=f) + ell_w <= max_w:
            lo = mid
        else:
            hi = mid - 1
    return text[:lo] + ell


def _set_about_btn(d, rect, text):
    """亚蓝信息页按钮：灰底细框黑字，文字垂直居中。"""
    x, y, w, h = rect
    d.rectangle([x, y, x + w - 1, y + h - 1], fill=SET_BTN_FILL, outline=SET_BTN_BD)
    f = font('simsun', 12)
    tw = d.textlength(text, font=f)
    d.text((x + (w - tw) / 2, y + (h - 14) / 2), text, font=f, fill=SET_BTN_TXT)


def _draw_set_about(d):
    """亚蓝信息：先说明用途，隐藏真实路径，改为复制路径 / 打开目录按钮。

    2026-12-18 用户要求：直接摆两条长路径用户看不懂是干什么的，改为文字
    说明 + 四个按钮；真实路径只在点击时复制或用于打开资源管理器。
    """
    f = font('simsun', 12)
    lines = [
        '本页用于查看程序安装位置与用户数据位置。',
        '桌面图标、设置、授权等数据保存在数据目录中，',
        '升级不会覆盖。可点击下方按钮复制或打开目录。',
    ]
    for i, line in enumerate(lines):
        d.text((134, 45 + i * 20), line, font=f, fill=(0, 0, 0))
    d.line([(134, 118), (460, 118)], fill=SET_BTN_BD, width=1)
    groups = [
        ('安装目录：', 138, 'copy_app', 'open_app'),
        ('数据目录：', 208, 'copy_data', 'open_data'),
    ]
    for label, ly, k_copy, k_open in groups:
        d.text((140, ly), label, font=f, fill=(0, 0, 0))
        _set_about_btn(d, SET_ABOUT_BTNS[k_copy], '复制路径')
        _set_about_btn(d, SET_ABOUT_BTNS[k_open], '打开目录')
    d.text((140, 288), '路径不在界面显示，备份或反馈问题时可点击复制。',
           font=f, fill=(90, 90, 90))


def draw_settings_window(canvas=None, page='general', state=None):
    """原程序设置中心 479x364：左导航 3 项 + 内容页 + 底部确定/取消。

    state 为交互状态字典（缺省用原程序实测默认值）：
      gen_checks[4] / gen_mid / gen_radio[2] / gen_inputs[2]
      ui_checks[2] / ui_check2 / ui_radio[2] / ui_inputs[2]
    """
    w, h = SET_W, SET_H
    st = state or {}
    c = canvas or Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(c)
    # 整体底 + 1px 边框
    d.rectangle([0, 0, w - 1, h - 1], fill=SET_BG)
    d.rectangle([0, 0, w - 1, h - 1], outline=SET_BORDER)
    # 标题栏（多段青蓝渐变，实测控制点 + 齿轮 + 黑字 + 关闭钮）
    _mgrad_v(c, 1, 0, w - 2, 29, [
        (0, (73, 150, 208)), (1, (20, 183, 242)), (8, (31, 174, 231)),
        (15, (49, 180, 230)), (22, (72, 188, 233)), (29, (89, 194, 235))])
    _set_gear(d, 8, 8)
    d.text((28, 8), brand.NAME_SETTINGS, font=font('simsun', 12), fill=SET_TITLE_TXT)
    _set_title_btn(d, 455)
    # 左导航：左缘浅蓝条 + 选中高亮带 + 居中文字
    d.rectangle([1, 31, 3, h - 3], fill=SET_NAV_STRIP)
    sel = 0 if page == 'general' else (1 if page == 'ui' else 2)
    for i, name in enumerate(SET_NAVS):
        iy = 45 + i * 24
        if i == sel:
            d.rectangle([4, iy - 11, 129, iy + 12], fill=SET_SEL_BG)
        f = font('simsun', 12)
        tw = d.textlength(name, font=f)
        d.text((61 - tw / 2, iy - 6), name, font=f, fill=(0, 0, 0))
    # 内容页
    if page == 'general':
        _draw_set_general(d, st)
    elif page == 'ui':
        _draw_set_ui(d, st)
    else:
        _draw_set_about(d)
    # 底部面板 + 确定/取消（实测 60x20 @y338，间隙 3px）
    d.rectangle([1, 332, w - 2, h - 2], fill=SET_PANEL)
    _set_btn(d, 352, 338, 60, 20, '确定')
    _set_btn(d, 415, 338, 60, 20, '取消')
    return c


# ================= 锁屏设置窗（原程序 OXScreenLockSetWnd 410x375，原程序 XML 35）=================
# 基准：原程序活体截图 shots/screenlock_real.png + 原程序界面库 皮肤 + XML 属性坐实。
# 注意：原程序 Skin/screenbg.png 缺失 → 窗口为 layered 黑 colorkey「破窗」态
# （背景透明只见控件）。重制按 逐像素 活体基准用纯黑底等效呈现，控件逐像素对齐。
SL_W, SL_H = 410, 375
# 原程序锁屏窗背景（2026-10-31 从 assets_real/subwin_lock.png 逐行中位数实测）：
#   纵向青蓝渐变 上 (95,182,193) → 下 (62,162,180)，1px 深青边框 (20,96,117)，
#   四角圆角外为透明（截图呈黑）。此前误当「纯黑透明窗」绘制，整窗色调全错。
SL_BG_TOP = (95, 182, 193)
SL_BG_BOT = (62, 162, 180)
SL_BORDER = (20, 96, 117)
SL_BG = (78, 172, 187)               # 背景中间值（控件内部填充用）
SL_EDIT_BD = (2, 98, 211)            # 输入框/Slider 边框（XML bordercolor #FF0262D3）
SL_EDIT_BG = (255, 255, 255)         # Edit 白底
SL_THUMB_TOP = (224, 249, 252)       # 滑块顶部（slider.png 实测）
SL_THUMB_MID = (170, 212, 231)
SL_THUMB_BOT = (110, 167, 204)       # 滑块底部
SL_BTN_BG = (237, 239, 236)          # 按钮底（button_normal.png 实测）
SL_BTN_BD = (194, 194, 194)          # 按钮边框
SL_BTN_TXT = (0, 28, 48)             # XML {c #001C30}
SL_CHECK_BD = (0, 107, 134)          # 勾选框青蓝边框（实测）
SL_CHECK_OK = (68, 178, 73)          # 勾选绿（check_selected.png #44B249）
SL_TITLE_TXT = (0, 0, 0)

# 7 个设置行起点 y（XML 行高 22 + childpadding 10 → 间距 32，全部墨迹实测）
SL_ROW_Y = [65, 92, 124, 156, 188, 220, 252]
SL_EDIT_X, SL_EDIT_W = 114, 259      # 常规 Edit x/宽（右缘 373）
SL_LABEL_X = 20                       # 标签左缘（XML inset 20）
SL_OPT_RECT = (27, 0, 16, 14)        # Option 勾选框（y 按行）
SL_FIX_EDITS = [(116, 55), (201, 55), (286, 55)]   # 时/分/秒 Edit (x,w)
SL_FIX_UNITS = [(171, '时'), (256, '分'), (341, '秒')]  # (x, 文字)
SL_INTERVAL_EDIT = (166, 208)         # 无操作锁屏间隔 Edit (x,w)
SL_SLIDER = (114, 65, 260, 12)        # 透明度滑轨 (x,y,w,h)
SL_BTN_BROWSE = (343, 92, 30, 22)     # 「...」浏览钮
SL_BTN_SAVE = (95, 311, 57, 25)       # 保存
SL_BTN_LOCK = (255, 311, 58, 25)      # 立即锁屏
SL_CLOSE = (364, 2, 42, 18)           # 标题栏关闭钮
SL_TITLE = '   锁屏设置'               # XML 前导 3 空格


def _sl_close_btn(d):
    """右上关闭钮：42x18 区 + 白 ×（实测 ×@x384-392,y8-15）"""
    x, y, w, h = SL_CLOSE
    # 原程序为 normal 皮肤浅灰 ×，截图呈白色（hot 态）；取实测白
    d.line([(x + 20, y + 6), (x + 28, y + 13)], fill=(255, 255, 255), width=1)
    d.line([(x + 28, y + 6), (x + 20, y + 13)], fill=(255, 255, 255), width=1)


def _sl_edit(d, box):
    """白底 1px 蓝框输入框（文字由 QLineEdit 叠加层显示）。box=(x,y,w,h)"""
    x, y, w, h = box
    d.rectangle([x, y, x + w - 1, y + h - 1], fill=SL_EDIT_BG,
                outline=SL_EDIT_BD)


def _sl_slider(d, thumb=0.0):
    """透明度滑轨：1px 蓝框 + 10x10 渐变 thumb（thumb: 0..1）。"""
    x, y, w, h = SL_SLIDER
    d.rectangle([x, y, x + w - 1, y + h - 1], outline=SL_EDIT_BD)
    tw = 9                                  # thumb 本体宽（含边框左 1px 共 10）
    span = w - 1 - tw - 1
    tx = x + 1 + int(round(span * max(0.0, min(1.0, thumb))))
    ty = y + 1
    # 三段渐变（slider.png 实测：上 (224,249,252) 中 (170,212,231) 下 (110,167,204)）
    for i in range(10):
        t = i / 9.0
        if t < 0.5:
            c = tuple(int(SL_THUMB_TOP[k] + (SL_THUMB_MID[k] - SL_THUMB_TOP[k]) * (t / 0.5))
                      for k in range(3))
        else:
            c = tuple(int(SL_THUMB_MID[k] + (SL_THUMB_BOT[k] - SL_THUMB_MID[k]) *
                          ((t - 0.5) / 0.5)) for k in range(3))
        d.line([(tx, ty + i), (tx + tw - 1, ty + i)], fill=c)
    d.rectangle([tx, ty, tx + tw - 1, ty + 9], outline=SL_EDIT_BD)


def _sl_check(d, x, y, checked):
    """16x14 勾选框：1px 青蓝框 + 内部黑（原程序透明等效）；选中画绿 ✓。"""
    d.rectangle([x, y, x + 15, y + 13], fill=SL_BG, outline=SL_CHECK_BD)
    if checked:
        # check_selected.png 实测 ✓ 形（绿 #44B249），相对框内 (4,4)-(11,11)
        pts = [(x + 4, y + 9), (x + 5, y + 10), (x + 6, y + 10), (x + 7, y + 9),
               (x + 8, y + 8), (x + 9, y + 7), (x + 10, y + 6), (x + 11, y + 5)]
        for px, py in pts:
            d.point((px, py), fill=SL_CHECK_OK)
        d.line([(x + 4, y + 9), (x + 7, y + 11)], fill=SL_CHECK_OK)
        d.line([(x + 7, y + 11), (x + 11, y + 5)], fill=SL_CHECK_OK)


def _sl_btn(d, box, text):
    """圆角灰钮（button_normal.png 实测）：底 (237,239,236) + 1px (194,194,194) + 黑字。"""
    x, y, w, h = box
    rr(d, [x, y, w - 1, h - 1], 3, fill=SL_BTN_BG, outline=SL_BTN_BD)
    f = font('simsun', 12)
    tw = d.textlength(text, font=f)
    d.text((x + (w - tw) / 2, y + (h - 12) / 2 - 1), text, font=f,
           fill=SL_BTN_TXT)


def _sl_label(d, x, y, text):
    d.text((x, y), text, font=font('simsun', 12), fill=(0, 0, 0))


def draw_screenlock_window(canvas=None, state=None):
    """原程序锁屏设置 410x375：透明度滑轨/背景路径/锁屏热键/定时锁屏/无操作锁屏/
    解锁密码/确认密码 + 保存/立即锁屏（原程序 XML 35，全部坐标墨迹实测）。

    state: {'transparent': 0..1, 'op_fixed': bool, 'op_interval': bool}
    输入框文字由 QLineEdit 叠加层显示，此处只画空框。
    """
    st = state or {}
    w, h = SL_W, SL_H
    c = canvas or Image.new('RGBA', (w, h), (0, 0, 0, 255))
    # 底：圆角外透明（黑）→ 内部纵向青蓝渐变（原程序实测），再描 1px 深青边
    mask = Image.new('L', (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], 2, fill=255)
    grad = Image.new('RGB', (w, h))
    rows = [tuple(int(SL_BG_TOP[k] + (SL_BG_BOT[k] - SL_BG_TOP[k])
                      * (i / max(1, h - 1))) for k in range(3))
            for i in range(h)]
    grad.putdata([px for r in rows for px in [r] * w])
    c.paste(grad, (0, 0), mask)
    d = ImageDraw.Draw(c)
    rr(d, [0, 0, w - 1, h - 1], 2, outline=SL_BORDER)
    # 标题栏 40px：幼圆14 黑字 + 右上关闭钮
    d.text((31, 13), SL_TITLE, font=font('youyuan', 14), fill=SL_TITLE_TXT)
    _sl_close_btn(d)
    # 行1：透明度 + slider
    _sl_label(d, SL_LABEL_X, 70, '透明度:')
    _sl_slider(d, st.get('transparent', 0.0))
    # 行2：背景图片路径 + Edit(225宽，右缘338) + 「...」钮(x343)
    _sl_label(d, SL_LABEL_X, 97, '背景图片路径:')
    _sl_edit(d, (SL_EDIT_X, 92, 225, 21))
    _sl_btn(d, SL_BTN_BROWSE, '...')
    # 行3：锁屏热键（无热键时 DUILib 显示「无」）
    _sl_label(d, SL_LABEL_X, 129, '锁屏热键:')
    _sl_edit(d, (SL_EDIT_X, 124, SL_EDIT_W, 21))
    if st.get('show_text'):
        d.text((SL_EDIT_X + 4, 129), st.get('hotkey', '无'),
               font=font('simsun', 12), fill=(0, 0, 0))
    # 行4：定时锁屏（Option + 时/分/秒）
    _sl_check(d, 27, 159, st.get('op_fixed', False))
    _sl_label(d, 50, 161, '定时锁屏:')
    for ex, ew in SL_FIX_EDITS:
        _sl_edit(d, (ex, 156, ew, 21))
    for ux, ut in SL_FIX_UNITS:
        _sl_label(d, ux, 161, ut)
    if st.get('show_text'):
        for i, (ex, ew) in enumerate(SL_FIX_EDITS):
            d.text((ex + 4, 161), st.get('fix_vals', ['0', '0', '0'])[i],
                   font=font('simsun', 12), fill=(0, 0, 0))
    # 行5：无操作锁屏间隔
    _sl_check(d, 27, 191, st.get('op_interval', False))
    _sl_label(d, 50, 193, '无操作锁屏间隔（分）:')
    _sl_edit(d, (SL_INTERVAL_EDIT[0], 188, SL_INTERVAL_EDIT[1], 21))
    if st.get('show_text'):
        d.text((SL_INTERVAL_EDIT[0] + 5, 193), st.get('interval', '1'),
               font=font('simsun', 12), fill=(0, 0, 0))
    # 行6/7：解锁密码 / 确认密码（password 模式不显示文字）
    _sl_label(d, SL_LABEL_X, 225, '解锁密码:')
    _sl_edit(d, (SL_EDIT_X, 220, SL_EDIT_W, 21))
    _sl_label(d, SL_LABEL_X, 257, '确认密码:')
    _sl_edit(d, (SL_EDIT_X, 252, SL_EDIT_W, 21))
    # 按钮行：保存 / 立即锁屏
    _sl_btn(d, SL_BTN_SAVE, '保    存')
    _sl_btn(d, SL_BTN_LOCK, '立即锁屏')
    return c


if __name__ == '__main__':
    img = draw_window(tab='常用')
    img.save(os.path.join(HERE, 'out_main.png'))
    print('out_main.png', img.size)
