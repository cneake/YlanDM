# -*- coding: utf-8 -*-
"""
牛牛换肤面板 —— 1:1 自绘复刻（点击工具栏第 5 个图标弹出）

真机实测规格（2026-10-28 活体采样，shots/op_bar5_scr.png）：
  面板   黑底 (51,51,51)
  缩略图 47x46，横向步距 51、纵向步距 50（即间距 4）
  布局   6 列 x 2 行，第三行 1 张（当前选中，带白色选中框）+ 绿色 "+" 按钮
  缩略图资源从真机面板直接裁剪（assets_t/skin/*.png，共 13 张）
"""
import os
import json

from PIL import Image

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QImage, QPixmap
from PyQt5.QtWidgets import QWidget, QLabel

import brand

HERE = os.path.dirname(os.path.abspath(__file__))
SKIN_DIR = os.path.join(HERE, 'assets_t', 'skin')
WALL_DIR = os.path.join(HERE, 'real_skin', 'skinbackground')

TH_W, TH_H = 47, 46          # 缩略图尺寸
STEP_X, STEP_Y = 51, 50      # 步距（含 4px 间距）
COLS = 6
PAD = 2     # 真机实测：换肤浮层 OXSelectSkinPopWnd 整体 306x150；
            # 克隆原为 302x146（PAD=0），每边补 2px 后与真机尺寸一致
BG = (51, 51, 51)
SEL_COLOR = (255, 255, 255)  # 选中框白色

# ---------------------------------------------------------------------------
# 缩略图 → 壁纸大图映射（2026-10-31 逐张 MSE 比对坐实，误差 4~37，'full' 变体命中）
#   00.png = 默认皮肤（无壁纸，恢复真机原始青蓝渐变背景），不匹配任何 jpg
#   01→1  02→10  03→11  04→12  05→2  06→3  07→4  08→5  09→6  10→7  11→8  12→9
#   13→v2（2026-10-31 真机重启后面板实为 14 格：第 14 张 = v2 壁纸，官方缩略图 MSE=0）
# ---------------------------------------------------------------------------
THUMB_ORDER = ['00', '01', '02', '03', '04', '05', '06', '07', '08', '09',
               '10', '11', '12', '13']
WALL_OF_THUMB = {
    '01': '1.jpg', '02': '10.jpg', '03': '11.jpg', '04': '12.jpg',
    '05': '2.jpg', '06': '3.jpg', '07': '4.jpg', '08': '5.jpg',
    '09': '6.jpg', '10': '7.jpg', '11': '8.jpg', '12': '9.jpg',
    '13': 'v2-61736466dfbd1c368e291d7506102595_r.jpg',
}
# 用户「+」添加的自定义壁纸（绝对路径），追加在 13 张内置之后
CUSTOM_FILE = brand.data_path('skins_custom.json')


def load_custom():
    """用户自定义壁纸列表（绝对路径），持久化在 _yal/skins_custom.json。"""
    try:
        with open(CUSTOM_FILE, encoding='utf-8') as f:
            d = json.load(f)
        return [p for p in d if isinstance(p, str) and os.path.exists(p)]
    except Exception:
        return []


def save_custom(paths):
    """登记自定义壁纸；返回是否写盘成功（build109：不再静默失败）。

    旧版既不建目录、也吞掉所有异常：目录不存在时「+ 添加壁纸」看起来成功，
    重启后清单为空。现在先建目录，失败明确返回 False 让调用方提示。
    """
    try:
        os.makedirs(os.path.dirname(CUSTOM_FILE), exist_ok=True)
        with open(CUSTOM_FILE, 'w', encoding='utf-8') as f:
            json.dump(paths, f, ensure_ascii=False, indent=1)
        return True
    except Exception:
        return False


def wallpaper_of(index):
    """缩略图序号 → 壁纸绝对路径；0（默认皮肤）与越界返回 None。"""
    if index <= 0:
        return None                      # 00 = 默认皮肤
    files = thumbs()
    if index >= len(files):
        # 内置之后为用户自定义壁纸
        cus = load_custom()
        k = index - len(files)
        return cus[k] if 0 <= k < len(cus) else None
    stem = os.path.splitext(files[index])[0]
    if stem == '14_spring':
        try:
            import spring_skin_asset
            return spring_skin_asset.wallpaper()
        except Exception:
            return None
    jpg = WALL_OF_THUMB.get(stem)
    if not jpg:
        return None
    p = os.path.join(WALL_DIR, jpg)
    return p if os.path.exists(p) else None


def add_custom_wallpaper(path):
    """「+」添加壁纸：登记并返回它在面板中的序号；登记失败返回 None。"""
    cus = load_custom()
    if path not in cus:
        cus.append(path)
        if not save_custom(cus):
            return None
    return len(thumbs()) + cus.index(path)


def thumbs():
    """返回可用缩略图文件名（按序号排序）。

    2026-12-22：内置第 15 格 = 2027 新春皮肤（14_spring.png），
    资源随程序打包（spring_skin_asset），不依赖磁盘上的图片文件。
    """
    if not os.path.isdir(SKIN_DIR):
        return []
    files = sorted(f for f in os.listdir(SKIN_DIR)
                   if f.endswith('.png') and f != 'plus.png')
    if '14_spring.png' not in files and len(files) >= 14:
        files.append('14_spring.png')
    return files


def panel_size(n):
    rows = (n + COLS - 1) // COLS
    return (PAD * 2 + COLS * STEP_X - (STEP_X - TH_W),
            PAD * 2 + max(rows, 1) * STEP_Y - (STEP_Y - TH_H))


def _thumb_image(i, files, custom):
    """第 i 格的缩略图：内置 png 或用户自定义壁纸（后者按需缩放）。"""
    try:
        if i < len(files):
            if files[i] == '14_spring.png':
                import spring_skin_asset
                th = Image.open(spring_skin_asset.thumb()).convert('RGB')
            else:
                th = Image.open(os.path.join(SKIN_DIR, files[i])).convert('RGB')
        else:
            th = Image.open(custom[i - len(files)]).convert('RGB')
        if th.size != (TH_W, TH_H):
            th = th.resize((TH_W, TH_H), Image.LANCZOS)
        return th
    except Exception:
        return None


def panel_image(selected=0, hover=-1):
    files = thumbs()
    if not files:
        return None
    custom = load_custom()
    n = len(files) + len(custom)
    w, h = panel_size(n + 1)   # +1 为绿色 "+" 按钮
    im = Image.new('RGB', (w, h), BG)
    for i in range(n):
        x = PAD + (i % COLS) * STEP_X
        y = PAD + (i // COLS) * STEP_Y
        th = _thumb_image(i, files, custom)
        if th is None:
            continue
        im.paste(th, (x, y))
        if i == selected:
            # 白色选中框（外扩 1px）
            from PIL import ImageDraw
            d = ImageDraw.Draw(im)
            d.rectangle([x - 1, y - 1, x + TH_W, y + TH_H], outline=SEL_COLOR)
        elif i == hover:
            from PIL import ImageDraw
            d = ImageDraw.Draw(im)
            d.rectangle([x - 1, y - 1, x + TH_W, y + TH_H], outline=(120, 200, 240))
    # 绿色 "+" 按钮：紧跟最后一格（真机 13 张时为第三行第二格）
    p = os.path.join(SKIN_DIR, 'plus.png')
    if os.path.exists(p):
        try:
            pl = Image.open(p).convert('RGBA')
            px = PAD + (n % COLS) * STEP_X
            py = PAD + (n // COLS) * STEP_Y
            im.paste(pl, (px, py), pl)
        except Exception:
            pass
    return im


def plus_rect(n):
    """第 n 格（"+" 按钮）的矩形 (x, y, 34, 33)。"""
    return (PAD + (n % COLS) * STEP_X, PAD + (n // COLS) * STEP_Y, 34, 33)


def to_pixmap(im):
    q = QImage(im.tobytes('raw', 'RGB'), im.width, im.height,
               im.width * 3, QImage.Format_RGB888)
    return QPixmap.fromImage(q)


class SkinPanel(QWidget):
    """换肤浮层。picked(index, 文件名) 选中缩略图时发出；add_clicked 点 + 时发出。"""

    picked = pyqtSignal(int, str)
    add_clicked = pyqtSignal()

    def __init__(self, selected=0, parent=None):
        self.files = thumbs()
        self.custom = load_custom()
        self.selected = selected
        self._hover = -1
        w, h = panel_image(selected).size
        super().__init__(parent)
        self.setWindowFlags(Qt.Popup | Qt.FramelessWindowHint |
                            Qt.NoDropShadowWindowHint)
        self.setFixedSize(w, h)
        self._lab = QLabel(self)
        self._lab.setFixedSize(w, h)
        self._repaint()
        self.setMouseTracking(True)

    def _repaint(self):
        im = panel_image(self.selected, self._hover)
        if im:
            self._lab.setPixmap(to_pixmap(im))

    def index_at(self, x, y):
        c = (x - PAD) // STEP_X
        r = (y - PAD) // STEP_Y
        if c < 0 or c >= COLS or r < 0:
            return -1
        i = r * COLS + c
        return i if 0 <= i < len(self.files) + len(self.custom) else -1

    def name_at(self, i):
        if i < len(self.files):
            return self.files[i]
        k = i - len(self.files)
        return self.custom[k] if 0 <= k < len(self.custom) else ''

    def mouseMoveEvent(self, e):
        i = self.index_at(e.x(), e.y())
        # 手型光标：格子与「+」按钮均为可点区域
        px, py, pw, ph = plus_rect(len(self.files) + len(self.custom))
        on_plus = (px <= e.x() <= px + pw and py <= e.y() <= py + ph)
        self.setCursor(Qt.PointingHandCursor if (i >= 0 or on_plus)
                       else Qt.ArrowCursor)
        if i != self._hover:
            self._hover = i
            self._repaint()

    def mousePressEvent(self, e):
        i = self.index_at(e.x(), e.y())
        if i >= 0:
            self.selected = i
            self.close()
            self.picked.emit(i, self.name_at(i))
            return
        # 绿色 + 按钮区域
        px, py, pw, ph = plus_rect(len(self.files) + len(self.custom))
        if px <= e.x() <= px + pw and py <= e.y() <= py + ph:
            self.close()
            self.add_clicked.emit()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(e)


if __name__ == '__main__':
    import sys
    from PyQt5.QtWidgets import QApplication
    app = QApplication(sys.argv)
    print('缩略图数量:', len(thumbs()), ' 面板尺寸:', panel_image().size)
    panel_image().save('out_skin_panel.png')
    p = SkinPanel()
    p.picked.connect(lambda i, f: print('选中皮肤', i, f))
    p.add_clicked.connect(lambda: print('点 + 添加壁纸'))
    p.show()
    sys.exit(app.exec_())
