# -*- coding: utf-8 -*-
"""
亚蓝右键菜单 —— 逐像素 自绘重制

布局参数来自 原程序 内嵌 Duilib XML（权威）+ 活体实测双向印证：
  XML: <List name="menuitemlist" inset="8,8,8,8">
       <ListContainerElement height="22" inset="30,0,0,0"><Label text="..."/>
  → 无图标菜单文字左缩进 = 8 + 30 = **38**（活体抓屏实测文字首像素 x=38 ✓）
  → 主菜单：item inset="5,0,0,0" + 图标 dest='3,3,19,19' + 文字 {x 25}
    故图标 x = 8+5+3 = 16，文字 x = 8+5+25 = **38**

配色来自 2026-10-30 活体 MenuWnd（类名 MenuWnd，非 layered）抓屏采样：
  背景渐变 (77,167,187) → (64,159,177)     边框 (47,133,156) 1px
  四边内高光 左(98,177,194) 右(101,178,196) 上(105,180,198) 下(98,177,192)
  四角 1px 透出桌面（原程序圆角）
  hover 块 = 原程序皮肤 menu_hot_bk.png：(63,152,217)→(48,134,198)
  文字 纯黑 (0,0,0)，无描边（实测暗像素均值恰为 0）

采样可信性：同管线抓取 (173,226,249) 对照色块，回读值完全一致（无色彩失真）；
菜单窗口 GWL_EXSTYLE=0x88（无 WS_EX_LAYERED）且文字存在纯黑像素 → 菜单不透明，
故抓屏色即原程序真实色。（注意：此前用的浅蓝 (173,226,249) 与原程序实测差 20~56，
已按实测修正。）
"""
import os

from PIL import Image, ImageDraw, ImageFont

from PyQt5.QtCore import Qt, pyqtSignal, QPoint, QRect
from PyQt5.QtGui import QImage, QPixmap
from PyQt5.QtWidgets import QWidget, QLabel, QApplication

import brand

_BRAND_SHORT = '亚蓝'      # 托盘菜单「显示亚蓝」（原程序原文为「显示原程序」）

HERE = os.path.dirname(os.path.abspath(__file__))
ICON_DIR = os.path.join(HERE, 'assets_t', 'menu')

# ---- 原程序实测配色（2026-10-30 活体 MenuWnd 抓屏）----
BG_TOP = (77, 167, 187)
BG_BOT = (64, 159, 177)
BORDER = (47, 133, 156)
HI_L = (98, 177, 194)      # 左内高光 x=1
HI_R = (101, 178, 196)     # 右内高光 x=w-2
HI_T = (105, 180, 198)     # 上内高光 y=1
HI_B = (98, 177, 192)      # 下内高光 y=h-2
HV_TOP = (63, 152, 217)    # menu_hot_bk.png 顶（原程序皮肤采样）
HV_BOT = (48, 134, 198)    # menu_hot_bk.png 底
TEXT = (0, 0, 0)
PAD_TOP, ROW_H, PAD_BOT = 7, 22, 8
PAD_LEFT = 38              # = List inset 8 + item inset 30（XML 与实测一致）
PAD_LEFT_ICON = 38         # = List inset 8 + item inset 5 + 文字 {x 25}
ICON_X = 16                # = List inset 8 + item inset 5 + 图标 dest 左 3
FONT_SIZE = 12

_FONT_CACHE = {}


def _font(size=FONT_SIZE):
    if size in _FONT_CACHE:
        return _FONT_CACHE[size]
    f = None
    # 原程序为宋体 12px（实测 simsun 比 msyh 更贴合，MAE 6.97 vs 23）
    for p in (r'C:\Windows\Fonts\simsun.ttc',
              r'C:\Windows\Fonts\msyh.ttc',
              r'C:\Windows\Fonts\msyhbd.ttc'):
        try:
            f = ImageFont.truetype(p, size)
            break
        except Exception:
            continue
    if f is None:
        f = ImageFont.load_default()
    _FONT_CACHE[size] = f
    return f


def menu_size(n, width):
    return width, PAD_TOP + ROW_H * n + PAD_BOT


def visible_items(items):
    """过滤掉原程序 XML 标注 visible="false" 的项（未登录态不显示）。"""
    return [it for it in items
            if not (isinstance(it, (tuple, list)) and len(it) > 3 and it[3])]


def menu_image(items, width, hover=-1, icon_dir=ICON_DIR):
    """绘制菜单为 PIL RGB 图。
    items 元素: (文字, key) / (文字, key, 图标文件名) /
                (文字, key, 图标, hidden)——hidden=True 时跳过该行。"""
    items = visible_items(items)
    n = len(items)
    w, h = menu_size(n, width)
    im = Image.new('RGBA', (w, h), BG_TOP + (255,))
    d = ImageDraw.Draw(im)
    for y in range(h):
        t = y / max(1, h - 1)
        d.line([(0, y), (w, y)],
               fill=tuple(int(BG_TOP[i] + (BG_BOT[i] - BG_TOP[i]) * t) for i in range(3))
               + (255,))
    f = _font()
    for i, it in enumerate(items):
        text = it[0] if isinstance(it, (tuple, list)) else it
        icon = it[2] if isinstance(it, (tuple, list)) and len(it) > 2 else None
        sub = it[4] if isinstance(it, (tuple, list)) and len(it) > 4 and it[4] else None
        y0 = PAD_TOP + i * ROW_H
        pad_left = PAD_LEFT_ICON if icon else PAD_LEFT
        if icon:
            p = os.path.join(icon_dir, icon)
            if os.path.exists(p):
                try:
                    ic = Image.open(p).convert('RGBA')
                    if ic.width > 18:
                        ic = ic.resize((16, int(ic.height * 16 / ic.width)), Image.LANCZOS)
                    im.paste(ic, (ICON_X, y0 + (ROW_H - ic.height) // 2), ic)
                except Exception:
                    pass
        if i == hover:
            for yy in range(y0, y0 + ROW_H):
                t = (yy - y0) / max(1, ROW_H - 1)
                d.line([(8, yy), (w - 8, yy)],
                       fill=tuple(int(HV_TOP[k] + (HV_BOT[k] - HV_TOP[k]) * t)
                                  for k in range(3)) + (255,))
        tx = pad_left
        ty = y0 + (ROW_H - FONT_SIZE) // 2 - 1
        # 原程序菜单文字无描边（实测：加白色描边反而把 MAE 从 4.5 拉到 17）
        d.text((tx, ty), text, font=f, fill=TEXT + (255,))
        if sub:
            ax = w - 13
            ay = y0 + ROW_H // 2
            d.polygon([(ax, ay - 3), (ax + 5, ay), (ax, ay + 3)],
                      fill=TEXT + (255,))
    # 原程序 1px 内高光（四边）+ 1px 边框 + 四角圆角透空
    d.line([(1, 1), (1, h - 2)], fill=HI_L + (255,))
    d.line([(w - 2, 1), (w - 2, h - 2)], fill=HI_R + (255,))
    d.line([(1, 1), (w - 2, 1)], fill=HI_T + (255,))
    d.line([(1, h - 2), (w - 2, h - 2)], fill=HI_B + (255,))
    d.rectangle([0, 0, w - 1, h - 1], outline=BORDER + (255,))
    for cx, cy in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        im.putpixel((cx, cy), (0, 0, 0, 0))
    return im


def to_pixmap(im):
    if im.mode == 'RGBA':
        q = QImage(im.tobytes('raw', 'RGBA'), im.width, im.height,
                   im.width * 4, QImage.Format_RGBA8888)
    else:
        im = im.convert('RGB')
        q = QImage(im.tobytes('raw', 'RGB'), im.width, im.height,
                   im.width * 3, QImage.Format_RGB888)
    return QPixmap.fromImage(q)


def place_popup(widget, anchor_global, margin=4):
    """把自绘弹窗放到锚点旁，自动避开屏幕边缘与任务栏。

    修复 2026-12-15「收纳图标右键菜单超出屏幕」：旧逻辑把菜单左上角
    固定在鼠标点正下方 (anchor + 8px)，列表滚到底时菜单向下溢出屏幕，
    底部「删除 / 访问目录」等项看不到。

    策略（与系统右键菜单一致）：
      · 竖直：优先落在锚点下方；下方放不下就翻到锚点上方；仍放不下则
        贴屏幕上下边夹逼。
      · 水平：优先贴锚点左侧；右侧放不下就翻到锚点左侧（菜单右边缘对齐
        锚点）；仍放不下则贴屏幕左右边夹逼。
      · 屏幕取锚点所在显示器（多屏），availableGeometry 排除任务栏。

    widget 必须是已经 setFixedSize 的弹窗（PopupMenu / DisplayModePopup）。
    anchor_global: 鼠标点击处的全局坐标 QPoint。
    返回实际落点 QPoint（全局坐标）。
    """
    # ★ 不能用 widget.width()/height()：PopupMenu.__init__ 里有 self.width
    #   实例属性，遮蔽了 QWidget.width() 方法，调用会抛
    #   TypeError: 'int' object is not callable。统一走 size()。
    _size = widget.size()
    w, h = _size.width(), _size.height()
    ax, ay = anchor_global.x(), anchor_global.y()
    # 锚点所在屏幕；取不到就退回主屏；再兜底一块常见分辨率。
    scr = None
    try:
        app = QApplication.instance()
        if app is not None:
            if hasattr(app, 'screenAt'):
                scr = app.screenAt(anchor_global)
            if scr is None:
                scr = app.primaryScreen()
    except Exception:
        scr = None
    if scr is not None:
        try:
            ag = scr.availableGeometry()   # 排除任务栏的工作区
        except Exception:
            ag = None
    else:
        ag = None
    if ag is None or ag.isEmpty():
        ag = QRect(0, 0, 1920, 1080)
    L, T, R, B = ag.left(), ag.top(), ag.right(), ag.bottom()

    # 竖直：锚点下方 margin；下方不够则翻到上方；最后夹逼进屏。
    y = ay + margin
    if y + h > B:
        y = ay - h - margin
    if y < T:
        y = T
    if y + h > B:
        y = max(T, B - h)

    # 水平：贴锚点左侧；右侧不够则翻到左侧（右边缘对齐锚点）；最后夹逼。
    x = ax
    if x + w > R:
        x = ax - w
    if x < L:
        x = L
    if x + w > R:
        x = max(L, R - w)

    pos = QPoint(int(x), int(y))
    widget.move(pos)
    return pos


# ---- 原程序菜单（全部取自 原程序 内嵌 Duilib XML，含真实控件名 / 顺序 / 图标名）----
#  来源：原程序目录\原程序 偏移 685031 / 698855 / 701167 / 715959 / 746055 / 772863
#  XML 结构: <ListContainerElement name="menu_xxx" height="22" inset="30,0,0,0">
#              <Label text="..." /></ListContainerElement>
#  主菜单额外: inset="5,0,0,0" + 图标 dest='3,3,19,19' + 文字 {x 25} 缩进
#
#  每项第 4 元素 hidden=True 表示原程序 XML 写了 visible="false"（默认隐藏，
#  登录后由代码置为可见）。PopupMenu 会跳过 hidden 项，保持与未登录原程序一致。
MENUS = {
    # 内容区空白右键：原程序 13 项（XML 全量）
    'content': {
        'width': 150,
        'items': [('添加文件...', 'add_file'),
                  ('添加目录...', 'add_dir'),
                  ('添加网址...', 'add_url'),
                  ('导入桌面...', 'import_desktop'),
                  # 2026-11-06 新增：把浏览器收藏(Chrome/Edge/Firefox/IE)导入本分类
                  ('导入浏览器收藏...', 'import_bookmarks'),
                  ('按名称排序', 'sort_name'),
                  ('按类型排序', 'sort_type'),
                  ('按使用次数排序', 'sort_freq'),
                  ('按添加时间排序', 'sort_time'),
                  # 2026-12-16 build440：拖拽排序后可一键恢复默认排列
                  ('恢复默认排列', 'sort_reset'),
                  # 2026-11-09 用户要求：右键里要能一键整理桌面。
                  # 复用 MainWindow._do_organize（dry-run 出计划 → 确认 → 移动，
                  # 可用「一键还原」撤回）；底栏「常用小工具」的「整」是同一动作。
                  ('一键整理桌面', 'organize_desktop'),
                  # 2026-12-19 小功能：按文件类型自动归类（跳过用户手动摆放项）。
                  # 复用 MainWindow._do_auto_classify：先出计划 → 确认 → 逐条移动（可逆）。
                  ('自动归类', 'auto_classify'),
                  ('全部选择', 'select_all'),
                  # 2026-12-10 用户要求：「桌面文件」等页里同一文件多来源重复，
                  # 右键给一个一键去重。dedup(磁盘文件按内容哈希/回收站) 与
                  # dedup_view(当前页列表去重/只隐藏不删文件) 是两个不同动作。
                  ('一键去重', 'dedup_view'),
                  ('恢复去重项', 'dedup_restore'),
                  ('去除重复', 'dedup'),
                  # 原程序这两项在「有选中图标」时才出现（活体实测未选中时菜单为 11 项）
                  ('放入回收站', 'content_recycle', None, True),
                  ('刷新', 'refresh'),
                  # 1.3.24：程序报错时给用户自查线索（全分类通用）
                  ('导出诊断信息...', 'diag_export'),
                  ('删除', 'content_delete', None, True)],
    },
    # 左栏（分类/选项卡）右键：2026-11-02 用户要求精简为 1 项
    'side': {
        'width': 140,
        'items': [('新建选项卡', 'new_tab')],
    },
    # 标签行（分组）右键：原程序 8 项；私有相关 3 项未登录隐藏
    'tab': {
        'width': 166,
        'items': [('新建公共组', 'new_group'),
                  ('新建私有组', 'new_pri_group', None, True),
                  ('转为私有组', 'to_private_group', None, True),
                  ('转为公共组', 'to_public_group', None, True),
                  # 实测活体标签行菜单 166x103 = 4 项：新建公共组/重命名组/右移分组/删除组
                  # 左移/右移分组按当前分组位置上下文显隐（非首组才显示左移、非末组才显示右移）
                  ('重命名组', 'rename_group'),
                  ('左移分组', 'move_left', None, 'ctx'),
                  ('右移分组', 'move_right', None, 'ctx'),
                  ('删除组', 'del_group')],
    },
    # 内容区条目右键：原程序 11 项（注意：原程序没有「打开文件方式」，
    # 那句是设置窗里的单选组标签 打开文件方式: 双击打开/单击打开）
    'item': {
        'width': 158,
        'items': [('打开', 'item_open'),
                  ('属性', 'item_props'),
                  ('复制', 'item_copy'),
                  ('删除', 'item_delete'),
                  ('访问目录', 'item_open_dir'),
                  ('搜索软件', 'item_search_soft', None, True),
                  ('移动到顶部', 'item_move_top'),
                  ('移动到', 'item_move_to', None, False, True),
                  ('还原到桌面', 'item_restore_desktop', None, True),
                  ('放入回收站', 'item_recycle'),
                  # 2026-12-15 用户反馈「一键去重功能也没有」：原先只在空白处
                  # 右键才有，点图标时菜单里没有。这里补到图标菜单（仅文件类
                  # 分类显示，网址/系统仍由下面的白名单排除）。
                  ('一键去重', 'dedup_view'),
                  ('恢复去重项', 'dedup_restore'),
                  ('设置快捷访问按钮', 'item_set_quicklaunch'),
                  ('创建桌面快捷方式', 'item_create_shortcut')],
    },
    # 底栏牛头主菜单：原程序 12 项，顺序与图标名均取自 XML
    'main': {
        'width': 150,
        'items': [('显示桌面', 'show_desktop', 'showdesktop_m.png'),
                  ('一键还原', 'restore', 'onkeyrestore_m.png'),
                  ('清理图标', 'clean', 'clearicon_m.png'),
                  ('检查更新', 'check_update', 'checkupdate_m.png'),
                  # build269：用户要求「右键增加一键升级」——检出线上新版本时，
                  # 点它直接下载+校验+自动替换重启（图标复用检查更新那张）
                  ('一键升级', 'upgrade', 'checkupdate_m.png'),
                  # build275：用户要求检测「被管理的本机软件」有没有新版，
                  # 与主程序自身的检查更新/一键升级分开，走 winget 只读查询。
                  ('检测软件升级', 'check_software_upgrade', 'checkupdate_m.png'),
                  ('导入配置', 'import_config', 'import_m.png'),
                  ('导入桌面', 'import_desktop', 'import_desk.png'),
                  # 原程序主菜单实测 10 项 = 12 项 XML 去掉这两项（未登录态隐藏，
                  # 实测顺序：设置中心 idx6、关于 idx7 → 即切换用户/注销 被跳过）
                  ('切换用户', 'switch_user', 'switchu_m.png', True),
                  ('注销', 'logout', 'logout_m.png', True),
                  ('设置中心', 'settings', 'settting_m.png'),
                  ('关于', 'about', 'about_m.png'),
                  ('帮助', 'help', 'help.png'),
                  ('退出', 'exit', 'exit_m.png')],
    },
    # 托盘图标右键菜单：原程序 6 项（显示亚蓝/置顶 属于这里，不在底栏主菜单）
    'tray': {
        'width': 150,
        'items': [('显示' + _BRAND_SHORT, 'show_ox', 'showox_m.png'),
                  ('置顶', 'topmost', 'topmost_m.png'),
                  ('检查更新', 'check_update', 'checkupdate_m.png'),
                  ('一键升级', 'upgrade', 'checkupdate_m.png'),
                  ('设置', 'settings', 'settting_m.png'),
                  ('关于', 'about', 'about_m.png'),
                  ('帮助', 'help', 'help.png'),
                  ('退出', 'exit', 'exit_m.png')],
    },
}


# ---- 内容区两张菜单按 (分类, 分组) 裁剪（2026-12-13）----
# 用户反馈：选中图标 / 点空白两套右键在六个分类里几乎一模一样，容易误导。
# 红线：这里只做「显隐减法」；动作实现、数据文件、启动行为一律不动。
# 菜单池仍是原程序实测的全量定义，自定义分类走兜底，不误伤。
_FS_KEYS = frozenset(('fs_open', 'fs_open_dir', 'fs_copy_path'))
_ITEM_ALL = frozenset(
    [it[1] for it in MENUS['item']['items']
     if isinstance(it, (tuple, list)) and len(it) > 1]
    + ['item_uninstall', 'item_delete_pkg']) | _FS_KEYS
# 网址无本地目录、无软件卸载语义；保留 fs 三项供全盘搜索结果兜底
_ITEM_URL = _ITEM_ALL - frozenset(
    ('item_open_dir', 'item_move_to', 'item_uninstall', 'item_delete_pkg',
     'dedup_view', 'dedup_restore'))
# 系统插件 / C:\ 目录项禁删禁搬，只留打开、属性、快捷访问
_ITEM_SYS = frozenset(('item_open', 'item_props',
                       'item_set_quicklaunch')) | _FS_KEYS

_CONTENT_ALL = frozenset(
    [it[1] for it in MENUS['content']['items']
     if isinstance(it, (tuple, list)) and len(it) > 1]
    + ['select_none', 'select_invert', 'sysdir_scan', 'systool_reload'])
# 软件 / 视频 / 图片：添加网址、导入浏览器收藏会把记录塞进不对口的分类
_CONTENT_NO_URL = _CONTENT_ALL - frozenset(('add_url', 'import_bookmarks'))
# 网址：只留网址记录相关 + 排序选择刷新；磁盘动作（整理/去重/加文件）全砍
_CONTENT_URL = frozenset(
    ('add_url', 'import_bookmarks', 'sort_name', 'sort_type', 'sort_freq',
     'sort_time', 'sort_reset', 'select_all', 'refresh', 'content_recycle',
     'content_delete', 'select_none', 'select_invert', 'diag_export'))
# 系统：只留排序刷新 + 各页专属项，禁删除、整理、去重、批量选择
_CONTENT_SYS = frozenset(
    ('sort_name', 'sort_type', 'sort_freq', 'sort_time', 'sort_reset', 'refresh',
     'sysdir_scan', 'systool_reload', 'diag_export'))


def _policy_keys(kind, cat, tab=None):
    """策略白名单。tab 保留给后续细分；当前系统两页共用同一份禁删策略。"""
    if kind == 'item':
        if cat == '网址':
            return _ITEM_URL
        if cat == '系统':
            return _ITEM_SYS
        return _ITEM_ALL
    if cat == '网址':
        return _CONTENT_URL
    if cat == '系统':
        return _CONTENT_SYS
    if cat in ('软件', '视频', '图片'):
        return _CONTENT_NO_URL
    return _CONTENT_ALL


def filter_by_category(kind, items=None, cat=None, tab=None):
    """按 (分类, 分组) 过滤内容区 item/content 两张菜单。

    只做显隐减法：返回过滤后的新列表，原 item 元组（含 hidden 标记）不改动，
    PopupMenu 自己的 visible_items() 继续负责未登录隐藏项。
    未知 kind / 未知分类一律返回全量池，避免误伤自定义分类。
    """
    if kind not in ('item', 'content'):
        return list(items) if items is not None else []
    raw = MENUS[kind]['items'] if items is None else items
    if cat is None:
        return list(raw)
    allow = _policy_keys(kind, cat, tab)
    return [it for it in raw
            if not (isinstance(it, (tuple, list)) and len(it) > 1)
            or it[1] in allow]


# ---- 登录态 / 上下文敏感的菜单项构造（供 app._on_right_click 调用）----
# 私有键：原程序 XML 标注 visible="false"，未登录隐藏、登录后显示。
# 标签行与左栏分类共享同一组键。
_PRIV_KEYS = {'new_pri_group', 'to_private_group', 'to_public_group',
              'new_pri_tab', 'to_private_tab', 'to_public_tab'}


def build_side_menu_items(logged_in, dock_index=None, n_cats=None, is_builtin=True):
    """左栏分类（选项卡）菜单项。

    2026-11-02 用户要求精简：内置分类右键**只保留一项**「新建选项卡」。
    2026-11-14 扩展：自定义分类（dock_index >= 内置数）右键额外暴露
    「设置图标」与「删除选项卡」——删除会把该分类（含自定义 icon 字段）
    一并移除，避免遗留空壳。对应的 _on_menu_pick 分支保留不删。
    logged_in / dock_index / n_cats 参数保留以兼容旧调用。"""
    items = [('新建选项卡', 'new_tab')]
    if not is_builtin:
        # ★ 2026-11-14 对齐原程序「分组是分类的子节点」：在自定义选项卡上
        #   右键即可直接给它建组，避免「在这建、跑到别的分类显示」。
        items.append(('在此新建组', 'new_group_here'))
        items.append(('设置图标', 'set_tab_icon'))
        items.append(('删除选项卡', 'del_tab'))
    return items


def build_tab_menu_items(ti, n_tabs, logged_in):
    """标签行（分组）菜单项：依据登录态 + 当前分组位置构造。

    · 未登录：隐藏 3 个私有组项（新建私有组 / 转为私有组 / 转为公共组）
    · 左移分组 仅在 ti>0 显示；右移分组 仅在 ti<n_tabs-1 显示（原程序上下文行为）
    返回的项已剥掉 hidden 标记，可直接交给 PopupMenu。"""
    keys = {'new_pri_group', 'to_private_group', 'to_public_group'}
    out = []
    for it in MENUS['tab']['items']:
        if not isinstance(it, (tuple, list)) or len(it) <= 1:
            out.append(it)
            continue
        k = it[1]
        if not logged_in and k in keys:
            continue
        if k == 'move_left' and ti <= 0:
            continue
        if k == 'move_right' and ti >= n_tabs - 1:
            continue
        out.append(it[:3])
    return out


# ---- 右上「改变显示方式」弹窗（原程序 OXRecordArrangementModeChooseWnd）----
#  XML: <Window size="57,24" roundcorner="0,0">
#       <HorizontalLayout height="40" inset="5,5,0,0" name="theshapeContainer">
#         <Button name="iconviewbtn"    height="15" width="15"
#                 tooltip="图标水平排列" normalimage="file='view1.png' dest='0,0,14,14'"/>
#         <Button name="iconverviewbtn" height="15" width="15"
#                 tooltip="图标垂直排列" normalimage="file='view2.png' dest='0,0,14,14'"/>
#         <Button name="listviewbtn"    height="15" width="15"
#                 tooltip="列表水平排列"  normalimage="file='view3.png' dest='0,0,14,14'"/>
DISPLAY_MODES = [
    ('icon_h', '图标水平排列', 'view1.png', 'view1_hover.png'),
    ('icon_v', '图标垂直排列', 'view2.png', 'view2_hover.png'),
    ('list_h', '列表水平排列', 'view3.png', 'view3_hover.png'),
]
DM_W, DM_H = 57, 24
DM_INSET_X, DM_INSET_Y = 5, 5
DM_BTN = 15
DM_ICON = 14


def display_mode_image(current=None, hover=-1, icon_dir=None):
    """绘制 57x24 显示方式弹窗（原程序尺寸/图标/间距 逐像素）。"""
    src = icon_dir or os.path.join(HERE, 'real_skin')
    im = Image.new('RGB', (DM_W, DM_H), (240, 248, 250))
    xs = DM_INSET_X
    for i, (key, tip, nor, hot) in enumerate(DISPLAY_MODES):
        use = hot if (i == hover or key == current) else nor
        p = os.path.join(src, use)
        if os.path.exists(p):
            try:
                ic = Image.open(p).convert('RGBA')
                if ic.size != (DM_ICON, DM_ICON):
                    ic = ic.resize((DM_ICON, DM_ICON), Image.LANCZOS)
                im.paste(ic, (xs, DM_INSET_Y), ic)
            except Exception:
                pass
        # 当前模式加 1px 选中框（原程序靠皮肤区分，这里给可见反馈）
        if key == current:
            d = ImageDraw.Draw(im)
            d.rectangle([xs - 1, DM_INSET_Y - 1,
                         xs + DM_BTN - 1, DM_INSET_Y + DM_BTN - 1],
                        outline=(70, 150, 200))
        xs += DM_BTN + 3
    return im


class DisplayModePopup(QWidget):
    """原程序「改变显示方式」弹窗：57x24 三按钮，非菜单。"""

    picked = pyqtSignal(str, str)     # (mode_key, 原程序 tooltip)

    def __init__(self, current=None, parent=None):
        super().__init__(parent)
        self._current = current
        self._hover = -1
        self.setWindowFlags(Qt.Popup | Qt.FramelessWindowHint |
                            Qt.NoDropShadowWindowHint)
        self.setFixedSize(DM_W, DM_H)
        self._lab = QLabel(self)
        self._lab.setFixedSize(DM_W, DM_H)
        # 同 PopupMenu：QLabel 穿透鼠标事件，父窗口才能收到 hover move
        self._lab.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self._repaint()
        self.setMouseTracking(True)

    def _repaint(self):
        self._lab.setPixmap(to_pixmap(
            display_mode_image(self._current, self._hover)))

    def _idx_at(self, x, y):
        if not (DM_INSET_Y <= y < DM_INSET_Y + DM_BTN):
            return -1
        xs = DM_INSET_X
        for i in range(len(DISPLAY_MODES)):
            if xs <= x < xs + DM_BTN:
                return i
            xs += DM_BTN + 3
        return -1

    def mouseMoveEvent(self, e):
        i = self._idx_at(e.x(), e.y())
        if i != self._hover:
            self._hover = i
            self._repaint()
            tip = DISPLAY_MODES[i][1] if i >= 0 else ''
            self.setToolTip(tip)

    def mousePressEvent(self, e):
        i = self._idx_at(e.x(), e.y())
        if i >= 0:
            key, tip = DISPLAY_MODES[i][0], DISPLAY_MODES[i][1]
            self.close()
            self.picked.emit(key, tip)
        else:
            self.close()      # 点小窗自身空白（边距/图标行外）也关闭

    def leaveEvent(self, e):
        if self._hover != -1:
            self._hover = -1
            self._repaint()


class PopupMenu(QWidget):
    """自绘无边框弹出菜单。picked(index, key, text) 信号在选中时发出。"""

    picked = pyqtSignal(int, str, str)

    def __init__(self, kind='content', parent=None, items=None, width=None):
        cfg = MENUS.get(kind, {'width': 150, 'items': []})
        # 原程序未登录态：跳过 XML 中 visible="false" 的项。
        # items 可由调用方传入（用于按上下文动态显隐，如「有选中项」才出现的项目）
        raw = cfg['items'] if items is None else items
        self.items = visible_items(raw)
        self.width = width if width else cfg['width']
        w, h = menu_size(len(self.items), self.width)
        super().__init__(parent)
        self.setWindowFlags(Qt.Popup | Qt.FramelessWindowHint |
                            Qt.NoDropShadowWindowHint)
        # 原程序菜单四角为圆角（1px 透空），需窗口支持半透明
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedSize(w, h)
        self._hover = -1
        self._lab = QLabel(self)
        self._lab.setFixedSize(w, h)
        # 关键：画面铺在 QLabel 上，鼠标事件落在 QLabel。QLabel 默认不吃鼠标事件，
        # press 能冒泡到父窗口（点击有效），但 hover 的 mouseMove 在无按键时
        # 只派发给开了 tracking 的控件——QLabel 没开，父窗口就永远收不到 move。
        # 设 WA_TransparentForMouseEvents 让所有鼠标事件穿透到 PopupMenu，
        # 悬停高亮（_hover → menu_image 蓝色渐变块）才能跟随鼠标。
        self._lab.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self._repaint()
        self.setMouseTracking(True)

    def _repaint(self):
        self._lab.setPixmap(to_pixmap(menu_image(self.items, self.width, self._hover)))

    def row_at(self, y):
        i = (y - PAD_TOP) // ROW_H
        return i if 0 <= i < len(self.items) else -1

    def mouseMoveEvent(self, e):
        i = self.row_at(e.y())
        if i != self._hover:
            self._hover = i
            self._repaint()

    def mousePressEvent(self, e):
        i = self.row_at(e.y())
        if i >= 0:
            it = self.items[i]
            text = it[0] if isinstance(it, (tuple, list)) else it
            key = it[1] if isinstance(it, (tuple, list)) and len(it) > 1 else ''
            self.close()
            self.picked.emit(i, key, text)
        else:
            # 点菜单自身空白（条目行距/内边距/末项以下）→ 跟点外面一样关闭，
            # 否则「点这个窗口关不掉」。
            self.close()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(e)

    def leaveEvent(self, e):
        if self._hover != -1:
            self._hover = -1
            self._repaint()


if __name__ == '__main__':
    import sys
    from PyQt5.QtWidgets import QApplication
    app = QApplication(sys.argv)
    for kind in MENUS:
        menu_image(MENUS[kind]['items'], MENUS[kind]['width'], hover=2) \
            .save('out_menu_%s.png' % kind)
        print('out_menu_%s.png' % kind,
              menu_size(len(MENUS[kind]['items']), MENUS[kind]['width']))
    m = PopupMenu('content')
    m.picked.connect(lambda i, k, t: print('选中:', i, k, t))
    m.show()
    sys.exit(app.exec_())
