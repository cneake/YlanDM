# -*- coding: utf-8 -*-
"""亚蓝设置中心窗口（Task#21，原程序 OXSettingWnd 479x364）

· 逐像素 重制原程序活体基准：三页导航（常规设置/界面设置/亚蓝信息）+ 底部确定/取消，
  PIL 位图保真（MAE：常规 4.23% / 界面 3.11% / 信息 2.34%）。
· 交互：导航切换、勾选框/单选框点选、输入框可编辑、确定保存到
  _settings/niuniu_settings.json，取消直接关闭。
"""
import json
import os

from PyQt5.QtCore import Qt, QPoint
from PyQt5.QtGui import QImage, QPixmap, QPainter
from PyQt5.QtWidgets import QWidget, QLineEdit, QLabel, QPushButton

import brand
import paint as paintmod
import prefs
import music_source_hint as music_source
import update_badge

W, H = paintmod.SET_W, paintmod.SET_H          # 479x364
TITLE_H = 30
CLOSE_RECT = (450, 2, 26, 26)                  # 标题栏关闭钮命中区
NAV_RECTS = [(4, 34, 126, 24), (4, 58, 126, 24), (4, 82, 126, 24)]
BTN_OK = (352, 338, 60, 20)
BTN_CANCEL = (415, 338, 60, 20)

# 各页控件命中区（窗内坐标）
GEN_CB = [(134, 103, 13, 13), (134, 123, 13, 13),
          (134, 143, 13, 13), (134, 163, 13, 13)]
GEN_MID_CB = (354, 45, 13, 13)
# 2026-12-17「要正圆」：单选圈由 10x13 竖椭圆改为 13x13 正圆，命中区同步放大。
GEN_RADIO = [(142, 219, 13, 13), (142, 239, 13, 13),
             (142, 279, 13, 13), (142, 299, 13, 13)]
GEN_INPUT = [(233, 42, 100, 20), (233, 67, 100, 20)]
# 云音乐音源（常规页右侧空白区）：失效时换个网址填进来即可，留空用默认。
SOURCE_TIP = (336, 88, 138, 32)
SOURCE_INPUT = (336, 122, 132, 20)
# 2026-12-23 升级出口：手动检查更新 + 跳过此版本（仅在常规页右侧空白区叠加控件，
# 不改 paint.py 底图、不动主窗首帧渲染指纹；有新的待升级版本时才显示「跳过此版本」）
UPDATE_CHECK_BTN = (336, 150, 132, 22)
UPDATE_SKIP_BTN = (336, 178, 132, 22)
UI_CB = [(134, 43, 13, 13), (134, 63, 13, 13), (134, 138, 13, 13)]
UI_RADIO = [(144, 191, 13, 13), (144, 213, 13, 13),
            (144, 255, 13, 13), (144, 277, 13, 13)]
UI_INPUT = [(195, 87, 88, 20), (195, 112, 88, 20)]
# 透明度滑块命中区（含轨道 + 手柄外扩），坐标与 paint.SET_OPACITY_TRACK 对应
_tx, _ty, _tw, _th = paintmod.SET_OPACITY_TRACK
OPACITY_SLIDER = (_tx - paintmod.SET_OPACITY_KNOB_R,
                  _ty - paintmod.SET_OPACITY_KNOB_R,
                  _tw + 2 * paintmod.SET_OPACITY_KNOB_R,
                  _th + 2 * paintmod.SET_OPACITY_KNOB_R)
# 亚蓝信息页按钮命中区（2026-12-18：隐藏路径，改为复制 / 打开目录）
ABOUT_BTNS = paintmod.SET_ABOUT_BTNS


def _open_dir(path):
    """在资源管理器中打开目录；失败返回 False，不往外抛。"""
    try:
        os.startfile(path)
        return True
    except Exception:
        try:
            import subprocess
            subprocess.Popen(['explorer', path])
            return True
        except Exception:
            return False

SET_FILE = brand.user_path('_settings', 'niuniu_settings.json')
SET_DIR = os.path.dirname(SET_FILE)

INPUT_CSS = ('QLineEdit{background:transparent;border:none;'
             'font-family:宋体;font-size:12px;color:#000;'
             'selection-background-color:#b8d8f0;}')


def _default_state():
    return {
        'page': 'general',
        # 第一项「自动检测桌面更新」默认打开：关着的时候往桌面拖东西内容区不跟着变，
        # 用户会以为软件坏了（原程序默认是关的，但原程序不靠它显示本机文件）。
        'gen_checks': [True, True, True, False],
        'gen_mid': False,
        'gen_radio': [0, 0],
        'gen_inputs': ['无', ''],
        'ui_checks': [True, True],
        'ui_check2': False,
        'ui_radio': [0, 0],
        'ui_inputs': ['80', '40'],
        # 窗口透明度（2026-12-17）：真值存 prefs.win_opacity，这里同步一份供界面显示；
        # 20~100，默认 100 不透明。留 20% 下限防止窗口全透明后找不到。
        'win_opacity': paintmod.SET_OPACITY_DEFAULT,
        '_cfg_ver': 2,          # 配置版本：prefs.load() 用它判断要不要做旧配置迁移
    }


def load_state():
    st = _default_state()
    try:
        with open(SET_FILE, encoding='utf-8') as fp:
            saved = json.load(fp)
        for k, v in saved.items():
            if k in st:
                st[k] = v
    except Exception:
        pass
    # 原程序每次打开设置中心都回到「常规设置」页，页签不是用户偏好、不该持久化。
    # 旧版 save() 把上次停留的页写进了配置：一旦在「亚蓝信息」页点过确定，
    # 以后每次点齿轮都直接打开那一页（只有两行路径、没有任何设置项），
    # 用户看到的就是「弹窗里什么都没有」。这里无条件复位。
    st['page'] = 'general'
    # 透明度真值在 prefs（跨模块共享、主窗启动时读取），这里同步显示值。
    try:
        _op = int(prefs.get('win_opacity', paintmod.SET_OPACITY_DEFAULT))
        st['win_opacity'] = max(paintmod.SET_OPACITY_MIN, min(100, _op))
    except (TypeError, ValueError):
        pass
    return st


class SettingsWindow(QWidget):
    def __init__(self, main=None, on_saved=None):
        super().__init__(None, Qt.FramelessWindowHint | Qt.Window)
        self.setWindowTitle(brand.NAME_SETTINGS)
        self.setFixedSize(W, H)
        self._main = main
        self._on_saved = on_saved          # 点「确定」并写盘后的回调（让设置真正生效）
        self._drag = False
        self._slider_drag = False          # 透明度滑块拖动中（与窗口拖动互斥）
        self._press_global = None
        # build277：设置中心是弹窗，按用户口径只按顶部标题栏拖动。
        # build275 的任意位置长按拖动已收回（保留 anywhere_drag 模块供功能窗用）。
        self._anywhere = None

        self.st = load_state()
        self._op_on_open = self.st.get('win_opacity', paintmod.SET_OPACITY_DEFAULT)
        self._inputs = []                       # QLineEdit 叠加层
        # 云音乐音源：一行说明 + 一个输入框，只在常规页出现（不新增窗口/菜单）
        self._src_tip = QLabel('云音乐打不开/白板，多半是音源失效。\n'
                              '换个网址填这里，重启生效；留空用默认。', self)
        self._src_tip.setGeometry(*SOURCE_TIP)
        self._src_tip.setWordWrap(True)
        self._src_tip.setStyleSheet(
            'QLabel{color:#557;background:transparent;font:9pt "Microsoft YaHei";}')
        self._src_edit = QLineEdit(self)
        self._src_edit.setGeometry(*SOURCE_INPUT)
        self._src_edit.setStyleSheet(
            'QLineEdit{background:#fff;border:1px solid #b8c6d0;'
            'font:10pt "Microsoft YaHei";color:#000;}')
        self._src_edit.setPlaceholderText('音源网址，留空用默认')
        try:
            self._src_edit.setText(str(prefs.get(music_source.KEY, '') or ''))
        except Exception:
            pass
        # 升级出口：手动检查更新（失败策略抑制时给小白一个明确重试入口）
        btn_css = ('QPushButton{background:#f0f0f0;border:1px solid #c1c1c1;'
                   'font:9pt "Microsoft YaHei";color:#001c30;}'
                   'QPushButton:hover{background:#e2f0fa;}')
        self._check_update_btn = QPushButton('检查更新', self)
        self._check_update_btn.setGeometry(*UPDATE_CHECK_BTN)
        self._check_update_btn.setStyleSheet(btn_css)
        self._check_update_btn.clicked.connect(self._on_manual_check_update)
        # 跳过此版本：把 update_badge.skip_version 接到可见界面，仅对当前新版本生效
        self._skip_version_btn = QPushButton('跳过此版本', self)
        self._skip_version_btn.setGeometry(*UPDATE_SKIP_BTN)
        self._skip_version_btn.setStyleSheet(btn_css)
        self._skip_version_btn.clicked.connect(
            lambda _checked=False: self._on_skip_version())
        self._render()

    # ---------- 渲染 ----------
    def _render(self):
        """按当前状态重绘底图（输入框文字由 QLineEdit 叠加层显示，故传空串）。"""
        st = dict(self.st)
        st['gen_inputs'] = ['', '']
        st['ui_inputs'] = ['', '']
        try:
            img = paintmod.draw_settings_window(page=st.get('page', 'general'), state=st)
        except Exception:
            # 兜底：任何绘制异常都至少画出一个带三页导航的常规页，绝不留空白窗口
            try:
                img = paintmod.draw_settings_window(page='general', state=_default_state())
            except Exception:
                from PIL import Image, ImageDraw
                img = Image.new('RGBA', (W, H), (255, 255, 255, 255))
                ImageDraw.Draw(img).text((10, 40), '设置中心', fill=(0, 0, 0, 255))
        data = img.convert('RGBA').tobytes()
        qimg = QImage(data, W, H, QImage.Format_RGBA8888)
        self._pix = QPixmap.fromImage(qimg)
        self._sync_inputs()
        _on = self.st['page'] == 'general'
        self._src_tip.setVisible(_on)
        self._src_edit.setVisible(_on)
        self._check_update_btn.setVisible(_on)
        target = self._pending_skip_version() if _on else ''
        self._skip_version_btn.setVisible(bool(target))
        if target:
            self._skip_version_btn.setText('跳过此版本 %s' % target)
        if _on:
            self._src_edit.raise_()
            self._check_update_btn.raise_()
            if target:
                self._skip_version_btn.raise_()
        self.update()

    # ---------- 升级出口（手动检查 / 跳过此版本）----------
    def _pending_skip_version(self, root=None):
        """返回当前「已发现且尚未跳过」的目标版本；没有则空串。

        只读状态文件与失败策略，不联网、不改盘。跳过是用户主动拒绝某个版本的
        明确动作，不受失败冷却 / 3 次静默影响——恰恰在被抑制时更要给这个出口；
        只受「版本确实比本机新」与「该版本没跳过」两个条件约束。
        """
        root = brand.DATA_DIR if root is None else root
        st = update_badge.load_state(root)
        pol = update_badge.load_policy(root)
        target = str(st.get('version') or pol.get('target') or '')
        if not update_badge.is_newer(target, brand.APP_VERSION):
            return ''
        if str(pol.get('skip_version') or '') == target:
            return ''
        return target

    def _on_manual_check_update(self):
        """手动检查更新：对应升级失败提示里的「到设置里手动检查更新」出口。"""
        m = getattr(self, '_main', None)
        fn = getattr(m, '_check_update', None)
        if fn is None:
            self._say('主程序暂不可用，请稍后重试')
            return
        try:
            fn()
        except Exception as e:
            self._say('检查更新失败：%s' % e)

    def _on_skip_version(self, root=None):
        """跳过当前目标版本：只影响这一个版本，新版发布后计数/跳过自动失效。"""
        root = brand.DATA_DIR if root is None else root
        target = self._pending_skip_version(root)
        if not target:
            self._say('当前没有可跳过的更新版本')
            return
        pol = update_badge.skip_version(update_badge.load_policy(root), target)
        if not update_badge.save_policy(root, pol):
            self._say('跳过记录写入失败，请重试')
            return
        m = getattr(self, '_main', None)
        forget = getattr(m, '_forget_update', None)
        if forget is not None:
            try:
                forget()
            except Exception:
                pass
        self._say('已跳过版本 %s，后续不再提醒' % target)
        self._render()

    def _sync_inputs(self):
        """按当前页放置透明输入框（先全部隐藏）。"""
        for e in self._inputs:
            e.hide()
        page = self.st['page']
        if page == 'general':
            rects, vals = GEN_INPUT, self.st['gen_inputs']
        elif page == 'ui':
            rects, vals = UI_INPUT, self.st['ui_inputs']
        else:
            return
        for i, (x, y, w, h) in enumerate(rects):
            if i >= len(self._inputs):
                e = QLineEdit(self)
                e.setStyleSheet(INPUT_CSS)
                e.setFrame(False)
                e.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
                e.setTextMargins(4, 0, 2, 0)
                e.textChanged.connect(self._on_input_changed)
                self._inputs.append(e)
            e = self._inputs[i]
            e.setGeometry(x + 1, y + 1, w - 2, h - 2)
            e.setText(vals[i])
            e.show()
            e.raise_()

    def _on_input_changed(self, _text):
        for i, e in enumerate(self._inputs):
            if not e.isVisible():
                continue
            if self.st['page'] == 'general' and i < 2:
                self.st['gen_inputs'][i] = e.text()
            elif self.st['page'] == 'ui' and i < 2:
                self.st['ui_inputs'][i] = e.text()

    # ---------- 保存 ----------
    def save(self):
        old = str(prefs.get(music_source.KEY, '') or '')
        ok, msg = music_source.set_source(self._src_edit.text())
        if not ok:
            raise ValueError(msg)          # 上面统一显示「设置保存失败：...」
        os.makedirs(SET_DIR, exist_ok=True)
        data = dict(self.st)
        data.pop('page', None)          # 页签不落盘，避免下次打开停在空白页
        data['gen_inputs'] = [e.text() for e in self._inputs[:2]] \
            if self.st['page'] == 'general' else self.st['gen_inputs']
        if self.st['page'] == 'ui':
            data['ui_inputs'] = [e.text() for e in self._inputs[:2]]
        with open(SET_FILE, 'w', encoding='utf-8') as fp:
            json.dump(data, fp, ensure_ascii=False, indent=1)
        # 透明度真值存 prefs，供主窗启动/保存时读取套用（拖动时已落盘，这里兜底）
        try:
            prefs.put('win_opacity', max(paintmod.SET_OPACITY_MIN,
                                         min(100, int(self.st.get('win_opacity', 100)))))
        except (TypeError, ValueError):
            pass
        if old != self._src_edit.text().strip():
            self._say(msg)                 # 只有真换了音源才说一句，平时不打扰
        return SET_FILE

    # ---------- 绘制 ----------
    def paintEvent(self, ev):
        pix = getattr(self, '_pix', None)
        if pix is None or pix.isNull():
            try:
                self._render()
            except Exception:
                pass
            pix = getattr(self, '_pix', None)
        if pix is not None and not pix.isNull():
            QPainter(self).drawPixmap(0, 0, pix)

    # ---------- 鼠标 ----------
    @staticmethod
    def _in(x, y, r):
        return r[0] <= x < r[0] + r[2] and r[1] <= y < r[1] + r[3]

    def _say(self, msg):
        m = getattr(self, '_main', None)
        if m is not None and hasattr(m, '_toast_msg'):
            try:
                m._toast_msg(msg)
            except Exception:
                pass

    def _apply_opacity(self, value, persist=False):
        """把透明度值钳制到 20~100，实时套到主窗；persist=True 时写盘。"""
        try:
            v = int(value)
        except (TypeError, ValueError):
            v = paintmod.SET_OPACITY_DEFAULT
        v = max(paintmod.SET_OPACITY_MIN, min(100, v))
        self.st['win_opacity'] = v
        m = getattr(self, '_main', None)
        if m is not None:
            try:
                m.setWindowOpacity(v / 100.0)
            except Exception:
                pass
        if persist:
            prefs.put('win_opacity', v)
        return v

    def _opacity_from_x(self, x):
        """把轨道上的鼠标 x 换算成 20~100 的透明度值。"""
        tx, _ty, tw, _th = paintmod.SET_OPACITY_TRACK
        ratio = (x - tx) / float(tw) if tw else 0.0
        ratio = max(0.0, min(1.0, ratio))
        return int(round(paintmod.SET_OPACITY_MIN
                         + ratio * (100 - paintmod.SET_OPACITY_MIN)))

    def mousePressEvent(self, ev):
        x, y = ev.x(), ev.y()
        # 界面设置页：透明度滑块优先命中，拖动滑块而不是拖窗口
        if self.st['page'] == 'ui' and self._in(x, y, OPACITY_SLIDER):
            self._slider_drag = True
            self._drag = False
            self._apply_opacity(self._opacity_from_x(x))
            self._render()
            return
        self._press_global = ev.globalPos()
        self._drag = (y < TITLE_H and not self._in(x, y, CLOSE_RECT))

    def mouseMoveEvent(self, ev):
        if self._slider_drag:
            self._apply_opacity(self._opacity_from_x(ev.x()))
            self._render()
            return
        if self._drag and self._press_global is not None:
            self.move(self.pos() + (ev.globalPos() - self._press_global))
            self._press_global = ev.globalPos()

    def mouseReleaseEvent(self, ev):
        if self._drag:
            self._drag = False
            return
        if self._slider_drag:
            self._slider_drag = False
            self._apply_opacity(self.st.get('win_opacity'), persist=True)  # 松手落盘
            return
        x, y = ev.x(), ev.y()
        if self._in(x, y, CLOSE_RECT):
            self._apply_opacity(self._op_on_open)          # 关闭=放弃改动，回滚预览
            self.close()
            return
        if self._in(x, y, BTN_OK):
            def _say(msg):
                m = getattr(self, '_main', None)
                if m is not None and hasattr(m, '_toast_msg'):
                    m._toast_msg(msg)
            try:
                self.save()
            except Exception as e:
                _say('设置保存失败：%s' % e)
                return                     # 不关窗，留出重试机会
            if self._on_saved is not None:
                try:
                    self._on_saved()
                except Exception as e:
                    _say('设置未生效：%s' % e)
                    return                 # 旧版吞异常后照样 close = 假成功
            else:
                _say('设置已保存')
            self.close()
            return
        if self._in(x, y, BTN_CANCEL):
            self._apply_opacity(self._op_on_open)          # 取消=放弃改动，回滚预览
            self.close()
            return
        # 左导航
        for i, r in enumerate(NAV_RECTS):
            if self._in(x, y, r):
                pages = ['general', 'ui', 'about']
                self.st['page'] = pages[i]
                self._render()
                return
        # 内容页控件
        if self.st['page'] == 'general':
            for i, r in enumerate(GEN_CB):
                if self._in(x, y, r):
                    self.st['gen_checks'][i] = not self.st['gen_checks'][i]
                    self._render()
                    return
            if self._in(x, y, GEN_MID_CB):
                self.st['gen_mid'] = not self.st['gen_mid']
                self._render()
                return
            for i, r in enumerate(GEN_RADIO):
                if self._in(x, y, r):
                    self.st['gen_radio'][i // 2] = i % 2
                    self._render()
                    return
        elif self.st['page'] == 'ui':
            for i, r in enumerate(UI_CB):
                if self._in(x, y, r):
                    if i < 2:
                        self.st['ui_checks'][i] = not self.st['ui_checks'][i]
                    else:
                        self.st['ui_check2'] = not self.st['ui_check2']
                    self._render()
                    return
            for i, r in enumerate(UI_RADIO):
                if self._in(x, y, r):
                    self.st['ui_radio'][i // 2] = i % 2
                    self._render()
                    return
            if self._in(x, y, OPACITY_SLIDER):
                self._apply_opacity(self._opacity_from_x(x))
                self._render()
                return
        elif self.st['page'] == 'about':
            key = next((k for k, r in ABOUT_BTNS.items() if self._in(x, y, r)), None)
            if key is None:
                return
            if key.startswith('copy_'):
                text = brand.APP_ROOT if key == 'copy_app' else brand.DATA_DIR
                try:
                    from PyQt5.QtWidgets import QApplication
                    QApplication.clipboard().setText(text)
                    self._say('安装路径已复制' if key == 'copy_app' else '数据路径已复制')
                except Exception:
                    self._say('复制路径失败')
            else:
                path = brand.APP_ROOT if key == 'open_app' else brand.DATA_DIR
                ok = _open_dir(path)
                if key == 'open_app':
                    self._say('已打开安装目录' if ok else '打开安装目录失败')
                else:
                    self._say('已打开数据目录' if ok else '打开数据目录失败')
            return
