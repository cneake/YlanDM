# -*- coding: utf-8 -*-
"""亚蓝桌面管家（原桌面管理程序 逐像素 重制）—— 可交互 PyQt 窗口

在 renderer.py（PIL 像素级渲染管线）之上套一层 PyQt5 外壳：
  · 无边框 257x618 窗口，PIL 图转 QPixmap 显示（外观与离线预览完全一致）
  · 标题栏拖拽
  · 区域命中测试：标签行 / 搜索框 / 底栏(牛头·官方孔雀 logo·工具) / 左侧分类 / 关闭
  · 点击分发：切 tab 重渲染、其余给 toast 反馈
  · 内容区目前沿用 paint.py 的占位应用，真实桌面数据接入为下一增量

坐标严格对齐 paint.py 的 draw_window 像素锚点。
"""
import os
import sys
import time
import shutil
import subprocess
import threading
import queue
import io
import hashlib          # 顶层加载：原先 _frame_key() 里函数级 import 冷启动白扣 0.43s
import webbrowser
from PIL import Image

# ★ build255 首帧缓存续用的人工契约：render_sig 只汇总 paint.py / 图标 /
#   原程序帧资源等「画面输出文件」的 md5，无法自动分辨 app.py 里改的是启动
#   调度还是绘制代码。**任何改到 app.py 内可见像素的改动（登录卡片、菜单、
#   _render/_render_now/_boot_frame 等）必须把此值 +1**，sync_to_entry 才会
#   隔离旧首帧、强制走新代码重绘。这是「改了能看到」铁律的人工保险丝。
FRAME_RENDER_REV = 13    # 2026-12-22 11:25 顶部竖线抹除：按契约 +1 隔离带挂绳的旧首帧

# WebEngine 子进程必须禁用 GPU/沙箱（本机无独显，GPUCache 权限会失败白屏）。
# 实测定位三连坑（2026-11-02 音乐窗全白修复）：
#   · --disable-software-rasterizer 会禁掉 SwiftShader 软件光栅化 → 页面内容
#     永远画不出来（渲染子进程甚至会 0xC0000135 崩溃）→ 必须去掉；
#   · 本机残留代理设置（ProxyServer=127.0.0.1:7897）会拦 127.0.0.1 本地
#     fs_proxy → 加 --no-proxy-server；
#   · 多进程模式稳定；--single-process 间歇性白屏，不采用。
os.environ.setdefault(
    'QTWEBENGINE_CHROMIUM_FLAGS',
    '--disable-gpu --no-sandbox --no-proxy-server')

from PyQt5.QtCore import (Qt, QPoint, QTimer, QRect, QEvent,
                          QPropertyAnimation, QEasingCurve)
from PyQt5.QtGui import (QImage, QPixmap, QFont, QFontMetrics, QPainter, QIcon,
                         QColor, QCursor, QInputMethodEvent, QPalette, QPen)
from PyQt5.QtWidgets import (QWidget, QApplication, QLabel, QMenu, QMessageBox,
                             QListWidget, QHBoxLayout, QVBoxLayout, QListWidgetItem,
                             QInputDialog, QFileDialog, QLineEdit, QPushButton,
                             QDialog, QTabWidget, QDialogButtonBox,
                             QProxyStyle, QStyle)

# ---- QtWebEngine：只设属性，不预载（2026-11-06 启动提速）----
# PyQt5 要求 QtWebEngineWidgets 在 QApplication 实例创建**之前** import 的真正
# 原因是它会设置 AA_ShareOpenGLContexts。run.py 已在建 QApplication 前设好该属性，
# 因此 music_window.load_webengine_view() 在事件循环中惰性导入完全可行（实测
# QApplication 之后 import 成功且 QWebEngineView 可用）。
# 旧版这里在 run.py 之后再调 QApplication.setAttribute → Qt 每次启动都报
# "Attribute Qt::AA_ShareOpenGLContexts must be set before QCoreApplication is
# created"，并且强制随进程装入 Chromium（冷 ~1.4s），纯属启动白扣。
# 仅在「没有 QApplication 实例」时（直接 python app.py）补设，避免那句告警。
if QApplication.instance() is None:
    try:
        from PyQt5.QtCore import QCoreApplication
        QCoreApplication.setAttribute(Qt.AA_ShareOpenGLContexts, True)
    except Exception:
        pass

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import renderer
import paint as paintmod
import dock_edge            # build197：主窗收起后把手/唤回块贴屏幕边缘（纯几何）
# build284：dock_handle 原先只在「点弹窗减号 / 主窗收起」时才 import（见下方
# _collapse_popup / _place_handle_* 等 6 处）。原程序事故：sync_to_entry.py
# --allow-running 会在程序运行时把入口 exe 换版，旧进程仍按打包时的 PYZ 偏移
# 重开 sys.executable 去读字节 → 偏移错位 → zlib.error -3；_collapse_popup 把
# 异常吞成一句一闪而过的 toast，用户看到的就是「点减号没反应」。
# 顶层预加载后模块常驻 sys.modules，后续所有 import dock_handle 都命中缓存、
# 不再读 exe 字节，换版也不会再让减号失效。依赖仅 paint(已加载)/PyQt(已加载)，
# 不改任何可见像素 → render_sig 指纹与 FRAME_RENDER_REV 均不变、首帧缓存续用。
import dock_handle
import hover_tip
import desktop_data
import classify_docs
import nn_data
import menu as menumod
import skin_panel
import skin_follow               # build230：聊天/助手/工具箱 皮肤跟随统一出口
import window_zorder as zorder   # build228：默认最前端 / 点别的程序自动降一层
import multi_select as msel      # build233：图标多选（框选 / Shift 连选）唯一策略出口
import open_target as otarget    # build235：图标「打开」唯一策略出口（目录 / 失效路径自愈）
import ad_popup                   # 2026-12-20：实用修复「广告弹窗」纯逻辑（枚举/温和关闭）
# music_window（0.7s+，含 QtWebEngine）改为用时加载：启动只为主窗，音乐窗
# 用户点了才 import（首次打开慢约 1s 属预期，后续有实例缓存）。
import feedback_window


# ---- 图标拖拽重排（build440）：纯逻辑，零 Qt 依赖，可 AST 提取独立测试 ----
# 设计：顺序按 (分类, 子组) 隔离存进 prefs（扁平 key，值是 path list，与 pinned 同构），
#       显示优先级高于 sort / pinned —— 用户显式拖出来的顺序就是最终顺序。
#       全局生效：所有分类/子组共用同一套函数，只是 key 不同。
DREORD_KEY_PREFIX = 'drag_order|'


def dreord_key(cat, tab):
    """某分类/子组的顺序持久化 key（扁平字符串，避免嵌套 dict 写回冲突）。"""
    return DREORD_KEY_PREFIX + str(cat) + '|' + str(tab)


def dreord_apply(items, order):
    """按 order(path 列表) 重排 items；order 外的项保持原相对顺序排末尾。"""
    if not order or not items:
        return list(items)
    idx = {}
    for i, p in enumerate(order):
        if p not in idx:
            idx[p] = i
    known, rest = [], []
    for it in items:
        p = it.get('path') if isinstance(it, dict) else None
        (known if p in idx else rest).append(
            (idx[p], it) if p in idx else it)
    known.sort(key=lambda t: t[0])
    return [it for _, it in known] + rest


def move_top_apply(path, pinned, drag_order):
    """「移动到顶部」：同时更新置顶清单与拖拽顺序，返回 (pinned, drag_order)。

    背景：_display_items 里 drag_order 优先级高于 pinned（build440），
    只写 pinned 会被拖拽顺序整个盖掉 → 图标不会到顶（本次修的 bug）。
    做法：两层都把 path 提到最前、其余保持原相对顺序，保证真正置顶。
    """
    new_pinned = [path] + [p for p in (pinned or []) if p != path]
    new_drag = [path] + [p for p in (drag_order or []) if p != path]
    return new_pinned, new_drag


def dreord_move(paths, moving, target_path, after):
    """把 moving(path 集合) 从 paths 抽出，插到 target_path 前/后；返回新顺序。
    边界：target 在被移动集内 / 不存在 / 全都被移动 → 原样返回（不改）。"""
    mv = set(moving)
    rest = [p for p in paths if p not in mv]
    if target_path not in rest:
        return list(paths)
    pos = rest.index(target_path) + (1 if after else 0)
    moved = [p for p in paths if p in mv]
    return rest[:pos] + moved + rest[pos:]


def dreord_drop_after(x, cell_x0, cell_cw):
    """落点在目标格子的右半 → True(插到后面)，左半 → False(插到前面)。"""
    return (x - cell_x0) >= (cell_cw / 2.0)


# ---- 弹窗按钮中文化（原生 QMessageBox / QInputDialog 标准按钮）----
# PyQt5 默认不带中文翻译，原生对话框的标准按钮会显示英文（Yes/No/OK/Cancel…），
# 与软件整体中文界面不搭。这里统一把标准按钮文字替换成中文：一处生效、全局覆盖，
# 不依赖外部翻译文件（qt_zh_CN.qm）。不影响自定义按钮（如「打开官网」「切换账号」）。
def _install_cn_dialog_buttons():
    # 标准按钮中文名表（枚举名 → 中文）。防御式构建：getattr 取不到就跳过，
    # 绝不让枚举名差异搞崩启动（教训：YesAll/NoAll 实为 YesToAll/NoToAll）。
    _NAMES = [
        ('Ok', '确定'), ('Cancel', '取消'), ('Yes', '是'), ('No', '否'),
        ('Open', '打开'), ('Save', '保存'), ('SaveAll', '保存全部'),
        ('Close', '关闭'), ('Apply', '应用'), ('Reset', '重置'),
        ('Help', '帮助'), ('Discard', '放弃'),
        ('YesToAll', '全是'), ('NoToAll', '全否'),
        ('Abort', '中止'), ('Retry', '重试'), ('Ignore', '忽略'),
        ('RestoreDefaults', '恢复默认'),
    ]

    def _build(cls):
        m = {}
        for name, txt in _NAMES:
            std = getattr(cls, name, None)
            if std is not None:
                m[std] = txt
        return m

    _CN_MSG = _build(QMessageBox)

    def _msgbox_retext(self):
        """把 box 里的标准按钮文字改成中文（幂等，可反复调用；测试也直接用）。"""
        try:
            for std, txt in _CN_MSG.items():
                b = self.button(std)
                if b is not None:
                    b.setText(txt)
        except Exception:
            pass  # 中文化失败绝不影响弹窗本身
        return self

    globals()['_msgbox_retext'] = _msgbox_retext   # 供测试/其它模块复用
    _orig_msgbox_exec = QMessageBox.exec_
    def _msgbox_exec(self):
        _msgbox_retext(self)
        return _orig_msgbox_exec(self)
    QMessageBox.exec_ = _msgbox_exec

    # 2026-11-06 用户截图：question 弹窗仍是英文 Yes/No。
    # 根因：QMessageBox.question/information 这类**静态便利函数**在 C++ 内部
    # 直接构造并 exec，不经过上面 Python 层的 exec_ 补丁，标准按钮原样英文。
    # 接管静态方法：自建对话框 → setStandardButtons → 走中文化 exec_，
    # 返回值保持 Yes/No/Ok 语义，全部调用点零改动。
    _orig_question = QMessageBox.question

    def _question_cn(*args, **kwargs):
        try:
            parent, title, text = args[0], args[1], args[2]
        except Exception:
            return _orig_question(*args, **kwargs)
        buttons = args[3] if len(args) >= 4 else (QMessageBox.Yes | QMessageBox.No)
        default = args[4] if len(args) >= 5 else QMessageBox.No
        box = QMessageBox(parent)
        box.setWindowTitle(title)
        box.setText(text)
        box.setIcon(QMessageBox.Question)
        box.setStandardButtons(buttons)
        box.setDefaultButton(default if default in (QMessageBox.Yes,
                                                    QMessageBox.No)
                             else QMessageBox.No)
        ret = box.exec_()            # 经中文化 exec_（静态框同样生效，且可测）
        return QMessageBox.Yes if ret == QMessageBox.Yes else QMessageBox.No

    QMessageBox.question = staticmethod(_question_cn)

    _orig_information = QMessageBox.information

    def _information_cn(*args, **kwargs):
        try:
            parent, title, text = args[0], args[1], args[2]
        except Exception:
            return _orig_information(*args, **kwargs)
        box = QMessageBox(parent)
        box.setWindowTitle(title)
        box.setText(text)
        box.setIcon(QMessageBox.Information)
        box.setStandardButtons(QMessageBox.Ok)
        box.exec_()                  # 经中文化 exec_
        return QMessageBox.Ok

    QMessageBox.information = staticmethod(_information_cn)

    # warning / critical 同为 C++ 静态便利函数，也要走自建框的中文化 exec_，
    # 否则 Qt 翻译文件会把按钮显示成「确定(&O)」，仍带英文字母。
    _orig_warning = QMessageBox.warning
    _orig_critical = QMessageBox.critical

    def _static_box_cn(orig, icon, *args, **kwargs):
        try:
            parent, title, text = args[0], args[1], args[2]
        except Exception:
            return orig(*args, **kwargs)
        buttons = args[3] if len(args) >= 4 else kwargs.get('buttons',
                                                              QMessageBox.Ok)
        box = QMessageBox(parent)
        box.setWindowTitle(title)
        box.setText(text)
        box.setIcon(icon)
        box.setStandardButtons(buttons)
        return box.exec_()          # 经 _msgbox_exec → 按钮纯中文

    QMessageBox.warning = staticmethod(
        lambda *a, **k: _static_box_cn(_orig_warning, QMessageBox.Warning,
                                       *a, **k))
    QMessageBox.critical = staticmethod(
        lambda *a, **k: _static_box_cn(_orig_critical, QMessageBox.Critical,
                                       *a, **k))

    from PyQt5.QtWidgets import QDialogButtonBox
    _CN_DBB = _build(QDialogButtonBox)
    _orig_input_exec = QInputDialog.exec_
    def _input_exec(self):
        try:
            bb = self.findChild(QDialogButtonBox)
            if bb is not None:
                for std, txt in _CN_DBB.items():
                    b = bb.button(std)
                    if b is not None:
                        b.setText(txt)
        except Exception:
            pass  # 同上：保底不炸
        return _orig_input_exec(self)
    QInputDialog.exec_ = _input_exec

    # 2026-11-10 用户截图：「添加网址」输入框仍是 OK / Cancel。
    # 与上面的 QMessageBox.question 同理——getText/getItem 是 C++ 静态便利
    # 函数，内部直接 exec，绕过 Python 层的 QInputDialog.exec_ 补丁。
    # 这里接管静态方法：自建对话框、显式设置中文按钮文字，返回值语义不变；
    # 额外支持 placeholder 参数，给输入框写纯中文提示（不再预填 https://）。
    def _get_text_cn(*args, **kwargs):
        parent = args[0] if args else kwargs.get('parent')
        title = args[1] if len(args) > 1 else kwargs.get('title', '')
        label = args[2] if len(args) > 2 else kwargs.get('label', '')
        echo = args[3] if len(args) > 3 else kwargs.get('echo', QLineEdit.Normal)
        text = args[4] if len(args) > 4 else kwargs.get('text', '')
        ph = kwargs.get('placeholder', '')
        dlg = QInputDialog(parent)
        dlg.setWindowTitle(title)
        dlg.setLabelText(label)
        dlg.setTextEchoMode(echo)
        if text:
            dlg.setTextValue(text)
        dlg.setOkButtonText('确定')
        dlg.setCancelButtonText('取消')
        if ph:
            le = dlg.findChild(QLineEdit)
            if le is not None:
                le.setPlaceholderText(ph)
        ok = (dlg.exec_() == QDialog.Accepted)
        return (dlg.textValue(), bool(ok))

    def _get_item_cn(*args, **kwargs):
        parent = args[0] if args else kwargs.get('parent')
        title = args[1] if len(args) > 1 else kwargs.get('title', '')
        label = args[2] if len(args) > 2 else kwargs.get('label', '')
        items = [str(x) for x in (args[3] if len(args) > 3
                                  else kwargs.get('items', []) or [])]
        cur = args[4] if len(args) > 4 else kwargs.get('current', 0)
        editable = args[5] if len(args) > 5 else kwargs.get('editable', True)
        dlg = QInputDialog(parent)
        dlg.setWindowTitle(title)
        dlg.setLabelText(label)
        dlg.setComboBoxItems(items)
        dlg.setComboBoxEditable(bool(editable))
        if isinstance(cur, int) and 0 <= cur < len(items):
            dlg.setTextValue(items[cur])
        elif cur:
            dlg.setTextValue(str(cur))
        dlg.setOkButtonText('确定')
        dlg.setCancelButtonText('取消')
        ok = (dlg.exec_() == QDialog.Accepted)
        return (dlg.textValue(), bool(ok))

    QInputDialog.getText = staticmethod(_get_text_cn)
    QInputDialog.getItem = staticmethod(_get_item_cn)

_install_cn_dialog_buttons()


# ---------------------------------------------------------------------------
# 后台渲染线程（性能优化：把「整帧重绘」移出 UI 线程，消除切页/启动时的冻结）
#
# 设计要点——刻意规避历史上 pyqtSignal 子线程白屏的两大坑（app.py:388 回退记录）：
#   1) 完全不用 pyqtSignal：渲染结果经 queue.Queue 回传，由主线程 QTimer 轮询取回，
#      因此「含 signal 的类须在 QApplication 之后导入」的隐式顺序问题不复存在；
#   2) 单一渲染线程 + 渲染锁串行化：paint/renderer 的模块级共享缓存绝不会被两个
#      渲染并发踩踏（当年白屏的根因）；
#   3) 任一渲染异常被吞掉，主线程保留旧帧，绝不出现错帧/白屏；
#   4) 主线程构造 QPixmap（Qt 要求 GUI 对象只在主线程），线程只产出 PNG 字节。
# ---------------------------------------------------------------------------
class RenderThread(threading.Thread):
    """后台渲染线程：从高/低优队列取任务，调用绘制管线，把 PNG 字节回传结果队列。"""

    def __init__(self, hi, lo, results, lock):
        super().__init__(daemon=True)
        self.hi, self.lo, self.results, self.lock = hi, lo, results, lock
        self._stop = threading.Event()
        self._wake = threading.Event()

    def wake(self):
        """有新任务入队时叫醒线程，别让它睡满 0.5s 才处理用户点击。"""
        self._wake.set()

    def run(self):
        while not self._stop.is_set():
            item = None
            try:
                item = self.hi.get_nowait()      # 用户渲染优先
            except queue.Empty:
                try:
                    item = self.lo.get_nowait()  # 预热次之
                except queue.Empty:
                    # ★ 2026-11-09 交互迟滞主因：旧版在这里用 lo.get(timeout=0.5)
                    #   阻塞等待，用户点击的高优帧入队后线程仍要睡满最多 500ms
                    #   （offscreen 实测出帧 424/489/618ms）。改为事件唤醒：
                    #   空闲时挂 Event，任何入队方 wake()，用户帧即时被取走。
                    self._wake.wait(timeout=0.5)
                    self._wake.clear()
                    continue
                if not self.hi.empty():
                    # 低优预热帧开画前再让一次路：一旦开始画（单张最多 1s）
                    # 就无法中断，用户帧只能排队。放回去，等空闲再画。
                    self.lo.put(item)
                    self._wake.wait(timeout=0.02)
                    self._wake.clear()
                    continue
            key, params = item
            try:
                with self.lock:
                    img = paintmod.draw_window(**params)
                buf = io.BytesIO()
                # 整窗 PNG 只用于跨线程回传，compress_level=1 比默认 6 快一倍；
                # 缓存文件略大，但省的是每次交互都要付的压缩耗时。
                img.convert('RGBA').save(buf, 'PNG', compress_level=1)
                self.results.put((key, buf.getvalue()))
            except Exception:
                pass                            # 本次不出图，主线程保留旧帧
# settings_window 冷导入实测 198ms，而它只服务于「点设置中心」这一条路径；
# 放到 _open_settings() 里惰性导入，启动期不再白付（2026-11-09 启动模拟实测）。
import screenlock_window
# fs_proxy（本地音乐代理）不在顶层导入：主窗一行代码也不用它，它的 http.server
# + json + re + email 一整套导入 commit 掉 0.32s（2026-11-03 实测），纯属启动白扣。
# 真正需要它的只有 music_window，那边自己 import（且 music_window 本身也是惰性加载）。
import trash
import brand
import accounts
import account                 # build132：统一账号（唯一账号源 = chat.eake.cn）
import userdata_sync           # build295：登录后云端同步歌单/历史/收藏网址/分类
import soft_search
import prefs
import music_source_hint as music_source
music_source.apply()      # 用户填过音源就用它；没填过保持默认，不做任何检测
import html as _html
import maintenance
import updater                # build112：有更新直接在软件端下载
import diagnostics            # 1.3.24：未捕获异常自动留痕 + 一键导出诊断
diagnostics.install()         # 尽早安装全局 / 线程异常钩子（幂等、吞异常）
import clean_window
import help_window
import message_window
import team_connect_window   # 企业版 P1：团队服务连接配置（build144）
import team_files_window     # 企业版 P2：团队资料共享与找回（build153）
import team_admin_window     # 企业版 P6：团队管理（放行/账号/空间/公告/审计，build162）
import local_team_service    # build157：本机团队服务随主窗启动（daemon，端口占用让位）
import ace_limiter           # build159：ACE 扫盘限速（限制而非禁用）；build442 起后台脚本隐藏运行
import ace_window            # build442：ACE 限速可视化窗口（状态可见、黑窗消失、关窗即停）
import junk_cleaner          # build167：清除系统垃圾（内置脚本，只清临时+回收站）
import junk_scan             # build435：图形化垃圾清理核心（白名单扫描+按类别删除）
import junk_window           # build435：图形化垃圾清理窗口（勾选+二次确认）
import chat_panel
import assistant_panel
import chat_assistant
import config_window
import notice
import tray_icon
import hotkey
import update_badge
import software_update              # build275：本机已安装软件的升级检测（winget 只读）

# 检查更新结果窗的固定按钮（绘制/命中同源：文字会变，调用方存对象引用）
UPDATE_BUTTONS = ('下载更新', '打开文件夹', '重新检查', '关闭')

# 全盘索引惰性导入：启动期不付 urllib/ssl 的导入成本（build71 启动惰性化）。
# PyInstaller 会扫描函数体内的 import 语句，模块照样进包。
_FS_MOD = None


def _fs_mod():
    global _FS_MOD
    if _FS_MOD is None:
        import fs_index
        _FS_MOD = fs_index
    return _FS_MOD


# ---------- build416「一句话搜索」：口语问句 → 检索关键词 ----------
# 内联在 app.py（不另起模块）：quick_update 是 PYZ 增量补丁，只能替换基线
# 已有的模块，新增模块会「基线缺失」中断。纯字符串逻辑，零副作用。
import re as _re_sq
_SQ_EXTRA_STOP = ('能找到', '找到', '能', '会', '有', '到', '给', '把', '帮忙',
                  '帮我', '看看', '一下', '吗', '呢', '呀', '吧')


def _sq_parse(text):
    """把一句话剥成关键词；解析不出时回退原句，绝不返回空导致无反应。"""
    raw = (text or '').strip()
    if not raw:
        return {'kws': [], 'fs_text': ''}
    try:
        r = chat_assistant.parse_query(raw)
        kws = [str(k).strip() for k in (r.get('kw') or []) if str(k).strip()]
    except Exception:
        kws = []
    cleaned = []
    for k in kws:
        s = k
        for w in sorted(_SQ_EXTRA_STOP, key=len, reverse=True):
            s = s.replace(w, ' ')
        cleaned += [t for t in _re_sq.split(r'\s+', s) if t]
    kws = cleaned or kws
    if not kws:
        kws = [t for t in _re_sq.split(r'[\s,，、。？?！!「」"\']+', raw)
               if t and not t.isspace()]
    if not kws:
        kws = [raw]
    seen, uniq = set(), []
    for k in kws:
        kl = k.lower()
        if kl not in seen:
            seen.add(kl)
            uniq.append(k)
    return {'kws': uniq, 'fs_text': ' '.join(uniq)}


def _sq_match(item, kws):
    """条目是否命中任一关键词（OR）；名称/URL/目标路径都参与。"""
    if not isinstance(item, dict) or not kws:
        return False
    name = (item.get('name') or '').lower()
    url = (item.get('url') or '').lower()
    target = (item.get('target') or '').lower()
    for k in kws:
        kl = str(k).lower()
        if kl in name or kl in url or kl in target:
            return True
    return False


W, H = renderer.size()

# ---- 交互区域坐标（全部来自界面布局实测，见 nn_blobs/nn_layout）----
# 2026-11-04 用户要求：删除淘宝 / 2345 的 logo 与链接；底栏中间改为官方孔雀 logo，
# 点击打开官网。牛头主菜单与右侧工具箱保持不变。
# 2026-11-08 20:50 用户拍板 B：五个图标 28px 统一尺寸、8px 间隙、整排从
# x7 起吸附左侧（x = 7/43/79/115/151，末端 x179）；孔雀也套同款磁贴。
# 与 paint.FOOTER_ICON_*
# 及 paint.footer_icon_boxes() 一一对应，改动必须同步 paint.py。
# ★ 2026-11-15 build107「底部图标热区太大，会盖住展示区图标」：
#   旧热区 y757..796 高 39，实际图标只有 28px（bar 内居中 y761..789），
#   多出的 11px 加上「底栏判定排在内容区之前」，在窗口拉高、内容区多出
#   图标行时直接抢走点击。现 x 由 paint.footer_icon_boxes() 单点派生，
#   热区收紧到图标实际 28x28；纵向再交给 footer_hit_key 用窗口坐标门控。
_FOOTER_Y0 = 755 + (paintmod.FOOTER_BAR_H - paintmod.FOOTER_ICON_SIZE) // 2
FOOTER = {k: QRect(x, _FOOTER_Y0,
                   paintmod.FOOTER_ICON_SIZE, paintmod.FOOTER_ICON_SIZE)
          for k, _n, x in paintmod.footer_icon_boxes()}
FOOTER['tools'] = QRect(paintmod.footer_tools_tile_x(255),
                        _FOOTER_Y0, paintmod.FOOTER_ICON_SIZE,
                        paintmod.FOOTER_ICON_SIZE)   # 工具箱磁贴（build133 贴右缘）


def footer_hit_key(x, y, win_y, win_h):
    """底栏命中唯一真源（build107）：返回 key 或 None。

    x/y 是标准帧坐标（_to_std 后）；win_y 必须是**原始窗口 y**，
    win_h 是窗口实际高度。底栏图标贴底，标准帧里恒在 y755..795，
    拉高窗口后内容区多出的图标行也会落到这个区间 → 只用标准坐标
    必然误判。只有真正落在底栏带 [H-FOOTER_BAR_H, H) 才认底栏，
    内容区 _content_index_at 同时以同一边界为上界，两者零重叠。
    """
    if win_y < win_h - paintmod.FOOTER_BAR_H:
        return None
    for key, r in FOOTER.items():
        if r.contains(x, y):
            return key
    return None
# 'gear' 牛头 → 主菜单（原程序 tooltip「主菜单」）；peacock 官网；
# genhub/ghost/artwork → 对应产品页 / 调度中心（2026-12-01 起 artwork=调度 diaodu.eake.cn）。
# 左侧分类栏：活体原程序实测 6 分类图标（x0-33，图标中心 y=111/136/161/188/216/241，
# 命中区间 2026-11-02 按原程序帧模板匹配（score=1.0）重校：
#   图标实际位置 软件97-126 / 文件127-147 / 视频148-173 / 图片174-199 /
#   系统202-225 / 网址228-250，中心 111/137/160/186/213/239。
# 命中框取相邻中心中点分界：124/148/173/199/226（旧框整体偏下 4~7px，
# 用户报「图标和背景卡片错位」的一部分）。
DOCK = [QRect(0, 92, 34, 32), QRect(0, 124, 34, 24), QRect(0, 148, 34, 25),
        QRect(0, 173, 34, 26), QRect(0, 199, 34, 27),  # index 4 = 便签动作按钮
        QRect(0, 226, 34, 26), QRect(0, 252, 34, 26)]
NOTES_DOCK_INDEX = 4            # 2026-12-02：便签插在「系统」正上方
BASE_CAT_COUNT = 6              # 原程序固定 6 个分类；便签是动作，不占 CATS 下标


def dock_cat_index(i):
    """左侧栏 dock 下标 → nn_data.CATS 下标；便签动作项返回 -1。"""
    try:
        i = int(i)
    except Exception:
        return -1
    if i == NOTES_DOCK_INDEX:
        return -1
    return i if i < NOTES_DOCK_INDEX else i - 1


def dock_rects():
    """左栏命中区唯一真源：固定 6 图标 + 自定义分类（与绘制同源）。

    2026-11-14 修复「左侧新建选项卡无效」：旧代码处处直接遍历 DOCK（固定
    6 个 QRect），新建的分类写进了 nn_data.CATS 却既没有绘制也没有命中区，
    用户看到的就是「建了等于没建」。自定义分类的几何由 paint.extra_cat_rects()
    提供，绘制与命中读同一份，避免再现「选 A 打开 B」。
    """
    out = list(DOCK)
    try:
        for _nm, y0, y1 in paintmod.extra_cat_rects():
            out.append(QRect(0, y0, 34, y1 - y0))
    except Exception:
        pass
    return out
# 工具栏 6 个功能图标（原程序实测 + 安装目录 Skin 图标比对确认）：
#   百科(baike) / 消息(imgMessage) / 音乐(music) / 锁屏(lock) / 换肤(changeskin) / 反馈(feedback)
TOOLBAR = [QRect(4, 30, 22, 26), QRect(25, 30, 21, 26), QRect(46, 30, 19, 27),
           QRect(65, 30, 21, 27), QRect(84, 30, 21, 27), QRect(103, 30, 22, 27)]
# 原程序 tooltip（原程序 内嵌 XML：baikebtn/msgbtn/musicbtn/screenLockbtn/
# changeskinbtn/feedbackbtn）——注意第 2 个是「个人中心」不是「消息」
# 2026-10-31 品牌改名：原程序音乐 → 亚蓝云音乐、原程序锁屏 → 亚蓝锁屏
# 第 2 个原程序 tooltip 为「个人中心」（XML: msgbtn），用户口径称「消息」
# 2026-11-06 用户要求：第 1 图标换成 原版小房子、改指官网首页 www.eake.cn，
# 名字/tooltip 一并跟着改（不再叫「百科」）。
TOOLBAR_NAMES = ['官网首页', '消息', brand.NAME_MUSIC, '亚蓝锁屏', '换肤',
                 '意见反馈']
# 悬停提示（2026-11-02 用户要求「每个按钮都有文字提示」）：
# 第一行 = 按钮名（加粗），第二行 = 点了会发生什么。
# 与 TOOLBAR 一一对应，长度必须一致，否则下标会错位（有无头用例断言）。
_TOOL_TITLE = ['官网首页', '消息中心', '亚蓝云音乐', '亚蓝锁屏', '换肤', '意见反馈']
_TOOL_SUB = ['打开亚蓝官网 www.eake.cn', '更新说明与使用提示', '打开在线歌单',
             '立即锁定屏幕', '选择皮肤或自定义壁纸', '提交问题或建议']
# 右上网格按钮（原程序实测 x230-253, y32-55）：显示方式（网格/大网格/列表）
GRID_RECT = QRect(228, 30, 27, 27)
# 2026-11-06 用户在截图上箭头标注的位置：工具栏 6 个图标（到 x125 为止）与
# 右上网格按钮（x228 起）之间的空白带。这里**只**放一个「登录 / 注册」入口，
# 用真实 Qt 子按钮绘制，不改 paint.py 的任何像素、不贴任何图片、不叠任何层。
# 用户标注框实测：上边线 y=31..32、下边线 y=63..64、左右 x=130 / x=227。
# 2026-11-06 第二版：原 95x25@y31 上沿正好压住橙线（用户「上部分超线了」），
# 缩小并下移，四边都留白：可用区 x131..226 / y33..62，按钮 x134..222 / y35..55。
MEMBER_ENTRY_RECT = QRect(134, 35, 88, 21)
SEARCH_RECT = QRect(1, 62, 253, 32)
# 原程序实测（2026-10-31）：搜索框本体 x8-250 y64-94（高 30），
# 框内默认灰字提示「搜索软件、文档、网址和图片」自 x14 起。
# 2026-11-10 A 方案：右端黑底方块改青蓝并加宽到 24px。paint.beautify_search
# 按画布实际宽度画（按钮 = W-30..W-6）；宽窗经 _to_std 右缘映射回标准帧
# 225..250，故命中区同步改为 225..250，两者逐点一致。
SEARCH_INPUT_RECT = QRect(8, 64, 217, 30)
SEARCH_BTN_RECT = QRect(225, 64, 25, 30)
MIN_RECT = QRect(166, 0, 26, 22)
MAX_RECT = QRect(194, 0, 26, 22)
CLOSE_RECT = QRect(226, 0, 28, 22)
# 标签行右端绿色「+」（原程序实测 x228-255, y90-130）：新建组
TAB_PLUS_RECT = QRect(237, 90, 18, 40)   # 绿+ 实测 x240..250
TITLE_H = 24
DRAG_MAX_X = 160  # 标题栏中除按钮区外可拖拽（原程序最小按钮左缘 168）

# 贴边吸附抽屉（原程序实测数值）：藏起后窗口**完全移出屏幕**（不占桌面任何像素）；
# 鼠标进入屏边 SNAP_PEEK_HIT px 内仍可滑出；滑出 140ms。托盘双击亦能唤回。
SNAP_PEEK = 0
SNAP_PEEK_HIT = 4
SNAP_MS = 140


_DOCK_GAP = 0  # 子窗与主窗之间的缝：build146 按用户要求改成 0 间隙贴合

# build195/196：把手纵向起点相对主窗顶边的下移量。
# 用户 2026-11-22：「吸附不遮挡已开界面的关闭（X）按钮」——原来顶边齐平，
# 把手正好落在旁边窗口标题栏那一行，压住它的右上角 X。build195 先让出一个
# 标题栏高度（48px）；build196 用户要求再往下 30px → 78px，视觉上离开标题区。
# 不写死：可用环境变量 YLAN_HANDLE_TOP 覆盖（不同缩放下 48/60/78 都能试）。
# 窗口很矮时退化为垂直居中，不会跑出主窗。
_HANDLE_TOP_OFFSET = 78
try:
    _HANDLE_TOP_OFFSET = max(0, int(os.environ.get('YLAN_HANDLE_TOP',
                                                   _HANDLE_TOP_OFFSET)))
except Exception:
    pass


# build204：用户「有功能把手时管就没必要再出现」——「管」改成兜底：
# 没有任何功能把手（音/聊…）时才出现，有了功能把手就收起，桌面只留功能把手。
# 三档可调、不写死：YLAN_RESTORE_BLOCK=auto(默认) | always(常显,旧行为) | never(永不)。
# 以后放进设置页也只是接这个开关，不用改布局代码。
def _restore_block_on(has_handles=False):
    v = (os.environ.get('YLAN_RESTORE_BLOCK') or 'auto').strip().lower()
    if v in ('0', 'off', 'no', 'false', 'never'):
        return False
    if v in ('1', 'on', 'yes', 'true', 'always'):
        return True
    # auto：零把手才需要「管」来唤回；有把手时点把手/托盘即可，管是多余的
    return not bool(has_handles)


def _place_beside(main_win, w_w, w_h):
    """build141：弹窗吸附到主窗**左侧**、顶边齐平（左侧放不下才退到右侧）。

    用户 2026-11-18 定调：「弹出窗口吸附到主窗左侧和主窗口齐平，音乐和所有
    弹窗都要」。所有功能弹窗（音乐/反馈/设置/锁屏/清理/配置/帮助/消息/关于/
    登录框）统一走这里，位置一处真源。主窗移动由 MainWindow.moveEvent 调
    _sync_docked_windows 跟随。
    """
    try:
        scr = QApplication.primaryScreen()
    except Exception:
        scr = None
    mx, my = main_win.x(), main_win.y()
    if scr is None:
        return mx - w_w - _DOCK_GAP, my
    ag = scr.availableGeometry()
    y = max(ag.top(), min(my, ag.bottom() - w_h))   # 顶边与主窗齐平（夹在屏内）
    left = mx - w_w - _DOCK_GAP
    if left >= ag.left():                            # 左侧够：贴左侧
        x = left
    else:                                            # 左侧不够：退到右侧
        x = mx + main_win.width() + _DOCK_GAP
    x = max(ag.left(), min(x, ag.right() - w_w))
    y = max(ag.top(), min(y, ag.bottom() - w_h))
    return x, y


# ---------- 浮层自动关闭（点空白/其它区域即消失） ----------
# 主窗是无边框自绘窗（Qt.FramelessWindowHint），Qt 原生 Qt.Popup 的
# 「点击外部自动关闭」在主窗区域内不可靠 —— 实测只有点软件外部（桌面/其它
# 程序）才关，点主窗空白或其它按钮时浮层一直赖着不走。
# 这里自己做一套：所有弹出的浮层统一登记，任何一次鼠标按下（无论落在主窗
# 空白、其它按钮、还是浮层自身）都会关掉「不在点击位置」的浮层。
_OPEN_POPUPS = []


def _track_popup(w):
    """登记一个浮层（菜单/换肤面板/显示方式小窗），纳入自动关闭管理。"""
    _OPEN_POPUPS.append(w)
    return w


# ---------- 按需加载模块的兜底（2026-11-26，原程序 zlib.error 事故） ----------
# 事实：同步脚本用 --allow-running 时会把正在运行的 exe 改名让位、再写入新版。
# PyInstaller 的延迟导入是「按路径重新打开 exe + 用打包时记录的偏移取字节」，
# 路径上的文件一旦换了版本，偏移就错位 → 解压抛 zlib.error(-3) incorrect header
# check。这不是包坏了（磁盘上 544 个模块逐个解压全通过），是这个进程读错了字节。
# 处理：捕获后给一句中文说明 + 一键重启，绝不把原始 traceback 丢给用户。
def _exe_sig(path=None):
    try:
        st = os.stat(path or sys.executable)
        return (st.st_size, st.st_mtime_ns)
    except Exception:
        return None


_BOOT_EXE_SIG = _exe_sig()


def _exe_replaced_while_running():
    cur = _exe_sig()
    return bool(cur and _BOOT_EXE_SIG and cur != _BOOT_EXE_SIG)


def _lazy_import_ui(name, what='该功能'):
    """导入点击才加载的窗口模块；文件被换版时给可执行提示而不是崩溃。

    返回模块对象；失败返回 None（调用方直接 return 即可）。
    """
    import importlib
    try:
        return importlib.import_module(name)
    except Exception as e:
        _txt = '%s: %s' % (type(e).__name__, e)
        _replaced = _exe_replaced_while_running() or 'incorrect header check' in _txt
        try:
            from PyQt5.QtWidgets import QMessageBox
            from PyQt5.QtCore import QProcess
            box = QMessageBox()
            box.setWindowTitle('需要重新打开亚蓝桌面管家')
            box.setIcon(QMessageBox.Warning)
            if _replaced:
                box.setText('程序已在运行期间更新为另一个版本')
                box.setInformativeText(
                    '当前窗口是旧的程序文件，无法再加载「%s」。\n\n'
                    '这不是设置或数据出问题，已保存的设置和桌面内容都不会丢。\n'
                    '点「立即重启」用新版本重新打开即可。' % what)
            else:
                box.setText('「%s」加载失败' % what)
                box.setInformativeText('%s\n\n可以稍后重试；若反复出现，请重新打开程序。' % _txt)
            box.setStandardButtons(QMessageBox.NoButton)
            btn_re = box.addButton('立即重启', QMessageBox.AcceptRole)
            box.addButton('稍后', QMessageBox.RejectRole)
            box.exec_()
            if box.clickedButton() is btn_re:
                # 带 --wait-pid：新实例先等本进程退出再申请单实例互斥，
                # 否则会命中互斥 → 去唤回正在关闭的旧窗 → 自己退出（点了没反应）
                QProcess.startDetached(sys.executable, ['--wait-pid', str(os.getpid())])
                QApplication.instance().quit()
        except Exception:
            pass
        return None


def _notify_exe_replaced(what='该功能'):
    """build284：运行中换版导致按需导入失败时，给可见的中文说明 + 一键重启。

    _lazy_import_ui 只在「导入语句本身」失败时兜底；_collapse_popup 的异常可能
    发生在导入之后的任何一步，旧版把它吞成一句一闪而过的 toast，用户看到的就
    是「点减号没反应」。这里补上同一套提示，绝不静默。抽成模块级独立函数，
    不改动 _lazy_import_ui（lazy_import_guard_sim 用 AST 单独抽它跑真分支）。
    """
    try:
        from PyQt5.QtWidgets import QMessageBox
        from PyQt5.QtCore import QProcess
        box = QMessageBox()
        box.setWindowTitle('需要重新打开亚蓝桌面管家')
        box.setIcon(QMessageBox.Warning)
        box.setText('程序已在运行期间更新为另一个版本')
        box.setInformativeText(
            '当前窗口是旧的程序文件，暂时无法完成「%s」。\n\n'
            '这不是设置或数据出问题，已保存的内容都不会丢。\n'
            '点「立即重启」用新版本重新打开即可。' % what)
        box.setStandardButtons(QMessageBox.NoButton)
        btn_re = box.addButton('立即重启', QMessageBox.AcceptRole)
        box.addButton('稍后', QMessageBox.RejectRole)
        box.exec_()
        if box.clickedButton() is btn_re:
            # 带 --wait-pid：新实例先等本进程退出再申请单实例互斥，
            # 否则会命中互斥 → 去唤回正在关闭的旧窗 → 自己退出（点了没反应）
            QProcess.startDetached(sys.executable,
                                   ['--wait-pid', str(os.getpid())])
            QApplication.instance().quit()
    except Exception:
        pass


def tools_click_close():
    """工具箱面板是否纳入「点主窗/点外面即关闭」。

    build209：工具箱面板已走 _place_beside 吸附主窗、_dock_wins 跟随主窗，
    和音乐/聊天弹窗同属常驻吸附工具，不该一点主窗就没了。默认 False（不关）；
    YLAN_TOOLS_CLICK_CLOSE=1 可切回旧的「点外面收起」行为。策略集中、不写死。
    """
    v = (os.environ.get('YLAN_TOOLS_CLICK_CLOSE') or '0').strip().lower()
    return v in ('1', 'on', 'yes', 'true')


def tools_min_enabled():
    """build214：工具箱面板标题栏「减号」按钮策略，默认开。
    减号 = 收成把手贴主窗（同音乐/聊天弹窗语义），点把手或底栏入口再展开。
    YLAN_TOOLS_MIN=0/off 可关掉减号、只留 X；策略集中不写死。
    """
    v = (os.environ.get('YLAN_TOOLS_MIN') or '1').strip().lower()
    return v not in ('0', 'off', 'no', 'false')


def drop_move_enabled():
    """build221：拖进软件的文件是否同时「搬进保险箱」（桌面不再留原件）。

    默认开 —— 用户把桌面文件拖进「常用」就是要桌面干净。只搬桌面来源的
    文件；从别的目录拖来的仍只登记路径、绝不擅自动用户别处的文件。
    YLAN_DROP_MOVE=0/off 可切回旧的「只登记不搬」行为。策略集中不写死。
    """
    v = (os.environ.get('YLAN_DROP_MOVE') or '1').strip().lower()
    return v not in ('0', 'off', 'no', 'false')


# 「工具箱」弹窗单例（原程序：再点一次工具箱 = 关闭已弹出的面板）
_tools_panel = None


def _qimage(pil_img):
    """PIL RGBA Image → QImage（零拷贝语义：tobytes 保活由 QImage 自持）。"""
    data = pil_img.convert('RGBA').tobytes()
    return QImage(data, pil_img.width, pil_img.height,
                  QImage.Format_RGBA8888)


def _close_popups(global_pos=None):
    """关闭所有已登记浮层。global_pos 给定则保留包含该点的浮层（点自己身上不关）。

    用异常兜底：浮层可能已被 Qt 销毁（C++ 对象失效），访问即 RuntimeError。
    """
    for w in list(_OPEN_POPUPS):
        try:
            alive = w.isVisible()
        except RuntimeError:
            if w in _OPEN_POPUPS:
                _OPEN_POPUPS.remove(w)
            continue
        if not alive:
            if w in _OPEN_POPUPS:
                _OPEN_POPUPS.remove(w)
            continue
        if global_pos is not None:
            try:
                if w.frameGeometry().contains(global_pos):
                    continue      # 点在浮层自己身上 → 交给浮层自己处理
            except RuntimeError:
                pass
        try:
            w.close()
        except RuntimeError:
            pass
        if w in _OPEN_POPUPS:
            _OPEN_POPUPS.remove(w)


def _any_visible_popup(cls):
    """是否已有该类浮层正显示（供「再点一次即收起」的 toggle 判断）。"""
    for w in list(_OPEN_POPUPS):
        try:
            if isinstance(w, cls) and w.isVisible():
                return True
        except RuntimeError:
            if w in _OPEN_POPUPS:
                _OPEN_POPUPS.remove(w)
    return False


class MediaListPanel(QWidget):
    """主窗侧边「视频」分类内容区叠加的本地音视频列表。

    原程序行为：侧栏「视频/音频」分类 → 主窗内容区显示本地音视频文件，
    双击用系统播放器打开。此处用叠加层实现，点击项即 os.startfile。
    （与工具栏音乐图标打开的云端窗口区分：那边是 freesound 云音乐。）
    """
    def __init__(self, parent):
        super().__init__(parent)
        self.setGeometry(34, 130, 219, 627)
        self.setStyleSheet('background:rgba(244,250,253,0.97);'
                           'border:1px solid #d9e8f0;border-radius:3px;')
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        self._list = QListWidget(self)
        self._list.setStyleSheet(
            'QListWidget{background:transparent;border:0;}'
            'QListWidget::item{height:48px;}')
        self._list.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        lay.addWidget(self._list)
        self._list.itemDoubleClicked.connect(self._open)
        self._list.itemClicked.connect(self._open)
        self._data = []

    def fill(self, items):
        self._list.clear()
        self._data = items
        for it in items:
            row = QWidget()
            h = QHBoxLayout(row)
            h.setContentsMargins(4, 3, 4, 3)
            icon = QLabel('▷' if it.get('is_video') else '♪')
            icon.setStyleSheet('font-size:16px;color:#3f95b8;')
            name = QLabel(it['name'])
            name.setStyleSheet('font:12px "Microsoft YaHei";color:#2c4340;')
            name.setFixedWidth(110)
            name.setWordWrap(False)
            size = QLabel('%.1f MB' % ((it.get('size') or 0) / 1048576))
            size.setStyleSheet('font:11px "Microsoft YaHei";color:#93a89a;')
            h.addWidget(icon)
            h.addWidget(name)
            h.addStretch(1)
            h.addWidget(size)
            item = QListWidgetItem(self._list)
            item.setSizeHint(row.sizeHint())
            self._list.addItem(item)
            self._list.setItemWidget(item, row)
        if not items:
            self._list.addItem('（本地未找到音视频文件）')

    def _open(self, item):
        if not self._data:
            return
        row = self._list.row(item)
        if not (0 <= row < len(self._data)):
            return
        path = self._data[row]['path']
        try:
            os.startfile(path)
        except Exception as e:
            print('打开失败:', e)


class SoftSearchDialog(QWidget):
    """「搜索软件」结果窗（右键条目菜单 → 搜索软件）。

    原程序该项是联网检索（XML 默认隐藏）。按「先按原程序标准做」的要求，
    先落本机检索：开始菜单快捷方式 + 注册表已安装软件 + App Paths，
    双击结果即启动（联网检索待接口就绪后叠加）。
    """

    def __init__(self, query='', parent=None):
        super().__init__(None, Qt.Window)
        self.setWindowTitle('搜索软件')
        self.resize(560, 420)
        self.setStyleSheet(
            'QWidget{background:#f2f8fa;font:12px "Microsoft YaHei";}'
            'QLineEdit{padding:6px;border:1px solid #a9c9d4;border-radius:3px;'
            'background:#fff;}'
            'QListWidget{background:#fff;border:1px solid #a9c9d4;'
            'border-radius:3px;}'
            'QPushButton{padding:5px 14px;background:#4aa6bd;color:#fff;'
            'border:0;border-radius:3px;}'
            'QPushButton:hover{background:#3d93a8;}')
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 10, 10, 10)
        self._edit = QLineEdit(query, self)
        self._edit.setPlaceholderText('输入软件名称关键字，回车检索')
        self._edit.returnPressed.connect(self._run)
        lay.addWidget(self._edit)
        self._list = QListWidget(self)
        self._list.itemDoubleClicked.connect(self._open_current)
        lay.addWidget(self._list, 1)
        bar = QHBoxLayout()
        bar.addStretch(1)
        b_open = QPushButton('打开', self)
        b_open.clicked.connect(self._open_current)
        b_close = QPushButton('关闭', self)
        b_close.clicked.connect(self.close)
        bar.addWidget(b_open)
        bar.addWidget(b_close)
        lay.addLayout(bar)
        self._hits = []
        if query:
            self._run()

    def _run(self):
        q = self._edit.text().strip()
        self._list.clear()
        self._hits = soft_search.search(q, limit=60)
        if not self._hits:
            self._list.addItem('（本机未找到匹配「%s」的软件）' % q)
            return
        for it in self._hits:
            kind = {'shortcut': '快捷方式', 'installed': '已安装',
                    'app': '程序'}.get(it.get('kind'), '')
            self._list.addItem('%s    [%s]    %s'
                               % (it['name'], kind, it.get('path') or ''))

    def _open_current(self, *_a):
        row = self._list.currentRow()
        if not (0 <= row < len(self._hits)):
            return
        path = self._hits[row].get('path') or ''
        if not path:
            return
        try:
            os.startfile(path)
        except Exception as e:
            print('启动失败:', e)


# 渲染说明（2026-11-01 修复「白板」回归）：
# 之前用 _RenderWorker 在子线程出图、靠 pyqtSignal(QueuedConnection) 把结果回主线程。
# 该方案依赖一条隐式顺序——「含 pyqtSignal 的类必须在 QApplication 创建之后导入」。
# 一旦入口（app.py 的 __main__）先于 QApplication 导入本模块，信号元类型注册失败，
# 后台渲染结果永远回不到主线程，主窗永久停在占位图（白板）。这正是反复修不好的根因。
# 现改为「纯主线程渲染」：首屏/切换先显占位图，再用 QTimer.singleShot 在事件循环里
# 同步出图并提交。无子线程、无跨线程信号、无导入顺序陷阱，从根本上杜绝白板。
# 预热（_prewarm_run）也改为纯主线程、靠 QTimer 逐张执行，与主渲染共用同一线程，零并发。


def settings_window_screenlock_state():
    """锁屏守卫读取的当前锁屏设置（独立函数便于无头测试替换）。"""
    return screenlock_window.load_state()


class MemberLoginDialog(QDialog):
    """登录会员账号（走官网同一套账号，接口 ylan/v1/login）。

    不取代本机账号：下面留了「用本机账号」退路，没网或没账号时原有功能照旧可用。
    登录是一次性动作，这里同步等待（最长 5s），期间给等待光标，不弹进度条。
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('登录会员账号')
        self.setMinimumWidth(340)
        self.local_fallback = False
        lay = QVBoxLayout(self)
        tip = QLabel('用亚蓝官网的账号密码登录（与软件、网页是同一个账号）：', self)
        tip.setWordWrap(True)
        lay.addWidget(tip)
        self._u = QLineEdit(self)
        self._u.setPlaceholderText('账号')
        self._p = QLineEdit(self)
        self._p.setPlaceholderText('密码')
        self._p.setEchoMode(QLineEdit.Password)
        lay.addWidget(self._u)
        lay.addWidget(self._p)
        self._msg = QLabel('', self)
        self._msg.setWordWrap(True)
        self._msg.setStyleSheet('color:#b8541c;')
        lay.addWidget(self._msg)
        row = QHBoxLayout()
        b_local = QPushButton('跳过，直接使用', self)
        b_cancel = QPushButton('取消', self)
        self._ok = QPushButton('登录', self)
        self._ok.setDefault(True)
        row.addWidget(b_local)
        row.addStretch(1)
        row.addWidget(b_cancel)
        row.addWidget(self._ok)
        lay.addLayout(row)
        b_local.clicked.connect(self._use_local)
        b_cancel.clicked.connect(self.reject)
        self._ok.clicked.connect(self._do_login)
        self._p.returnPressed.connect(self._do_login)

    def _use_local(self):
        self.local_fallback = True
        self.accept()

    def _do_login(self):
        u = self._u.text().strip()
        p = self._p.text()
        if not u or not p:
            self._msg.setText('账号和密码都要填')
            return
        self._ok.setEnabled(False)
        self._ok.setText('登录中…')
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            r = account.login(u, p)
        except Exception as e:
            r = {'ok': False, 'msg': str(e)}
        finally:
            QApplication.restoreOverrideCursor()
            self._ok.setEnabled(True)
            self._ok.setText('登录')
        if r.get('ok'):
            self.accept()
            return
        self._msg.setText('登录失败：' + (r.get('msg') or '未知原因'))


# ---------------------------------------------------------------------------
# 顶部工具栏「登录 / 注册」入口（2026-11-06 用户截图箭头标注的空白带）
#
# 范围严格限定：只在 MEMBER_ENTRY_RECT 这一块加一个入口按钮 + 登录/注册弹窗。
# 不碰 paint.py、不改资源像素、不贴任何图片、不加第二个功能。
# ---------------------------------------------------------------------------

def _member_level_text(m):
    """会员等级中文名（弹窗与顶部按钮共用一套口径）。"""
    m = m or {}
    vip = bool(m.get('is_vip'))
    lvl = str(m.get('level') or ('vip' if vip else 'free')).lower()
    names = {'free': '全功能免费', 'vip': '会员', 'svip': '超级会员',
             'pro': '专业会员', 'premium': '高级会员',
             'year': '年度会员', 'month': '月度会员'}
    return names.get(lvl) or ('会员' if vip else '全功能免费')


def _draw_member_badge(p, r, name, level, vip, hover=False):
    """把「登录注册 / 会员名」卡片画到任意 QPainter 上（模块级唯一绘制出口）。

    ★ build258：主窗原生按钮与「启动闪窗首帧缓存」共用这一套绘制，两处像素
    完全一致。以前启动闪窗的 last_frame.png 里这一块是空的，主窗上屏后按钮
    又先写「登录注册」、2.5s 后才改成用户名 —— 用户看到的正是「卡一下，然后
    登录显示像贴上去一样」。现在缓存帧也带同一张卡片，第一眼就是最终态。
    r 可以是按钮自身 rect，也可以是离屏 QImage 的 (0,0,w,h)。
    """
    p.setRenderHint(QPainter.Antialiasing, True)
    # 2026-12-22 新春默认皮肤：登录框/账号卡片改香槟金，与红金界面同色系
    spring = False
    try:
        import json, brand
        with open(brand.data_path('skin.json'), encoding='utf-8') as _f:
            spring = int(json.load(_f).get('index', 14)) == 14
    except Exception:
        spring = False
    p.setPen(QColor(255, 236, 186, 190) if spring else QColor(255, 255, 255, 170))
    if spring:
        p.setBrush(QColor(214, 156, 54) if hover else QColor(178, 120, 38))
    else:
        p.setBrush(QColor(14, 84, 108) if hover else QColor(22, 100, 124))
    p.drawRoundedRect(r.x(), r.y(), r.width(), r.height(), 3, 3)
    if not name:
        p.setFont(QFont('Microsoft YaHei', 8))
        p.setPen(QColor(255, 255, 255))
        p.drawText(r, Qt.AlignCenter, '登录注册')
        return
    # 缩小后的卡片只有 21px 高：两行文字按行高分配，字号同步收小，
    # 避免会员名 / 等级互相挤压或被裁掉。
    # ★ 2026-11-25：普通账号不再有第二行（不写「已登录」），此时用户名
    #   单行居中占满整块，不再偏在上方、下方留一段无字空行。
    f1 = QFont('Microsoft YaHei', 7)
    f1.setBold(True)
    if not level:
        p.setFont(f1)
        p.setPen(QColor(255, 255, 255))
        nm = QFontMetrics(f1).elidedText(name, Qt.ElideRight, r.width() - 8)
        p.drawText(r, Qt.AlignCenter, nm)
        return
    f2 = QFont('Microsoft YaHei', 6)
    top = r.y() + 1
    h1 = 10
    p.setFont(f1)
    p.setPen(QColor(255, 255, 255))
    nm = QFontMetrics(f1).elidedText(name, Qt.ElideRight, r.width() - 8)
    p.drawText(QRect(r.x() + 4, top, r.width() - 8, h1),
               Qt.AlignCenter, nm)
    p.setFont(f2)
    p.setPen(QColor(255, 231, 166) if vip else QColor(222, 240, 246))
    lv = QFontMetrics(f2).elidedText(level, Qt.ElideRight, r.width() - 8)
    p.drawText(QRect(r.x() + 4, top + h1, r.width() - 8,
                     r.height() - h1 - 1), Qt.AlignCenter, lv)


class MemberEntryButton(QPushButton):
    """未登录显示「登录 / 注册」；登录后原地显示会员名称 + 等级。

    用 QPainter 画一个不透明圆角按钮，不贴图片、不在底下叠任何东西：
    这块区域原本就是纯色渐变空白，画完只有这一层，用户此前反复指出的
    「下面还有一层牛头 / 一直往上叠」在本控件里不可能发生。
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCursor(Qt.PointingHandCursor)
        self.setAutoFillBackground(False)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self._name = ''
        self._level = ''
        self._vip = False
        self._tip = '登录同一账号，桌面软件全功能免费'
        self.setToolTip(self._tip)

    def set_member(self, name, level, vip=False, tip=None):
        self._name = name or ''
        self._level = level or ''
        self._vip = bool(vip)
        self._tip = tip or ('%s · %s（点击查看会员信息）'
                            % (self._name, self._level)
                            if self._name else '登录同一账号，桌面软件全功能免费')
        self.setToolTip(self._tip)
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        _draw_member_badge(p, self.rect().adjusted(0, 0, -1, -1),
                           self._name, self._level, self._vip,
                           self.underMouse())
        p.end()


class MemberAuthDialog(QDialog):
    """登录 / 注册弹窗：两个页签，只做账号这一件事。

    outcome: 'login' = 云端登录成功；'local' = 用户选择用本机账号；None = 取消。
    ★ build132（2026-11-17 用户定调「用户的选择是我来决定，我们要帮用户省好」）：
      账号源改成我们自己的 chat.eake.cn（account 模块），桌面端**不再出现任何
      服务器地址 / 套餐选择**。注册只要账号 + 密码，注册完自动登录，省掉
      「注册成功请再登一次」那一步；老 WordPress 会员登录不再是桌面端入口。
    """

    # build300：登录页高度不再写死。旧值 120 在部分字体/DPI 下会把底部
    # 「忘记密码？」压出可视区；改为按当页 sizeHint 实时算（见 _fit_tab）。
    _PAGE_H = (120, 158)   # 仅保留供旧回归脚本读取，不参与布局
    _PAGE_PAD = 10

    _CSS = (
        # 2026-12-22：新春默认皮肤配色，登录/注册弹窗由青蓝改红金，与界面一致
        'QDialog{background:#fff8ef;}'
        'QTabWidget::pane{border:1px solid #e5c9a0;background:#ffffff;}'
        'QTabBar{min-height:38px;}'
        'QTabBar::tab{background:#f3e2c8;color:#7a4a1c;padding:9px 26px;'
        'min-height:22px;font-weight:bold;'
        'border:1px solid #e5c9a0;}'
        'QTabBar::tab:selected{background:#ffffff;color:#9a5316;font-weight:bold;}'
        'QWidget#guide{background:#fdf4e4;border:1px solid #edd3ad;}'
        'QLabel#guide_main{color:#9a5316;font:bold 10pt "Microsoft YaHei";}'
        'QLabel#guide_sub{color:#5b4632;font:9pt "Microsoft YaHei";}'
        'QLabel#switch_hint{color:#8a7054;font:9pt "Microsoft YaHei";}'
        'QLabel{font:9pt "Microsoft YaHei";color:#5b4632;}'
        'QLineEdit{border:1px solid #dfc39a;border-radius:3px;padding:5px 7px;'
        'background:#ffffff;font:9pt "Microsoft YaHei";}'
        'QLineEdit:focus{border:1px solid #c98a2e;}'
        'QPushButton{font:9pt "Microsoft YaHei";padding:5px 11px;}'
        'QPushButton#primary{background:#c07c22;color:#ffffff;border:none;'
        'border-radius:3px;font-weight:bold;min-width:70px;}'
        'QPushButton#primary:hover{background:#a8681a;}'
        'QPushButton#primary:disabled{background:#d8c0a0;}'
        'QPushButton#link{border:none;color:#a8681a;background:transparent;'
        'text-decoration:underline;padding:5px 2px;}')

    def _fit_tab(self, i):
        """按真实字体/DPI 的 sizeHint 给页内容高度，防止底部链接被裁。"""
        page = self._tabs.widget(i)
        if page is None:
            return
        bar_h = max(38, self._tabs.tabBar().sizeHint().height())
        self._tabs.setFixedHeight(bar_h + page.sizeHint().height()
                                  + self._PAGE_PAD)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('亚蓝账号 · 登录注册')
        self.setFixedWidth(348)
        # ★ 2026-11-10：不再写死 310 的最小高度（登录页会被撑出半屏空白），
        #   改由 _on_tab 按当前页调整 QTabWidget 高度后 adjustSize()。
        self.setMinimumHeight(0)
        self.setStyleSheet(self._CSS)
        self.outcome = None
        self._need_web = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(8)

        # 顶部引导：一眼知道「不登录也能用」，不再只说会员名称那一句。
        guide = QWidget(self)
        guide.setObjectName('guide')
        guide.setFixedHeight(44)
        g = QHBoxLayout(guide)
        g.setContentsMargins(0, 0, 8, 0)
        g.setSpacing(9)
        bar = QWidget(guide)
        bar.setFixedWidth(3)
        bar.setStyleSheet('background:#b87622;border:none;')
        g.addWidget(bar)
        col = QVBoxLayout()
        col.setSpacing(2)
        gm = QLabel('全功能免费，不登录也能正常使用', guide)
        gm.setObjectName('guide_main')
        self._guide_sub = QLabel('登录后聊天记录跟着账号走，换电脑也在', guide)
        self._guide_sub.setObjectName('guide_sub')
        col.addWidget(gm)
        col.addWidget(self._guide_sub)
        g.addLayout(col, 1)
        lay.addWidget(guide)

        self._tabs = QTabWidget(self)
        # 样式表的 min-height 在部分 Qt/高 DPI 组合下不生效，再给控件一个硬下限
        self._tabs.tabBar().setMinimumHeight(38)
        # 显式字体（粗体 11pt）：QSS 的 font 简写解析不稳定，曾让「注册」
        # 的三点水丢失、显示成「主册」。
        self._tabs.tabBar().setFont(QFont('Microsoft YaHei', 11, QFont.Bold))
        self._tabs.addTab(self._login_page(), '登录')
        self._tabs.addTab(self._register_page(), '注册')
        self._fit_tab(0)
        self._tabs.currentChanged.connect(self._on_tab)
        lay.addWidget(self._tabs)

        # 错误提示与「去官网注册」链接同一行：链接出现时不会把底部三个按钮挤出去。
        err_row = QHBoxLayout()
        err_row.setSpacing(6)
        self._err = QLabel('', self)
        self._err.setWordWrap(True)
        self._err.setStyleSheet('color:#b8541c;font:9pt "Microsoft YaHei";')
        err_row.addWidget(self._err, 1)
        self._web = QPushButton('去官网首页注册', self)
        self._web.setObjectName('link')
        self._web.setToolTip('打开亚蓝智能体中心首页，点右上角「注册」')
        self._web.hide()
        err_row.addWidget(self._web)
        lay.addLayout(err_row)

        row = QHBoxLayout()
        row.setSpacing(6)
        b_local = QPushButton('跳过，直接使用', self)
        b_cancel = QPushButton('取消', self)
        self._submit = QPushButton('登录', self)
        self._submit.setObjectName('primary')
        self._submit.setDefault(True)
        row.addWidget(b_local)
        row.addStretch(1)
        row.addWidget(b_cancel)
        row.addWidget(self._submit)
        lay.addLayout(row)
        b_local.clicked.connect(self._use_local)
        b_cancel.clicked.connect(self.reject)
        self._web.clicked.connect(self._open_web)
        self._submit.clicked.connect(self._do_submit)
        self.adjustSize()

    @staticmethod
    def _row(label, edit, lay):
        h = QHBoxLayout()
        h.setSpacing(8)
        lb = QLabel(label)
        # 「确认密码：」5 个汉字 + 冒号在 9pt 下约 66px，60px 会截掉末字。
        lb.setFixedWidth(68)
        h.addWidget(lb)
        h.addWidget(edit, 1)
        lay.addLayout(h)

    def _login_page(self):
        w = QWidget(self)
        lay = QVBoxLayout(w)
        lay.setContentsMargins(14, 14, 14, 10)
        lay.setSpacing(10)
        self._lu = QLineEdit(w)
        self._lu.setPlaceholderText('账号')
        self._lp = QLineEdit(w)
        self._lp.setPlaceholderText('请输入密码')
        self._lp.setEchoMode(QLineEdit.Password)
        self._row('账号：', self._lu, lay)
        self._row('密码：', self._lp, lay)
        hint = QLabel('还没有账号？点上方「注册」', w)
        hint.setObjectName('switch_hint')
        lay.addWidget(hint)
        # build297：忘记密码入口（账号 + 邮箱验证码重置）
        b_forgot = QPushButton('忘记密码？', w)
        b_forgot.setObjectName('link')
        b_forgot.clicked.connect(self._forgot)
        lay.addWidget(b_forgot)
        lay.addStretch(1)
        self._lp.returnPressed.connect(self._do_submit)
        return w

    def _forgot(self):
        """打开找回密码对话框，账号带过去省得再输一次。"""
        d = ResetPasswordDialog(self)
        u = self._lu.text().strip()
        if u:
            d._user.setText(u)
        d.exec_()

    def _register_page(self):
        w = QWidget(self)
        lay = QVBoxLayout(w)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(8)
        self._ru = QLineEdit(w)
        self._ru.setPlaceholderText('3 个字符以上，登录时用它')
        # 2026-12-21 用户要求：注册强制邮箱。
        # 邮箱写进账号库，忘记密码时用它收临时密码和改密链接；管理员协助改密也发这个邮箱。
        self._re = QLineEdit(w)
        self._re.setPlaceholderText('必填，用于找回密码和接收通知')
        self._rp = QLineEdit(w)
        self._rp.setPlaceholderText('至少 6 位')
        self._rp.setEchoMode(QLineEdit.Password)
        self._rp2 = QLineEdit(w)
        self._rp2.setPlaceholderText('再输入一次密码')
        self._rp2.setEchoMode(QLineEdit.Password)
        self._row('账号：', self._ru, lay)
        self._row('邮箱：', self._re, lay)
        self._row('密码：', self._rp, lay)
        self._row('确认密码：', self._rp2, lay)
        hint = QLabel('已有账号？点上方「登录」', w)
        hint.setObjectName('switch_hint')
        lay.addWidget(hint)
        lay.addStretch(1)
        self._rp2.returnPressed.connect(self._do_submit)
        return w

    def _set_err(self, msg):
        """改错误文案后重算窗口高度，长提示换行时不会被裁掉。"""
        self._err.setText(msg)
        self.adjustSize()

    def _on_tab(self, i):
        self._submit.setText('登录' if i == 0 else '注册')
        self._set_err('')
        self._web.setVisible(self._need_web and i == 1)
        self._guide_sub.setText(
            '登录后聊天记录跟着账号走，换电脑也在' if i == 0
            else '账号 + 密码 + 邮箱注册，邮箱必填用于找回')
        # 高度随页签变化：按当前字体/DPI 实测，登录页的「忘记密码？」不再被裁。
        self._fit_tab(i)
        self.adjustSize()

    def _busy(self, on, text=''):
        self._submit.setEnabled(not on)
        self._submit.setText(text if on else
                             ('登录' if self._tabs.currentIndex() == 0 else '注册'))
        if on:
            QApplication.setOverrideCursor(Qt.WaitCursor)
            QApplication.processEvents()
        else:
            QApplication.restoreOverrideCursor()

    def _use_local(self):
        self.outcome = 'local'
        self.accept()

    def _open_web(self):
        # build132：注册已经能在弹窗里直接完成，不再需要跳官网。
        self._set_err('直接在上方填账号和密码就能注册')

    def _do_submit(self):
        if self._tabs.currentIndex() == 0:
            self._do_login()
        else:
            self._do_register()

    def _do_login(self):
        u = self._lu.text().strip()
        p = self._lp.text()
        if not u or not p:
            self._set_err('账号和密码都要填')
            return
        self._set_err('')
        self._busy(True, '登录中…')
        try:
            r = account.login(u, p)
        except Exception as e:
            r = {'ok': False, 'msg': str(e)}
        finally:
            self._busy(False)
        if r.get('ok'):
            self.outcome = 'login'
            self.accept()
            return
        self._set_err('登录失败：' + (r.get('msg') or '未知原因'))

    def _do_register(self):
        u = self._ru.text().strip()
        e = self._re.text().strip() if self._re is not None else ''
        p, p2 = self._rp.text(), self._rp2.text()
        if not (u and p and p2):
            self._set_err('请把注册信息填完整')
            return
        # 2026-12-21 用户要求：注册强制邮箱（找回密码 / 接收变更通知都要靠它）
        if not e:
            self._set_err('邮箱必填，用于找回密码和接收通知')
            return
        if '@' not in e or '.' not in e.rsplit('@', 1)[-1]:
            self._set_err('邮箱格式不对，请填正确的邮箱')
            return
        if p != p2:
            self._set_err('两次输入的密码不一致')
            return
        self._set_err('')
        self._busy(True, '注册中…')
        try:
            # account.register 内部注册成功后直接登录，省掉「再登一次」
            r = account.register(u, p, u, e)
        except Exception as e:
            r = {'ok': False, 'msg': str(e)}
        finally:
            self._busy(False)
        if r.get('ok'):
            self.outcome = 'login'
            self.accept()
            return
        self._set_err('注册失败：' + (r.get('msg') or '未知原因'))


class BindEmailGuideDialog(QDialog):
    """build305：登录后引导绑定邮箱（应用内窗口，不用系统弹窗）。

    2026-12-21 起注册已强制邮箱，新账号都有邮箱；此引导用于历史未绑邮箱
    的老账号兜底（没邮箱的人忘记密码只能找管理员）。
    所以未绑邮箱的账号**每次登录**都提醒一次（已有邮箱不弹）。
    「稍后绑定」会明确告知后果，不再永久记住跳过。
    """

    # 按账号记标记：换账号登录仍会各提示一次，同一账号不重复。
    @staticmethod
    def _key(user):
        return 'bind_email_guide_done_' + str(user or '').strip().lower()

    @staticmethod
    def seen(user):
        return bool(prefs.get(BindEmailGuideDialog._key(user), False))

    @staticmethod
    def mark(user):
        try:
            prefs.put(BindEmailGuideDialog._key(user), True)
        except Exception:
            pass

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('绑定邮箱 · 找回密码')
        self.setFixedWidth(350)
        self.setStyleSheet(MemberAuthDialog._CSS)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 12)
        lay.setSpacing(8)

        tip = QLabel('绑定邮箱后，忘记密码时系统会发临时密码和改密链接到邮箱，\n'
                     '自己就能改回密码；不绑的话只能联系管理员重置。')
        tip.setWordWrap(True)
        tip.setStyleSheet('color:#5b7784;font:9pt "Microsoft YaHei";')
        lay.addWidget(tip)

        self._email = QLineEdit(self)
        self._email.setPlaceholderText('常用邮箱，如 example@qq.com')
        self._code = QLineEdit(self)
        self._code.setPlaceholderText('邮箱收到的 6 位验证码')
        lay.addWidget(QLabel('邮箱：'))
        lay.addWidget(self._email)
        lay.addWidget(QLabel('验证码：'))
        erow = QHBoxLayout()
        erow.addWidget(self._code, 1)
        b_code = QPushButton('获取验证码', self)
        erow.addWidget(b_code)
        lay.addLayout(erow)

        self._err = QLabel('', self)
        self._err.setWordWrap(True)
        self._err.setStyleSheet('color:#c92a2a;font:9pt "Microsoft YaHei";')
        lay.addWidget(self._err)

        row = QHBoxLayout()
        row.addStretch(1)
        b_skip = QPushButton('稍后绑定', self)
        b_ok = QPushButton('绑定邮箱', self)
        b_ok.setObjectName('primary')
        row.addWidget(b_skip)
        row.addWidget(b_ok)
        lay.addLayout(row)
        b_code.clicked.connect(self._send_code)
        b_skip.clicked.connect(self._skip)
        b_ok.clicked.connect(self._bind)

    def _msg(self, s):
        self._err.setText(s)
        self.adjustSize()

    def _skip(self):
        # build305：不再永久记住「跳过」—— 未绑邮箱每次登录都会再提醒，
        # 这里只把后果讲清楚，避免用户以为不绑也没影响。
        r = QMessageBox.warning(
            self, '未绑定邮箱',
            '不绑定邮箱，忘记密码时收不到临时密码和改密链接，只能联系管理员重置。\n\n'
            '确定以后再说吗？',
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if r == QMessageBox.Yes:
            self.reject()

    def _send_code(self):
        e = self._email.text().strip()
        if '@' not in e:
            self._msg('请先填邮箱')
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        QApplication.processEvents()
        try:
            r = account.send_code(e, 'bind')
        finally:
            QApplication.restoreOverrideCursor()
        self._msg('验证码已发送，请查收邮件' if r.get('ok')
                  else ('发送失败：' + (r.get('msg') or '未知原因')))

    def _bind(self):
        e = self._email.text().strip()
        c = self._code.text().strip()
        if '@' not in e or not c:
            self._msg('请填邮箱和验证码')
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        QApplication.processEvents()
        try:
            r = account.bind_email(e, c)
        finally:
            QApplication.restoreOverrideCursor()
        if not r.get('ok'):
            self._msg('绑定失败：' + (r.get('msg') or '未知原因'))
            return
        QMessageBox.information(self, '绑定邮箱', '邮箱已绑定，以后忘记密码可收临时密码邮件自助改密。')
        self.accept()


class ChangePasswordDialog(QDialog):
    """已登录：修改密码 + 绑定邮箱（账号安全两件事放一起）。

    改密只改虚机账号库，主站不同步——聊天已是团队功能，个人用户不受影响。
    绑邮箱走验证码：先点「获取验证码」，收到 6 位码后填进去再保存。
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('账号安全')
        self.setFixedWidth(340)
        self.setStyleSheet(MemberAuthDialog._CSS)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 12)
        lay.setSpacing(7)

        tip = QLabel('改密码后请用新密码重新登录；绑邮箱后，忘记密码可收临时密码和改密链接自助改密。')
        tip.setWordWrap(True)
        tip.setStyleSheet('color:#5b7784;font:9pt "Microsoft YaHei";')
        lay.addWidget(tip)

        # --- 修改密码 ---
        lay.addWidget(QLabel('—— 修改密码 ——'))
        self._old = QLineEdit(self)
        self._old.setPlaceholderText('当前密码')
        self._old.setEchoMode(QLineEdit.Password)
        self._new = QLineEdit(self)
        self._new.setPlaceholderText('新密码（至少 6 位）')
        self._new.setEchoMode(QLineEdit.Password)
        self._new2 = QLineEdit(self)
        self._new2.setPlaceholderText('再输入一次新密码')
        self._new2.setEchoMode(QLineEdit.Password)
        lay.addWidget(self._old)
        lay.addWidget(self._new)
        lay.addWidget(self._new2)

        # --- 绑定邮箱 ---
        lay.addWidget(QLabel('—— 绑定邮箱（用于找回密码）——'))
        self._email = QLineEdit(self)
        self._email.setPlaceholderText('example@qq.com')
        self._ecode = QLineEdit(self)
        self._ecode.setPlaceholderText('邮箱收到的 6 位验证码')
        lay.addWidget(self._email)
        erow = QHBoxLayout()
        erow.addWidget(self._ecode, 1)
        b_code = QPushButton('获取验证码', self)
        erow.addWidget(b_code)
        lay.addLayout(erow)

        self._err = QLabel('', self)
        self._err.setWordWrap(True)
        self._err.setStyleSheet('color:#c92a2a;font:9pt "Microsoft YaHei";')
        lay.addWidget(self._err)

        row = QHBoxLayout()
        row.addStretch(1)
        b_cancel = QPushButton('取消', self)
        b_save = QPushButton('保存', self)
        b_save.setObjectName('primary')
        row.addWidget(b_cancel)
        row.addWidget(b_save)
        lay.addLayout(row)
        b_cancel.clicked.connect(self.reject)
        b_code.clicked.connect(self._send_code)
        b_save.clicked.connect(self._save)

    def _msg(self, s):
        self._err.setText(s)

    def _send_code(self):
        e = self._email.text().strip()
        if '@' not in e:
            self._msg('请先填邮箱')
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        QApplication.processEvents()
        try:
            r = account.send_code(e, 'bind')
        finally:
            QApplication.restoreOverrideCursor()
        self._msg('验证码已发送，请查收邮件' if r.get('ok')
                  else ('发送失败：' + (r.get('msg') or '未知原因')))

    def _save(self):
        old = self._old.text()
        new = self._new.text()
        new2 = self._new2.text()
        email = self._email.text().strip()
        code = self._ecode.text().strip()
        doing_pw = bool(new or new2 or old)
        doing_mail = bool(email or code)
        if not doing_pw and not doing_mail:
            self._msg('没有要保存的内容')
            return
        if doing_pw:
            if new != new2:
                self._msg('两次输入的新密码不一致')
                return
            if len(new) < 6:
                self._msg('新密码至少 6 位')
                return
            if not old:
                self._msg('请填当前密码')
                return
        if doing_mail:
            if '@' not in email:
                self._msg('邮箱格式不对')
                return
            if not code:
                self._msg('请填邮箱验证码')
                return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        QApplication.processEvents()
        msgs = []
        try:
            if doing_pw:
                r = account.change_password(old, new)
                msgs.append(('密码已修改' if r.get('ok')
                             else '密码修改失败：' + (r.get('msg') or '未知原因'), r.get('ok')))
            if doing_mail:
                r = account.bind_email(email, code)
                msgs.append(('邮箱已绑定' if r.get('ok')
                             else '邮箱绑定失败：' + (r.get('msg') or '未知原因'), r.get('ok')))
        finally:
            QApplication.restoreOverrideCursor()
        bad = [x for x, ok in msgs if not ok]
        if bad:
            self._msg('\n'.join(bad))
            return
        QMessageBox.information(self, '账号安全', '\n'.join(x for x, _ in msgs))
        self.accept()


class ResetPasswordDialog(QDialog):
    """未登录：忘记密码，系统发临时密码到邮箱，邮件内链接改密。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('找回密码')
        self.setFixedWidth(350)
        self.setStyleSheet(MemberAuthDialog._CSS)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 12)
        lay.setSpacing(8)
        tip = QLabel('输入账号和已绑定的邮箱，系统会发临时密码和改密链接到邮箱。')
        tip.setWordWrap(True)
        tip.setStyleSheet('color:#5b7784;font:9pt "Microsoft YaHei";')
        lay.addWidget(tip)
        self._user = QLineEdit(self)
        self._user.setPlaceholderText('账号')
        self._email = QLineEdit(self)
        self._email.setPlaceholderText('已绑定的邮箱')
        # 2026-12-21 用户「先注释掉，后续再决定」：旧「验证码 + 两次新密码」重置流程
        # 已随服务端改为「临时密码 + 一次性改密链接」而失效：/api/send_code 的 reset
        # 用途不再发 6 位验证码，/api/reset_password 仍要 code_check 必然失败。
        # 代码整段保留为注释，便于后续决定恢复或彻底删除；不要直接删掉。
        # self._code = QLineEdit(self)
        # self._code.setPlaceholderText('邮箱收到的 6 位验证码')
        # self._new = QLineEdit(self)
        # self._new.setPlaceholderText('新密码（至少 6 位）')
        # # 2026-12-21 用户拍板：输入那一刻显示字符、随后自动变成圆点
        # # （Qt 原生 PasswordEchoOnEdit），兼顾「看清输入」和「不一直明文」。
        # self._new.setEchoMode(QLineEdit.PasswordEchoOnEdit)
        # self._new2 = QLineEdit(self)
        # self._new2.setPlaceholderText('再输入一次新密码（确认）')
        # self._new2.setEchoMode(QLineEdit.PasswordEchoOnEdit)
        b_code = QPushButton('发临时密码到邮箱', self)
        for label, w in (('账号：', self._user), ('邮箱：', self._email),
                         # ('验证码：', self._code), ('新密码：', self._new),
                         # ('确认新密码：', self._new2)
                         ):
            lay.addWidget(QLabel(label))
            if w is self._email:
                # 按钮紧跟邮箱输入框：填完邮箱就能点，不用到底部一排里找
                email_row = QHBoxLayout()
                email_row.setSpacing(6)
                email_row.addWidget(w, 1)
                email_row.addWidget(b_code)
                lay.addLayout(email_row)
            else:
                lay.addWidget(w)
        self._err = QLabel('', self)
        self._err.setWordWrap(True)
        self._err.setStyleSheet('color:#c92a2a;font:9pt "Microsoft YaHei";')
        lay.addWidget(self._err)
        row = QHBoxLayout()
        row.addStretch(1)
        b_cancel = QPushButton('取消', self)
        # b_ok = QPushButton('重置密码', self)
        # b_ok.setObjectName('primary')
        row.addWidget(b_cancel)
        # row.addWidget(b_ok)
        lay.addLayout(row)
        b_code.clicked.connect(self._send_code)
        b_cancel.clicked.connect(self.reject)
        # b_ok.clicked.connect(self._reset)

    def _msg(self, s):
        self._err.setText(s)

    def _send_code(self):
        u = self._user.text().strip()
        e = self._email.text().strip()
        if not u or '@' not in e:
            self._msg('请填账号和邮箱')
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        QApplication.processEvents()
        try:
            r = account.send_code(e, 'reset', u)
        finally:
            QApplication.restoreOverrideCursor()
        # 2026-12-21：这个按钮现在发的是临时密码 + 改密链接，
        # 提示直接采用服务端 msg，别再写死「验证码已发送」。
        self._msg((r.get('msg') or '已发送到邮箱，请查收') if r.get('ok')
                  else ('发送失败：' + (r.get('msg') or '未知原因')))

    # 2026-12-21 用户「先注释掉，后续再决定」：旧重置流程整段保留为注释，暂不启用。
    # def _reset(self):
    #     u = self._user.text().strip()
    #     e = self._email.text().strip()
    #     c = self._code.text().strip()
    #     p = self._new.text()
    #     p2 = self._new2.text()
    #     if not u or '@' not in e or not c:
    #         self._msg('请填账号、邮箱和验证码')
    #         return
    #     # 2026-12-21 用户要求：二次确认，输错不一致就不提交，
    #     # 避免密码被设成一个自己都不知道的值。
    #     if not p2:
    #         self._msg('请再输入一次新密码确认')
    #         return
    #     if p != p2:
    #         self._msg('两次输入的新密码不一致，请重新输入')
    #         return
    #     if len(p) < 6:
    #         self._msg('新密码至少 6 位')
    #         return
    #     QApplication.setOverrideCursor(Qt.WaitCursor)
    #     QApplication.processEvents()
    #     try:
    #         r = account.reset_password(u, e, c, p)
    #     finally:
    #         QApplication.restoreOverrideCursor()
    #     if r.get('ok'):
    #         QMessageBox.information(self, '找回密码', '密码已重置，请用新密码登录')
    #         self.accept()
    #     else:
    #         self._msg('重置失败：' + (r.get('msg') or '未知原因'))


class MemberInfoDialog(QDialog):
    """已登录时点顶部入口：显示账号 / 昵称 / 身份，可退出登录。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.action = None
        self.setWindowTitle('亚蓝账号')
        self.setFixedWidth(300)
        self.setStyleSheet(MemberAuthDialog._CSS)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 14)
        lay.setSpacing(10)
        p = account.profile()
        # 桌面端全功能免费，不再显示「有效期 / 剩 N 天」这类付费信息。
        rows = [('账号', p.get('name') or '—'),
                ('昵称', p.get('nick') or p.get('name') or '—'),
                ('身份', '管理员' if account.is_admin() else '普通用户'),
                ('聊天', '已登录 · 消息保存在服务器')]
        for k, v in rows:
            h = QHBoxLayout()
            a = QLabel(k)
            a.setStyleSheet('color:#6b8794;font:9pt "Microsoft YaHei";')
            a.setFixedWidth(52)
            b = QLabel(v)
            b.setStyleSheet('color:#14536b;font:bold 10pt "Microsoft YaHei";')
            h.addWidget(a)
            h.addWidget(b, 1)
            lay.addLayout(h)
        row = QHBoxLayout()
        b_close = QPushButton('关闭', self)
        b_pwd = QPushButton('修改密码', self)
        b_out = QPushButton('退出登录', self)
        row.addStretch(1)
        row.addWidget(b_close)
        row.addWidget(b_pwd)
        row.addWidget(b_out)
        lay.addLayout(row)
        b_close.clicked.connect(self.reject)
        b_pwd.clicked.connect(self._change_password)
        b_out.clicked.connect(self._logout)

    def _change_password(self):
        """打开账号安全对话框（改密 + 绑邮箱）。"""
        ChangePasswordDialog(self).exec_()

    def _logout(self):
        self.action = 'logout'
        self.accept()


class _NoCaretStyle(QProxyStyle):
    """build420：隐藏 QLineEdit 的**原生**竖线光标，避免与自绘光标重复。

    原生光标的坐标由 Qt 字体度量决定，与 paint 的 PIL 自绘文字对不齐（离屏
    实测 "139"：Qt 12px=36px / Qt 12pt=51px，PIL 12px=21px），会落在自绘文字
    右侧形成「像空格」的空白。可见光标改由 paint 按 PIL 度量紧贴文字绘制；
    原生竖线必须关掉，否则屏幕上会有两根。本机 PyQt5 没有 setCursorWidth，
    唯一可靠做法是代理样式把 PM_TextCursorWidth 返回 0（默认 1）。
    """
    def pixelMetric(self, metric, option=None, widget=None):
        if metric == QStyle.PM_TextCursorWidth:
            return 0
        return super().pixelMetric(metric, option, widget)


class _SearchEdit(QLineEdit):
    """搜索框的「输入法接收器」（build87）。

    主窗是一整张自绘位图，没有真正的文本控件；只在 QWidget 上开
    WA_InputMethodEnabled + 自己接 inputMethodEvent，在原程序微软拼音/搜狗下
    并不可靠（2026-11-10 用户实测：中文打不进搜索框）。这里叠一个**视觉全
    透明**的原生 QLineEdit 承担输入法：
      · 文字/背景/边框/选区全透明，可见文字、提示由
        paint.beautify_search 自绘，像素回归基线不变；
      · build420：原生竖线由 _NoCaretStyle 隐藏，可见光标由 paint 按 PIL
        自绘文字宽度紧贴文字末尾绘制（避免 Qt/PIL 字体度量错位留白）；
      · build421：空输入且聚焦时也画起点光标，点进空框有明确「点中」反馈；
      · 候选窗定位、组字、粘贴、退格由 Qt 原生链路保证；
      · WA_TransparentForMouseEvents 让鼠标事件穿透到主窗，点击命中与
        拖动窗口和原来逐点一致（否则子控件会抢走 mousePressEvent）。
    """

    def __init__(self, owner):
        super().__init__(owner)
        self._owner = owner
        self.setFrame(False)
        self.setMaxLength(40)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAttribute(Qt.WA_InputMethodEnabled, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setStyleSheet(
            'QLineEdit { background: transparent; border: 0px; '
            'color: transparent; selection-color: transparent; '
            'selection-background-color: transparent; padding: 0px; }')
        # 双保险：部分 Qt 样式下 stylesheet 背景不生效，透明 palette 确保
        # 子控件不会盖住自绘白框/提示字（原程序观感与 build86 逐点一致）。
        pal = self.palette()
        pal.setColor(QPalette.Base, QColor(0, 0, 0, 0))
        pal.setColor(QPalette.Text, QColor(0, 0, 0, 0))
        # ★ build420：部分 Qt 样式用 Highlight 色画原生光标/选区，一并设透明，
        #   配合 _NoCaretStyle 保证不露出第二根竖线（可见光标由 paint 自绘）。
        pal.setColor(QPalette.Highlight, QColor(0, 0, 0, 0))
        pal.setColor(QPalette.HighlightedText, QColor(0, 0, 0, 0))
        self.setPalette(pal)
        # ★ build420 修正：原来 12 **磅**（"139" 实测 Qt 51px vs 自绘 21px）偏差
        #   过大，改成 12 像素让候选窗/组字位置尽量贴近自绘文字（Qt 12px=36px
        #   仍与 PIL 21px 有差，但比 12 磅小得多）。**可见光标不再依赖 Qt 度量**，
        #   已改由 paint 用 PIL 度量自绘，所以这里只影响输入法候选窗落点。
        _sqf = QFont('Microsoft YaHei')
        _sqf.setPixelSize(12)
        self.setFont(_sqf)
        self.setTextMargins(4, 0, 0, 0)
        # ★ build420：只隐藏**原生**竖线（可见光标由 paint 自绘），避免双光标。
        #   setStyle 需要持有引用，否则 QProxyStyle 被 GC 后样式失效。
        self._no_caret = _NoCaretStyle()
        self.setStyle(self._no_caret)
        self.textChanged.connect(self._owner._on_search_text)

    def focusInEvent(self, ev):
        super().focusInEvent(ev)
        self._owner._on_search_focus(True)

    def focusOutEvent(self, ev):
        super().focusOutEvent(ev)
        self._owner._on_search_focus(False)

    def keyPressEvent(self, ev):
        k = ev.key()
        if k == Qt.Key_Escape:
            self._owner._clear_search()
            self.clearFocus()
            return
        if k in (Qt.Key_Return, Qt.Key_Enter):
            self._owner._commit_search()
            self.clearFocus()
            return
        super().keyPressEvent(ev)


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self._pix = None
        self._root = os.environ.get('NN_DESKTOP_ROOT') or desktop_data.real_desktop()
        # 2026-11-04 需求：启动即常驻桌面最前端；菜单里的「取消置顶」仍可切换。
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        # ★ build90/92：无边框自绘窗「静止/拖动都闪黑」的根因修复。
        # 旧版 paintEvent 只贴 self._pix，却没告诉 Qt「这扇窗我自己画满」，
        # 于是每次 update()（后台渲染轮询 16ms / 置顶巡检 2s / 图标预提取
        # 1.2s 都在不断 request 重绘）Windows/DWM 都先用系统黑底擦掉无效区
        # 再回调 paintEvent，中间那一帧就是用户看到的「闪一下黑屏」。
        # WA_OpaquePaintEvent＝承诺 paintEvent 画满每个像素、Qt 别替我们擦背景
        # → 根除擦黑。paintEvent 里另有 fillRect 铺底兜底守住承诺。
        # ★ build92：回退 WA_NoSystemBackground。build91 原程序「启动后鼠标移动
        # 变漏斗」——置顶无边框窗再声明「不画系统背景」时，Windows DWM 在
        # 合成/鼠标命中阶段可能误判窗口忙态、显示沙漏光标。build89 两属性
        # 全无时用户未见漏斗；防黑屏靠 opaque+铺底已够（比 build89 更强）。
        self.setAttribute(Qt.WA_OpaquePaintEvent, True)
        self._topmost = True
        # 2026-11-06：恢复「拖窗口四边/四角自定义大小」。
        # 铁律：命中判定仍基于标准 255×796 帧坐标，所以 _to_std 必须按
        # paint.FRAME_BANDS 反向映射（左段原样 / 右缘段贴右 / 中间平铺区归纹理源），
        # 否则窗口一放大所有点击错位（2026-11-03 真实故障根因）。
        # 最小尺寸 = 原程序默认帧：reframe 只保证 W>=255、H>=796 时 逐像素 像素，
        # 不允许缩得更小；上限取当前屏可用区域，避免拖出屏幕后渲染超大帧。
        self.setMinimumSize(W, H)
        try:
            _ag = QApplication.primaryScreen().availableGeometry()
            # 取「屏幕」与「最小帧」的较大者：低分辨率/无头环境下屏幕可能比
            # 255x796 还矮，直接设 max 会把窗口压到小于 minimum，反而拖不动。
            _maxw, _maxh = max(_ag.width(), W), max(_ag.height(), H)
            self.setMaximumSize(_maxw, _maxh)
        except Exception:
            _maxw, _maxh = 4096, 4096
        _sw, _sh = W, H
        try:
            _s = prefs.get('main_win_size')
            if isinstance(_s, (list, tuple)) and len(_s) == 2:
                _sw = max(W, min(int(_s[0]), _maxw))
                _sh = max(H, min(int(_s[1]), _maxh))
        except Exception:
            pass
        self.resize(_sw, _sh)
        # 搜索框需要键盘输入，故窗口须能获得焦点
        self.setFocusPolicy(Qt.StrongFocus)
        # ★ build87：主窗是「一整张图」，只在 QWidget 上开输入法属性、自己接
        #   inputMethodEvent，原程序微软拼音/搜狗下中文仍打不进来。叠一个视觉
        #   全透明的原生 QLineEdit 专门承接输入法；自绘文字/提示/光标不变。
        #   主窗的属性与 inputMethodEvent 保留为兜底（焦点在主窗时仍能接中文）。
        self.setAttribute(Qt.WA_InputMethodEnabled, True)
        # ★ build256 启动提速（原程序 quit_trace 实证，不是离屏推测）：
        #   MainWindow 构造在原程序 exe 要 4s（13:48:38→13:48:42），而逐函数
        #   计时显示首个 QLineEdit() 独占 1.1s（源码真实平台）/ 冻编冷盘更久，
        #   QWidget/QLabel 都只要 0.0001s —— 这是 Windows TSF 输入法框架在
        #   第一次创建输入控件时的冷初始化。以前 build254/255 全在改「构造
        #   完成之后」才触发的定时器，对这 4 秒一秒都没碰，所以用户感觉
        #   「还是一样」。现在启动期不建输入法接收器，窗口先上屏可操作；
        #   用户点搜索框（_focus_search_edit）或事件循环空闲（main 里的
        #   _warm_search_edit）时再幂等补建，中文输入功能完全不变。
        #   _sync_* 系列本来就 getattr 判空，像素与点击命中零改动。
        self._search_edit = None
        self._sync_search_edit_geometry()
        # 支持把文件/文件夹拖入窗口添加为图标
        self.setAcceptDrops(True)
        # ★ 悬停光标反馈的前提：不开 mouseTracking 时 Qt 只在按住鼠标时
        #   才发 mouseMoveEvent，手型光标永远不会出现（2026-10-31 实测漏配）。
        self.setMouseTracking(True)
        # ★ 悬停文字提示（2026-11-02）：主窗是「一整张图」，没有任何真实控件，
        #   所以没有 Qt 自带的 tooltip 可用。命中判定自己算（_hover_text），
        #   显示用自绘提示窗（hover_tip）：窗口只有 255px 宽，提示必须能溢出到
        #   窗口外；且原生 QToolTip 的 hideText() 实测不立即生效，移开鼠标会留残影。
        self._tip_timer = QTimer(self)
        self._tip_timer.setSingleShot(True)
        self._tip_timer.timeout.connect(self._tip_show)
        self._tip_key = None             # 当前悬停控件的身份（换控件才重新计时）
        self._tip_rows = []              # 当前提示要显示的行
        self._tip_anchor = QPoint(0, 0)  # 显示锚点（全局坐标）
        # 品牌：亚蓝桌面管家（与参照产品区分）
        self.setWindowTitle(brand.NAME)
        self.tab = nn_data.tabs_of(nn_data.CATS[nn_data.DEFAULT_CAT]['name'])[0]
        self.cat = nn_data.CATS[nn_data.DEFAULT_CAT]['name']
        self._skin = self._load_skin()   # 当前壁纸序号（0=原程序默认皮肤）
        self._drag = False
        self._press_pos = None
        self._press_global = None
        self._sort_key = None    # 内容区排序：None/name/type/time/usage
        # 显示方式：直接按设置中心的「查看类型/记录显示方式」初始化，
        # 否则首帧用默认值、_apply_prefs 再改一次 → 首屏要多渲染一遍
        self._display_mode = ('列表' if prefs.list_view()
                             else ('网格' if prefs.vertical_records() else '大网格'))
        self._selected = set()   # 选中项 path 集合
        # ★ build233 图标多选增强：框选 / Shift 连选 / 反选 / 取消选择。
        #   策略全在 multi_select（env 可整关回退）；默认「单击 toggle」旧语义不变。
        self._rubber_origin = None    # 内容区按下起点（原始窗口坐标 QPoint）
        self._rubber_cur = None       # 框选当前点（原始窗口坐标 QPoint）
        self._rubber_active = False   # 已越过阈值、正在画框
        self._rubber_additive = False # 按下时按了 Ctrl/Shift → 松手叠加而非替换
        self._sel_anchor = None       # Shift 连选锚点（可见条目序号）
        # ★ build440 图标拖拽重排：按下在图标上=拖动，按下在空白=框选（二者互斥）
        self._drag_item = None        # 拖拽：按下命中的 path
        self._drag_idx = None         # 拖拽：按下命中的可见序号
        self._drag_origin = None      # 拖拽：按下点（原始窗口坐标 QPoint）
        self._drag_active = False     # 拖拽：是否已越过阈值进入拖动态
        self._drag_moving = None      # 拖拽：本次要一起移动的 path 集合
        self._drop_idx = None         # 拖拽：当前落点序号
        self._drop_after = False      # 拖拽：落点在目标格右半(插后面)
        self._quicklaunch = prefs.get('quicklaunch', '') or ''   # 底栏快捷访问（持久化）
        self._items = []         # 当前内容区条目（供点击命中）
        self._scroll = 0         # 内容区滚动起始行（1 行=2 项，2026-11-02 滚轮滚动）
        self._search = ''        # 搜索框文字（空=显示原程序灰字提示）
        self._search_active = False   # 搜索框是否获得输入焦点
        # ★ build422：自绘光标闪烁相位。原生竖线已隐藏，Qt 自己的 blink 看不到，
        #   这里只切相位 + update() 走 paintEvent 叠加层；绝不进 _render()，
        #   否则每 500ms 一次 1~1.5s 冷渲染会卡死界面。
        self._caret_blink_on = True
        self._caret_blink_timer = QTimer(self)
        self._caret_blink_timer.setInterval(paintmod.CARET_BLINK_MS)
        self._caret_blink_timer.timeout.connect(self._caret_blink_tick)
        # 全盘秒搜（A 方案）：结果并进现有图标网格，不弹新面板、不加新控件。
        # 后台线程 → queue.Queue → QTimer 轮询，主线程零阻塞（build75 教训）。
        self._fs_hits = []            # 当前搜索词命中的全盘文件
        self._fs_q = queue.Queue()
        self._fs_token = 0            # 只认最新一次查询，防旧结果覆盖新词
        self._fs_pending = 0          # 在途查询数
        self._fs_build_pending = 0    # 索引构建在途
        self._fs_cache_pending = 0    # build257：按需载入上次索引缓存在途
        self._fs_backend = 'index'
        self._fs_index_started = False
        self._render_cache = {}   # 渲染结果缓存（按状态去重，避免重复整帧重绘 → 切换瞬时）
        self._render_inflight = set()   # 已调度但尚未完成的渲染 key，防止重复冷渲染
        # 后台渲染管线（不冻结 UI）
        self._render_hi = queue.Queue()       # 用户渲染（高优）
        self._render_lo = queue.Queue()       # 预热渲染（低优）
        self._render_results = queue.Queue()  # 渲染结果（PNG bytes）
        self._render_lock = threading.Lock()  # 单渲染锁：杜绝跨线程踩共享缓存
        self._render_thread = RenderThread(self._render_hi, self._render_lo,
                                           self._render_results, self._render_lock)
        try:
            self._render_thread.start()
        except Exception:
            self._render_thread = None          # 失败则走同步回退（等同原行为）
        self._render_poll = QTimer(self)
        self._render_poll.setInterval(16)
        self._render_poll.timeout.connect(self._poll_render_results)
        self._render_poll.start()
        # 全盘搜索：输入防抖 + 结果轮询（都只在有事时运行）
        self._fs_poll = QTimer(self)
        self._fs_poll.setInterval(140)
        self._fs_poll.timeout.connect(self._poll_fs)
        self._fs_debounce = QTimer(self)
        self._fs_debounce.setSingleShot(True)
        self._fs_debounce.setInterval(260)
        self._fs_debounce.timeout.connect(self._run_fs_query)
        # build295：用户数据云同步——每 20 秒扫一次数据文件指纹，变了才推。
        # 低频 + 后台线程，不占启动资源、不卡界面；未登录时直接跳过。
        self._cloud_sync_timer = QTimer(self)
        self._cloud_sync_timer.setInterval(20000)
        self._cloud_sync_timer.timeout.connect(self._on_cloud_sync_tick)
        self._cloud_sync_timer.start()
        self._cloud_sync_sig = ''
        # 启动任务延后 4s：不与冷启动 / 首帧抢资源（build70 教训）。
        # 离线回归 / 特殊环境用 YLAN_NO_FS_INDEX=1 关掉，绝不扫真实磁盘。
        if os.environ.get('YLAN_NO_FS_INDEX') == '1':
            self._fs_index_started = True
        else:
            # ★ build257（原程序监测实证）：启动期「零索引加载」。
            #   15:27:09 原程序重启实测：主窗上屏后 3.6~4.4s 出现 CPU 88~137%、
            #   内存 +148MB 的尖峰，用户感知为「启动了还卡一下」。定位为
            #   build254 遗留的后台 load_cache()：原程序缓存 83.7MB / 58.4 万条，
            #   反序列化 1.1s、内存 +150~235MB、主线程被 GIL 打断最长 445ms。
            #   改为「首次全盘搜索时按需载入」，启动期完全不读缓存；
            #   用户不搜索则旧缓存根本不必进内存。重建未跑 / 失败时，
            #   首次搜索仍会 load_cache 兜底，搜索能力不降级。
            #   （build259 起连 20s 自动重建也删除，见下方说明。）
            self._fs_cache_state = 'idle'   # idle / loading / ready / empty
            # ★ build259（原程序取证）：删掉启动后 20s 的自动全盘重建。
            #   18:12:56 原程序重启实测：启动后 20s 定时器一到，MFT 扫全盘约
            #   30s、18:13:49 写出 64.2MB fs_index_v2.pkl，并把 58 万条
            #   all_rows 常驻内存（进程 115MB → 409MB）。这就是用户反复说的
            #   「启动了还卡一下」里最后一处、也是最重的一处重活；build257
            #   只移走了 load_cache，误以为「20s 重建会自然填好索引」很轻，
            #   实际它比读缓存更重（扫盘 30s + 写 64MB + 内存 +150MB）。
            #   新口径：启动后无论多久都不扫盘；只有用户首次使用全盘搜索
            #   （_ensure_fs_cache → cache_ready）才安排一次重建，且必须等
            #   用户空闲 30s 才起，有操作就顺延，绝不打断正在用的界面。
            #   用户从不搜索 → 永远零扫盘、零 64MB 写盘、索引不进内存。
            self._fs_rebuild_scheduled = False
        self._prewarm_queued = False
        # 条目缓存：本机语义 tab（文件/桌面文件、软件/桌面软件 等）扫盘很慢
        # （文件/桌面文件 ~0.72s），每次切页都重扫会冻结主线程。改为按 (分类,标签)
        # 缓存，启动后后台预扫 + 桌面变化时后台重扫，切页直接命中缓存（0.72s→0）。
        self._items_cache = {}                    # (cat, tab) -> 条目列表
        self._items_cache_lock = threading.Lock()
        self._items_rescan_q = queue.Queue()      # 待后台重扫的 (cat, tab)
        self._items_watch_queue = queue.Queue()   # 后台扫完→通知主线程重绘当前页
        self._items_worker_stop = False
        self._items_worker = threading.Thread(
            target=self._items_worker, daemon=True)
        try:
            self._items_worker.start()
        except Exception:
            self._items_worker_stop = True
        # 启动即后台预扫所有本机语义页（不冻结 UI）
        for _ct in self._LOCAL_VIEWS:
            self._items_rescan_q.put(_ct)
        self._resize_render_timer = QTimer(self)      # resize 防抖重渲染
        self._resize_render_timer.setSingleShot(True)
        self._resize_render_timer.setInterval(40)
        self._resize_render_timer.timeout.connect(self._render)
        self._resize_dir = None
        self._resize_geo = None
        self._raw_pos = None

        # 常驻置顶巡检：全屏游戏 / 其它 TOPMOST 窗口偶尔把本进程窗口压下去，
        # 每 2s 检查一次，缺 WS_EX_TOPMOST 就补回来（NOACTIVATE，不抢焦点）。
        # 只处理可见的本进程顶层窗口，菜单、换肤面板、音乐窗等弹出层一并覆盖。
        self._top_guard = QTimer(self)
        self._top_guard.setInterval(2000)
        self._top_guard.timeout.connect(self._keep_topmost)
        self._top_guard.start()

        # 前台窗口层级（build228）：启动默认最前端；用户点了别的程序窗口，
        # 本进程全部可见顶层窗自动降一层（不再压着别人），点回来恢复置顶。
        # 与 _keep_topmost 互斥：降级态巡检不补 TOPMOST，否则会互相打架。
        # YLAN_ZORDER_AUTO=0 关（回旧的永远置顶），POLL_MS 可调周期。
        self._zorder_on = True
        self._zorder_timer = QTimer(self)
        self._zorder_timer.setInterval(zorder.poll_ms())
        self._zorder_timer.timeout.connect(self._zorder_tick)
        self._zorder_timer.start()
        # ★ build260：把手/唤回块常驻最顶层，不随「点别的程序降一层」退层。
        #   只注册一个回调，窗口 show/hide 时动态取句柄，不维护悬空引用。
        zorder.set_pin_provider(self._pinned_hwnds)

        # 贴边吸附抽屉（原程序实证 2026-11-02 15:48）：
        #   左/右/上越出屏幕 → 自动藏起只留 3px 探条；鼠标移到探条 → 滑出；
        #   离开 → 收回（上方原程序滑出后保持展开，不收回）。下方不吸附。
        self._snap = None             # None / 'left' / 'right' / 'top'
        # 最大化/还原状态：自绘无边框窗的 □ 按钮用几何切换模拟，不用系统 TitleBar。
        self._maximized = False
        self._normal_geo = None       # 最大化前的窗口几何，还原时回填
        self._snap_shown = False
        self._snap_anim = None
        self._snap_timer = QTimer(self)
        self._snap_timer.setInterval(60)
        self._snap_timer.timeout.connect(self._snap_tick)
        # 位置轮询：原程序是「位置越界即藏」（MoveWindow / 键盘移窗同样触发），
        # 不只拖动松手 —— 400ms 一次，成本可忽略。
        self._snap_watch = QTimer(self)
        self._snap_watch.setInterval(400)
        self._snap_watch.timeout.connect(self._snap_watch_tick)
        self._snap_watch.start()

        # ★ 2026-11-12：托盘浮窗态「点软件以外任意地方自动收起」。
        #   仅"从系统托盘拉出"进入浮窗态（tray.show_main → _enter_popup_mode），
        #   正常双击桌面图标启动是常驻态，不启用——避免用着用着突然消失。
        #   判定内核在 popup_dismiss.py（纯函数，离屏 21/21 回归），
        #   这里只做 80ms 只读轮询 + 白名单命中则不收，原程序手感由用户重开验。
        self._popup_mode = False          # 是否处于"托盘拉出的临时浮窗"态
        self._popup_pressed_at = None     # 待确认的"窗外按下"时间戳
        self._popup_shown_at = None       # 本次展开时刻（展开悬停宽限期用）
        self._popup_timer = QTimer(self)
        self._popup_timer.setInterval(80)
        self._popup_timer.timeout.connect(self._popup_tick)

        # 标签命中框（与 paint.draw_fronts 同算法：x=40 起，高22 y=160，宽=文字+16，间隔2）
        self.tab_rects = self._compute_tab_rects()

        self._toast = QLabel('', self)
        # 2026-12-25：点击运行软件的提示字号调小，短句一行、长句最多两行。
        self._toast.setStyleSheet(
            'QLabel{background:rgba(40,95,125,0.92);color:#eef6f8;'
            'padding:3px 8px;border-radius:4px;font:8pt "Microsoft YaHei";}')
        self._toast.hide()
        self._toast_timer = QTimer(self)
        self._toast_timer.timeout.connect(self._toast.hide)

        # 图标后台预提取进度轮询（2026-11-02 提速）：预提取在工作线程往
        # icon_util._cache 里塞，这里 1.2s 一次比较数量，有增长就清渲染缓存
        # 重绘一次（图标逐步到位）；约 50s 后必然齐了，自动停。
        self._icon_cache_n = -1
        self._icon_poll_ticks = 0
        self._icon_poll = QTimer(self)
        self._icon_poll.setInterval(1200)
        self._icon_poll.timeout.connect(self._icons_ready)
        self._icon_poll.start()
        # build306：网址 favicon 后台抓取完成后重绘（图标轮询 42 ticks 后停，
        # 这里只在本页时轻量比对计数，不碰网络、不冻结主线程）。
        self._fav_n = -1
        self._fav_poll = QTimer(self)
        self._fav_poll.setInterval(1500)
        self._fav_poll.timeout.connect(self._fav_ready)
        self._fav_poll.start()

        self._apply_skin(self._skin, silent=True)
        # 首屏：优先贴「上次整帧」PNG（见 _boot_frame），命中则窗口一出现就是
        # 完整界面；未命中（首次运行/换皮肤/改尺寸）才退化成浅青蓝占位块。
        self._items = self._current_items()   # 供首屏帧校验用（boot 页不扫盘，0 开销）
        self._boot_saved_key = None
        self._boot_saved_t = 0.0
        # ★ 2026-12-07：先把盘上 key 的原始末段（面板开合）抓下来。_boot_frame()
        #   命中后会用**当前** key 重写 key 文件，启动时面板还没恢复 → 末段被写成 0，
        #   再去读就丢了。先抓一份，后面 _notes_was_open() 回退用。
        self._boot_notes_hint = False
        try:
            _png0, _keyf0 = self._boot_paths()
            if os.path.isfile(_keyf0):
                _sp0 = open(_keyf0, encoding='utf-8').read().strip().split('|')
                self._boot_notes_hint = (len(_sp0) >= 9 and _sp0[8] == '1')
        except Exception:
            pass
        _boot_pm = self._boot_frame()
        self._pix = _boot_pm or self._placeholder_pix()
        # ★ build396（2026-12-07）「切回软件分类，滚到顶又变成便签」根因：
        #   build394 起首屏 PNG 在写盘时把便签面板 grab 合成进去（给闪窗用），
        #   这张帧的 _frame_key 末段 notes_on=1。启动时本对象还没恢复面板，
        #   _render_key 的 notes_on=0 —— 若把这张「含便签」帧登记进底图渲染
        #   缓存的「无便签」key，切回软件分类且 _scroll=0 时就会命中它，
        #   屏幕显示合成进去的便签画面；往下滚动换了 key 才重新渲染出软件
        #   图标，滚回顶又命中污染帧。
        #   修法：含便签的合成帧只贴首屏（用户第一眼仍看到便签），绝不登记
        #   进底图渲染缓存；真面板由 _restore_notes_inline() 在 show 前 show，
        #   底图交给正常 _render() 出纯帧。_boot_notes_hint 正是盘上末段标记。
        if (_boot_pm is not None
                and not getattr(self, '_boot_frame_approx', False)
                and not getattr(self, '_boot_notes_hint', False)):
            # ★ 2026-11-06 第 41 轮「上屏快了、加载还卡」的主因：首屏帧已经
            #   贴上了，但 _render() 看到的 _render_cache 是空的，于是又排了
            #   一次整窗冷渲染（离屏实测 4.3s），期间界面看着像一直在加载。
            #   _boot_frame() 已逐项校验 cat/tab/skin/尺寸/条目指纹，而启动
            #   状态恒为干净默认态，这张帧就是当前 key 的渲染结果 —— 直接
            #   登记进缓存，让 _render() 走瞬时复用分支。
            # ★ 2026-11-09：仅「尺寸完全一致」才登记。缩放复用的近似帧不能
            #   冒充精确结果，否则后台永远不会重画正确高度的那一帧。
            try:
                self._render_cache[self._render_key()] = _boot_pm
            except Exception:
                pass
        self._rdlog('init pix=%s null=%s' % (
            'none' if self._pix is None else 'ok',
            '?' if self._pix is None else self._pix.isNull()))
        self._render()                        # 主线程延迟渲染：先显占位，再同步出图（不白板）
        self._media = MediaListPanel(self)
        self._notes_inline = None       # 左侧「签」→ 内容区便签面板（2026-12-02 拍板）
        # 2026-12-02 用户拍板：左侧「签」图标显示待处理数（1 红点 / 2+ 数字），
        # 与屏幕边缘常驻吸附块同口径。走 paintEvent 叠加层，不进整帧渲染缓存。
        self._notes_pending = 0
        self._notes_badge_timer = QTimer(self)
        self._notes_badge_timer.setInterval(1000)
        self._notes_badge_timer.timeout.connect(self.refresh_notes_badge)
        self._notes_badge_timer.start()
        self.refresh_notes_badge()
        # ★ 2026-12-16（1.3.23）：消息中心每个版本一条更新日志；
        #   有新版本更新日志未读时，顶栏「消息」图标右上角亮红点 / 数字。
        #   与便签角标同机制：paintEvent 叠加层，不进整帧渲染缓存。
        self._msg_pending = 0
        self._msg_badge_timer = QTimer(self)
        self._msg_badge_timer.setInterval(2000)
        self._msg_badge_timer.timeout.connect(self.refresh_message_badge)
        self._msg_badge_timer.start()
        self.refresh_message_badge()
        self._update_audio_panel()
        # 预热换肤合成缓存（详见 _prewarm_run）
        self._prewarm_cat, self._prewarm_tab = self.cat, self.tab
        self._prewarm_queue = []
        self._prewarm_timer = QTimer(self)
        self._prewarm_timer.setSingleShot(True)
        self._prewarm_timer.timeout.connect(self._prewarm_run)
        # ★ 2026-11-06 第 41 轮：启动不再把 25 张预热一次性塞满低优队列。
        #   实测那样后台渲染线程连跑 5s（单张最长 1.7s），而线程无法抢占
        #   「正在跑的低优任务」→ 高优的用户点击/滚动要干等，就是加载期卡顿。
        #   改为 9s 后起、每 1.5s 只投 1 张，且用户渲染在飞时整轮让路。
        self._prewarm_pending = []
        self._prewarm_pump = QTimer(self)
        self._prewarm_pump.setInterval(3000)
        self._prewarm_pump.timeout.connect(self._prewarm_tick)
        # 25s 起、每 3s 最多 1 张：启动后第一分钟后台整窗绘制实测 13 张 /
        # 累计 9.7s，其中大半是预热，用户点击要排队等它画完（出帧 0.3~1.5s）。
        # 首帧缓存已能保证启动即出画面，预热只做「锦上添花」，大幅让路给用户。
        QTimer.singleShot(25000, self._prewarm_start_throttled)
        # 全局浮层自动关闭：把主窗注册为应用级事件过滤器，任何鼠标按下都会关掉
        # 「不在点击位置」的浮层（详见 _close_popups 说明）
        _qapp = QApplication.instance()
        if _qapp is not None:
            _qapp.installEventFilter(self)
        # build141：弹窗吸附主窗左侧、跟随移动。登记 {win: 上次吸附点 QPoint}；
        # Show 时登记、用户手动拖走时脱离、主窗 moveEvent 时统一重定位。
        self._dock_wins = {}
        self._dock_syncing = False
        # build148：弹窗减号收成把手（贴主窗左边缘）+ 主窗收起时桌面唤回块。
        # _handles: win -> DockHandle；桌面块单例。窗口尺寸一个像素都不动。
        self._handles = {}
        self._desktop_restore = None
        # build262：用户拖过的吸附块位置（按窗口标题 / '__restore__' 存），
        # 读自 _yal/dock_positions.json；坏文件退化成空字典，不影响启动。
        self._dock_positions = self._load_dock_positions()
        # 设置中心 → 运行时行为（托盘 / 关闭行为 / 查看类型 / 自动检测桌面）
        self._tray = None
        self._watch = None
        self._init_tray()
        # 主窗口全局快捷键（设置里「主窗口快捷键」，默认「无」= 不注册）
        # 必须在 _apply_prefs 之前建好：_apply_prefs 会按设置去注册它
        self._hotkey = hotkey.Hotkey(self, self._show_self)
        self._apply_prefs(startup=True)
        # build312：反捆绑守护（阶段二本机底片 + 阶段三可开关哨兵）。
        # 设置项默认关闭；只有用户勾了才创建轻量定时器。启动期不扫描、
        # 不写注册表、不联网、不抢焦点，勾掉立刻停。
        self._guard_watcher = None
        self._sync_guard_watch()
        # 在线版本清单后台预取：静默检查与之后手动点击都读缓存，取不到
        # 自动回退本地/离线自检，绝不因联网阻塞主线程。
        # ★ build255 启动提速（用户问「启动是不是还调服务器登录页」）：
        #   实测启动期唯一外网请求是 agent.eake.cn 的版本清单（后台线程
        #   0.42s，代理慢时 2.37s），没有登录/会员接口请求（登录态只读本地
        #   member.json）。虽不阻塞主线程，但它和首帧冷渲染/66~90MB 索引
        #   加载/图标预取挤在启动后同几秒，正是「启动了还卡一下」的叠加项。
        #   改为窗口稳定后 15s 才预取、17s 才静默检查：启动阶段零外联，
        #   菜单点「检查更新」仍走 refresh=True 实时 GET，功能不变。
        QTimer.singleShot(15000, maintenance.prefetch_update)
        if prefs.auto_check_update():
            QTimer.singleShot(17000, lambda: self._check_update(silent=True))
        # 上次自动升级若失败，延后 3 秒用应用内轻提示告知一次（不弹系统窗、不抢焦点）
        QTimer.singleShot(3000, self._check_upgrade_failed)
        # 锁屏守卫（定时 / 无操作）：两项目标默认都不勾选，用户开了才会动手
        import lock_guard
        self._lock_guard = lock_guard.LockGuard(
            self._auto_lock, settings_window_screenlock_state, self)
        # 顶部工具栏箭头标注位置的「登录 / 注册」入口（本次唯一新增控件）
        self._init_member_entry()
        # build269：标题栏「可升级」圆圈↑徽标。子控件实时画在首帧缓存之上，
        # 不改 paint.py → 渲染指纹不变、首帧缓存继续命中（启动不回退）。
        self._init_update_badge()
        # 便签：主窗稳定后再恢复上次贴在桌面的贴纸（延后 1.2s，不挤首帧）。
        # restore_all 内部只 show 不 activate，不抢焦点；异常一律吞掉，
        # 便签文件损坏也不能拖累启动。
        def _boot_notes():
            try:
                import notes_window
                notes_window.restore_all(self)
            except Exception:
                pass
            # 便签闹钟：恢复完贴纸再挂轮询与常驻「签」块（不抢焦点、不弹窗）
            try:
                import notes_alarm
                notes_alarm.start(self)
            except Exception:
                pass
        QTimer.singleShot(1200, _boot_notes)

    # ---------- 顶部「登录 / 注册」入口 ----------
    def _init_member_entry(self):
        btn = MemberEntryButton(self)
        btn.setGeometry(MEMBER_ENTRY_RECT)
        btn.clicked.connect(self._on_member_entry)
        self._member_btn = btn
        self._member_sig = None
        # ★ build258（用户反馈「启动还是卡一下，登录显示像贴上去一样」）：
        #   会员名是纯本地 prefs JSON（account.logged_in/nick/name/is_admin
        #   实测 4 次读取共 0.32ms）且 app.py 顶层早已 import account，零网络。
        #   旧版却用「后台预热线程 + QTimer.singleShot(2500)」，启动第一眼是
        #   「登录注册」，2.5 秒后才突然改成用户名 —— 那个跳变就是「贴片感」。
        #   改为构造里同步填最终态：主窗第一帧就是用户名，之后不再变。
        self._sync_member_entry()
        # build303：桌面图标/歌单/收藏永远显示，与登录状态无关。
        # 撤销 build298~302 的「退出收起、登录恢复」——用户 22:55 明确：
        # 桌面软件必须第一时间显示图标，看不到图标用户会疯。
        # 启动 3 秒零外网请求仍是硬契约（boot_network_defer_sim），
        # 这里完全不碰用户数据，也不拉云端。
        # 兜底：主菜单的登录/注销、支付回来后的权益刷新都会写 member.json，
        # 2s 一次只比对本地快照签名（无网络请求），状态一变按钮文字就跟上。
        self._member_entry_timer = QTimer(self)
        self._member_entry_timer.setInterval(2000)
        self._member_entry_timer.timeout.connect(self._sync_member_entry)
        self._member_entry_timer.start()

    def _sync_member_entry(self):
        btn = getattr(self, '_member_btn', None)
        if btn is None:
            return
        try:
            if account.logged_in():
                name = account.nick() or account.name() or '账号'
                # 2026-11-25 用户定调：登录卡片只显示用户名，不再写「已登录」。
                # 管理员仍保留身份角标（那是等级语义，不是登录状态字样）。
                lvl = '管理员' if account.is_admin() else ''
                sig = ('in', account.name(), lvl)
                tip = '%s · 点击查看账号' % account.name()
            else:
                name, lvl = '', ''
                sig = ('out',)
                tip = '登录后聊天记录跟着账号走，换电脑也在'
            if sig != self._member_sig:
                changed = self._member_sig is not None  # 构造里的首次同步不算变更
                self._member_sig = sig
                btn.set_member(name, lvl, False, tip)
                # 运行期登录/注销后，磁盘启动闪窗帧还画着旧用户名：异步补成新态，
                # 下次启动第一眼也一致（不改 key、不触发 2.7s 冷渲染）。
                if changed:
                    self._patch_boot_frame_badge()
                    # build306：网址收藏按登录态门禁；别处改了登录态也要即时刷新。
                    if self.cat == '网址':
                        try:
                            self._render_cache.clear()
                            self._render()
                        except Exception:
                            pass
        except Exception:
            pass

    def _member_badge_png(self):
        """用与主窗按钮同一套绘制代码，生成 88x21 透明卡片 PNG 字节。

        QPainter 只能在 GUI 线程用，所以只在这里画一次；得到的 bytes 可安全
        交给后台写盘线程合成进 last_frame*.png / 启动闪窗帧。
        """
        btn = getattr(self, '_member_btn', None)
        if btn is None:
            return None
        try:
            from PyQt5.QtCore import QBuffer, QByteArray
            r = MEMBER_ENTRY_RECT
            qimg = QImage(r.width(), r.height(), QImage.Format_ARGB32)
            qimg.fill(Qt.transparent)
            p = QPainter(qimg)
            # 与 paintEvent 的 self.rect().adjusted(0,0,-1,-1) 严格同尺寸：
            # 差 1px 会让圆角/抗锯齿整体错位（实测 12% 像素不同）。
            _draw_member_badge(p, QRect(0, 0, r.width(), r.height())
                               .adjusted(0, 0, -1, -1),
                               btn._name, btn._level, btn._vip, False)
            p.end()
            ba = QByteArray()
            buf = QBuffer(ba)
            buf.open(QBuffer.WriteOnly)
            qimg.save(buf, 'PNG')
            buf.close()
            return bytes(ba)
        except Exception:
            return None

    def _patch_boot_frame_badge(self):
        """会员身份在运行中变化：把已有 last_frame*.png 里的卡片换成新态。"""
        badge = self._member_badge_png()
        if not badge:
            return
        import threading
        r = MEMBER_ENTRY_RECT

        def work():
            try:
                base = os.path.join(
                    os.environ.get('LOCALAPPDATA') or os.path.expanduser('~'),
                    'DesktopManager', 'cache')
                if not os.path.isdir(base):
                    return
                card = Image.open(io.BytesIO(badge)).convert('RGBA')
                for fn in os.listdir(base):
                    if not (fn.startswith('last_frame') and fn.endswith('.png')):
                        continue
                    path = os.path.join(base, fn)
                    try:
                        im = Image.open(path).convert('RGBA')
                        if (im.width < r.x() + r.width()
                                or im.height < r.y() + r.height()):
                            continue
                        im.alpha_composite(card, (r.x(), r.y()))
                        tmp = '%s.tmp%d' % (path, os.getpid())
                        im.convert('RGB').save(tmp, 'PNG', compress_level=1)
                        os.replace(tmp, path)
                    except Exception:
                        pass
            except Exception:
                pass

        threading.Thread(target=work, daemon=True).start()

    def _on_member_entry(self):
        if account.logged_in():
            dlg = MemberInfoDialog(self)
            if dlg.exec_() == QDialog.Accepted and dlg.action == 'logout':
                try:
                    account.logout()
                    userdata_sync.on_logout()
                except Exception as e:
                    self._toast_msg('退出登录失败：' + str(e))
                    return
                self._toast_msg('已退出登录')
                self._sync_member_entry()
                # build303：本机歌单/收藏/图标原样保留，不随登录状态隐藏。
                self._reload_user_data()
            return
        dlg = MemberAuthDialog(self)
        if dlg.exec_() != QDialog.Accepted:
            return
        if dlg.outcome == 'local':
            self._switch_local_user()
            return
        if dlg.outcome != 'login':
            return
        # ★ build132：登录只影响账号身份与聊天，**不切本地用户档案** ——
        #   否则登录后桌面条目清单会换成另一个账号的，看着像文件丢了。
        self._toast_msg('已登录：%s' % (account.nick() or account.name()))
        self._sync_member_entry()
        self._after_member_change()
        # build295：登录成功后后台拉取云端数据（歌单/历史/收藏网址/分类），
        # 与本机合并后推回，换电脑也能拿回来。不阻塞界面、失败静默。
        # 异常防护在 userdata_sync 模块内部，调用处保持干净（agent_fix F1 闸门）。
        userdata_sync.on_login()
        # build304：登录成功后引导绑定邮箱（用户 00:02 要求）。
        # 延后到事件循环，保证首帧桌面图标先显示；只在应用内弹，可跳过，
        # 绑定成功或跳过都写本地标记，同一账号不再重复打扰。
        QTimer.singleShot(0, self._maybe_guide_bind_email)

    def _maybe_guide_bind_email(self):
        """登录成功后按需弹绑定邮箱引导：已有邮箱不弹，未绑则每次登录都提醒。"""
        try:
            if not account.logged_in():
                return
            if account.email():
                return
            BindEmailGuideDialog(self).exec_()
        except Exception:
            pass

    # ---------- build141：弹窗吸附主窗左侧、跟随移动 ----------
    # ---------- build148：弹窗收起把手 + 桌面唤回块 ----------
    # ---------- build197：主窗收起后改贴屏幕边缘 ----------
    def _screen_ag(self):
        """屏幕可用区 (left, top, right, bottom)；取不到返回 None。

        build202：校验几何有效性。多显示器 / 缩放 / 空 QRect 会给出
        right<left 之类的坏值，旧代码照样拿去算，right/top 图标会被
        clamp 压到 x≈0，看起来「都吸附在左边」。这里逐级兜底到
        QDesktopWidget，并拒绝无效矩形，宁可返回 None 也不喂坏坐标。
        """
        try:
            scr = QApplication.primaryScreen()
            if scr is not None:
                g = scr.availableGeometry()
                if g.width() > 200 and g.height() > 200:
                    return (g.left(), g.top(), g.right(), g.bottom())
        except Exception:
            pass
        try:
            g = QApplication.desktop().availableGeometry()
            if g is not None and g.width() > 200 and g.height() > 200:
                return (g.left(), g.top(), g.right(), g.bottom())
        except Exception:
            pass
        return None

    def _edge_view(self):
        """返回 (side, ag, corner)；屏幕信息不可用时 side=None。弹窗贴边用。"""
        ag = self._screen_ag()
        if ag is None:
            return None, None, 'left'
        rect = (self.x(), self.y(), self.width(), self.height())
        side = dock_edge.nearest_edge(rect, ag)
        return side, ag, dock_edge.top_corner(rect, ag)

    def _edge_handles(self):
        """返回 (edges, ag, corner)：一张「把手 + 唤回块」共用的轮转分配表。

        build201：用户原程序「管还是只在右边，要和音、聊的吸附一样的效果」。
        旧版把手表用 max(1, len(_handles)) 虚拟槽位、唤回块再单独「补空边」，
        主窗直接收起（没开音乐/聊天）时唤回块就被永远补到右边。现在所有
        桌面小图标共处一张表：把手占前 n 格、唤回块占表尾第 n 格，
        走同一个 assign_edges 轮转和同一套 handle_edge_pos 几何，
        左/右/上按顺序轮到，位置规则与「音/聊」完全一致。
        唤回块被 YLAN_RESTORE_BLOCK 关掉、或 auto 模式下已有功能把手时都不占格，
        把手紧凑排列（build204：有功能把手时「管」不再出现，也不该占一格）。
        """
        handles = getattr(self, '_handles', None) or {}
        n = len(handles)
        if _restore_block_on(bool(handles)):
            n += 1
        ag = self._screen_ag()
        if ag is None:
            return None, None, 'left'
        rect = (self.x(), self.y(), self.width(), self.height())
        edges, _mode = dock_edge.edges_for(n, rect, ag)
        return edges, ag, dock_edge.top_corner(rect, ag)

    def _place_handle_normal(self, index):
        """主窗可见：贴主窗左/右缘外侧，从顶边下方一个标题栏高度起堆叠。

        build195：不再与主窗顶边齐平。齐平时把手正好落在旁边窗口标题栏那一行，
        会压住它的关闭（X）按钮（用户实测反馈）。现在起点下移 _HANDLE_TOP_OFFSET，
        多个把手向下依次排；窗口太矮时退化为垂直居中，并夹在屏幕可用区内。
        """
        import dock_handle as dh
        x, _y = _place_beside(self, dh.HANDLE_W, dh.HANDLE_H)
        n = max(1, len(getattr(self, '_handles', None) or {}))
        total = n * dh.HANDLE_H + max(0, n - 1) * dh.HANDLE_GAP
        mh = max(0, self.height())
        # 让出的高度不超过「把手整体居中」的位置，避免小窗口把把手挤出下沿
        off = min(_HANDLE_TOP_OFFSET, max(0, (mh - total) // 2))
        y = self.y() + off + index * (dh.HANDLE_H + dh.HANDLE_GAP)
        y = min(y, self.y() + mh - dh.HANDLE_H)
        try:
            scr = QApplication.primaryScreen()
            if scr is not None:
                ag = scr.availableGeometry()
                y = max(ag.top(), min(y, ag.bottom() - dh.HANDLE_H))
        except Exception:
            pass
        return x, y

    def _place_handle_at_edge(self, index):
        """主窗已收起：把手按共用分配表贴左/右/上三条边，不留在桌面中间。

        build201：这里必须用**含唤回块的完整表**（不裁切）。贴顶边时整排
        右对齐的基准由 edge_counts(表) 决定，把手与唤回块若用不同长度的表
        会算成不同 row_w，两个图标叠在同一格。共用一张表才能真正对齐。
        """
        import dock_handle as dh
        edges, ag, corner = self._edge_handles()
        if edges is None:
            return self._place_handle_normal(index)
        return dock_edge.handle_edge_pos_for(
            edges, index, ag, dh.HANDLE_W, dh.HANDLE_H,
            dh.HANDLE_GAP, _HANDLE_TOP_OFFSET, corner)

    # ---- build262：吸附块自由拖动 + 位置持久化 --------------------------
    _DOCK_POS_FILE = 'dock_positions.json'
    _RESTORE_DOCK_KEY = '__restore__'

    def _dock_pos_path(self):
        # 放 _yal 用户数据目录，不放源码顶层：spec 会把顶层 *.json 收进安装包。
        return brand.data_path(self._DOCK_POS_FILE)

    def _load_dock_positions(self):
        """读用户拖过的位置；坏文件 / 脏数据一律安全退化，绝不让启动失败。"""
        import json
        try:
            with open(self._dock_pos_path(), encoding='utf-8') as f:
                d = json.load(f)
            if not isinstance(d, dict):
                return {}
            out = {}
            for k, v in d.items():
                if (isinstance(v, dict)
                        and isinstance(v.get('x'), (int, float))
                        and isinstance(v.get('y'), (int, float))
                        and not isinstance(v.get('x'), bool)
                        and not isinstance(v.get('y'), bool)):
                    out[str(k)] = (int(v['x']), int(v['y']))
            return out
        except Exception:
            return {}
        # 注：文件不存在是正常情况（用户还没拖过），无需提示。

    def _save_dock_positions(self):
        # build283 / 优化清单 P1：复用已有「唯一真源」safe_io.write_json
        # （tmp + flush/fsync + os.replace），不再 open('w')；
        # 函数内惰性导入，零启动开销，spec 已显式声明 hiddenimports。
        try:
            import safe_io
            safe_io.write_json(
                self._dock_pos_path(),
                {k: {'x': int(x), 'y': int(y)}
                 for k, (x, y) in self._dock_positions.items()},
                indent=1)
        except Exception:
            pass

    def _dock_key(self, block):
        """把手按窗口标题、唤回块按固定键；不持有窗口对象。"""
        try:
            import dock_handle as dh
            if isinstance(block, dh.DesktopRestore):
                return self._RESTORE_DOCK_KEY
        except Exception:
            pass
        return str(getattr(block, 'label', '') or '')

    def _on_dock_moved(self, block, x, y):
        """_ColorBlock 拖拽结束回调（经弱引用主窗调用，无强引用）。"""
        key = self._dock_key(block)
        if not key:
            return
        self._dock_positions[key] = (int(x), int(y))
        self._save_dock_positions()

    def _screen_bounds(self):
        """当前主屏可用区 (left,top,right,bottom)；拿不到返回 None。"""
        try:
            scr = QApplication.primaryScreen()
            if scr is None:
                return None
            ag = scr.availableGeometry()
            return (ag.left(), ag.top(), ag.right(), ag.bottom())
        except Exception:
            return None

    def _saved_handle_pos(self, key):
        """取保存位置并夹回当前屏幕；没存过返回 None。"""
        pos = (getattr(self, '_dock_positions', None) or {}).get(key)
        if pos is None:
            return None
        import dock_handle as dh
        return dh.clamp_pos(pos[0], pos[1], dh.HANDLE_W, dh.HANDLE_H,
                            self._screen_bounds())

    def _handle_pos(self, h, index):
        """把手位置唯一真源②：用户拖过的位置优先，否则按布局算。"""
        saved = self._saved_handle_pos(self._dock_key(h))
        return saved if saved is not None else self._place_handle(index)

    def _place_handle(self, index):
        """把手默认位置：主窗藏着 → 贴屏幕边；否则贴主窗旁（拖过的走 _handle_pos）。"""
        if getattr(self, '_handles_at_edge', False):
            return self._place_handle_at_edge(index)
        return self._place_handle_normal(index)

    def _place_popup_at_edge(self, w_w, w_h):
        """主窗藏着时点把手展开弹窗：也贴同一条边，不回到桌面中间。"""
        side, ag, corner = self._edge_view()
        if side is None:
            return _place_beside(self, w_w, w_h)
        return dock_edge.popup_edge_pos(side, ag, w_w, w_h, corner, self.y())

    def _relayout_handles(self):
        """主窗移动/把手数量变化时重排。

        build197：不再因 isMinimized 跳过。旧版跳过是怕最小化期间主窗坐标跳变
        把把手带跑；现在收起态走「贴屏幕边」布局，压根不读主窗坐标，可以安全
        重排（减号最小化时把手也要立刻贴边）。
        整体包 try：本方法常被 QTimer.singleShot(0,...) 延后一拍调用，主线程
        可能已经销毁窗口；此时 isMinimized() 会抛 RuntimeError，离屏回归的
        退出码会因此变 127（Qt 事件循环里未捕获异常 → abort）。
        """
        try:
            if not getattr(self, '_handles', None):
                return
            for i, h in enumerate(self._handles.values()):
                try:
                    # build149：不再用 isHidden 跳过。Qt.Tool 无父顶层窗在多次
                    # 拖动后可能被系统临时隐藏或压到主窗下面——"多拉几次就不
                    # 见了"。每次重排都归位并 raise_，让它始终贴在主窗左缘。
                    x, y = self._handle_pos(h, i)
                    h.move(x, y)
                    if not h.isHidden():
                        h.raise_()
                except RuntimeError:
                    pass
        except RuntimeError:
            pass

    def _sync_edge_icons(self):
        """build204：把手数量变了 → 重排把手 + 重新决策「管」显隐。

        auto 模式下「管」只在零把手时出现，所以收起弹窗（把手+1）和点把手
        展开弹窗（把手-1）后都必须重算，否则会残留「音」+「管」两个图标。
        主窗可见时等价于原来的 _relayout_handles()，不引入新窗口。
        """
        try:
            self._relayout_handles()
            if getattr(self, '_handles_at_edge', False):
                self._show_desktop_restore()
        except Exception:
            pass

    def _collapse_popup(self, win, label):
        """弹窗减号：从桌面收成小把手贴主窗左侧；窗口尺寸一个像素不动。"""
        if win is None:
            return
        h = self._handles.get(win)
        if h is not None:
            try:
                win.hide()
                h.show()
                h.raise_()
                self._sync_edge_icons()
                return
            except RuntimeError:
                self._handles.pop(win, None)
        try:
            import dock_handle as dh
            # build189：每个把手显示自己窗口的首个中文字；把已占用的字传进去，
            # 避免「团队管理 / 团队资料」两个把手都显示「团」分不清。
            # build200：唤回块也成了同款小图标并占「管」字，一并列入防撞集合。
            taken = (getattr(dh, 'RESTORE_CHAR', '') or '') + ''.join(
                getattr(x, 'char', '') or '' for x in self._handles.values())
            h = dh.DockHandle(label, lambda w=win: self._expand_popup(w),
                              main=self, taken=taken)
            self._handles[win] = h
            x, y = self._handle_pos(h, len(self._handles) - 1)
            h.move(x, y)
            win.hide()
            h.show()
            h.raise_()
            # build204：把手 +1 后同步「管」显隐（有把手时管收起）
            self._sync_edge_icons()
        except Exception as e:
            # build284：顶层已预加载 dock_handle（见文件头），正常路径不会再
            # 按旧 PYZ 偏移重开 exe 读字节；这里只兜极端情况。旧版把 zlib.error
            # 吞成一句一闪而过的 toast，原程序表现就是「点减号没反应」。
            # 判定口径与 _lazy_import_ui 完全一致：签名变了，或异常就是换版
            # 特有的 incorrect header check。命中就给可见中文说明 + 一键重启，
            # 绝不静默；普通异常仍只提示重试，不弹窗打扰。
            _txt284 = '%s: %s' % (type(e).__name__, e)
            if (_exe_replaced_while_running()
                    or 'incorrect header check' in _txt284):
                _notify_exe_replaced('收起「%s」窗口' % label)
            else:
                self._toast_msg('收起失败，请重新打开程序后重试')

    def _expand_popup(self, win):
        """点把手：把手收起，弹窗回到吸附位重新展开（尺寸不变）。"""
        try:
            h = self._handles.pop(win, None)
            if h is not None:
                h.hide()
            if getattr(self, '_handles_at_edge', False):
                x, y = self._place_popup_at_edge(win.width(), win.height())
            else:
                x, y = _place_beside(self, win.width(), win.height())
            win.move(x, y)
            win.show()
            win.raise_()
            win.activateWindow()
        except Exception:
            pass
        # build204：把手 -1 后同步「管」显隐（零把手时管兜底出现）
        self._sync_edge_icons()

    def _show_desktop_restore(self, reassert=True):
        """主窗收起：按 _restore_block_on() 决定「管」是否出现。

        build204：默认只在零个功能把手时兜底出现；一旦有「音/聊」等把手，
        「管」收起，桌面只留功能把手。开关仍可调，不写死。

        build326：修「开机自启后首次收起，吸附的『管』字不见了」。
          ① 旧版把「定位 + 创建 + show」整段塞进一个 try，开机早期屏幕
             几何/字体未稳时任一步抛异常就被 except 静默吞掉，r.show()
             根本没执行，且没有重试 —— 所以只有「首次」看不到、之后正常。
             现在定位单独兜底，show/raise_ 放在兜底之外，一定执行。
          ② 旧守卫 `or self.isVisible()` 会在 Win32 原生最小化（isVisible
             仍可能为 True）时把「管」挡掉；改成按收起态判定。
          ③ 收起后一拍做一次幂等补显示，覆盖开机首帧 Z 序/几何抖动。
        """
        try:
            # 每次都重新决策：把手数量会变（收起/展开弹窗），不能只在
            # hideEvent 那一刻算一次。该藏时连已创建的那块一起 hide。
            if not _restore_block_on(bool(getattr(self, '_handles', None) or {})):
                self._hide_desktop_restore()
                return
            # 离屏回归（QT_QPA_PLATFORM=offscreen）不建真实桌面顶层窗：
            # 这类 Qt.Tool|StaysOnTopHint 窗在解释器退出期销毁会让进程退出码
            # 变 127。桌面可见性只能原程序验，离屏跳过不影响任何功能逻辑。
            import os
            if os.environ.get('QT_QPA_PLATFORM') == 'offscreen':
                return
            if getattr(self, '_quitting', False):
                return
            # build326：不再用 self.isVisible() 一刀切。开机自启减号收起走
            # Win32 SW_MINIMIZE，窗口 isVisible() 仍可能是 True；「主窗回来」
            # 由 showEvent 显式 _hide_desktop_restore() 负责，这里只认收起态。
            if (self.isVisible() and not self.isMinimized()
                    and not getattr(self, '_handles_at_edge', False)):
                return
            import dock_handle as dh
            if self._desktop_restore is None:
                self._desktop_restore = dh.DesktopRestore(main=self)
            r = self._desktop_restore
            # 定位单独兜底：开机早期 _screen_ag()/edges_for()/字体任一环
            # 抖动都不能连累「管」上屏。失败就退到收起前记下的主窗位置。
            try:
                # build201：唤回块与「音/聊」把手共用 _edge_handles() 的同一张
                # 轮转表，取表尾那格；不再单独「补空边」，主窗直接收起时不会
                # 再被固定塞到右边。
                edges, ag, corner = self._edge_handles()
                saved = self._saved_handle_pos(self._RESTORE_DOCK_KEY)
                if saved is not None:
                    r.move(*saved)
                elif ag is None:
                    pos = getattr(self, '_restore_at', None) or self.pos()
                    r.move(pos.x(), pos.y())
                else:
                    r.move(*dock_edge.restore_edge_pos_for(
                        edges, ag, dh.HANDLE_W, dh.HANDLE_H, dh.HANDLE_GAP,
                        _HANDLE_TOP_OFFSET, dh.RESTORE_W, dh.RESTORE_H, corner))
            except Exception:
                try:
                    pos = getattr(self, '_restore_at', None) or self.pos()
                    r.move(pos.x(), pos.y())
                except Exception:
                    pass
            # ★ 放在定位兜底之外：不管定位成没成，唤回块都要显示。
            r.show()
            r.raise_()
            # 一拍幂等补显示：用 reassert=False 避免无限递归；只补显示、
            # 绝不新建窗口（build186 教训：退出期建顶层窗会 rc=127）。
            if reassert:
                QTimer.singleShot(0, self._reassert_restore_block)
        except Exception:
            pass

    def _reassert_restore_block(self):
        """build326：收起后一拍的幂等补显示，治开机首帧「管」没上屏。

        严格遵守 build186 的教训：延迟回调里**绝不新建 QWidget**（解释器
        退出期创建顶层窗会让退出码变 127）。只操作已建好的唤回块；
        由于 _show_desktop_restore 已保证同步 show，这里只做一次确认。
        """
        try:
            if getattr(self, '_quitting', False):
                return
            import os
            if os.environ.get('QT_QPA_PLATFORM') == 'offscreen':
                return
            if (self.isVisible() and not self.isMinimized()
                    and not getattr(self, '_handles_at_edge', False)):
                return
            if not _restore_block_on(bool(getattr(self, '_handles', None) or {})):
                return
            r = getattr(self, '_desktop_restore', None)
            if r is None:            # 没建过就不建，等下次收起自然重试
                return
            if not r.isVisible():
                r.show()
            r.raise_()
        except Exception:
            pass

    def _hide_desktop_restore(self):
        r = getattr(self, '_desktop_restore', None)
        if r is not None:
            try:
                r.hide()
            except RuntimeError:
                pass

    def _cleanup_dock(self):
        """退出：把手/唤回块一起关掉，不留残留顶层窗。"""
        try:
            self._hide_desktop_restore()
            for h in list(getattr(self, '_handles', {}).values()):
                try:
                    h.close()
                except RuntimeError:
                    pass
            self._handles.clear()
        except Exception:
            pass

    def hideEvent(self, ev):
        """主窗收起（托盘/贴边）：把手留在桌面原地可见，另显唤回块。

        build186 修：旧版把把手一起 hide() 了，用户看到「最小化图标跟随主窗
        隐藏」。把手是 Qt.Tool 独立顶层窗，本就该独立存在——主窗收进托盘后
        点把手仍能展开对应弹窗。这里不再隐藏把手，只记位置 + 显唤回块。

        同步调用，不用 QTimer.singleShot：延迟一拍的回调会在测试/退出阶段
        Qt 对象销毁后触发，创建 QWidget 会崩（退出码变 127）。
        """
        try:
            self._restore_at = self.pos()
            # build186：把手不再跟随主窗隐藏，留在桌面并置顶可见。
            # build197：主窗都藏了就别再贴它——左 / 右 / 上三条边同时贴，
            # 把手按序分到三条边，避免主窗拖到屏幕中间时把手留在桌面正中。
            self._handles_at_edge = True
            # build204：有功能把手时「管」不出现，这里 _show_desktop_restore()
            # 会按当前把手数重新决策；零把手才摆「管」兜底。
            for i, h in enumerate(list(self._handles.values())):
                try:
                    h.move(*self._handle_pos(h, i))
                    if not h.isHidden():
                        h.raise_()
                except RuntimeError:
                    pass
            self._show_desktop_restore()
        except Exception:
            pass
        super().hideEvent(ev)

    def showEvent(self, ev):
        """主窗回来：唤回块消失，把手按吸附位重排（本来就可见）。"""
        try:
            self._hide_desktop_restore()
            # build197：主窗回来了，把手从屏幕边接回主窗旁的吸附位。
            self._handles_at_edge = False
            for h in list(self._handles.values()):
                try:
                    if not h.isHidden():
                        h.raise_()
                except RuntimeError:
                    pass
            self._relayout_handles()
        except Exception:
            pass
        super().showEvent(ev)

    def _sync_docked_windows(self):
        """主窗移动时：把仍吸附的弹窗贴回主窗左侧、顶部齐平。

        登记表中 win→上次吸附点；实测位置≠上次点 = 用户手动拖过 → 脱离。
        """
        if not self._dock_wins:
            return
        # build145：主窗最小化（减号缩到任务栏）时不重定位弹窗。Win32 原生
        # SW_MINIMIZE 可能让主窗坐标跳到任务栏，若此时触发 moveEvent 把弹窗
        # 按主窗位置挪走，弹窗会跟着"消失"或跑飞。主窗最小化期间弹窗保持原位，
        # 用户自己点弹窗的减号最小化 / X 关闭即可。
        if self.isMinimized():
            return
        self._dock_syncing = True
        try:
            dead = []
            for w, last in list(self._dock_wins.items()):
                try:
                    if w.isHidden() or w.isMinimized():
                        continue
                    if w.pos() != last:      # 用户拖走了 → 脱离
                        dead.append(w)
                        continue
                    x, y = _place_beside(self, w.width(), w.height())
                    w.move(x, y)
                    self._dock_wins[w] = QPoint(x, y)
                except RuntimeError:        # C++ 对象已销毁
                    dead.append(w)
            for w in dead:
                self._dock_wins.pop(w, None)
        finally:
            self._dock_syncing = False

    def moveEvent(self, ev):
        self._sync_docked_windows()
        self._relayout_handles()
        super().moveEvent(ev)

    def eventFilter(self, obj, ev):
        """应用级过滤：鼠标按下/Esc → 关闭不在点击位置的浮层。

        不用 Qt.Popup 的原生「点击外部自动关闭」：主窗是无边框自绘窗，原生
        行为在主窗区域内不可靠（实测只有点软件外部才关）。这里统一在事件
        分发前处理，无论点击落在主窗空白、其它按钮还是浮层自身都生效。
        """
        t = ev.type()
        # build141：功能弹窗 show 时自动登记吸附（按 _main 指回本窗判断，
        # 覆盖音乐/反馈/设置/锁屏/清理/配置/帮助/消息/关于/聊天全部弹窗）。
        if (t == QEvent.Show and obj is not self
                and not getattr(obj, '_dock_handle', False)   # build148：把手不进普通弹窗跟随表
                and obj.parent() is not self                  # ★ 主窗子控件（内容区内嵌面板）不是弹窗：登记进去会被 _sync_docked_windows 按全局坐标挪走（2026-12-02 拖窗 BUG 根因）
                and getattr(obj, '_main', None) is self
                and hasattr(self, '_dock_wins')):
            try:
                self._dock_wins[obj] = QPoint(obj.x(), obj.y())
            except Exception:
                pass
            # build148：从原入口（底栏音乐/工具箱）重新打开曾收起的弹窗 →
            # 把手要跟着收掉，避免「窗口和把手同时在」。
            try:
                h = getattr(self, '_handles', {}).pop(obj, None)
                if h is not None:
                    h.hide()
            except Exception:
                pass
        # 用户手动拖动已吸附的弹窗 → 从跟随列表移除（不再被拉回）
        if (t == QEvent.Move and not getattr(self, '_dock_syncing', False)
                and getattr(self, '_dock_wins', None)
                and obj in self._dock_wins):
            self._dock_wins.pop(obj, None)
        if t in (QEvent.MouseButtonPress, QEvent.MouseButtonDblClick,
                 QEvent.KeyPress, QEvent.Wheel,
                 QEvent.NonClientAreaMouseButtonPress):
            # 供「只在空闲时段预热音乐窗 Chromium」判断用户是否正在操作
            self._last_user_t = time.time()
        if t in (QEvent.MouseButtonPress, QEvent.MouseButtonDblClick,
                 QEvent.NonClientAreaMouseButtonPress,
                 QEvent.NonClientAreaMouseButtonDblClick):
            gp = None
            try:
                gp = ev.globalPos()
            except AttributeError:
                gp = None
            _close_popups(gp)
        elif t == QEvent.KeyPress and ev.key() == Qt.Key_Escape:
            _close_popups()
        return super().eventFilter(obj, ev)

    # ---------- 预热（换肤/切分类提速，纯主线程） ----------
    def _prewarm_skins(self, cat, tab):
        """登记预热请求，**不做立即启动**（debounce 600ms）。

        纯主线程实现：每次只画一张皮肤合成缓存，画完让出事件循环，绝不另起线程。
        与 _render 共用同一主线程，不存在并发碰 paint/renderer 共享缓存的问题，
        从根本上消除「后台线程踩踏共享缓存 → 偶发白板/崩溃」的风险。"""
        self._prewarm_cat, self._prewarm_tab = cat, tab
        self._prewarm_queue = []   # 换分类/皮肤：丢弃旧队列，下一轮按新参数重建
        try:
            self._prewarm_timer.start(600)
        except Exception:
            pass

    def _prewarm_run(self, throttle=False):
        """把预热任务投到后台低优队列（主线程本身不渲染）。

        throttle=True  = 启动自动预热：只登记任务，交给 _prewarm_tick 每 1.5s
                         放行 1 张，用户渲染在飞就整轮让路（第 41 轮修「加载卡」）。
        throttle=False = 用户主动换肤/切分类：一次投完，愿意等就立即铺热。
        范围：当前皮肤下所有 (分类,标签) + 当前页所有内置皮肤。
        """
        t = getattr(self, '_render_thread', None)
        if t is None or not t.is_alive():
            return                      # 线程不可用：跳过预热（切换走同步回退）
        # 旧实现用一次性布尔 _prewarm_queued 挡重复，启动预热设 True 后永不
        # 复位，导致用户之后换肤的预热被永久跳过。改看队列是否已有积压。
        if self._render_lo.qsize() > 4:
            return
        n_builtin = len(skin_panel.thumbs())
        cur_skin = paintmod.SKIN_INDEX
        base = dict(sort_key=None, selected=set(), items=None,
                    display_mode=self._display_mode, search_text='',
                    search_active=False, scroll=0,
                    size=(self.width(), self.height()))
        tasks, seen = [], set()
        # 1) 当前皮肤：所有 (分类, 标签)
        for c in nn_data.CATS:
            cat = c['name']
            for tab in nn_data.tabs_of(cat):
                key = self._prewarm_key(cat, tab, cur_skin)
                if key in self._render_cache or key in seen:
                    continue
                seen.add(key)
                p = dict(base); p.update(tab=tab, cat=cat, skin=cur_skin)
                tasks.append((key, p))
        # 2) 当前 (分类, 标签)：所有内置皮肤 —— 仅用户主动换肤/切分类时铺热。
        #    启动自动预热跳过：换肤态要走 skin_render 合成实拍帧，单张实测
        #    1.0~1.1s，一旦开画就占住渲染线程，用户点击只能干等（40s 模拟里
        #    预热期滚轮出帧 1255ms 就是这么来的）。
        if not throttle:
            for s in range(n_builtin):
                if s == cur_skin:
                    continue
                key = self._prewarm_key(self.cat, self.tab, s)
                if key in self._render_cache or key in seen:
                    continue
                seen.add(key)
                p = dict(base); p.update(tab=self.tab, cat=self.cat, skin=s)
                tasks.append((key, p))
        # 注：旧版在这里同步调 desktop_data._wsh() 预热 COM（主线程 0.15s）。
        # 首次真的用到时后台渲染线程会自然初始化，不必在启动路径上占用主线程。
        # ★ 2026-11-09：当前页排最前、总量限 8 张。旧版一次排 25 张
        #   （所有分类×标签 + 所有内置皮肤），后台渲染线程连画半分钟，
        #   用户点击的高优帧要排队等低优帧画完 —— 这是「操作迟滞」的主因。
        cur = (self.cat, self.tab, cur_skin)
        tasks.sort(key=lambda kp: 0 if (kp[1].get('cat'), kp[1].get('tab'),
                                        kp[1].get('skin')) == cur else 1)
        tasks = tasks[:8]
        if throttle:
            self._prewarm_pending = tasks
            self._prewarm_tick()
            if self._prewarm_pending and not self._prewarm_pump.isActive():
                self._prewarm_pump.start()
        else:
            for item in tasks:
                self._render_lo.put(item)
            try:
                self._render_thread.wake()
            except Exception:
                pass

    def _prewarm_start_throttled(self):
        if getattr(self, '_prewarm_pending', None):
            return
        self._prewarm_run(throttle=True)

    def _prewarm_tick(self):
        """每 3s 只放行 1 张预热；有高优渲染在飞 / 用户刚操作过就整轮让路。"""
        pending = getattr(self, '_prewarm_pending', None)
        if not pending:
            self._prewarm_pump.stop()
            return
        if (self._render_hi.qsize() or self._render_inflight
                or not self._render_results.empty()):
            return                       # 高优永远优先
        # mousePressEvent / keyPressEvent 会更新 _last_user_ts；连续操作期间
        # 不投新预热帧，宁可少几张缓存也不让后台渲染线程被预热占住。
        last = getattr(self, '_last_user_ts', 0.0)
        if last and time.perf_counter() - last < 6.0:
            return
        self._render_lo.put(pending.pop(0))
        try:
            self._render_thread.wake()
        except Exception:
            pass
        if not pending:
            self._prewarm_pump.stop()

    # ---------- 渲染 ----------
    def _items_for(self, cat, tab):
        """计算 (cat,tab) 的条目（含本机扫盘），纯函数式、不碰 self 渲染状态，可后台调用。"""
        # ★ build306：用户自己添加的网址收藏(url:)属账号数据，未登录不显示。
        #   1.3.20（用户 2026-12-15 明确）：「网址/推荐网站」里的亚蓝官方内置
        #   入口(nn: 虚拟项，brand.BUILTIN_URLS / nn_data.BUILTIN_ITEMS) 是产品
        #   自带内容，不是用户自定义收纳，全新安装 / 未登录时必须照常保留。
        #   所以不再整页 return []：只过滤用户 url: 项，让下面的
        #   nn_data.builtin_items() 生效。全新安装包依旧不带任何用户数据文件。
        _web_guest = (cat == '网址' and not account.logged_in())
        _u = []
        for _x in nn_data.user_items(cat, tab):
            if _web_guest and not str(_x.get('path') or '').startswith('nn:'):
                continue
            _it = dict(_x)
            try:
                for _k in ('path', 'target'):
                    _v = _it.get(_k)
                    if isinstance(_v, str):
                        _nv = self._remap_stale_app_path(_v)
                        if _nv != _v:
                            _it[_k] = _nv
            except Exception:
                pass
            _u.append(_it)
        base = nn_data.builtin_items(cat, tab) + _u
        # 内置虚拟项(nn: 无实体文件)的旧「隐藏」记录，仍按 (cat,tab,name) 生效。
        hidden = set(prefs.get('hidden_builtins', []) or [])
        # ★ 用户定义（2026-11-09）：「删除」不是隐藏，是把文件/快捷方式放回桌面，
        #   交给用户自己在桌面上操作。软件仍需记住「这一项已移出管理」，否则
        #   桌面根仍在扫描范围里，图标会立刻冒回来。
        #   口径**只按绝对路径**、不按名称：用户在桌面删掉文件后该记录自动失效，
        #   以后新建的同名文件照常显示，绝不会像旧版按名称隐藏那样误伤。
        released = set(prefs.get('hidden_paths', []) or [])
        released_fp = prefs.get('released_fp', {}) or {}
        # build428 右键「一键去重」：只隐藏当前页判定为重复的卡片，不删文件、
        # 不改写 user_items.json；清空 prefs 的 dedup_hidden 即可全部恢复。
        _dedup_hidden = set(prefs.get('dedup_hidden', []) or [])

        def _hidden(it, local=False):
            if not isinstance(it, dict):
                return False
            # ★ build434 / 1.3.11：旧包外发的开发机快照条目（新建文件夹 / 子溪 /
            #   网站工程 / 音源.txt 等）在老用户 user_items.json 里长期残留。
            #   只在显示层隐藏，不删数据、不改名（红线 2：老用户收纳原样保留）；
            #   用户自己真有同名文件时判定不成立，照常显示。
            if not local and nn_data.is_dev_snapshot_residue(it):
                return True
            if _dedup_hidden and str(it.get('path') or '') in _dedup_hidden:
                return True
            nm = it.get('name', '') or ''
            pth = os.path.abspath(it.get('path', '') or '') if it.get('path') else ''
            # ★ 2026-11-26 修「已卸载的文件，图标无法删除」：
            #   旧条件写成 `pth in released and os.path.exists(pth)`，等于「只有文件
            #   还在才隐藏」。可「已卸载」恰恰是文件不在了 —— 用户点了删除、记录
            #   也写进了 hidden_paths，界面却因为文件不存在而不肯过滤，图标永远留着。
            #   原程序证据：_settings/ui_prefs.json 的 hidden_paths 第 4 条
            #   ProgramData\...\QClaw.lnk 已不存在，条目照旧显示。
            #   口径改为：
            #     · 记录在案 + 文件不在 → 隐藏（卸载残留，本来就该消失）
            #     · 记录在案 + 文件在 + 指纹一致 → 隐藏（还在原样躺着）
            #     · 记录在案 + 文件在 + 指纹不同 → 显示（同名新文件/重装后的新文件）
            #   软件清单项(runinfo)是静态库，卸载后路径永久失效，只能靠这条记录兜住。
            if pth and pth in released:
                if not os.path.exists(pth):
                    return True
                fp = released_fp.get(pth)
                if not fp:
                    return True                  # 旧记录没记指纹：按路径过滤
                try:
                    st = os.stat(pth)
                    # 用户在桌面上删掉后重建/改过的同名文件 → 指纹不同，照常显示
                    return (abs(st.st_mtime - float(fp[0])) < 2
                            and st.st_size == int(fp[1]))
                except (OSError, ValueError, TypeError, IndexError):
                    return True
            # ★ 2026-11-09 修「删除的文件没落到桌面」：旧版 _hide_local_item
            #   把实体文件名写进了 hidden_builtins（如「软件|桌面软件|NSIS.lnk」、
            #   「产品.url」「旧的 Firefox 数据」）。这些记录对 local=True 的扫盘项
            #   仍然生效，会把用户想「删除→放回桌面」的文件藏起来：界面里点不到，
            #   看起来就像「删了但文件没回来」。按名称隐藏只允许作用在**无实体
            #   文件的虚拟项**（nn:/url:、内置清单、原程序 runinfo 静态软件表）上。
            if ('%s|%s|%s' % (cat, tab, nm)) not in hidden:
                return False
            p = str(it.get('path', '') or '')
            if p.startswith(('nn:', 'url:')):
                return True
            return (it.get('kind') == 'builtin' or it.get('src') == 'runinfo')

        base = [it for it in base if not _hidden(it)]
        # ★ build430 启动零扫描：图标 = builtin + user_items 静态数据，读一个
        #   25KB JSON < 1ms。绝不在此扫开始菜单 / 桌面 / 收纳库，也绝不逐个
        #   提取系统图标 —— 那正是「启动卡几秒、加载又几秒」的根源。
        #   全新安装没有 user_items.json → 该页 0 条（红线 1）；
        #   老机器原样读，131 条一条不少、文件字节不动（红线 2）。
        if (cat, tab) in self._LOCAL_VIEWS:
            local = [it for it in self._local_items(cat, tab)
                     if not _hidden(it, True)]
            return self._merge_local(base, local)
        if base:
            return base
        return [it for it in self._local_items(cat, tab) if not _hidden(it, True)]

    def _current_items(self):
        """当前内容区条目（主线程用）。

        本机语义 tab（文件/桌面文件 等）扫盘很慢，按 (分类,标签) 缓存，命中则零开销；
        未命中（首次/失效后）才扫盘。缓存失效由桌面监视链路后台触发
        （_schedule_items_rescan → _items_worker），不冻结主线程。
        """
        self._demo_default = False
        cat, tab = self.cat, self.tab
        if (cat, tab) in self._LOCAL_VIEWS:
            with self._items_cache_lock:
                c = self._items_cache.get((cat, tab))
            if c is not None:
                return c
        return self._items_for(cat, tab)

    def _schedule_items_rescan(self, cat=None, tab=None):
        """后台重扫 (cat,tab) 并刷新缓存；若影响当前页，主线程随后重绘（不冻结）。"""
        cat = cat or self.cat
        tab = tab or self.tab
        self._items_rescan_q.put((cat, tab))

    def _items_worker(self):
        """后台条目扫描线程：消费 _items_rescan_q，更新 _items_cache；

        扫的是当前页则经 _items_watch_queue 通知主线程轮询重绘（命中已更新的缓存，
        主线程零开销）。所有本机语义 tab 的扫盘都走这里，主线程永不直接扫盘。
        """
        while not self._items_worker_stop:
            try:
                cat, tab = self._items_rescan_q.get(timeout=0.5)
            except queue.Empty:
                continue
            try:
                items = self._items_for(cat, tab)
            except Exception:
                items = []
            with self._items_cache_lock:
                self._items_cache[(cat, tab)] = items
            if (cat, tab) == (self.cat, self.tab):
                try:
                    self._items_watch_queue.put((cat, tab))
                except Exception:
                    pass

    @staticmethod
    def _merge_local(base, local):
        """用户条目 + 本机扫描结果合并去重（同一个 path 只留用户条目那条）。

        用户条目在前（拖入即置顶可见），本机扫描里与用户条目同 path 的不再重复。
        """
        def _k(it):
            p = (it or {}).get('path') or ''
            return os.path.normcase(os.path.normpath(p)) if p else ''

        seen = set()
        out = []
        for it in list(base) + list(local or []):
            if not isinstance(it, dict):
                continue
            k = _k(it)
            if k:
                if k in seen:
                    continue
                seen.add(k)
            out.append(it)
        return out

    # 无内置数据、需扫描本机真实条目的 tab → items_for_view 的 view 名。
    # ★ build427 根治：唯一真源在 desktop_data.AUTO_SCAN_VIEWS，这里直接引用，
    #   不再各自硬编码。「软件/桌面软件」永不入表（新装空白、只显示手动条目），
    #   app 与 sync_to_entry 共用同一张表，杜绝 425/426 那种「改一处漏一处」。
    #   _sync_rename_view 改名时在本表上换键，不影响真源语义。
    _LOCAL_VIEWS = desktop_data.AUTO_SCAN_VIEWS

    def _local_items(self, cat, tab):
        """本机真实条目：仅用于「本该展示本机内容」却无内置数据的 tab。

        内容区可视网格为 2 列 × 15 行 = 30 格；2026-11-02 起超出部分由滚轮
        滚动查看（wheelEvent + _draw_items(start=)），故扫描上限放宽到 200。
        其它 tab 保持返回空，以维持原程序 逐像素 原样（原程序那些页本身就是空态）。

        ★ 文件夹必须计入（2026-11-01）：本机桌面实测 5 项**全是文件夹、0 个文件**，
        只收文件会让「文件/桌面文件」拿到 0 条目 → 内容区空白、点击/排序/选中全部
        失效（用户报「图标点击无效」的根因之一）。
        """
        view = self._LOCAL_VIEWS.get((cat, tab))
        if view is None:
            return []
        try:
            import desktop_data
            items = desktop_data.items_for_view(
                self._root, view, max_items=200,   # 2026-11-02 放开：超出 30 项走滚轮滚动
                include_dirs=(view in ('桌面文件', '文件夹')))
            if view == '文件夹':      # 该页只要目录
                items = [it for it in items if os.path.isdir(it.get('path') or '')]
            return [dict(x) for x in items]
        except Exception:
            return []

    def _display_items(self):
        """当前内容区显示顺序（排序 + 置顶 + 搜索筛选后，与渲染完全一致）。

        搜索：名称/URL/目标路径 任一包含关键字即命中（不区分大小写）。
        「移动到顶部」= 登记到置顶清单（prefs），只改显示顺序，不动文件时间戳。
        """
        items = paintmod._sort_items(self._items, self._sort_key)
        pinned = prefs.get('pinned', []) or []
        if pinned:
            order = {p: i for i, p in enumerate(pinned)}
            items = sorted(items, key=lambda it: (
                0, order.get(it.get('path'), 0))
                if isinstance(it, dict) and it.get('path') in order else (1, 0))
        # ★ build440：拖拽顺序优先级最高（在 sort/pinned 之后应用）。
        #   用户拖出来的顺序即最终显示序；未列入的新条目按原相对顺序排末尾。
        drag_order = prefs.get(dreord_key(self.cat, self.tab), []) or []
        if drag_order:
            items = dreord_apply(items, drag_order)
        q = (self._search or '').strip().lower()
        if q:
            # ★ build416「一句话搜索」：整句 in 名称 → 剥掉口语词后按关键词
            #   模糊命中（OR）。"帮我找微信" 也能搜到 "微信"。纯关键词输入
            #   parse 后仍是原词，行为与旧版一致（零回归）。
            _kws = _sq_parse(q)['kws']
            items = [it for it in items if _sq_match(it, _kws)]
            # ★ A 方案：全盘结果并进同一张图标网格（不弹浮层）。
            #   这份列表会被 _render 冻结成 _frame_items，绘制与命中天然同源
            #   （build77 教训）。只在结果属于「当前搜索词」时才并入。
            if getattr(self, '_fs_query', '') == q and self._fs_hits:
                have = {os.path.normcase(os.path.normpath(
                    str(it.get('path') or ''))) for it in items
                    if isinstance(it, dict) and it.get('path')}
                extra = []
                for h in self._fs_hits:
                    if not isinstance(h, dict) or not h.get('path'):
                        continue
                    k = os.path.normcase(os.path.normpath(str(h['path'])))
                    if k and k not in have:
                        have.add(k)
                        extra.append(h)
                    if len(extra) >= 12:
                        break
                items = items + extra
        return items

    def _visible_items(self):
        """与当前屏幕帧严格一致的条目顺序（帧提交时冻结）。

        渲染帧是异步产出并缓存的；若鼠标命中侧再实时重算 _display_items()，
        一旦期间条目/置顶/搜索状态变化，索引就会指向别的项（选 A 打开 B）。
        ★ build130：命中绑定帧提交——None=冷渲染提交中，命中按空处理
        （点「空白」绝不误启动图标，离屏实测旧版此处会直接启动 WeGame）。
        """
        fi = getattr(self, '_frame_items', None)
        return fi if fi is not None else []

    def _rdlog(self, msg):
        """渲染诊断日志（仅 NN_RENDER_DEBUG=1 时写文件，避免影响正式用户）。"""
        if os.environ.get('NN_RENDER_DEBUG'):
            try:
                with open(os.path.join(os.getcwd(), '_render_diag.log'), 'a', encoding='utf-8') as f:
                    f.write('[%s] %s\n' % (time.strftime('%H:%M:%S'), msg))
            except Exception:
                pass

    def _cat_order_fp(self):
        """★ 分类/组结构指纹唯一真源：任一结构字段变化都必须让整帧失效。

        2026-11-14 连着几版「左边修好右边坏」的根因就在这里：每加一个
        结构字段都要人肉记得把它塞进渲染 key，漏一个就命中旧整帧缓存，
        表现成「点了没反应 / 要重启才看得见」。先后补过 tab_off、icon、
        private、组顺序，全是同一类。现在把结构快照集中到本函数：
        以后新增任何结构字段，只改这一处，运行时与预热自动同步。

        · name / icon / private / order        分类
        · tabs 顺序 + tab_order 映射           子组（原程序 OrderType 语义）
        组级私有标记仍由 _render_key 的 tab_order 覆盖当前分类；这里刻意
        不再逐组调 is_private（那会每次重绘触发 N 次磁盘读，拖慢界面）。
        """
        out = []
        for c in nn_data.CATS:
            if not isinstance(c, dict):
                continue
            tabs = tuple(c.get('tabs') or ())
            _to = c.get('tab_order')
            to = _to if isinstance(_to, dict) else {}
            out.append((c.get('name'), c.get('icon'), bool(c.get('private')),
                        c.get('order'), tuple(sorted(to.items())), tabs))
        return tuple(out)

    def _build_key(self, cat, tab, skin, scroll, selected, search, search_active,
                   display_mode, items_fp, cat_order=None, tab_order=None,
                   tab_off=0, notes_on=0):
        """渲染状态指纹（与 _render_key 同口径，可指定任意 cat/tab/skin，供预热用）。

        末尾 cat_order / tab_order 为「结构指纹」：分类顺序与当前分类子组顺序
        （含私有标记）。仅当这些结构变化时（左移/右移分组、上移/下移分类、新建/
        删除/重命名组或分类、私有切换）才需重绘——否则渲染缓存命中旧帧，界面表现
        为「点了菜单没反应」（如「左移分组」后标签行纹丝不动）。
        """
        bg = getattr(paintmod, 'SKIN_BG_PATH', None) or getattr(
            paintmod, '_skin_bg_path', None)
        return (cat, tab, self._sort_key, frozenset(selected),
                search, search_active, display_mode, skin, bg, scroll,
                self.width(), self.height(),
                tuple(prefs.get('pinned', []) or []),
                tuple(prefs.get(dreord_key(cat, tab), []) or []),  # build440 拖拽顺序
                items_fp, cat_order, tab_order, tab_off, notes_on)

    def _render_key(self):
        """渲染状态指纹：任一变化都需重绘，否则命中缓存瞬时返回。

        末尾两份「结构指纹」是本次修复关键：分类顺序（cat_order）决定左侧栏图标
        排布，当前分类子组顺序（tab_order，含私有标记）决定标签行排布。draw_window
        直接依据 nn_data.tabs_of(cat) 实时绘制标签行——若只因「左移/右移分组」调整了
        cat['tabs'] 顺序而 cat/tab/skin/items 都没变，原 key 会与旧帧完全相同，导致
        _render 命中旧缓存、屏幕不刷新，表现成「点菜单向左移动无效」。把顺序纳入 key
        后，任何结构重排都会让 key 失效并触发真实重绘。
        """
        cat_order = self._cat_order_fp()
        try:
            tab_order = tuple((t, bool(nn_data.is_private(self.cat, t)))
                             for t in nn_data.tabs_of(self.cat))
        except Exception:
            tab_order = ()
        # ★ 2026-11-14 修复「新建公共组后 ◄► 点了不动」：标签条滚动档位
        #   （paint._TAB_SCROLL）原先不在渲染指纹里。点箭头只改了档位、
        #   cat/tab/结构全没变 → _render() 命中旧帧缓存直接 return，屏幕纹丝
        #   不动。把当前档位并进 key；预热 key 用默认 0，与档位 0 的帧仍匹配。
        try:
            tab_off = paintmod.tab_offset(self.cat, self.tab)
        except Exception:
            tab_off = 0
        return self._build_key(self.cat, self.tab, paintmod.SKIN_INDEX,
                               self._scroll, self._selected, self._search,
                               self._search_active, self._display_mode,
                               self._items_fingerprint(), cat_order, tab_order,
                               tab_off, int(bool(self._notes_plus_blocked())))

    def _items_fingerprint(self):
        """当前条目指纹：名称/时间/路径。桌面新增、删除、改名都会变。"""
        out = []
        for it in (self._items or [])[:200]:
            if isinstance(it, dict):
                out.append((it.get('name') or '',
                            round(float(it.get('mtime') or 0), 1),
                            it.get('path') or ''))
        return tuple(out)

    # ---------- 后台渲染（不冻结 UI） ----------
    def _safe_render(self, params):
        """在渲染锁内调用绘制管线（同步/异步共用，杜绝跨线程踩共享缓存）。"""
        with self._render_lock:
            return paintmod.draw_window(**params)

    def _enqueue_render(self, key):
        """把当前状态投到后台渲染线程；成功返回 True，失败（线程不可用）返回 False。"""
        t = getattr(self, '_render_thread', None)
        if t is None or not t.is_alive():
            return False
        try:
            # ★ 2026-11-09 交互卡顿：连续滚轮/输入会产生一串不同的 key，旧版
            #   全部排队，后台线程串行画完才轮到最新一帧（offscreen 实测滚轮
            #   两格等 1.5s）。状态已经变了，排队中的旧帧贴不上来也没人看 ——
            #   入队前直接丢弃，只留最新一次请求。
            while True:
                try:
                    stale, _ = self._render_hi.get_nowait()
                except queue.Empty:
                    break
                self._render_inflight.discard(stale)
            # 还在排队的低优预热帧也丢弃：用户这一帧优先，预热可以稍后重排。
            while True:
                try:
                    self._render_lo.get_nowait()
                except queue.Empty:
                    break
            # 与 _render_now 同口径：绘制用当前状态的可见列表（现算，禁止 paint
            # 二次排序）。★ build130：不能读 _visible_items()——冷渲染窗口期
            # _frame_items 已被 _render 清空，读它会把空列表交给后台线程渲染。
            params = dict(tab=self.tab, cat=self.cat, skin=paintmod.SKIN_INDEX,
                         sort_key=None, selected=set(self._selected),
                         items=(None if getattr(self, '_demo_default', False)
                                else self._display_items()),
                         display_mode=self._display_mode, search_text=self._search,
                         search_active=self._search_active, scroll=self._scroll,
                         size=(self.width(), self.height()),
                         # build379：便签面板在场 → 底图标签行右端绿+ 不画
                         hide_tab_plus=bool(self._notes_plus_blocked()),
                         # build411：便签在场 → 侧栏高亮卡画到「便签」按钮，
                         # 不再留在底图分类（否则「图片高亮 + 便签内容」混淆）
                         sel_override=('便签' if self._notes_plus_blocked()
                                       else None))
            self._render_hi.put((key, params))
            try:
                t.wake()                     # 立刻叫醒后台线程处理用户帧
            except Exception:
                pass
            return True
        except Exception:
            return False

    def _poll_render_results(self):
        """主线程轮询后台渲染结果（Qt 安全：QPixmap 只在主线程构造）。

        ★ 第 41 轮：每 tick 最多消化 2 个结果。预热批量回传时若一次 while
          到底，主线程会连续解码 20+ 张整窗 PNG（每张 5~8ms，首张 72ms），
          表现为加载期一顿一顿；剩余结果留到下一个 16ms tick，肉眼无差。
        """
        try:
            budget = 2
            while budget > 0:
                key, png = self._render_results.get_nowait()
                budget -= 1
                self._render_inflight.discard(key)
                pm = QPixmap()
                if not pm.loadFromData(png):
                    continue
                self._render_cache[key] = pm
                if self._render_key() == key:      # 状态已变 → 仅缓存不贴，避免错帧
                    self._pix = pm
                    # ★ build130：新帧此刻才上屏，命中列表同一时刻才切换
                    # （key 相同 ⇒ 状态相同 ⇒ 现算列表与帧内容同源）。
                    self._frame_items = list(self._display_items())
                    # ★ 2026-11-06 启动提速真因：旧代码走 _qpix_to_pil(pm)
                    #   （QPixmap.save(Python BytesIO) 必抛 TypeError 被吞），
                    #   导致「上次整帧」缓存永远写不出来 → 每次启动都要冷渲染
                    #   1.8s 占位图。后台线程本来就已产出 PNG 字节，直接落盘，
                    #   主线程零编码开销、零异常。
                    try:
                        self._save_boot_frame(None, png_bytes=png)
                    except Exception:
                        pass
                    self.update()
        except queue.Empty:
            pass
        # 后台条目扫描完成 → 若影响当前页，重绘（命中已更新的缓存，主线程零开销）
        try:
            while True:
                ctab = self._items_watch_queue.get_nowait()
                if ctab == (self.cat, self.tab):
                    self._render()
        except queue.Empty:
            pass

    def _qpix_to_pil(self, pm):
        """QPixmap → PIL（保留给诊断/兜底用，启动主链路已不走这里）。

        ★ QPixmap.save() 只接受文件路径或 QBuffer/QIODevice，**不接受 Python
          io.BytesIO**；旧实现直接抛 TypeError 并被上层吞掉，害得首屏缓存
          永远写不出来。真要用必须走 QBuffer + QByteArray。
        """
        from PyQt5.QtCore import QBuffer, QByteArray
        ba = QByteArray()
        buf = QBuffer(ba)
        buf.open(QBuffer.WriteOnly)
        pm.save(buf, 'PNG')
        buf.close()
        return Image.open(io.BytesIO(bytes(ba))).convert('RGBA')

    def _prewarm_key(self, cat, tab, skin):
        """预热用的渲染 key（空内容态），需与 _render 实际计算的 key 完全一致。"""
        cat_order = self._cat_order_fp()
        try:
            tab_order = tuple((t, bool(nn_data.is_private(cat, t)))
                             for t in nn_data.tabs_of(cat))
        except Exception:
            tab_order = ()
        return self._build_key(cat, tab, skin, 0, set(), '', False,
                              self._display_mode, (), cat_order, tab_order)

    def _render(self):
        """纯主线程渲染当前状态。命中缓存→瞬时复用（解决菜单切换慢）；未命中→
        先显占位图，再用 QTimer.singleShot 在事件循环里同步出图并提交。

        无子线程、无跨线程信号、无导入顺序陷阱——这是修复「白板」的关键：渲染结果
        自始至终在主线程产生并提交，永远能回到主窗。

        冷渲染（首屏/切换未命中缓存）会在主线程同步执行，耗时约 1~1.5s（皮肤帧合成），
        期间 UI 短暂冻结。已用 _render_cache 把重复渲染降到最低：仅首次与切换未命中时才
        冷渲染，预热(_prewarm_run)会把常用皮肤/分类提前算入缓存。"""
        # ★ build418：所有写 _search 的路径（_on_search_text / inputMethodEvent /
        #   keyPressEvent 的空格键、退格）最终都汇到这里。此前 build417 只修了前两个
        #   入口，数字/英文态按空格走 keyPressEvent 的 `self._search += t` 绕过修复，
        #   「139 」的尾空格就留在自绘光标前、要按退格才消。这里做全局兜底：任何
        #   尾随空格一律剥掉并同步回输入框；中间空格（多词查询）不动。
        _sq_norm = (self._search or '').rstrip()
        if _sq_norm != self._search:
            self._search = _sq_norm
            self._sync_search_text(_sq_norm)
        self._items = self._current_items()
        self._clamp_scroll()
        key = self._render_key()
        if key in self._render_cache:            # 同状态：直接复用（解决菜单切换慢）
            # ★ build130：缓存帧即将上屏，命中列表此刻才切换到该帧的列表。
            self._frame_items = list(self._display_items())
            self._pix = self._render_cache[key]
            self.update()
            return
        # 未命中缓存（冷渲染）：屏幕此刻仍停在旧帧/占位帧上。
        # ★ build130 修「点空白启动图标」：旧版在这里就把 _frame_items 换成
        #   新列表，冷渲染 1~1.5s 内视觉还是旧帧/占位帧、命中却已是新分类，
        #   用户点“空白”＝点图标，单击打开模式直接启动（离屏实测启动 WeGame）。
        #   窗口期内命中一律为空（点了无反应，好过误启动）；新帧提交时才切换。
        # ★ _frame_items 语义：None=帧提交中（命中按空处理）；list=与屏帧同源。
        self._frame_items = None
        # 立即给一帧占位，避免首屏空白（白板）
        if self._pix is None:
            self._pix = self._placeholder_pix()
            self.update()
        # 已在飞行中（同 key 的渲染已调度未提交），不再重复调度（避免重复冷渲染卡顿）
        if key in self._render_inflight:
            return
        # 优先后台线程渲染（不冻结 UI）；线程不可用则回退主线程同步（原行为）
        if self._enqueue_render(key):
            self._render_inflight.add(key)
            return
        QTimer.singleShot(0, lambda: self._render_now(key))

    def _render_now(self, key):
        """在主线程同步完成渲染并提交到主窗。无跨线程、无导入顺序陷阱。"""
        self._render_inflight.discard(key)
        # 若状态在此期间又变了，key 已失效，跳过（避免贴旧帧）
        if self._render_key() != key:
            return
        try:
            self._rdlog('render_now enter key=%r size=%r' % (key, (self.width(), self.height())))
            # items 已按 排序 + 置顶 + 搜索 定稿；sort_key 必须传 None，
            # 否则 paint 会二次排序把置顶项重新打散。
            params = dict(tab=self.tab, cat=self.cat, skin=paintmod.SKIN_INDEX,
                         sort_key=None, selected=set(self._selected),
                         items=(None if getattr(self, '_demo_default', False)
                                else self._display_items()),
                         display_mode=self._display_mode, search_text=self._search,
                         search_active=self._search_active, scroll=self._scroll,
                         size=(self.width(), self.height()),
                         # build379：便签面板在场 → 底图标签行右端绿+ 不画
                         hide_tab_plus=bool(self._notes_plus_blocked()),
                         # build411：侧栏高亮跟随便签按钮（见上）
                         sel_override=('便签' if self._notes_plus_blocked()
                                       else None))
            img = self._safe_render(params)
            self._rdlog('render_now ok img=%dx%d' % img.size)
        except Exception:
            import traceback
            self._rdlog('render_now EXC:\n' + traceback.format_exc())
            return
        # ★ build130：新帧在此刻才上屏，命中列表同一时刻才切换（绘制/命中同源）
        self._frame_items = list(self._display_items())
        qimg = img.convert('RGBA')
        iw, ih = img.size
        qimage = QImage(qimg.tobytes(), iw, ih, QImage.Format_RGBA8888)
        self._pix = QPixmap.fromImage(qimage)   # fromImage 深拷贝数据，pix 自持
        self._render_cache[key] = self._pix
        if len(self._render_cache) > 64:        # 简单淘汰，防无限增长
            keep = list(self._render_cache)[-32:]
            self._render_cache = {k: self._render_cache[k] for k in keep}
        self._save_boot_frame(img)              # 供下次启动秒出界面（异步写盘）
        self.update()

    def _placeholder_pix(self):
        """占位首屏：优先贴「用户上次整帧」，绝不闪默认皮肤（build406）。

        ★ 2026-12-07 用户「启动非要先加载这个界面后才能启动用户的设置皮肤」：
          _boot_frame() 只要 exe 版本段 / 窗口尺寸 / 条目名任一变化就作废，
          旧实现随即贴 assets_real/boot_frame_default.png —— 那是**默认皮肤**
          的浅蓝空态帧（云朵＋「拖入或右键添加图标」），于是每次升级或改窗口
          尺寸都先闪一下默认界面，再冷渲染 1~3s 才切回用户自己的皮肤。
          修法：缓存失效时仍贴 last_frame.png（用户皮肤、用户自己的界面），
          按当前窗口尺寸缩放。它只用于「首屏一瞬间」，不登记进
          _render_cache（_boot_pm 为 None 时不会登记），后台仍会用新代码
          冷渲染并替换，不存在「改了代码重启看到旧画面」。只有首次运行、
          连缓存都没有时，才退化到随包默认静态帧 / 纯色。
        """
        W, H = self.width(), self.height()
        # 1) 用户上次的整帧（皮肤/分类/标签都对，只是代码或尺寸旧了）。
        #   ★ 2026-12-24：必须优先于随包静态帧。此前春节皮肤分支排在前面并
        #   直接 return，换 exe 导致 _boot_frame() 作废时第一帧贴的是
        #   14_boot.png（空态、分类「常用」、无图标），1~3s 冷渲染后才跳到
        #   用户真实界面 —— 观感就是「第一帧很丑/变扭」。皮肤校验通过后，
        #   用户真实整帧永远比任何静态帧更接近真机界面。
        #    sync_to_entry 升级时会把 last_frame.png「隔离」成
        #    last_frame.png.bak_syncentry_<ts>（rename 保留，不是删除）——
        #    那一帧同样是用户皮肤，按 mtime 取最新一份补上，保证每次升级
        #    后第一次启动也不会闪默认皮肤帧。
        try:
            import glob as _glob
            png, _ = self._boot_paths()
            _d = os.path.dirname(png)
            _cur_skin = str(getattr(self, '_skin', ''))
            _cands = [os.path.join(_d, self.BOOT_PNG), png] + sorted(
                _glob.glob(os.path.join(_d, 'last_frame.png.bak_*')),
                key=lambda p: os.path.getmtime(p), reverse=True)[:4]
            _seen = set()
            for _p in _cands:
                if _p in _seen:
                    continue
                _seen.add(_p)
                # ★ 2026-12-15：占位帧也必须校验皮肤。测试/便携副本（不同
                #   数据目录）与本机共享 %LOCALAPPDATA% 缓存，曾把默认皮肤
                #   空态帧写进 last_frame*.png；启动时若不看 key 就贴上，
                #   第一帧又变成默认皮肤、收纳为空。key 的皮肤段与当前不符
                #   就跳过该候选。
                _kf = os.path.splitext(_p)[0] + '.txt'
                try:
                    if os.path.isfile(_kf):
                        _seg = open(_kf, encoding='utf-8').read().strip().split('|')
                        if len(_seg) >= 3:
                            if _seg[2] != _cur_skin:
                                continue
                            # 非主文件（按尺寸缓存）还要求分类/标签一致，
                            # 否则可能是旧窗口尺寸下的空态/别的分类帧。
                            if (_p != os.path.join(_d, self.BOOT_PNG)
                                    and (_seg[0], _seg[1]) != (self.cat, self.tab)):
                                continue
                except Exception:
                    pass
                pm = QPixmap(_p)
                if pm.isNull():
                    continue
                if (pm.width(), pm.height()) != (W, H):
                    pm = pm.scaled(W, H, Qt.IgnoreAspectRatio,
                                   Qt.SmoothTransformation)
                self._rdlog('boot: placeholder = user frame %s' %
                            os.path.basename(_p))
                return pm
        except Exception:
            pass
        # 2) 春节皮肤静态兜底：连用户整帧都没有/皮肤不符时才用
        try:
            import json as _json
            with open(brand.data_path('skin.json'), encoding='utf-8') as _f:
                _is_spring = int(_json.load(_f).get('index', 0)) == 14
            if _is_spring:
                import spring_skin_asset
                _fr = (spring_skin_asset.boot_frame()
                       or spring_skin_asset.frame())
                if _fr and os.path.isfile(_fr):
                    pm = QPixmap(_fr)
                    if not pm.isNull():
                        if (pm.width(), pm.height()) != (W, H):
                            pm = pm.scaled(W, H, Qt.IgnoreAspectRatio,
                                           Qt.SmoothTransformation)
                        self._rdlog('boot: placeholder = spring festival frame')
                        return pm
        except Exception:
            pass
        # 3) 首次运行：随包默认静态帧（此时本来就没有用户皮肤可贴）
        try:
            pm = QPixmap(os.path.join(HERE, 'assets_real',
                                      'boot_frame_default.png'))
            if not pm.isNull():
                if (pm.width(), pm.height()) != (W, H):
                    pm = pm.scaled(W, H, Qt.IgnoreAspectRatio,
                                   Qt.SmoothTransformation)
                return pm
        except Exception:
            pass
        pm = QPixmap(W, H)
        pm.fill(QColor(230, 244, 253))
        return pm

    # ---------- 首屏贴「上次整帧」PNG（2026-11-03 启动提速） ----------
    # 背景：窗口 0.6s 就能上屏，但真实首帧要走一遍冷渲染（皮肤合成 + 字体 + 图标），
    # 那段时间用户看到的是纯色占位块 —— 观感上就是「启动慢」。这里把上次退出前
    # 的整帧存成 PNG，启动时直接贴，上屏即有完整界面，随后的真实渲染无感替换。
    BOOT_PNG = 'last_frame.png'
    BOOT_KEY = 'last_frame.txt'

    def _boot_state(self):
        """启动后的初始展示状态（与 __init__ 里 cat/tab 的取值完全一致）。"""
        c = nn_data.CATS[nn_data.DEFAULT_CAT]['name']
        return c, nn_data.tabs_of(c)[0]

    def _boot_paths(self, for_write=False):
        """首屏帧存放位置：与图标缓存同目录（%LOCALAPPDATA%\\DesktopManager\\cache）。

        不放程序目录：那属于「程序文件」，而这是可随时删除的缓存；放一起也便于
        将来「清理缓存」一类的维护动作统一处理。

        ★ 2026-11-09 启动模拟实测：整帧按**窗口尺寸**分别缓存。旧版只有单文件
          last_frame.png，用户只要拖过窗口（真实数据 255x823，默认 255x796），
          下次启动就 SIZE MISMATCH → 白等一次 972ms 的后台冷渲染，观感就是
          「启动后一直卡在加载」。写盘时另外更新主文件，供 run.py 首屏闪窗用。
        """
        base = os.path.join(
            os.environ.get('LOCALAPPDATA') or os.path.expanduser('~'),
            'DesktopManager', 'cache')
        try:
            os.makedirs(base, exist_ok=True)
        except Exception:
            base = brand.DATA_DIR
        w, h = self.width(), self.height()
        sized = (os.path.join(base, 'last_frame_%dx%d.png' % (w, h)),
                 os.path.join(base, 'last_frame_%dx%d.txt' % (w, h)))
        if for_write or (os.path.isfile(sized[0]) and os.path.isfile(sized[1])):
            return sized
        return (os.path.join(base, self.BOOT_PNG),
                os.path.join(base, self.BOOT_KEY))

    def _frame_key(self):
        """整帧指纹：皮肤/壁纸/尺寸/显示方式/页面/条目名称，任一变化即失效。

        ★ 2026-11-07 第 12 轮「每次启动要三秒才显示自定义设置」根因修复：
        旧口径把 `_items_fingerprint()`（含每个条目的 mtime 与路径）算进指纹，
        而桌面快捷方式的 mtime 会被系统/浏览器/游戏平台频繁改写 —— 于是
        几乎每次启动 items_fp 都不同，`_boot_frame()` 必然 KEY MISMATCH，
        退回静态默认帧（浅色空态 + 默认标签顺序），再冷渲染约 3s 才切回
        用户自己的皮肤与图标。首屏帧只需要「页面结构正确」，条目改名/增删
        仍会让名称列表变化而失效，不会贴错帧。
        """
        bg = getattr(paintmod, 'SKIN_BG_PATH', None) or getattr(
            paintmod, '_skin_bg_path', None) or ''
        # 注意：不能用内置 hash()——str 的哈希每个进程随机加盐，跨次启动必然对不上。
        # hashlib 已提到模块顶层（函数级 import 在冷启动关键路径上要 ~0.43s）。
        names = tuple((it.get('name') or '') for it in (self._items or [])[:200])
        fp = hashlib.md5(repr(names).encode('utf-8')).hexdigest()
        # ★ build248（2026-11-25 用户怒斥「改一小时重启看到的还是旧画面」）：
        #   真凶＝这张落盘的首屏整帧 PNG 缓存。旧 key 只有 分类/标签/皮肤/
        #   壁纸/尺寸/显示方式/条目名，全是页面数据、**不含代码/exe 版本**。
        #   于是每次升级 exe 后重启，只要页面没变就 key 匹配 → 直接贴旧 PNG，
        #   我改的渲染代码根本没被调用！用户连续四轮「改了看不到」由此而来。
        #   加入 exe 的 (size,mtime_ns) 作为末段：每次发版 exe 换新 → key 必变
        #   → 旧帧作废 → 强制走新代码冷渲染一次，之后再正常缓存。
        try:
            _exe = sys.executable
            _st = os.stat(_exe)
            exe_fp = '%d-%d' % (_st.st_size, _st.st_mtime_ns)
        except Exception:
            exe_fp = 'na'
        return '%s|%s|%s|%s|%dx%d|%s|%s|%s|%d' % (
            self.cat, self.tab, paintmod.SKIN_INDEX, bg,
            self.width(), self.height(), self._display_mode, fp, exe_fp,
            int(bool(self._notes_plus_blocked())))

    def _boot_frame(self):
        """读上次的整帧 PNG 作为首屏；任何一项对不上就返回 None（走占位块）。

        ★ 2026-11-09 启动模拟：尺寸一变就整帧作废，会白等一次 972ms 后台冷渲染。
          现允许「只有窗口高度不同」时把缓存帧缩放贴上来（_boot_frame_approx），
          用户先看到完整界面，后台随后无感重画精确帧；尺寸完全一致才登记进
          _render_cache（零冷渲染）。
        """
        self._boot_frame_approx = False
        try:
            png, keyf = self._boot_paths()
            if not (os.path.isfile(png) and os.path.isfile(keyf)):
                self._rdlog('boot: NO FILE png=%s keyf=%s' % (os.path.isfile(png), os.path.isfile(keyf)))
                return None
            with open(keyf, encoding='utf-8') as fp:
                saved = fp.read().strip()
            cur = self._frame_key()
            if saved != cur:
                # ★ build248：exe 版本段（末段）不同 = 代码升级了，旧帧作废，
                #   必须走新代码重渲染。绝不能落进下面的 legacy 沿用分支——
                #   否则「改了代码重启还是旧画面」（用户怒斥四轮的真凶）。
                #   旧 key 8 段无版本段；新 key 9 段。段数不同或版本段不同
                #   都直接返回 None，强制冷渲染一次（之后会写回新 key）。
                sp, cp = saved.split('|'), cur.split('|')
                # 版本段是末段（当前 8 段 key 的 index 7），格式 "size-mtime_ns"。
                # 旧 7 段 key 末段是 32 位 md5(fp)，无版本段 → 段数不同即作废。
                # 段数相同则仅比对版本段：版本不同（exe 换了）→ 作废；
                # 版本相同但其它段不同（如仅窗口高度变）→ 走下面的既有兼容逻辑。
                # ★ 2026-12-07：版本段固定在 index7（末段是 notes_plus 开关），
                #   旧代码写 sp[-1] 比的是便签开关 → 升级后旧帧照样命中，
                #   冷启动先闪旧界面。改为显式 index7，与闪窗 boot_cache_valid 同口径。
                _exe_ver_changed = (len(sp) != len(cp)) or (
                    len(cp) >= 8 and sp[7] != cp[7])
                if _exe_ver_changed:
                    self._rdlog('boot: EXE-VERSION CHANGED saved=%r cur=%r' % (saved, cur))
                    return None
                # 旧版 key 末段是含 mtime 的条目指纹；只要前 6 段（分类/标签/
                # 皮肤/壁纸/尺寸/显示方式）一致，这张帧就是正确的首屏画面。
                # 直接沿用并用新口径重写 key 文件，避免升级后白等一次冷渲染。
                hs, hc = saved.split('|')[:6], cur.split('|')[:6]
                if hs != hc:
                    size_only = (len(hs) >= 6 and len(hc) >= 6
                                 and hs[:4] == hc[:4] and hs[5:] == hc[5:])
                    if not size_only:
                        self._rdlog('boot: KEY MISMATCH saved=%r cur=%r' % (saved, cur))
                        return None
                    # 只有尺寸段不同：帧内容仍对，按当前高度缩放复用
                    self._boot_frame_approx = True
                    self._rdlog('boot: SIZE-ONLY REUSE saved=%r cur=%r' % (saved, cur))
                else:
                    self._rdlog('boot: LEGACY KEY UPGRADE saved=%r cur=%r' % (saved, cur))
                    try:
                        with open(keyf, 'w', encoding='utf-8') as fp:
                            fp.write(cur)
                    except Exception:
                        pass
            pm = QPixmap(png)
            if pm.isNull():
                self._rdlog('boot: QPixmap NULL')
                return None
            w, h = self.width(), self.height()
            if (pm.width(), pm.height()) != (w, h):
                if (self._boot_frame_approx and pm.width() == w
                        and 0 < abs(pm.height() - h) <= 96):
                    ow, oh = pm.width(), pm.height()
                    pm = pm.scaled(w, h, Qt.IgnoreAspectRatio,
                                   Qt.SmoothTransformation)
                    self._rdlog('boot: APPROX %dx%d -> %dx%d' % (ow, oh, w, h))
                else:
                    self._rdlog('boot: SIZE MISMATCH pm=%dx%d win=%dx%d' % (
                        pm.width(), pm.height(), w, h))
                    return None
            self._rdlog('boot: OK %dx%d' % (pm.width(), pm.height()))
            return pm
        except Exception as e:
            self._rdlog('boot: EXC %r' % (e,))
            return None

    def _save_boot_frame(self, img, png_bytes=None):
        """把当前整帧异步落盘，供下次启动直接贴图（启动提速的关键缓存）。

        img       : PIL 图（同步渲染回退路径用）
        png_bytes : 后台渲染线程已编码好的 PNG 字节（主路径，零重编码）
        只缓存「启动后第一眼」那一页；写盘在后台线程做，同一指纹 1.5s 内不重复写。
        """
        if (self.cat, self.tab) != self._boot_state():
            return
        # ★ 2026-12-15：测试/便携副本短时启动一律不写首屏缓存，避免覆盖
        #   本机真实用户的 last_frame.png（曾导致重启第一帧变默认皮肤空态）。
        if os.environ.get('YLAN_NO_BOOT_CACHE') == '1':
            return
        # ★ 第 41 轮：只写「干净默认态」整帧。滚动/选中/搜索态的帧贴到下次
        #   启动（默认态）就是错帧，还白写一次 ~140KB；配合 _boot_frame 把
        #   命中帧登记进渲染缓存，二者状态口径严格一致。
        try:
            if (self._scroll or self._selected or self._search
                    or self._search_active):
                return
        except Exception:
            pass
        try:
            key = self._frame_key()
        except Exception:
            return
        now = time.time()
        if key == self._boot_saved_key and now - self._boot_saved_t < 1.5:
            return
        self._boot_saved_key, self._boot_saved_t = key, now
        try:
            png, keyf = self._boot_paths(for_write=True)
        except Exception:
            return

        # ★ build258：run.py / native_splash 启动闪窗读的就是这张 PNG。以前
        #   它不含会员卡片（卡片是原生子控件，渲染帧里没有），于是双击后先
        #   看到空一块，主窗上屏才「贴」上卡片。这里在写盘时用同一套绘制
        #   把卡片合成进去：启动第一眼就是完整画面。卡片 PNG 由 GUI 线程
        #   生成 bytes，后台线程只做 PIL 合成，不碰 QPainter。
        badge = self._member_badge_png()
        r = MEMBER_ENTRY_RECT
        # ★ 2026-12-07 用户「怎么还是这个界面」：启动闪窗贴的是这张 PNG，而便签
        #   面板是 Qt 子控件、不进底图整帧 → 闪窗阶段永远是「软件分类」画面，
        #   主窗上屏后才补面板。和会员卡片同一套办法：写盘时把面板 grab 下来
        #   合成进帧，闪窗第一眼就是用户上次的界面。grab 必须在 GUI 线程做，
        #   后台线程只做 PIL 合成。
        panel_png = None
        panel_rect = None
        try:
            _np = getattr(self, '_notes_inline', None)
            if _np is not None and _np.isVisible():
                _pm = _np.grab()
                if not _pm.isNull() and _pm.width() > 20 and _pm.height() > 20:
                    from PyQt5.QtCore import QBuffer
                    _buf = QBuffer()
                    _buf.open(QBuffer.WriteOnly)
                    _pm.save(_buf, 'PNG')
                    panel_png = bytes(_buf.data())
                    panel_rect = self._notes_content_rect()
        except Exception:
            panel_png = None

        def work():
            try:
                os.makedirs(os.path.dirname(png), exist_ok=True)
                tmp = '%s.tmp%d' % (png, os.getpid())
                if badge is None and panel_png is None and png_bytes is not None:
                    with open(tmp, 'wb') as fp:
                        fp.write(png_bytes)
                else:
                    frame = (Image.open(io.BytesIO(png_bytes)).convert('RGBA')
                             if png_bytes is not None else img.convert('RGBA'))
                    if (badge and frame.width >= r.x() + r.width()
                            and frame.height >= r.y() + r.height()):
                        card = Image.open(io.BytesIO(badge)).convert('RGBA')
                        frame.alpha_composite(card, (r.x(), r.y()))
                    if (panel_png and panel_rect is not None
                            and frame.width >= panel_rect.x() + panel_rect.width()
                            and frame.height >= panel_rect.y() + panel_rect.height()):
                        pnl = Image.open(io.BytesIO(panel_png)).convert('RGBA')
                        frame.alpha_composite(pnl, (panel_rect.x(),
                                                    panel_rect.y()))
                    frame.convert('RGB').save(tmp, 'PNG', compress_level=1)
                os.replace(tmp, png)
                tmp2 = '%s.tmp%d' % (keyf, os.getpid())
                with open(tmp2, 'w', encoding='utf-8') as fp:
                    fp.write(key)
                os.replace(tmp2, keyf)
                # 主文件副本：run.py 的启动闪窗仍读 last_frame.png / .txt。
                # 始终同步成「最近一次渲染」，换尺寸时闪窗也有完整界面可贴。
                main_png = os.path.join(os.path.dirname(png), self.BOOT_PNG)
                main_key = os.path.join(os.path.dirname(keyf), self.BOOT_KEY)
                try:
                    shutil.copy2(png, main_png)
                    shutil.copy2(keyf, main_key)
                except OSError:
                    pass
            except Exception:
                pass

        import threading
        threading.Thread(target=work, daemon=True).start()

    # ---------- 内容区命中 ----------
    def _clamp_scroll(self):
        """滚动位置夹紧：条目增删/搜索/切分类后防止越界（可见行数随窗口高度）。"""
        cols = paintmod.content_cols(self.width())
        vis = ((self.height() - 41 - 130) // 41) * cols
        n = len(self._visible_items())
        self._scroll = max(0, min(self._scroll, max(0, (n - vis + 1) // cols)))

    def wheelEvent(self, e):
        """内容区滚轮滚动（2026-11-02）：条目超过可见项数时 1 行(2 项)/格滚动。
        2026-11-02 resize：可见行数随窗口高度、内容区下界=H-41。"""
        try:
            pos = e.pos()
        except Exception:
            pos = None
        vis = (self.height() - 41 - 130) // 41
        cols = paintmod.content_cols(self.width())
        if pos is not None and pos.x() >= 34 and 130 <= pos.y() < self.height() - 41:
            n = len(self._visible_items())
            if n > vis * cols:
                d = e.angleDelta().y()
                self._scroll = max(0, min(
                    self._scroll + (-1 if d > 0 else 1),
                    (n - vis * cols + 1) // cols))
                self._render()
                return
        super().wheelEvent(e)

    def _content_index_at(self, x, y):
        """把内容区坐标映射到条目序号；命中行内（去掉右侧留白）返回 index，否则 None。
        几何与 paint._draw_items 一致（原程序实测 x0=37,y0=130,cw=108,行距41）。
        2026-11-02：加滚动偏移（1 行=cols 项）。
        2026-11-06：列数随窗口宽度增加（paint.content_cols，原程序拉宽后把条目
        并进同一行），默认 255 宽仍是 2 列、命中逐点不变。"""
        x0, y0, cw, ch = (paintmod.CONTENT_X0, paintmod.CONTENT_Y0,
                          paintmod.CONTENT_CW, paintmod.CONTENT_CH)
        cols = paintmod.content_cols(self.width())
        if x < x0 or y < y0:
            return None
        # ★ build107：内容区下界与 footer_hit_key 的门控同一份常量。
        # 旧版只判 y>=130 没有上界，底栏带（含拉高窗口后多出的图标行）
        # 既被底栏判定抢、又会被这里算成条目 → 点 A 开 B。
        if y >= self.height() - paintmod.FOOTER_BAR_H:
            return None
        c = (x - x0) // cw
        r = (y - y0) // ch
        if c < 0 or c >= cols or r < 0:
            return None
        # 默认 255 宽：第 2 列文字延伸到 W-10，命中范围跟着放宽（旧行为）。
        # 拉宽后每列独立截断，命中一律限在本列内，与 paint._draw_items 一致。
        if self.width() > 255:
            cell_w = cw - 8
        else:
            cell_w = (cw - 8 if c < cols - 1
                      else max(cw - 8, self.width() - 10 - (x0 + c * cw)))
        if (x - x0) - c * cw > cell_w:
            return None
        idx = r * cols + c + self._scroll * cols
        disp = self._visible_items()
        if 0 <= idx < len(disp):
            return idx
        return None

    # ---------- 图标多选（build233）：框选 / Shift 连选 / 反选 ----------
    def _in_content_area(self, pos):
        """能否作为框选起点：内容带内、避开左栏分类图标 / 标签行 / 底栏。
        与 _on_click 的 ``y > 130`` 同一口径。"""
        return (paintmod.CONTENT_Y0 < pos.y()
                < self.height() - paintmod.FOOTER_BAR_H
                and pos.x() > 34)

    def _clear_rubber(self):
        """清掉框选临时态（按下 / 松手 / 右键 / 缩放都调），幂等。"""
        self._rubber_origin = None
        self._rubber_cur = None
        self._rubber_active = False
        self._rubber_additive = False

    def _clear_drag(self):
        """清掉拖拽临时态（按下 / 松手 / 右键 / 缩放都调），幂等。"""
        self._drag_item = None
        self._drag_idx = None
        self._drag_origin = None
        self._drag_active = False
        self._drag_moving = None
        self._drop_idx = None
        self._drop_after = False

    def _finish_rubber(self, end):
        """框选松手：矩形与可见格子求交 → 并入选中集。

        ★ 格子几何与 _content_index_at / paint._draw_items 同源（集中到
          multi_select.cell_rects），全盘搜索结果由 select_path 排除。
        """
        a = getattr(self, '_rubber_origin', None)
        if a is None:
            return
        b = end if end is not None else a
        x0, y0 = self._to_std(a.x(), a.y())
        x1, y1 = self._to_std(b.x(), b.y())
        rect = msel.norm_rect((x0, y0), (x1, y1))
        disp = self._visible_items()
        if not disp:
            # 帧提交窗口期 _frame_items=None：框选是显式手势，按实时数据兜底，
            # 只按 path 选中、不启动任何东西，不会触发「点空白误开」。
            disp = self._display_items()
        cells = msel.cell_rects(
            len(disp), paintmod.content_cols(self.width()), self._scroll,
            paintmod.CONTENT_X0, paintmod.CONTENT_Y0,
            paintmod.CONTENT_CW, paintmod.CONTENT_CH,
            self.width(), self.height() - paintmod.FOOTER_BAR_H)
        self._selected = msel.select_by_rect(
            rect, cells, disp, self._selected,
            getattr(self, '_rubber_additive', False)
            or msel.additive_default())
        self._sel_anchor = None
        self._render()
        self._toast_msg('已选 %d 项' % len(self._selected))

    def _finish_drag(self):
        """build440 拖拽松手：把选中项插到落点目标前/后，按 (cat,tab) 持久化。

        ★ 顺序源 = 当前显示序列（_frame_items，帧/命中同源），先把 moving 抽出，
          再插到 target 前/后；target 若在 moving 内（拖到自己身上）→ 不动。
        ★ 只改显示顺序，不动真实文件 / mtime / 分类归属（同「移动到顶部」原则）。
        """
        disp = self._visible_items() or self._display_items()
        paths = [it.get('path') for it in disp
                 if isinstance(it, dict) and it.get('path')]
        moving = [p for p in paths if p in (self._drag_moving or set())]
        tgt_idx = self._drop_idx
        if not moving or tgt_idx is None or not (0 <= tgt_idx < len(disp)):
            return                      # 落点在空白 / 无效 → 保持原样
        target = disp[tgt_idx].get('path') if isinstance(disp[tgt_idx], dict) else None
        new_order = dreord_move(paths, moving, target, self._drop_after)
        if new_order == paths:
            return                      # 拖到自己身上 / 位置没变 → 不写盘
        key = dreord_key(self.cat, self.tab)
        prefs.put(key, new_order)
        # 选中集跟着走，用户能立刻看到刚移动的那批仍选中
        self._selected = set(moving)
        self._sel_anchor = None
        self._render()
        if target:
            where = '后' if self._drop_after else '前'
            self._toast_msg('已移动 %d 项（到「%s」%s）' % (
                len(moving), self._show_name(target), where))
        else:
            self._toast_msg('已移动 %d 项' % len(moving))

    def _draw_rubber(self, p):
        """paintEvent 贴帧之后叠加半透明选框；只在框选激活时画，零成本回退。

        坐标系是原始窗口坐标（内容带 _to_std 恒等），与命中比较一致。
        """
        if not (getattr(self, '_rubber_active', False)
                and getattr(self, '_rubber_origin', None) is not None
                and getattr(self, '_rubber_cur', None) is not None):
            return
        r = QRect(self._rubber_origin, self._rubber_cur).normalized()
        if r.width() < 1 and r.height() < 1:
            return
        p.save()
        p.setBrush(QColor(70, 145, 220, 55))
        pen = QPen(QColor(55, 125, 205, 220))
        pen.setWidth(1)
        pen.setStyle(Qt.DashLine)
        p.setPen(pen)
        p.drawRect(r)
        p.restore()

    def _draw_drag(self, p):
        """build440：拖拽时在落点格子画一条插入指示线（前=左缘 / 后=右缘）。"""
        if not (getattr(self, '_drag_active', False)
                and getattr(self, '_drop_idx', None) is not None):
            return
        disp = self._visible_items()
        idx = self._drop_idx
        if not (0 <= idx < len(disp)):
            return
        cols = paintmod.content_cols(self.width())
        row = (idx - self._scroll * cols) // cols
        col = (idx - self._scroll * cols) % cols
        x0 = paintmod.CONTENT_X0 + col * paintmod.CONTENT_CW
        y0 = paintmod.CONTENT_Y0 + row * paintmod.CONTENT_CH
        h = paintmod.CONTENT_CH - 2
        line_x = x0 + (paintmod.CONTENT_CW - 12 if self._drop_after else 0)
        p.save()
        pen = QPen(QColor(255, 175, 45, 245))
        pen.setWidth(3)
        p.setPen(pen)
        p.drawLine(int(line_x), int(y0), int(line_x), int(y0 + h))
        # 两端圆点，指示更醒目
        p.setBrush(QColor(255, 175, 60, 240))
        p.setPen(Qt.NoPen)
        r = 4
        p.drawEllipse(QRect(int(line_x) - r, int(y0) - r, 2 * r, 2 * r))
        p.drawEllipse(QRect(int(line_x) - r, int(y0 + h) - r, 2 * r, 2 * r))
        p.restore()

    @property
    def tab_rects(self):
        """★ 标签命中框唯一真源：按需现算，永不缓存。

        2026-11-14 收口「左边修好右边坏」：原来 7 处结构动作各自手写
        ``self.tab_rects = self._compute_tab_rects()``，只要新增一个动作
        漏写，帧重画了、命中框还停在旧位置 → 点 A 打开 B / 看得见点不着。
        改成 property 后读取即当前帧几何，所有显式赋值降级为无操作，
        以后加任何交互都不用再记得同步命中框。绘制侧同样读
        paint.tab_layout（_compute_tab_rects 内部调用它），天然同源。"""
        return self._compute_tab_rects()

    @tab_rects.setter
    def tab_rects(self, _value):
        # 兼容历史 7 处显式刷新（__init__ / 箭头翻页 / 菜单尾段 / 切分类 / 新建组）。
        # 赋值无副作用：真源永远是 getter 的现算结果，杜绝缓存漂移。
        pass

    def _compute_tab_rects(self):
        """标签命中框：按当前分类的子组动态计算（原程序标签随分类变化）"""
        out = []
        for name, x, w, _fw in paintmod.tab_layout(nn_data.tabs_of(self.cat),
                                                    cat=self.cat, tab=self.tab):
            out.append((name, QRect(x, paintmod.TAB_Y, w, paintmod.TAB_H)))
        return out

    # ---------- 绘制 ----------
    _EDGE = 6          # 无边框窗拖拽调大小的边缘感应宽度（px）

    def _edge_at(self, x, y):
        """返回鼠标所在边缘方向（'l'/'r'/'t'/'b' 组合）或 None。

        2026-11-06：标题栏「- □ ×」三个按钮本身就贴在上边缘/右边缘上
        （y0..21 与上缘 y<=6 重叠、关闭按钮 226..253 与右缘 x>=248 重叠），
        不排除的话悬停按钮会显示拖动箭头、按下变成拉窗口而不是点按钮。
        按钮坐标先用 _to_std 映射回标准帧，窗口拉宽后同样准确。

        最大化态返回 None：整屏铺满时窗口四边贴着屏幕边，若允许拖边缘会把
        最大化几何拖坏（拖完又不是最大化、尺寸还被写回 prefs）。原程序最大化
        窗口同样不靠拖边缘改大小。
        """
        if getattr(self, '_maximized', False):
            return None
        sx, sy = self._to_std(x, y)
        if (CLOSE_RECT.contains(sx, sy) or MIN_RECT.contains(sx, sy)
                or MAX_RECT.contains(sx, sy)):
            return None
        w, h = self.width(), self.height()
        l = x <= self._EDGE
        r = x >= w - 1 - self._EDGE
        t = y <= self._EDGE
        b = y >= h - 1 - self._EDGE
        d = ''
        if l: d += 'l'
        if r: d += 'r'
        if t: d += 't'
        if b: d += 'b'
        return d or None

    _EDGE_CURSORS = {'l': Qt.SizeHorCursor, 'r': Qt.SizeHorCursor,
                     't': Qt.SizeVerCursor, 'b': Qt.SizeVerCursor,
                     'lt': Qt.SizeFDiagCursor, 'rb': Qt.SizeFDiagCursor,
                     'rt': Qt.SizeBDiagCursor, 'lb': Qt.SizeBDiagCursor}

    def resizeEvent(self, ev):
        # 原程序行为：窗口大小变化 → 内容区自适应重渲染（reframe 见 paint.reframe）。
        # 拖拽调大小时连续触发，用 40ms 防抖合并成一次冷渲染。
        self._sync_search_edit_geometry()   # build87：透明输入框随白框右缘伸缩
        # build140：聊天已是独立弹窗，不再随主窗内容区伸缩
        ap = getattr(self, '_assistw', None)  # 本机助手面板随内容区伸缩
        if ap is not None and ap.isVisible():
            ap.sync_geometry(self._chat_content_rect())
        np_ = getattr(self, '_notes_inline', None)  # 内容区便签面板跟随
        if np_ is not None and np_.isVisible():
            np_.sync_geometry(self._notes_content_rect())
        self._resize_render_timer.start()
        super().resizeEvent(ev)

    def _to_std(self, x, y):
        """窗口坐标 → 255×796 标准帧坐标（命中判定用）。

        paint.reframe 按 FRAME_BANDS 水平重排：左段原样、中间平铺纹理、
        右缘段贴到窗口右缘；垂直方向顶部/内容区原样、底栏 41px 贴底。
        这里按同一份常量反向映射，窗口放大后按钮/标签/条目仍点得准。
        当窗口正好是 255×796 时，各带 lw+rw==255，映射结果与旧版逐点相同。
        """
        W, H = self.width(), self.height()
        if y >= H - 41:
            y = 755 + (y - (H - 41))
        _b0, _b1, lw, mx0, mx1, rw = paintmod.frame_band_for_y(y)
        if _b0 == 130:
            # 内容带（y130..755）：2026-11-06 起条目按窗口实际宽度排布，
            # 列数随宽度增加（原程序行为），中间区不再是「纯纹理」。
            # 这里必须保留实际 x，否则拉宽后新列图标看得见却点不着。
            # 255 宽时 x 原值即标准坐标，行为逐点不变。
            return x, y
        if x >= W - rw:
            # 右缘段：把「贴到窗口右缘」还原成标准帧里的 255-rw..255
            x = (255 - rw) + (x - (W - rw))
        elif x >= lw:
            # 中间是平铺的纹理带，没有任何控件；映射到该带纹理源坐标，
            # 避免拉宽后点空白处误命中左侧/右侧按钮。
            mw = max(1, mx1 - mx0)
            x = mx0 + (x - lw) % mw
        return x, y

    def _save_win_size(self):
        """把用户拖出来的尺寸记到 ui_prefs.json（属于受保护的用户数据）。

        最大化态不保存：否则退出时把整屏尺寸记回普通态，下次启动就开成巨窗。
        """
        if getattr(self, '_maximized', False):
            return
        try:
            prefs.put('main_win_size', [self.width(), self.height()])
        except Exception:
            pass

    def _toggle_maximize(self):
        """右上角 □：在「铺满可用屏」与「还原到最大化前几何」间切换。

        本窗是 FramelessWindowHint，不挂系统标题栏，所以不能靠 showMaximized
        （无边框置顶窗下它常不生效、还会触发吸附轮询把窗口藏起）。这里自己
        记几何 + setGeometry，并在最大化期间关掉贴边吸附，避免刚铺满就被当成
        「越过右/上边界」而收进抽屉。
        """
        try:
            if getattr(self, '_maximized', False):
                # —— 还原 ——
                self._maximized = False
                g = self._normal_geo
                self._normal_geo = None
                if g is not None:
                    self.setGeometry(g)
                self._snap_clear()          # 清掉最大化期间可能攒下的吸附态
                if not self._snap_watch.isActive():
                    self._snap_watch.start()
                self._toast_msg('已还原窗口')
            else:
                # —— 最大化 ——
                self._normal_geo = QRect(self.geometry())
                self._maximized = True
                self._snap_clear()
                if self._snap_watch.isActive():
                    self._snap_watch.stop()  #  maximization 期间禁止贴边吸附
                ag = self._scr_geo()
                self.setGeometry(ag)
                self._toast_msg('已最大化（再点 □ 还原）')
        except Exception as e:
            self._toast_msg('切换最大化失败：%s' % e)

    def _maximized_hover_text(self):
        """□ 按钮的提示文案随状态切换，避免最大化后还写「最大化」。"""
        if getattr(self, '_maximized', False):
            return [('还原', False), ('点 □ 恢复原来的窗口大小', True)]
        return [('最大化', False), ('点 □ 铺满整个屏幕', True)]

    # ---------- 便签待处理角标（左侧栏「签」图标） ----------
    # 2026-12-02 用户拍板「红点 + 数字，同步到侧栏」：
    #   · 1 条 = 小红点；2..99 = 红色数字；>99 = 99+；0 = 不画。
    #   · 口径与 dock_handle.render_notes_badge（屏幕边缘常驻吸附块）完全一致，
    #     只算 remind_pending（到点未处理）；提前提醒那次不计入。
    #   · 实现走 paintEvent 叠加层：不进 draw_window / _render_key / 首帧缓存，
    #     待处理数变化只需一次轻量 update()，不会触发整帧重渲染。
    NOTES_BADGE_Y = 202          # paint._SIDE_GEOM 里「便签」行的上缘

    def refresh_notes_badge(self):
        """刷新左侧「签」角标；只在数量变化时 update（1s 轮询 + 闹钟同步调用）。"""
        try:
            import notes_data as nd
            n = max(0, int(nd.pending_count()))
        except Exception:
            n = 0
        if n == getattr(self, '_notes_pending', 0):
            return
        self._notes_pending = n
        self.update()

    def _draw_notes_badge(self, p):
        n = getattr(self, '_notes_pending', 0)
        if n <= 0:
            return
        red = QColor(214, 69, 69)
        white = QColor(255, 255, 255)
        y = self.NOTES_BADGE_Y - 3
        p.save()
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setBrush(red)
        if n == 1:
            p.setPen(QPen(white, 1.5))
            p.drawEllipse(QRect(22, y, 10, 10))
        else:
            txt = str(n) if n <= 99 else '99+'
            f = QFont('Microsoft YaHei', 8)
            f.setBold(True)
            p.setFont(f)
            bw = max(15, QFontMetrics(f).horizontalAdvance(txt) + 7)
            box = QRect(33 - bw, y, bw, 14)
            p.setPen(QPen(white, 1.2))
            p.drawRoundedRect(box, 7, 7)
            p.setPen(white)
            p.drawText(box, Qt.AlignCenter, txt)
        p.restore()

    # ---------- 消息图标更新红点（顶栏「消息」） ----------
    # 2026-12-16（1.3.23）：消息中心按 changelog.HISTORY 给每个版本实例化
    # 一条更新日志；有未读的新版本日志时，消息图标右上角亮红点 / 数字。
    # 口径：只算 id 以 log- 开头的未读条目，使用提示与运营消息不算「有更新」；
    # 企业档走服务端公告（不混源），恒 0。走 paintEvent 叠加层，不进渲染缓存。
    def refresh_message_badge(self):
        """刷新消息图标红点；只在数量变化时 update（2s 轮询 + 打开消息窗同步调用）。"""
        try:
            import message_source as ms
            if ms.mode() != ms.FREE:
                n = 0
            else:
                n = sum(1 for m in message_window.messages()
                        if (not m.get('read')
                            and str(m.get('id', '')).startswith('log-')))
        except Exception:
            n = 0
        if n == getattr(self, '_msg_pending', 0):
            return
        self._msg_pending = n
        self.update()

    def _draw_message_badge(self, p):
        n = getattr(self, '_msg_pending', 0)
        if n <= 0:
            return
        red = QColor(214, 69, 69)
        white = QColor(255, 255, 255)
        r = TOOLBAR[1]                # 消息图标 QRect(25, 30, 21, 26)
        p.save()
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setBrush(red)
        if n == 1:
            p.setPen(QPen(white, 1.5))
            p.drawEllipse(QRect(r.right() - 9, r.top() - 5, 10, 10))
        else:
            txt = str(n) if n <= 99 else '99+'
            f = QFont('Microsoft YaHei', 8)
            f.setBold(True)
            p.setFont(f)
            bw = max(15, QFontMetrics(f).horizontalAdvance(txt) + 7)
            box = QRect(r.right() - bw + 1, r.top() - 6, bw, 14)
            p.setPen(QPen(white, 1.2))
            p.drawRoundedRect(box, 7, 7)
            p.setPen(white)
            p.drawText(box, Qt.AlignCenter, txt)
        p.restore()

    def paintEvent(self, ev):
        if not getattr(self, '_rdlog_painted', False):
            self._rdlog_painted = True
            self._rdlog('paint#1 pix=%s null=%s' % (
                'none' if self._pix is None else 'ok',
                '?' if self._pix is None else self._pix.isNull()))
        p = QPainter(self)
        # ★ build90/92：主窗声明 WA_OpaquePaintEvent（build92 已回退
        # WA_NoSystemBackground 以消除漏斗），Qt 不再替我们擦系统背景——
        # 那正是「静止/拖动都闪一下黑」的根因：
        # 后台 16ms 渲染轮询 / 2s 置顶巡检 / 1.2s 图标预提取都在不停 update()，
        # 每次 Qt 先用系统黑底擦一遍再回调贴帧，中间那一帧就是用户看到的黑屏。
        # 新契约：paintEvent 必须自己画满每个像素。这里先同步铺一层黑底
        # （与旧版系统背景色一致，半透明抗锯齿边缘外观不变），紧接着贴整帧；
        # 两步在同一 paint 事件内连续完成、无「擦黑→停顿→贴帧」间隙 → 不闪。
        # 正常态整帧 逐像素 完全盖住黑底，零视觉差异；仅 resize 40ms 防抖窗口期
        # 旧帧尺寸偏小时露黑边（与旧版行为一致，肉眼不可察）。
        p.fillRect(self.rect(), QColor(0, 0, 0))
        if self._pix and not self._pix.isNull():
            p.drawPixmap(0, 0, self._pix)
        self._draw_notes_badge(p)   # 便签待处理角标：叠加层，不走整帧渲染缓存
        self._draw_message_badge(p)  # 消息图标未读更新日志红点：叠加层
        self._draw_rubber(p)   # build233：框选框叠在整帧之上，不走异步渲染
        self._draw_drag(p)     # build440：拖拽落点插入线，叠在整帧之上
        self._draw_search_caret_blink(p)   # build422：灭相盖掉自绘光标，不走整帧渲染

    # ---------- 鼠标 ----------
    def mousePressEvent(self, ev):
        self._last_user_ts = time.perf_counter()   # 让预热给用户点击让路
        self._tip_hide()          # 一按下就收提示，别挡着要点的东西
        if self._snap_timer.isActive():
            self._snap_timer.stop()   # 操作窗口时暂停抽屉轮询（松手后重新判定）
        if ev.button() == Qt.RightButton:
            self._clear_rubber()      # build233：右键不继承未完成的框选
            self._clear_drag()        # build440：右键不继承未完成的拖拽
            # 右键也要记录当前按下位置：_raw_pos 原只在左键分支更新，
            # 否则右键菜单会落到「上一次左键」的位置 → 右键选项对不齐。
            self._raw_pos = ev.pos()
            x, y = self._to_std(ev.pos().x(), ev.pos().y())
            self._on_right_click(QPoint(x, y))
            return
        # 无边框窗边缘拖拽调大小（2026-11-06 恢复，原程序行为）
        # _resize_geo 用数值元组 (x,y)，不要塞 QPoint —— 旧版曾把 QPoint
        # 当 (px,py) 解包，拖一下就抛 "cannot unpack non-iterable QPoint"。
        edge = self._edge_at(ev.pos().x(), ev.pos().y())
        if edge and ev.button() == Qt.LeftButton:
            self._clear_rubber()
            self._clear_drag()
            self._resize_dir = edge
            self._resize_geo = ((self.x(), self.y()), ev.globalPos(),
                                self.width(), self.height())
            self._drag = False
            self._press_pos = None
            return
        self._resize_dir = None
        self._resize_geo = None
        self._press_pos = ev.pos()
        self._raw_pos = ev.pos()      # 未映射的窗口坐标（弹出层定位用）
        self._press_global = ev.globalPos()
        if (ev.y() < TITLE_H and ev.x() < DRAG_MAX_X
                and not getattr(self, '_maximized', False)):
            self._drag = True
        else:
            self._drag = False
        # ★ build233 框选起点：只认内容区、非拖拽、非边缘、启用时。
        #   不越过阈值就当普通单击，松手照旧走 _on_click（旧语义零回归）。
        self._clear_rubber()
        self._clear_drag()
        if (not self._drag and ev.button() == Qt.LeftButton
                and self._in_content_area(ev.pos())):
            # ★ build440：按下点在「图标」上 → 进入拖拽候选；在「空白」→ 框选。
            #   命中用 _content_index_at（标准帧坐标），与 _on_click 完全同源。
            sx, sy = self._to_std(ev.pos().x(), ev.pos().y())
            hit = self._content_index_at(sx, sy)
            disp = self._visible_items()
            hit_path = (disp[hit].get('path')
                        if hit is not None and hit < len(disp)
                        and isinstance(disp[hit], dict) else None)
            if hit_path:
                self._drag_item = hit_path
                self._drag_idx = hit
                self._drag_origin = QPoint(ev.pos())
            elif msel.rubber_enabled():
                self._rubber_origin = QPoint(ev.pos())
                self._rubber_additive = bool(
                    ev.modifiers() & (Qt.ControlModifier | Qt.ShiftModifier))

    def _clear_stuck_wait_cursor(self):
        """清掉遗留的全局忙光标（沙漏/漏斗），幂等防御。

        全项目只有登录弹窗 _busy() 会 setOverrideCursor(Qt.WaitCursor)，
        且成对 restore；极端情况（弹窗异常/强关）可能残留，导致全局光标
        一直漏斗。这里没设就什么也不做，绝不误伤正常使用。
        """
        try:
            if QApplication.overrideCursor() is not None:
                QApplication.restoreOverrideCursor()
        except Exception:
            pass

    def mouseMoveEvent(self, ev):
        # ★ build92：防御「启动后鼠标移动变漏斗」——若登录弹窗遗留全局
        # WaitCursor，鼠标一动就清掉，避免漏斗挂住光标。
        self._clear_stuck_wait_cursor()
        if getattr(self, '_resize_dir', None) and self._resize_geo:
            # 边缘拖拽：按方向调整几何（左/上拖动同时移动位置）
            _origin, gp, w0, h0 = self._resize_geo
            # 兼容历史写入的 QPoint 与新版的数值元组；QPoint 不能解包。
            if isinstance(_origin, QPoint):
                px, py = _origin.x(), _origin.y()
            else:
                px, py = _origin
            dx = ev.globalPos().x() - gp.x()
            dy = ev.globalPos().y() - gp.y()
            d = self._resize_dir
            mnw, mnh = self.minimumWidth(), self.minimumHeight()
            nx, ny, nw, nh = px, py, w0, h0
            if 'r' in d: nw = max(mnw, w0 + dx)
            if 'b' in d: nh = max(mnh, h0 + dy)
            if 'l' in d:
                nw = max(mnw, w0 - dx)
                nx = px + (w0 - nw)
            if 't' in d:
                nh = max(mnh, h0 - dy)
                ny = py + (h0 - nh)
            self.setGeometry(nx, ny, nw, nh)
            return
        if self._drag and self._press_global is not None:
            self._tip_hide()      # 拖窗时不要把提示一路拖着走
            self.move(self.pos() + (ev.globalPos() - self._press_global))
            self._press_global = ev.globalPos()
            return
        # ★ build440 拖拽重排：越过阈值 → 进入拖动态，实时算落点并叠加画提示。
        #   与框选互斥（按下时已二选一），优先于边缘悬停。
        if getattr(self, '_drag_origin', None) is not None:
            origin = self._drag_origin
            dist = abs(ev.pos().x() - origin.x()) + abs(ev.pos().y() - origin.y())
            if not self._drag_active:
                self._drag_active = dist >= msel.drag_threshold()
                if self._drag_active:
                    # 多选一起拖：命中的图标在选中集里 → 拖整组；否则拖单个
                    if (self._drag_item in self._selected
                            and len(self._selected) > 1):
                        disp = self._visible_items()
                        self._drag_moving = {
                            it.get('path') for it in disp
                            if isinstance(it, dict)
                            and it.get('path') in self._selected}
                    else:
                        self._drag_moving = {self._drag_item}
            if self._drag_active:
                self._tip_hide()
                self.setCursor(Qt.ClosedHandCursor)
                sx, sy = self._to_std(ev.pos().x(), ev.pos().y())
                self._drop_idx = self._content_index_at(sx, sy)
                cols = paintmod.content_cols(self.width())
                if self._drop_idx is not None:
                    row = (self._drop_idx - self._scroll * cols) // cols
                    col = (self._drop_idx - self._scroll * cols) % cols
                    cx0 = paintmod.CONTENT_X0 + col * paintmod.CONTENT_CW
                    self._drop_after = dreord_drop_after(
                        sx, cx0, paintmod.CONTENT_CW)
                else:
                    self._drop_after = False
                self.update()
                return
        # ★ build233 框选：优先于边缘悬停，否则拖到窗口右缘会被拉伸手势截走。
        #   只叠加画框（paintEvent 直接画），不走异步 _render，跟手且零闪烁。
        if getattr(self, '_rubber_origin', None) is not None:
            cur = ev.pos()
            if not getattr(self, '_rubber_active', False):
                self._rubber_active = msel.rubber_active(
                    (self._rubber_origin.x(), self._rubber_origin.y()),
                    (cur.x(), cur.y()))
            if self._rubber_active:
                self._rubber_cur = QPoint(cur)
                self._tip_hide()
                self.setCursor(Qt.CrossCursor)
                self.update()
                return
            # 未越过阈值：仍走正常悬停反馈，松手当普通单击处理
        # 边缘悬停：给「可拉伸」手势光标（固定尺寸时期禁用，2026-11-06 恢复）。
        # 边缘优先级高于控件光标，否则右下角永远显示手型、用户以为拖不动。
        if not self._drag:
            d = self._edge_at(ev.pos().x(), ev.pos().y())
            if d:
                self.setCursor(self._EDGE_CURSORS.get(d, Qt.ArrowCursor))
                self._tip_hide()
                return
        self._update_cursor(ev.pos())

    def _update_cursor(self, pos):
        """悬停反馈：光标形状 + 文字提示（原程序为手型）。

        tip 定位用原始窗口坐标；命中判定用标准坐标（右缘/底部映射，见 _to_std）。
        """
        x, y = pos.x(), pos.y()
        sx, sy = self._to_std(x, y)
        # 命中判定与点击路径共用标准坐标；提示气泡仍锚在鼠标真实位置。
        self._sync_tip(pos, (sx, sy))
        if SEARCH_INPUT_RECT.contains(sx, sy):
            self.setCursor(Qt.IBeamCursor)
            return
        self.setCursor(Qt.PointingHandCursor if self._cursor_hit(sx, sy, win_y=y)
                       else Qt.ArrowCursor)

    # ---------- 悬停文字提示 ----------
    # 主窗是「一整张图」，没有真实控件，所以命中判定自己做。返回
    # (行列表, 控件身份键)：行列表第一行是主体（加粗），其余作补充说明。
    def _hover_text(self, x, y, win_y=None):
        """(行列表, 控件身份键)；没东西可提示返回 (None, None)。
        win_y = 鼠标原始窗口 y（build107，底栏带门控用）。

        身份键用来判断「是不是换到了另一个控件上」——键不变就不重新计时，
        否则鼠标在同一按钮上轻微移动会让提示反复闪。
        """
        if CLOSE_RECT.contains(x, y):
            return [('关闭', False)], 'close'
        if MIN_RECT.contains(x, y):
            return [('最小化', False)], 'min'
        if MAX_RECT.contains(x, y):
            return self._maximized_hover_text(), 'max'
        for i, r in enumerate(TOOLBAR):
            if r.contains(x, y):
                return [(_TOOL_TITLE[i], False), (_TOOL_SUB[i], True)], ('tool', i)
        if GRID_RECT.contains(x, y):
            return [('显示方式', False), ('大网格 / 网格 / 列表', True)], 'grid'
        if SEARCH_BTN_RECT.contains(x, y):
            return [('搜索', False), ('回车或点此执行', True)], 'search'
        if SEARCH_INPUT_RECT.contains(x, y):
            return [('搜索软件、文档、网址和图片', False)], 'sinput'
        if paintmod.tab_has_buttons(self.cat):
            if (paintmod.TAB_BTN_L_RECT[0] <= x <= paintmod.TAB_BTN_L_RECT[2]
                    and paintmod.TAB_BTN_L_RECT[1] <= y <= paintmod.TAB_BTN_L_RECT[3]):
                return [('左滚标签', False)], 'tabL'
            if (paintmod.TAB_BTN_R_RECT[0] <= x <= paintmod.TAB_BTN_R_RECT[2]
                    and paintmod.TAB_BTN_R_RECT[1] <= y <= paintmod.TAB_BTN_R_RECT[3]):
                return [('右滚标签', False)], 'tabR'
        for name, r in self.tab_rects:
            if r.contains(x, y):
                return ([('切换到「%s」' % name, False),
                         ('当前分组', True)] if name == self.tab
                        else [('切换到「%s」' % name, False)]), ('tab', name)
        if TAB_PLUS_RECT.contains(x, y) and not self._notes_plus_blocked():
            return [('新建分组', False), ('在「%s」下加一个标签' % self.cat, True)], 'plus'
        _foot = {'gear': [('主菜单', False), ('点击打开主菜单', True)],
                 'peacock': [('亚蓝官方', False), ('点击进入亚蓝官网', True)],
                 'genhub': [('GenHub', False), ('智能体平台 · 打开产品详情', True)],
                 'ghost': [('精灵位置', False), ('安卓虚拟定位 · 打开产品详情', True)],
                 'artwork': [('调度', False), ('打开亚蓝调度中心', True)],
                 'tools': [('工具箱', False), ('整理 / 还原 / 备份配置', True)]}
        fk = footer_hit_key(x, y, win_y if win_y is not None else y,
                            self.height())
        if fk is not None:
            return _foot.get(fk, [(fk, False)]), ('foot', fk)
        for i, r in enumerate(dock_rects()):
            if r.contains(x, y):
                ci = dock_cat_index(i)
                if ci < 0:
                    return [('便签 · 提醒', False),
                            ('随手记 · 到点提醒', True)], ('dock_notes', i)
                if not (0 <= ci < len(nn_data.CATS)):
                    continue
                nm = nn_data.CATS[ci]['name']
                try:
                    n = len(nn_data.tabs_of(nm))
                except Exception:
                    n = 0
                sub = '当前分类 · %d 个分组' % n if nm == self.cat else '%d 个分组' % n
                return [('切换到「%s」' % nm, False), (sub, True)], ('dock', i)
        idx = self._content_index_at(x, y)
        if idx is not None:
            disp = self._visible_items()
            if 0 <= idx < len(disp):
                it = disp[idx]
                nm = it.get('name') or ''
                sub = it.get('path') or it.get('url') or it.get('target') or ''
                rows = [(nm, False)]
                if sub:
                    rows.append((sub, True))
                rows.append(('单击选中 · 双击打开 · 右键更多', True))
                return rows, ('item', sub or nm)
        return None, None

    def _notes_plus_blocked(self):
        """便签面板在场时，主窗标签行右端的绿「+」（新建分组）整体禁用。

        ★ 用户 12-04 定稿「管理旁边的绿色+号删除」= 删除，不是拿色块遮盖。
        build371~377 六版一直在给遮盖块补色，那块独立控件本身就是用户反复
        标注的「白色超格」（盖住蓝放大镜按钮下沿）。build378 整个删掉控件：
        绿+ 主体 y95..130 被铺满右缘的便签面板盖住，交互上三处命中全短路。
        其他分类页面板收起时绿+ 照常显示 / 可用。env YLAN_NOTES_PLUS_BLOCK=0
        可回退（便于对照）。
        """
        if os.environ.get('YLAN_NOTES_PLUS_BLOCK', '1') == '0':
            return False
        _np = getattr(self, '_notes_inline', None)
        return _np is not None and _np.isVisible()

    def _sync_tip(self, pos, hit=None):
        """鼠标移动时调用：换控件 → 重新计时；同一控件 → 什么都不做。"""
        # 便签面板是不透明覆盖层，内容区里的悬停只归面板自己管（编辑页控件
        # 自带 Qt tooltip）。主窗底图的标签行「新建分组 / 切换分组」属于软件
        # 分类功能区，便签页不能透出这些提示。
        _np = getattr(self, '_notes_inline', None)
        if (_np is not None and _np.isVisible()
                and pos.x() >= paintmod.CONTENT_AREA_X0
                and 95 <= pos.y() <= self.height() - paintmod.FOOTER_BAR_H):
            self._tip_hide()
            return
        # 绿+ 命中区 y90..94 在内容区屏蔽之外：面板在场时整片禁用
        # （build378 删除绿+：不弹提示 / 不变手型 / 不响应点击）。
        if self._notes_plus_blocked() and TAB_PLUS_RECT.contains(pos):
            self._tip_hide()
            return
        hx, hy = hit if hit is not None else (pos.x(), pos.y())
        rows, key = self._hover_text(hx, hy, win_y=pos.y())
        if key == self._tip_key:
            return
        self._tip_key = key
        self._tip_timer.stop()
        hover_tip.hide()
        self._tip_rows = rows or []
        if not rows:
            return
        self._tip_anchor = self.mapToGlobal(pos)
        self._tip_timer.start(550)       # 接近 Windows 默认悬停延迟

    def _tip_show(self):
        if not self._tip_rows or self._tip_key is None:
            return
        # 气泡一律贴主窗外侧：菜单/dock 在左半 → 左缘外，其余 → 右缘外。
        wr = QRect(self.mapToGlobal(QPoint(0, 0)), self.size())
        hover_tip.show(self._tip_rows, self._tip_anchor, wr)

    def _tip_hide(self):
        self._tip_timer.stop()
        self._tip_key = None
        self._tip_rows = []
        hover_tip.hide()

    def leaveEvent(self, ev):
        """鼠标离开主窗：收掉提示，否则会僵在屏幕上不走。"""
        self._tip_hide()
        super().leaveEvent(ev)

    def _cursor_hit(self, x, y, win_y=None):
        """是否悬停在可点击区域上（与 _on_click 的命中范围一致）。
        win_y = 鼠标原始窗口 y（build107，底栏带门控用）。"""
        if (CLOSE_RECT.contains(x, y) or MIN_RECT.contains(x, y)
                or MAX_RECT.contains(x, y)):
            return True
        for r in TOOLBAR:
            if r.contains(x, y):
                return True
        if GRID_RECT.contains(x, y) or SEARCH_BTN_RECT.contains(x, y):
            return True
        if paintmod.tab_has_buttons(self.cat):
            for r in (paintmod.TAB_BTN_L_RECT, paintmod.TAB_BTN_R_RECT):
                if r[0] <= x <= r[2] and r[1] <= y <= r[3]:
                    return True
        for _name, r in self.tab_rects:
            if r.contains(x, y):
                return True
        if TAB_PLUS_RECT.contains(x, y) and not self._notes_plus_blocked():
            return True
        if footer_hit_key(x, y, win_y if win_y is not None else y,
                          self.height()) is not None:
            return True
        for r in dock_rects():
            if r.contains(x, y):
                return True
        return self._content_index_at(x, y) is not None

    def mouseReleaseEvent(self, ev):
        if getattr(self, '_resize_dir', None):
            self._clear_rubber()
            self._resize_dir = None
            self._resize_geo = None
            self._save_win_size()        # 记住用户拖出来的尺寸，下次启动保持
            self._snap_after_drag()      # 缩放后越界也要吸附
            return
        if self._drag:
            self._clear_rubber()
            # 拖动距离很小则视为点击（兼容标题栏内点击）
            moved = (ev.globalPos() - (self._press_global or ev.globalPos())).manhattanLength()
            self._drag = False
            if moved < 4 and self._press_pos:
                x, y = self._to_std(self._press_pos.x(), self._press_pos.y())
                self._on_click(QPoint(x, y), win_pos=self._press_pos,
                               mods=ev.modifiers())
            self._snap_after_drag()      # 松手：越界则贴边藏起
            return
        # ★ build440 拖拽松手：执行顺序重排并持久化，绝不落到 _on_click
        #   （否则会把拖动的那一项又 toggle 一次，看着像选中态错乱）。
        if getattr(self, '_drag_active', False):
            self._finish_drag()
            self._clear_drag()
            self._update_cursor(ev.pos())
            return
        self._clear_drag()
        # ★ build233 框选松手：走批量选中，绝不落到 _on_click
        #   （否则会把框内某一项又 toggle 掉一次，看着像少选了一个）。
        if getattr(self, '_rubber_active', False):
            self._finish_rubber(ev.pos())
            self._clear_rubber()
            self.update()
            self._update_cursor(ev.pos())   # 从十字光标恢复成正常悬停形状
            return
        self._clear_rubber()
        if self._press_pos:
            x, y = self._to_std(self._press_pos.x(), self._press_pos.y())
            self._on_click(QPoint(x, y), win_pos=self._press_pos,
                           mods=ev.modifiers())

    # ---------- 贴边吸附抽屉（原程序 逐像素，2026-11-02 实证） ----------
    # 原程序行为（SendInput + MoveWindow 逐边实测）：
    #   左 x<0      → 藏到 (-W+3, y)，屏内露右侧 3px；鼠标进入左缘探条 → 滑出到 (0,y)；
    #                 鼠标离开窗口 → 收回。
    #   右 x+W>=屏宽 → 藏到 (屏宽-3, y)，屏内露左侧 3px；进入右缘 → 滑出；离开 → 收回。
    #   上 y<0      → 藏到 (x, -H+3)，屏内露底部 3px；进入顶缘 → 滑出到 (x,0) 后**保持展开**。
    #   下：不吸附（原程序实测 + 用户要求）。
    def _scr_geo(self):
        """窗口当前所在屏幕的可用区域。"""
        scr = None
        try:
            scr = QApplication.screenAt(self.geometry().center())
        except Exception:
            scr = None
        if scr is None:
            scr = QApplication.primaryScreen()
        return scr.availableGeometry()

    def _snap_points(self, side):
        """(藏起点, 展开点) —— 均为窗口左上角的全局坐标。"""
        g = self._scr_geo()
        geo = self.geometry()
        w, h = geo.width(), geo.height()
        if side == 'left':
            return (QPoint(g.left() - w + SNAP_PEEK, geo.y()),
                    QPoint(g.left(), geo.y()))
        if side == 'right':
            return (QPoint(g.right() + 1 - SNAP_PEEK, geo.y()),
                    QPoint(g.right() + 1 - w, geo.y()))
        return (QPoint(geo.x(), g.top() - h + SNAP_PEEK),
                QPoint(geo.x(), g.top()))

    def _snap_after_drag(self):
        """拖动/缩放结束后判定是否越界贴边。"""
        if getattr(self, '_maximized', False):
            return   # 最大化铺满屏幕，四边贴边不是「越界藏起」
        g = self._scr_geo()
        geo = self.geometry()
        if geo.x() < g.left():
            self._snap_enter('left')
        elif geo.x() + geo.width() >= g.right() + 1:
            self._snap_enter('right')
        elif geo.y() < g.top():
            self._snap_enter('top')
        else:
            self._snap_clear()

    def _snap_watch_tick(self):
        """位置轮询：窗口因任何途径（拖动/键盘/Win 吸附/外部 MoveWindow）越界
        到左/右/上屏外，就自动贴边藏起（原程序行为，实测 MoveWindow 也会藏）。
        下方不吸附。拖动/缩放重排进行中不抢位置。"""
        if self._drag or getattr(self, '_resize_dir', None) or self._snap:
            return
        if getattr(self, '_maximized', False):
            return   # 最大化铺满屏幕，四边贴边不能当成越界收进抽屉
        if not self.isVisible() or self.isMinimized():
            return
        try:
            g = self._scr_geo()
            geo = self.geometry()
            if geo.x() < g.left():
                self._snap_enter('left')
            elif geo.x() + geo.width() >= g.right() + 1:
                self._snap_enter('right')
            elif geo.y() < g.top():
                self._snap_enter('top')
        except Exception:
            pass

    def _snap_enter(self, side):
        # 贴边抽屉与"托盘浮窗点外面收起"是两套收起机制，互斥：
        # 一旦开始贴边吸附，停掉浮窗轮询（窗仍可见，交给 _snap 管理 hide/show）。
        if getattr(self, '_popup_mode', False):
            self._exit_popup_mode(hide=False)
        self._snap = side
        self._snap_shown = False
        self._snap_move(False)
        if not self._snap_timer.isActive():
            self._snap_timer.start()

    def _snap_move(self, shown):
        if not self._snap:
            return
        hid, sh = self._snap_points(self._snap)
        target = sh if shown else hid
        self._snap_shown = shown
        if not shown:
            self._snap_shown_at = None    # 收回后清宽限起点，下次滑出重新计时
        if shown and not self.isVisible():
            # 收起态整窗是 hide() 的（任务栏不占位）：先无激活地显示在藏起点，
            # 再滑入展开位（WA_ShowWithoutActivating 防止贴边唤回抢焦点）。
            self.move(hid)
            self.setAttribute(Qt.WA_ShowWithoutActivating, True)
            self.show()
            self.setAttribute(Qt.WA_ShowWithoutActivating, False)
        if self.pos() == target:
            if not shown and self.isVisible():
                self.hide()           # 已在藏起点也直接摘掉，保证任务栏不占位
            return
        try:
            if self._snap_anim is not None:
                self._snap_anim.stop()
        except Exception:
            pass
        anim = QPropertyAnimation(self, b'pos', self)
        anim.setDuration(SNAP_MS)
        anim.setStartValue(self.pos())
        anim.setEndValue(target)
        anim.setEasingCurve(QEasingCurve.OutCubic)
        anim.start()
        self._snap_anim = anim

    def _snap_clear(self):
        if self._snap_timer.isActive():
            self._snap_timer.stop()
        self._snap = None
        self._snap_shown = False
        self._snap_shown_at = None

    def _snap_restore(self):
        """从收起态完整唤回（托盘「显示亚蓝」/热键/双击托盘入口用）：
        清吸附态、回到展开位并激活。收起时整窗被 hide()（任务栏不占位），
        这里负责恢复可见；未处于收起态返回 False（调用方走原逻辑）。"""
        if not self._snap:
            return False
        side = self._snap
        self._snap_clear()
        if not self.isVisible():
            _hid, sh = self._snap_points(side)
            self.move(sh)
            self.showNormal()
        self.raise_()
        self.activateWindow()
        return True

    def _snap_tick(self):
        """藏起态：轮询全局鼠标，进入 3px 探条滑出、离开窗口收回。"""
        if not self._snap:
            self._snap_timer.stop()
            return
        if self._snap_anim is not None:
            try:
                if self._snap_anim.state() == QPropertyAnimation.Running:
                    return           # 动画中不抢位置
            except Exception:
                pass
        g = self._scr_geo()
        geo = self.geometry()
        c = QCursor.pos()
        side = self._snap
        # 收起态任务栏不占位：滑出动画一结束（回到藏起点）就把整窗 hide()，
        # 任务栏/Alt-Tab 立刻不再显示本软件（用户要求「收起就不占位」）。
        if (not self._snap_shown and self.isVisible()
                and self.pos() == self._snap_points(side)[0]):
            self.hide()
            return
        if side == 'left':
            in_peek = (c.x() <= g.left() + SNAP_PEEK_HIT and
                       geo.top() <= c.y() <= geo.bottom())
        elif side == 'right':
            in_peek = (c.x() >= g.right() + 1 - SNAP_PEEK_HIT and
                       geo.top() <= c.y() <= geo.bottom())
        else:
            in_peek = (c.y() <= g.top() + SNAP_PEEK_HIT and
                       geo.left() <= c.x() <= geo.right())
        if not self._snap_shown:
            if in_peek:
                self._snap_move(True)
                # 展开悬停：滑出完成前记时刻，宽限期内不因鼠标还在探条/窗外
                # 就立刻缩回（否则窗口一弹就躲，鼠标追着跑）。
                self._snap_shown_at = time.time()
            return
        # 展开悬停宽限期：与托盘浮窗共用 YLAN_POPUP_GRACE，给鼠标移进窗口的时间。
        try:
            import popup_dismiss as pdm_g
            if pdm_g.in_open_grace(getattr(self, '_snap_shown_at', None)):
                return
        except Exception:
            pass
        if geo.contains(c):
            return
        if side == 'top':
            self._snap_clear()       # 原程序：上方滑出后保持展开，不再收回
        else:
            self._snap_move(False)

    # ---------- 2026-12-18：启动后核验「程序是否真的起来」，杜绝投递成功即报已打开 ----------
    def _launch(self, path, item=None):
        """用系统默认方式打开条目（文件 / 文件夹 / 网址 / 内置项 / 快捷方式目标）。

        build235：旧版三处「打开」只认 os.path.isfile —— 文件夹一律打不开、
        build221 前「只登记」的旧条目 path 失效也静默无反应。现在统一走
        open_target.resolve()：目录交给 os.startfile 打开资源管理器，失效路径
        按名称在收纳目录**只读自愈**（不回写 user_items.json），网址 / nn: /
        快捷方式 target 一并收敛到同一出口。YLAN_OPEN_RESOLVE=0 可整关回退。
        """
        if item is None:
            item = next((it for it in self._display_items()
                         if isinstance(it, dict) and it.get('path') == path),
                        None)
        kind, tgt, note = otarget.resolve(path, item)
        suffix = ('（' + note + '）') if note else ''
        if kind == 'nn':
            # 原程序内置项（软件/常用、网址/推荐网站）：本机没有实体文件，
            # 按名称查 brand.BUILTIN_URLS 打开对应站点（原程序也是联网打开）；
            # 表里没有（已下线站点）则退化为百度搜索，保证点击必有反应。
            name = tgt
            url = brand.BUILTIN_URLS.get(name, '')
            import webbrowser
            try:
                if url:
                    webbrowser.open(url)
                    self._toast_msg('已打开：%s' % name)
                else:
                    import urllib.parse
                    webbrowser.open(brand.BUILTIN_SEARCH_FALLBACK
                                    + urllib.parse.quote(name))
                    self._toast_msg('已在百度搜索：%s' % name)
            except Exception as e:
                self._toast_msg('打开失败：' + str(e))
            return
        if kind == 'url':
            import webbrowser
            try:
                webbrowser.open(tgt)
                self._toast_msg('已打开网址：%s' % tgt)
            except Exception as e:
                self._toast_msg('打开失败：' + str(e))
            return
        if kind in ('file', 'dir'):
            desktop_data.bump_usage(tgt)
            _nm = ''
            if isinstance(item, dict):
                _nm = str(item.get('name') or '')
            if not _nm:
                _nm = os.path.splitext(os.path.basename(str(tgt).rstrip('\\/')))[0] or str(tgt)
            try:
                os.startfile(tgt)   # 文件走默认程序；目录由资源管理器打开
                self._toast_msg('已打开：%s%s'
                                % (os.path.basename(tgt.rstrip('\\/')) or tgt,
                                   suffix))
                # 设置「启动单个软件,亚蓝最小化」→ 启动后自动让位
                if prefs.minimize_after_launch():
                    QTimer.singleShot(600, self._minimize_to_tray)  # build119：标准最小化到任务栏
            except Exception as e:
                # 2026-12-15 修复：程序文件不在本机（如装在已断开的 E 盘）时，
                # 旧版把 ShellExecute 的「[WinError 1223] 用户取消」原样糊在
                # 状态栏，用户只看到一堆乱码。改为识别快捷方式真实目标，
                # 给出人话原因，并提供「重新定位程序 / 从列表移除」两个出口。
                if not self._handle_launch_failure(tgt, _nm, item, e):
                    self._toast_msg('打开失败：' + str(e))
            return
        # build236：不再叫用户补回原件 —— 桌面文件当初是软件自己搬进
        # 保险箱的（manifest 有 src→dst），桌面根本没原件，用户没东西可拖。
        # 找不到时如实说「当初收纳到哪 / 现已不在」，出口只有删除死登记。
        why = note or '原文件已不在收纳目录；可删除这条记录'
        _nm2 = ''
        if isinstance(item, dict):
            _nm2 = str(item.get('name') or '')
        if not _nm2:
            _nm2 = os.path.splitext(os.path.basename(str(path or '').rstrip('\\/')))[0] or str(path or '')
        # 2026-12-15：失效的是软件/快捷方式/程序，不再只给一句「无法打开」，
        # 同样走「说清原因 + 重新定位 / 从列表移除」对话框。
        if self._looks_like_program(path, item):
            if self._handle_launch_failure(path, _nm2, item, None, why):
                return
        self._toast_msg('无法打开：%s（%s）'
                        % (path or '（无路径）', why))

    # ---------- 2026-12-15：启动失败的可解释化 + 重新定位 / 移除 ----------
    def _remap_stale_app_path(self, p):
        """把旧版随包插件/自身条目的 E:\\wokBudyy\\YlanDM_app\\… 路径映射到
        当前程序目录下的同相对路径（文件确实存在才换）。

        1.3.15 重建后程序在 C:\\Users\\...\\YlanDM_app，但老 user_items.json 里
        「系统工具」5 个插件条目与「YlanDM.exe」自身条目仍写死旧 E 盘路径；
        E 盘断开后它们全都点不开。这里只在显示/打开时做只读重映射，不改数据。
        """
        if not isinstance(p, str) or not p:
            return p
        try:
            if os.path.exists(p):
                return p
        except Exception:
            return p
        import re as _re
        m = _re.match(r'^[A-Za-z]:[\\/]+wokBudyy[\\/]+YlanDM_app[\\/]+(.+)$',
                      p, _re.I)
        if not m:
            return p
        rel = m.group(1).replace('/', os.sep).replace('\\', os.sep)
        try:
            cand = os.path.join(brand.APP_ROOT, rel)
            if os.path.exists(cand):
                return cand
        except Exception:
            pass
        return p

    def _looks_like_program(self, path, item=None):
        p = str(path or '').lower()
        if p.endswith(('.lnk', '.exe', '.msi', '.bat', '.cmd', '.url')):
            return True
        if getattr(self, 'tab', '') == '桌面软件':
            return True
        if isinstance(item, dict) and str(item.get('src') or '') == 'runinfo':
            return True
        return False

    def _handle_launch_failure(self, tgt, name, item, exc=None, missing_note=''):
        """启动失败统一出口。返回 True 表示已处理（弹窗或提示），False 交回调用方。

        顺序：
          1) 快捷方式(.lnk)目标本身存在 → 直接拉起目标 exe（绕开 ShellExecute 偶发失败）；
          2) 目标缺失 → 判断是「磁盘没连」还是「文件已没」→ 弹窗说明 + 重新定位/移除；
          3) 无目标可解析 / ShellExecute 1223 等 → 仅对程序类条目弹窗，其余给提示。
        """
        low = str(tgt or '').lower()
        real = ''
        if low.endswith('.lnk'):
            try:
                real = (desktop_data.shortcut_info(tgt) or {}).get('target') or ''
                real = real.strip()
            except Exception:
                real = ''
        if real and os.path.exists(real):
            try:
                os.startfile(real)
                self._toast_msg('已打开：%s'
                                % (name or os.path.basename(real)))
                if prefs.minimize_after_launch():
                    QTimer.singleShot(600, self._minimize_to_tray)
                return True
            except Exception as e2:
                exc = e2
        winerr = None
        try:
            winerr = getattr(exc, 'winerror', None) if exc is not None else None
        except Exception:
            winerr = None
        if real and not os.path.exists(real):
            drive = os.path.splitdrive(real)[0]
            if drive and not os.path.exists(drive + os.sep):
                head = ('「%s」装在 %s 盘，但这个磁盘现在没连到电脑（或已移除），'
                        '所以启动不了。' % (name, drive))
                body = ('程序原位置：%s\n\n'
                        '如果软件已重装或搬到别的盘，可点「重新定位程序」'
                        '指向它的 .exe；否则请重新安装后再从列表打开。' % real)
            else:
                head = '「%s」的程序文件已经不在这台电脑上，所以启动不了。' % name
                body = ('程序原位置：%s\n\n'
                        '可点「重新定位程序」指向它现在的位置；'
                        '不需要的话可点「从列表移除」。' % real)
            self._offer_relink_dialog(name, tgt, item, head, body)
            return True
        looks = self._looks_like_program(tgt, item)
        if looks or winerr in (2, 3, 1155, 1223):
            head = '系统没能启动「%s」。' % name
            body = ('可能原因：程序已被卸载或移动，或快捷方式指向的磁盘未连接。'
                    + ('\n原位置：%s' % tgt if tgt else '')
                    + ('\n%s' % missing_note if missing_note else '')
                    + '\n\n可点「重新定位程序」指向程序现在的位置，'
                      '或点「从列表移除」把这条失效记录清掉。')
            self._offer_relink_dialog(name, tgt, item, head, body)
            return True
        return False

    def _offer_relink_dialog(self, name, path, item, head, body):
        """说明为什么启动不了，并给「重新定位程序 / 从列表移除 / 关闭」。"""
        try:
            box = QMessageBox(self)
            box.setWindowTitle('无法启动')
            box.setIcon(QMessageBox.Warning)
            box.setText(head)
            box.setInformativeText(body)
            b_loc = box.addButton('重新定位程序…', QMessageBox.AcceptRole)
            b_rm = box.addButton('从列表移除', QMessageBox.DestructiveRole)
            b_no = box.addButton('关闭', QMessageBox.RejectRole)
            box.setDefaultButton(b_loc)
            box.exec_()
            clicked = box.clickedButton()
        except Exception as e:
            self._toast_msg('无法启动：%s（%s）' % (name, e))
            return
        if clicked is b_loc:
            self._relink_item(name, path, item)
        elif clicked is b_rm:
            self._remove_dead_item(name, path)

    def _remove_dead_item(self, name, path):
        n = 0
        try:
            n = nn_data.remove_user_item_path(path)
        except Exception:
            n = 0
        if not n:
            try:
                self._hide_local_item(name)
            except Exception:
                pass
        try:
            self._items = self._current_items()
        except Exception:
            pass
        try:
            self._render_cache.clear()
        except Exception:
            pass
        try:
            self._render()
        except Exception:
            pass
        self._toast_msg('已从列表移除：%s' % name)

    def _relink_item(self, name, old_path, item=None):
        """让用户挑一个新的 .exe，把清单里这条失效记录改指向它并立即启动。"""
        try:
            from PyQt5.QtWidgets import QFileDialog
        except Exception:
            return
        start = ''
        for c in ((item or {}).get('target') or '', old_path):
            try:
                d = os.path.dirname(str(c).replace('/', os.sep))
                if d and os.path.isdir(d):
                    start = d
                    break
            except Exception:
                pass
        if not start:
            for d in (os.environ.get('ProgramFiles', r'C:\Program Files'),
                      os.environ.get('ProgramFiles(x86)',
                                     r'C:\Program Files (x86)')):
                if d and os.path.isdir(d):
                    start = d
                    break
        f, _sel = QFileDialog.getOpenFileName(
            self, '选择「%s」的程序' % name, start,
            '程序 (*.exe *.bat *.cmd *.msi);;所有文件 (*.*)')
        if not f:
            return
        f = os.path.normpath(f)
        if not os.path.isfile(f):
            return
        it = dict(item) if isinstance(item, dict) else {}
        new_item = {'name': it.get('name') or name, 'path': f, 'kind': 'file'}
        try:
            new_item['mtime'] = os.path.getmtime(f)
        except Exception:
            pass
        for extra in ('icon', 'icon_asset', 'origin'):
            if it.get(extra):
                new_item[extra] = it[extra]
        ok = False
        try:
            ok = nn_data.replace_user_item(self.cat, self.tab, old_path,
                                           new_item)
        except Exception:
            ok = False
        if not ok:
            try:
                os.startfile(f)
                self._toast_msg('已启动：%s' % (name or os.path.basename(f)))
            except Exception as e:
                self._toast_msg('启动失败：%s' % e)
            return
        try:
            self._items = self._current_items()
        except Exception:
            pass
        try:
            self._render_cache.clear()
        except Exception:
            pass
        try:
            self._render()
        except Exception:
            pass
        self._toast_msg('已重新定位：%s' % name)
        try:
            os.startfile(f)
            if prefs.minimize_after_launch():
                QTimer.singleShot(600, self._minimize_to_tray)
        except Exception as e:
            self._toast_msg('已保存新位置，但启动失败：%s' % e)

    def dragEnterEvent(self, ev):
        """拖入：本地文件/文件夹，或浏览器拖来的网页链接/纯文本网址。"""
        if ev.mimeData().hasUrls() or ev.mimeData().hasText():
            ev.acceptProposedAction()
        else:
            ev.ignore()

    def dragMoveEvent(self, ev):
        if ev.mimeData().hasUrls() or ev.mimeData().hasText():
            ev.acceptProposedAction()

    def dropEvent(self, ev):
        """拖入文件/目录 → 当前分类；拖入网页链接 → 统一归「网址」分类。

        2026-11-10：从浏览器地址栏拖网址进来也要能添加，且自动抓标题、归到
        「网址」分类（与右键「添加网址」完全同一条链路）。
        """
        md = ev.mimeData()
        all_urls = list(md.urls()) if md.hasUrls() else []
        local = [u.toLocalFile() for u in all_urls if u.isLocalFile()]
        remote = [u.toString().strip() for u in all_urls
                  if (not u.isLocalFile()
                      and u.scheme().lower() in ('http', 'https'))]
        if not local and not remote and md.hasText():
            txt = (md.text() or '').strip()
            first = txt.splitlines()[0].strip() if txt else ''
            if first.lower().startswith(('http://', 'https://', 'www.')):
                remote = [first]
        added = 0
        stashed = 0
        paths = []
        for p in local:
            if not os.path.exists(p):
                continue
            name = os.path.basename(os.path.normpath(p)) or p
            reg_path, origin = p, ''
            # ★ build221：拖进软件 = 搬进保险箱（桌面不再留原件）。
            #   只搬桌面来源；别处拖来的仍只登记，绝不动用户别处的文件。
            #   搬成后登记 path 必须指向收纳后的新路径 —— 否则图标变占位、
            #   点击打不开（与 build220 修的是同一类路径失效问题）。
            if drop_move_enabled():
                try:
                    dest = desktop_data.stash_file(p, self._root)
                except Exception:
                    dest = None
                if dest:
                    reg_path, origin = dest, p
                    stashed += 1
            try:
                mt = os.path.getmtime(reg_path)
            except OSError:
                mt = 0
            it = {
                'name': name,
                'path': reg_path,
                'mtime': mt,
                'kind': 'file' if os.path.isfile(reg_path) else 'dir',
            }
            if origin:
                it['origin'] = origin      # 原桌面路径，便于还原/追溯
            nn_data.add_user_item(self.cat, self.tab, it)
            paths.append(reg_path)
            added += 1
        ev.acceptProposedAction()
        # ★ 2026-11-03：先把这几个新条目的系统图标同步提取进缓存，再渲染。
        #   否则新条目会先以通用占位图标出现，等后台预提取线程下一轮（最长
        #   1.2s）才换成真图标 —— 用户看到的就是「拖进去没有立即显示」。
        #   单文件首次提取 5~30ms（含磁盘缓存写入），拖几个也只多几十毫秒。
        if paths:
            try:
                import icon_util
                for p in paths:
                    icon_util.file_icon(p, 32)
            except Exception:
                pass
        if remote:
            for r in remote:
                self._create_url_shortcut('', r)
            if len(remote) > 1:
                self._toast_msg('已添加 %d 个网址到「网址」分类，标题正在自动获取…'
                                % len(remote))
            return
        # 拖入的多为本机语义页（文件/桌面文件等）：清掉该页缓存，保证扫描结果
        # 与用户条目合并后立即反映在画面上
        self._render_cache.clear()
        self._render()
        if stashed:
            self._toast_msg('已收纳 %d 项到软件，桌面已移除（可用「一键还原」放回）'
                            % stashed)
        else:
            self._toast_msg('已添加 %d 项到「%s / %s」' % (added, self.cat, self.tab)
                            if added else '没有可添加的文件')

    # ---------- 全盘秒搜（A 方案：结果并进图标网格，界面零新增控件） ----------
    def _ensure_fs_cache(self):
        """build257：首次全盘搜索时按需载入上次索引缓存（幂等、后台、不占启动）。

        启动期绝不读 83MB pkl：原程序实测它会在上屏后 ~4s 造成 445ms 主线程
        打断 + 150MB 内存尖峰。20s 的 build_async 会自然填好索引；若用户
        在那之前搜索，才起后台线程 load_cache()，完成后 put('cache_ready')
        让 _poll_fs 重查当前词。重建失败也由这条路径兜底。
        """
        if getattr(self, '_fs_cache_state', None) != 'idle':
            return False
        mod = None
        try:
            mod = _fs_mod()
            # 后台重建已完成 → 索引已在内存，无需再读旧缓存
            if mod.is_ready() and (mod.count() or 0) > 20:
                self._fs_cache_state = 'ready'
                return False
        except Exception:
            pass
        self._fs_cache_state = 'loading'
        self._fs_cache_pending = 1
        self._start_fs_poll()          # 主线程启动轮询，保证 cache_ready 被消费
        _mod = mod

        def _work():
            n = 0
            try:
                n = (_mod or _fs_mod()).load_cache()
            except Exception:
                n = 0
            self._fs_cache_state = 'ready' if n else 'empty'
            try:
                self._fs_q.put(('cache_ready', n))
            except Exception:
                pass

        threading.Thread(target=_work, daemon=True,
                         name='ylan-fs-cache-lazy').start()
        return True

    def _schedule_idle_fs_rebuild(self):
        """build259：只在「用户用过全盘搜索 + 已空闲」后才刷新一次索引。

        启动期零扫盘。首次搜索由 load_cache() 立即给出旧索引结果，重建只
        负责新鲜度：等用户 30s 无操作才起；期间有任何点击/按键/滚轮就
        顺延 10s，绝不在用户正在看搜索结果时抢磁盘和 GIL。
        _fs_rebuild_scheduled 幂等，整个进程最多一次；YLAN_NO_FS_REBUILD=1
        可完全禁用（回归用）。用户从不搜索 → 这条路径永远不会被触发。
        """
        if getattr(self, '_fs_rebuild_scheduled', False):
            return
        if os.environ.get('YLAN_NO_FS_REBUILD') == '1':
            return
        self._fs_rebuild_scheduled = True

        def _try():
            try:
                if self._fs_index_started:
                    return
                if time.time() - getattr(self, '_last_user_t', 0.0) < 30.0:
                    QTimer.singleShot(10000, _try)
                    return
                self._start_fs_index()
            except Exception:
                pass
        QTimer.singleShot(30000, _try)

    def _start_fs_index(self):
        """延后建索引：后台线程扫盘，完成经队列通知主线程。"""
        if self._fs_index_started:
            return
        self._fs_index_started = True
        self._fs_build_pending = 1
        self._start_fs_poll()
        try:
            _fs_mod().build_async(self._fs_q)
        except Exception:
            self._fs_build_pending = 0

    def _start_fs_poll(self):
        t = getattr(self, '_fs_poll', None)
        if t is not None and not t.isActive():
            t.start()

    def _schedule_fs_query(self):
        """输入防抖：连续打字只发最后一次查询，不每键起一个线程。"""
        t = getattr(self, '_fs_debounce', None)
        if t is not None:
            t.start()          # singleShot 重复 start 会重置计时

    def _run_fs_query(self):
        q = (self._search or '').strip()
        if not q:
            self._fs_hits = []
            self._fs_query = ''
            self._fs_token += 1
            return
        self._ensure_fs_cache()       # build257：启动期零加载，首次搜索才读缓存
        try:
            mod = _fs_mod()
        except Exception:
            return
        # ★ build416「一句话搜索」：全盘也用剥掉口语词后的关键词串查询，
        #   "帮我找微信" → 查 "微信"；fs_index 本身支持空格多词，无需改它。
        fs_text = _sq_parse(q)['fs_text'] or q
        self._fs_token += 1
        self._fs_pending += 1
        self._start_fs_poll()
        mod.query_async(fs_text, self._fs_q, self._fs_token)

    def _poll_fs(self):
        got = []
        while True:
            try:
                got.append(self._fs_q.get_nowait())
            except queue.Empty:
                break
        dirty = False
        for msg in got:
            if not msg:
                continue
            if msg[0] == 'cache_ready':
                # build257：按需载入的上次索引就绪 → 重查当前词（之前可能查空索引）
                self._fs_cache_pending = 0
                if (self._search or '').strip():
                    self._run_fs_query()
                # build259：缓存结果已经给到用户，才安排一次「空闲时刷新索引」。
                # 启动期绝不触发；用户没搜过 → 这段代码根本不会走到。
                self._schedule_idle_fs_rebuild()
                continue
            if msg[0] == 'ready':
                self._fs_build_pending = 0
                # 索引刚建好时若已有搜索词，重查一次（之前可能查的是空索引）
                if (self._search or '').strip():
                    self._run_fs_query()
                else:
                    # 让用户直观看到索引覆盖到哪些盘（回应「只搜 C 盘」）
                    try:
                        cov = _fs_mod().coverage()
                        if cov.get('drives'):
                            self._toast_msg('全盘索引就绪：%d 项 · 已覆盖 %s'
                                            % (cov['count'],
                                               ' '.join(cov['drives'])))
                    except Exception:
                        pass
                continue
            if msg[0] != 'hits':
                continue
            _, token, text, hits, backend = msg
            self._fs_pending = max(0, self._fs_pending - 1)
            # ★ build416：text 是解析后的关键词串（如"帮我找微信"→"微信"），
            #   与当前搜索词解析结果比对；token 已保证最新，双保险防旧结果覆盖。
            _cur_fs = _sq_parse(
                (self._search or '').strip())['fs_text']
            if (token != self._fs_token
                    or (text or '').strip().lower() != _cur_fs.strip().lower()):
                continue        # 过期结果，丢弃，绝不覆盖新词的画面
            self._fs_hits = list(hits or [])
            # _fs_query 存用户原句，与 _display_items 的 q 同口径（结果并入网格）
            self._fs_query = (self._search or '').strip().lower()
            self._fs_backend = backend or 'index'
            dirty = True
            if self._fs_hits:
                self._toast_msg('全盘搜到 %d 项 · 已显示在下方（%s）'
                                % (len(self._fs_hits),
                                   'Everything 加速'
                                   if self._fs_backend == 'everything'
                                   else '内置索引'))
        if dirty:
            # fs 结果不在 _render_key 的指纹里，必须清缓存才会出帧
            self._render_cache.clear()
            self._render()
        if (self._fs_pending <= 0 and self._fs_build_pending <= 0
                and getattr(self, '_fs_cache_pending', 0) <= 0
                and not self._fs_debounce.isActive()):
            self._fs_poll.stop()

    def _is_fs_path(self, path):
        """是否全盘搜索结果（这类文件只可打开，不能走删除 / 移出管理）。"""
        try:
            k = os.path.normcase(os.path.normpath(str(path or '')))
        except Exception:
            return False
        for h in (self._fs_hits or []):
            if isinstance(h, dict) and os.path.normcase(
                    os.path.normpath(str(h.get('path') or ''))) == k:
                return True
        return False

    def _fs_menu_action(self, key, ctx):
        p = ctx.get('path') or ''
        if not p:
            return
        if key == 'fs_open':
            try:
                os.startfile(p)
                self._toast_msg('已打开：' + os.path.basename(p))
            except Exception as e:
                self._toast_msg('打开失败：' + str(e))
        elif key == 'fs_open_dir':
            d = os.path.dirname(p)
            if os.path.isdir(d):
                try:
                    os.startfile(d)
                except Exception as e:
                    self._toast_msg('打开失败：' + str(e))
        elif key == 'fs_copy_path':
            try:
                QApplication.clipboard().setText(p)
                self._toast_msg('已复制完整路径')
            except Exception as e:
                self._toast_msg('复制路径失败：%s' % e)

    # ---------- build87：原生输入框（输入法接收器）同步链路 ----------
    def _ensure_search_edit(self):
        """build256：惰性补建输入法接收器（幂等）。

        首个 QLineEdit 会触发 Windows 输入法框架冷初始化，原程序实测
        1.1s（源码真实平台）～3/4s（冻编冷盘）。放在启动关键路径上就是
        「双击后卡五六秒」。这里只在真正需要输入 / 空闲时补建一次。
        """
        ed = getattr(self, '_search_edit', None)
        if ed is not None:
            return ed
        ed = _SearchEdit(self)
        self._search_edit = ed
        self._sync_search_edit_geometry()
        self._sync_search_text(self._search)
        # 父窗此时已经 show()，后建的子控件不会随父自动可见；不显式 show
        # 就是隐藏控件，setFocus() 拿不到焦点 → 中文输入法收不到组字。
        # 控件本身全透明、鼠标穿透，像素与原版（构造期创建）逐点一致。
        ed.show()
        return ed

    def _sync_search_edit_geometry(self):
        """与 paint.beautify_search 的白框对齐；窗口拉宽时按钮贴右，框随之变宽。"""
        ed = getattr(self, '_search_edit', None)
        if ed is None:
            return
        # paint: build249 起 x0=3, y0=64, y1=94, x1=W-6, btn_x0=x1-24
        btn_x0 = self.width() - 6 - 24
        ed.setGeometry(10, 66, max(40, btn_x0 - 14), 26)

    def _sync_search_text(self, text):
        """把 _search 写回 QLineEdit，屏蔽信号避免递归渲染。"""
        ed = getattr(self, '_search_edit', None)
        if ed is None or ed.text() == text:
            return
        ed.blockSignals(True)
        ed.setText(text)
        ed.setCursorPosition(len(text))
        ed.blockSignals(False)

    def _on_search_text(self, text):
        """原生输入框的内容变化 → 唯一真源 _search → 自绘 + 全盘查询。"""
        text = (text or '')[:40]
        # ★ build417：中文输入法按空格选字时，微软拼音/搜狗会把那一下空格
        #   一并 commit 给 QLineEdit，textChanged 把「微信 」整串写进 _search，
        #   自绘光标前就多出一段空白，要按退格才消掉。搜索词不需要尾随空格，
        #   这里剥掉并同步回输入框（屏蔽信号，不递归）；中间空格（如「QQ 微信」
        #   多词查询）原样保留，不影响 _sq_parse 的空格分词。
        stripped = text.rstrip()
        if stripped != text:
            ed = getattr(self, '_search_edit', None)
            if ed is not None:
                ed.blockSignals(True)
                ed.setText(stripped)
                ed.setCursorPosition(len(stripped))
                ed.blockSignals(False)
            text = stripped
        if text == self._search:
            return
        self._search = text
        self._reset_caret_blink()   # build422：打字时先亮，不被闪烁相位误伤
        self._render()
        self._schedule_fs_query()

    def _caret_blink_tick(self):
        """build422：500ms 翻转一次相位，只重绘叠加层（不碰缓存帧）。"""
        if not self._search_active:
            self._caret_blink_timer.stop()
            self._caret_blink_on = True
            return
        self._caret_blink_on = not self._caret_blink_on
        self.update()

    def _reset_caret_blink(self):
        """刚聚焦/正在输入时让光标先亮一拍，再按 500ms 周期闪。"""
        self._caret_blink_on = True
        if getattr(self, '_caret_blink_timer', None) is not None:
            self._caret_blink_timer.start(paintmod.CARET_BLINK_MS)

    def _draw_search_caret_blink(self, p):
        """build422：灭相时用白块盖掉缓存帧里的自绘竖线（约 3×20px）。

        与 _draw_notes_badge / _draw_rubber 同为 paintEvent 叠加层：不触发
        _render()，避免每次闪烁都做 1~1.5s 冷渲染。光标 x 由 paint 同款
        PIL 度量算出；空态 x14、有字态紧贴墨迹右边界，遮罩不压字。
        """
        if not self._search_active or self._caret_blink_on:
            return
        try:
            cx = paintmod.search_caret_x(self._search or '', self.width())
        except Exception:
            return
        p.save()
        p.fillRect(QRect(cx - 1, 70, 3, 20), QColor(255, 255, 255))
        p.restore()

    def _on_search_focus(self, on):
        on = bool(on)
        if self._search_active == on:
            # build423：点击路径已先置 True，focusIn 再进来会早退；这里也要
            # 保证定时器启动（键盘 Tab 聚焦同理），否则光标只会静态显示。
            if on:
                self._reset_caret_blink()
            return
        self._search_active = on
        if on:
            self._reset_caret_blink()
        else:
            self._caret_blink_timer.stop()
            self._caret_blink_on = True
        if not on:
            try:
                QApplication.inputMethod().reset()
            except Exception:
                pass
        self._render()

    def _focus_search_edit(self):
        """点击搜索框：把键盘/输入法焦点交给透明原生输入框。"""
        ed = self._ensure_search_edit()   # build256：首次点击在此补建，中文输入不丢
        self._sync_search_text(self._search)
        ed.setFocus()
        # ★ build423：点击路径在 _on_click 里先把 _search_active 置成 True，
        #   focusInEvent 里的 _on_search_focus(True) 因「状态没变」直接早退，
        #   build422 的定时器因此从未启动（用户看到光标固定不动）。
        #   _focus_search_edit 是点击搜索框的必经汇合点，必须在这里补启动。
        self._reset_caret_blink()
        try:
            QApplication.inputMethod().update(
                Qt.ImEnabled | Qt.ImCursorRectangle)
        except Exception:
            pass

    def _clear_search(self):
        self._search = ''
        self._search_active = False   # Esc 一定退出输入态（不依赖 focusOut 是否投递）
        self._fs_hits = []
        self._fs_query = ''
        self._fs_token += 1
        self._render_cache.clear()
        self._sync_search_text('')
        self._render()

    def _reset_transient_state(self):
        """切分类/切标签/关浮层面板：清掉搜索提交残留，恢复正常内容区。

        ★ build129 修「点聊天/助手再点桌面管理＝空白」：_commit_search 把提问
        留在 _search，网格被它过滤成空；助手/聊天面板是叠在内容区上的独立
        QWidget，切分类时既不关也不清搜索词，关掉面板就只剩壁纸＋拖入提示。
        两件事在这里一次收口。无残留时返回 False，不伤渲染缓存。
        """
        ap = getattr(self, '_assistw', None)
        cw = getattr(self, '_chatw', None)
        overlay_on = bool((ap is not None and ap.isVisible())
                          or (cw is not None and cw.isVisible()))
        if not (self._search or self._fs_hits or overlay_on):
            return False
        self._search = ''
        self._search_active = False
        self._fs_hits = []
        self._fs_query = ''
        self._fs_token += 1
        self._render_cache.clear()
        self._sync_search_text('')
        try:
            _ed = getattr(self, '_search_edit', None)
            if _ed is not None:
                _ed.clearFocus()
            QApplication.inputMethod().reset()
        except Exception:
            pass
        for w in (ap, cw):
            if w is not None and w.isVisible():
                w.hide()
        return True

    def _on_overlay_closed(self):
        """助手面板『关闭』：连搜索词一起清，别留一张空白内容区。

        build140：聊天已是独立弹窗，按钮关闭走 chat_panel._close_panel() 兜底
        调到此处时，主窗没开助手、也没搜索词，_reset_transient_state 返回 False，
        不会误伤；保留通用收口即可。
        """
        if self._reset_transient_state():
            self._render()

    def _commit_search(self):
        """回车 = 把搜索词交给本机助手，在内容区展开对话作答。

        2026-11-17「助手替换搜索框」：底层筛选 / 全盘查询一行不动（结果仍并进
        图标网格），只是提交时额外打开助手对话面板，把这句话当作第一问。
        """
        self._search_active = False
        self._render()
        self._run_fs_query()          # 回车立即查全盘，不等防抖
        q = (self._search or '').strip()
        if q:
            self._open_assistant(q)
        else:
            self._toast_msg('输入你想找的内容，回车问本机助手')

    def inputMethodQuery(self, prop):
        """告诉中文输入法：搜索框是否可输入、候选窗该贴在哪个位置。"""
        if prop == Qt.ImEnabled:
            return bool(self._search_active)
        if prop in (Qt.ImCursorRectangle, Qt.ImMicroFocus):
            x = 14
            try:
                # ★ build419：与 _SearchEdit / paint 自绘统一为 12 像素字体，
                #   否则候选窗也按 12 磅摆到自绘文字右侧，看着像多一段空白。
                _imf = QFont('Microsoft YaHei')
                _imf.setPixelSize(12)
                x += QFontMetrics(_imf).width(self._search or '')
            except Exception:
                pass
            return QRect(min(x, 220), 66, 2, 22)
        return super().inputMethodQuery(prop)

    def inputMethodEvent(self, ev):
        """接住中文输入法的提交串，写进自绘搜索词并触发筛选 / 全盘查询。

        英文态仍走 keyPressEvent；输入法组字期间 Qt 不会把可打印字符
        重复送进 keyPressEvent，所以这里不做去重，避免误吞正常打字。
        """
        if not self._search_active:
            ev.ignore()
            return
        commit = ev.commitString() or ''
        # ★ build417：同 _on_search_text，输入法提交串尾部空格一并剥掉，
        #   免得两个入口口径不一致又冒出尾随空白。
        add = ''.join(ch for ch in commit if ch.isprintable()).rstrip()
        if add:
            room = 40 - len(self._search)
            if room > 0:
                self._search += add[:room]
                self._reset_caret_blink()   # build422：输入法提交后光标先亮
                self._render()
                self._schedule_fs_query()
        ev.accept()

    def keyPressEvent(self, ev):
        """搜索框键盘输入：聚焦时接收文字/退格/回车/Esc，并实时筛选内容区。

        2026-11-06 新增：Ctrl+A 全选内容区图标（与右键「全部选择」同一路径、
        同一提示文案）。搜索输入态下 Ctrl+A 不抢键（否则会把 'a' 灌进搜索词）。
        """
        # ★ build233：非搜索态 Esc = 取消选择 / 中断框选（搜索态留给清空搜索词）
        if (ev.key() == Qt.Key_Escape and not self._search_active
                and msel.enabled()):
            had = (bool(self._selected)
                   or getattr(self, '_rubber_active', False))
            self._clear_rubber()
            if self._selected:
                self._selected.clear()
            self._sel_anchor = None
            if had:
                self._render()
                self._toast_msg('已取消选择')
                return
        if ev.key() == Qt.Key_A and (ev.modifiers() & Qt.ControlModifier):
            if self._search_active:
                return          # 输入态：留给文本语义，不当字符灌入
            self._content_menu_action('select_all', '全部选择')
            return
        if not self._search_active:
            return
        k = ev.key()
        # 输入态忽略 Ctrl/Alt 组合键：Ctrl+X 等不应变成字符进搜索词
        if ev.modifiers() & (Qt.ControlModifier | Qt.AltModifier):
            return
        if k == Qt.Key_Escape:
            self._search_active = False
            self._clear_search()
            return
        if k in (Qt.Key_Return, Qt.Key_Enter):
            self._commit_search()
            return
        if k == Qt.Key_Backspace:
            self._search = self._search[:-1]
            self._sync_search_text(self._search)
            self._reset_caret_blink()   # build422：退格后光标先亮
            self._render()
            self._schedule_fs_query()
            return
        t = ev.text()
        if t and t.isprintable() and len(self._search) < 40:
            self._search += t
            self._sync_search_text(self._search)
            self._reset_caret_blink()   # build422：打字后光标先亮
            self._render()
            self._schedule_fs_query()
            return

    def mouseDoubleClickEvent(self, ev):
        x, y = self._to_std(ev.x(), ev.y())
        if y > 130:
            idx = self._content_index_at(x, y)
            if idx is not None:
                it = self._visible_items()[idx]
                path = it.get('path') if isinstance(it, dict) else ''
                # build235：目录 / 网址 / 快捷方式目标 / 失效路径自愈全部交给
                # open_target.resolve()，不再用 os.path.isfile 一刀切。
                # 拿不到目标时由 _launch 统一给可见 toast，绝不静默无反应。
                self._launch(path, it)
                return
        super().mouseDoubleClickEvent(ev)

    def _on_click(self, pos, win_pos=None, mods=0):
        # pos 是 _to_std 后的**标准帧坐标**；win_pos 是鼠标原始窗口坐标，
        # 仅供 footer_hit_key 判定「是否真的落在贴底栏带」。
        x, y = pos.x(), pos.y()
        win_pos = win_pos if win_pos is not None else pos
        # ★ build139 兜底：助手面板可见时，落在其几何内的点击一律不命中底下
        #   网格图标（面板自身已吞事件；这里是双保险，防边缘穿透）。
        #   build140：聊天已改独立弹窗，不叠在主窗上，无需此处兜底。
        _aw = getattr(self, '_assistw', None)
        if _aw is not None and _aw.isVisible() and _aw.geometry().contains(win_pos):
            return
        if os.environ.get('NN_CLICK_DEBUG'):
            try:
                with open('_click_debug.log', 'a', encoding='utf-8') as _f:
                    _f.write('CLICK raw=(%d,%d) w=%dx%d tab=%s cat=%s\n'
                             % (x, y, self.width(), self.height(), self.tab, self.cat))
            except Exception:
                pass
        # 点搜索框以外任何地方 → 搜索框失焦（光标消失，筛选结果保留）
        if self._search_active and not SEARCH_INPUT_RECT.contains(x, y):
            self._search_active = False
            try:
                _ed = getattr(self, '_search_edit', None)
                if _ed is not None:
                    _ed.clearFocus()   # build87：原生输入框一起失焦
                QApplication.inputMethod().reset()
            except Exception:
                pass
            self._render()
        if CLOSE_RECT.contains(x, y):
            self.close()
            return
        if MIN_RECT.contains(x, y):
            self._minimize_to_tray()   # build116：系统原生最小化在原程序触发进程退出
            return
        if MAX_RECT.contains(x, y):
            self._toggle_maximize()
            return
        if y < TITLE_H:
            return  # 标题栏空白处（非按钮）不处理
        for i, r in enumerate(TOOLBAR):
            if r.contains(x, y):
                if i == 2:                       # 音乐（Skin/music.png 比对确认）
                    self._open_music()
                elif i == 3:                     # 锁屏（Skin/lock.png）
                    self._open_screenlock()
                elif i == 4:                     # 换肤（Skin/changeskin.png）
                    self._open_skin_panel()
                elif i == 5:                     # 意见反馈（Skin/feedback.png）
                    self._open_feedback()
                elif i == 0:                     # 百科 → 百度百科检索当前项
                    self._open_baike()
                elif i == 1:                     # 消息（Skin/imgMessage.png）
                    self._open_messages()
                else:
                    self._toast_msg('%s（暂无此功能）' % TOOLBAR_NAMES[i])
                return
        if GRID_RECT.contains(x, y):
            self._open_display_menu(pos)
            return
        if SEARCH_BTN_RECT.contains(x, y):
            # 放大镜按钮 = 助手提交（等同回车）：退出输入态、查全盘、展开对话
            self._search_active = False
            try:
                _ed = getattr(self, '_search_edit', None)
                if _ed is not None:
                    _ed.clearFocus()
            except Exception:
                pass
            self._render()
            self._run_fs_query()          # 点放大镜也立即查全盘
            q = (self._search or '').strip()
            if q:
                self._open_assistant(q)
            else:
                self._toast_msg('输入你想找的内容，点放大镜问本机助手')
            return
        if SEARCH_INPUT_RECT.contains(x, y):
            # build87：焦点交给视觉透明的原生 QLineEdit，中文输入法才收得到
            # 组字/候选；主窗仍负责自绘文字与命中，鼠标穿透保持原样。
            self._search_active = True
            self._focus_search_edit()
            self._render()
            return
        if SEARCH_RECT.contains(x, y):
            return      # 搜索栏内但非输入框/按钮的空白，忽略
        # ★ 2026-11-14：左右箭头门控统一（旧代码只给左箭头加 tab_has_buttons，
        #   hover/cursor 又两个都加，三处口径不一致），并在滚档后重算标签命中框
        #   ——tab_rects 来自 tab_layout，随档位变化，不重算会「看得见却点不着」。
        _tab_btn_on = paintmod.tab_has_buttons(self.cat)
        if _tab_btn_on and paintmod.TAB_BTN_L_RECT[0] <= x <= paintmod.TAB_BTN_L_RECT[2] and \
                paintmod.TAB_BTN_L_RECT[1] <= y <= paintmod.TAB_BTN_L_RECT[3]:
            paintmod.tab_scroll_by(-1, self.cat)   # ◄ 左滚一块（不动选中，原程序同）
            self.tab_rects = self._compute_tab_rects()
            self._render()
            return
        if _tab_btn_on and paintmod.TAB_BTN_R_RECT[0] <= x <= paintmod.TAB_BTN_R_RECT[2] and \
                paintmod.TAB_BTN_R_RECT[1] <= y <= paintmod.TAB_BTN_R_RECT[3]:
            paintmod.tab_scroll_by(1, self.cat)    # ► 右滚一块
            self.tab_rects = self._compute_tab_rects()
            self._render()
            return
        for name, r in self.tab_rects:
            if r.contains(x, y):
                self._set_tab(name)
                return
        if TAB_PLUS_RECT.contains(x, y) and not self._notes_plus_blocked():
            self._new_group_by_plus()
            return
        fk = footer_hit_key(x, y, win_pos.y(), self.height())
        if fk is not None:
            if fk == 'gear':
                # 牛头（原原程序 logo 位置）：2026-11-08 原程序活体点击确认，
                # 原程序弹的是 10 项主菜单（MenuWnd 150x235，第 7 项「设置中心」），
                # 不是直接打开设置窗口。主菜单里点「设置中心」才进设置中心。
                self._open_main_menu()
            elif fk == 'tools':
                self._open_tools_menu(pos)
            elif fk == 'peacock':
                # 亚蓝官方 logo：点击进入亚蓝官网（2026-11-06 起为 www.eake.cn）
                self._open_site(brand.SITE_HOME, '亚蓝官网')
            elif fk in ('genhub', 'ghost', 'artwork'):
                # 2026-11-26 用户更正：昨天误把这里当成产品中心；GenHub 底栏
                # 入口必须回 /genhub-cn/ 专属页。图标名与 tooltip 一律不动。
                # 故意不改 brand.py：它参与主窗渲染指纹，改了会作废首帧缓存、
                # 让用户下一次启动回退到 2.7s 冷渲染。
                _links = {
                    'genhub':  (brand.SITE_PRODUCT_GENHUB, 'GenHub'),
                    'ghost':   (brand.SITE_PRODUCT_GHOST, '精灵位置'),
                    'artwork': (brand.SITE_ARTWORK, '调度'),
                }
                _url, _title = _links[fk]
                self._open_site(_url, _title)
            elif fk == 'chat':
                self._toggle_chat()
            else:
                self._toast_msg(fk)
            return
        for i, r in enumerate(dock_rects()):
            if r.contains(x, y):
                ci = dock_cat_index(i)
                if ci < 0:
                    self._toggle_notes_inline()  # 左侧「签」→ 内容区便签面板
                else:
                    self._set_cat(ci)
                return
        # 内容区：单击条目 → 选中/取消选中
        if y > 130:
            idx = self._content_index_at(x, y)
            if idx is not None:
                disp = self._visible_items()
                it = disp[idx]
                path = it.get('path') if isinstance(it, dict) else ''
                if path:
                    # 设置中心「打开文件方式：单击打开」→ 单击即启动
                    if prefs.single_click_open():
                        self._selected = {path}
                        self._sel_anchor = None
                        self._render()
                        self._launch(path)
                        return
                    # ★ build233：默认仍是旧 toggle 累加；Shift 连选 / standard
                    #   模式 / 整关回退全部集中在 multi_select.apply_click。
                    if msel.enabled():
                        self._selected, self._sel_anchor = msel.apply_click(
                            self._selected, path, disp, idx,
                            getattr(self, '_sel_anchor', None),
                            ctrl=bool(mods & Qt.ControlModifier),
                            shift=(bool(mods & Qt.ShiftModifier)
                                   and msel.shift_enabled()))
                    else:
                        if path in self._selected:
                            self._selected.discard(path)
                        else:
                            self._selected.add(path)
                        self._sel_anchor = idx
                    self._render()
                    self._toast_msg('已选 %d 项' % len(self._selected))
                return

    # ---------- 右键菜单（逐像素 自绘，文字/尺寸来自原程序实测）----------
    def _on_right_click(self, pos):
        x, y = pos.x(), pos.y()
        kind = None
        ctx = {}
        for i, r in enumerate(dock_rects()):
            if r.contains(x, y):
                kind = 'side'
                ctx['dock_index'] = i          # dock i → CATS[i]（含自定义分类）
                break
        if kind is None and x < 34 and y >= 95:
            # 原程序行为（2026-11-02 活体实证）：左栏【整列】右键——包括图标之间
            # 与图标下方的空白——都弹侧栏菜单，而不是落到内容区菜单。
            # ★ 2026-11-14：就近映射改用 dock_rects() 的真实几何，否则自定义
            #   分类区域（y254+）会被错误归到「网址」（旧 centers 只到 245）。
            kind = 'side'
            rs = dock_rects()
            ctx['dock_index'] = min(
                range(len(rs)),
                key=lambda i: abs((rs[i].y() + rs[i].height() / 2.0) - y))
        if kind is None:
            for idx, (name, r) in enumerate(self.tab_rects):
                if r.contains(x, y):
                    kind = 'tab'
                    # ★ 2026-11-06 修复「左移/右移分组无效」第二根因：
                    # tab_rects 来自 tab_layout（可见标签，受 ◄► 滚动档位影响），
                    # 它的下标 idx 并不等于 cat['tabs'] 的真实下标。旧代码直接把
                    # idx 当真实下标传给 _tab_menu_action → 有滚动偏移时移动了
                    # 屏幕外的组，看起来「点了没反应」。这里按标签名反查真实下标，
                    # 同时保证菜单项的「左移/右移」显隐判定也用真实下标。
                    _all = nn_data.tabs_of(self.cat)
                    try:
                        ctx['tab_index'] = _all.index(name)
                    except ValueError:
                        ctx['tab_index'] = idx
                    ctx['tab_name'] = name
                    break
        if kind is None and 95 <= y <= 130 and x > 34:
            # 原程序行为（2026-11-02 活体实证 r5_1R）：标签行【空白带】右键
            # 同样弹组菜单（新建公共组/重命名分组/左移分组/删除组），并非无反应。
            # 按当前选中分组为上下文（原程序当时选中末组 → 菜单含「左移分组」）。
            kind = 'tab'
            names = nn_data.tabs_of(self.cat)
            try:
                ctx['tab_index'] = names.index(self.tab)
            except ValueError:
                ctx['tab_index'] = 0
            ctx['tab_name'] = self.tab
        if kind is None and y > 130:      # 内容区（含空白）
            kind = 'content'
            idx = self._content_index_at(x, y)
            if idx is not None:
                kind = 'item'
                ctx['index'] = idx
                it = self._visible_items()[idx]
                ctx['path'] = it.get('path', '')
                ctx['name'] = it.get('name', '')
                ctx['target'] = it.get('target', '')
                ctx['src'] = it.get('src', '')
                # 右键卡片即选中并高亮：让弹出的菜单明确指向你点的这张卡。
                # 已在多选集里则保持多选，否则单选该卡（与系统资源管理器一致）。
                if ctx['path'] and ctx['path'] not in self._selected:
                    self._selected = {ctx['path']}
                    self._render()
        if kind is None:
            return
        # 内容区右键：「放入回收站」「删除」仅在有选中图标时出现（原程序行为）
        # 左栏分类菜单：未登录隐藏私有选项卡项，登录后显示
        # 标签行菜单：按登录态 + 当前分组位置上下文显隐（左移/右移分组）
        override = None
        if kind == 'side':
            _ci = dock_cat_index(ctx.get('dock_index', 0))
            override = menumod.build_side_menu_items(
                accounts.logged_in(),
                _ci, len(nn_data.CATS),
                is_builtin=0 <= _ci < BASE_CAT_COUNT)
        elif kind == 'tab' and 'tab_index' in ctx:
            ci = nn_data.cat_index(self.cat)
            n = len(nn_data.CATS[ci]['tabs']) if ci >= 0 else 0
            override = menumod.build_tab_menu_items(
                ctx['tab_index'], n, accounts.logged_in())
            if ctx.get('tab_name') == '系统目录':
                override = list(override) + [('一键扫描', 'sysdir_scan')]
        elif kind == 'item':
            # 原程序实测（2026-11-04 活体对比）：网址类条目右键菜单比文件类少
            # 「访问目录」「移动到」两项——网址无本地目录可访问、无同组移动语义。
            # 克隆此前两种都给 10 项，与原程序对不上（用户报「右边坏」）。这里对
            # nn: 网址项隐藏这两项，使其与原程序一致变为 8 项。文件类条目保持原样。
            try:
                _vis = self._visible_items()
                if not _vis:
                    # ★ build130：右键选中会触发 _render()，帧提交中命中列表
                    # 为空。菜单是瞬态 UI 且上下文已按 path 锁定（下面反查），
                    # 这里按实时数据兜底，绝不能因渲染窗口丢掉 fs/nn 守卫。
                    _vis = self._display_items()
                _i = ctx.get('index')
                it = _vis[_i] if isinstance(_i, int) and 0 <= _i < len(_vis) else {}
                # ★ 右键到弹菜单之间若列表被重扫重排，index 会漂移。以右键时
                #   记下的 path 反查为准，保证菜单上下文始终是点的那张卡。
                _cp = ctx.get('path')
                if _cp and (it.get('path') or '') != _cp:
                    it = next((x for x in _vis
                               if (x.get('path') or '') == _cp), it)
                # 所有 nn: 虚拟内置项（网址导航/百度一下/淘宝购物/腾讯QQ…）在原程序里
                # 都属于「网址/快捷方式」类，右键菜单比文件类少「访问目录」「移动到」
                # 两项（2026-11-04 活体对比：淘宝购物弹 8 项）。故以 nn: 前缀统一判定，
                # 不依赖 brand.BUILTIN_URLS 的键名（该字典未覆盖 淘宝购物/网址导航）。
                is_url = str(it.get('path', '')).startswith('nn:')
                is_fs = bool(it.get('fs')) if isinstance(it, dict) else False
            except Exception:
                it, is_url, is_fs = {}, False, False
            # 按软件类型动态插入专属项：已安装程序→「卸载程序」；绿色/便携→「打开软件文件夹」。
            # 2026-12-15 用户定稿：绿色软件没有系统卸载器，不能假装卸载，也不直接删除；
            # 正确兜底是打开软件所在位置，让用户自己决定保留、备份或删除。
            # 仅对「软件清单项(src=runinfo)」或「可执行文件(.exe/.msi/.bat/.cmd/.lnk)」生效，
            # 不污染文档/图片等普通文件菜单（那些仍走原有「删除/放入回收站」）。
            items = list(menumod.MENUS['item']['items'])
            if not is_url:
                stype = self._software_classify(it)
                if stype == 'installed':
                    extra = [('卸载程序', 'item_uninstall')]
                elif stype in ('packaged', 'unknown'):
                    extra = [('打开软件文件夹', 'item_open_software_dir')]
                else:
                    extra = []
                if extra:
                    i_od = next((i for i, x in enumerate(items)
                                 if isinstance(x, (tuple, list))
                                 and x[1] == 'item_open_dir'), len(items) - 1)
                    items = items[:i_od + 1] + extra + items[i_od + 1:]
            if is_url:
                items = [x for x in items
                         if not (isinstance(x, (tuple, list))
                                 and x[1] in ('item_open_dir', 'item_move_to'))]
            override = items
            if is_fs:
                # ★ 全盘搜索结果不是软件纳管项：只给「打开 / 打开所在文件夹 /
                #   复制路径」。绝不出现删除 / 移出管理 / 放入回收站——否则会把
                #   任意全盘文件搬回桌面甚至送进回收站（build73 删除语义的边界）。
                override = [('打开', 'fs_open'),
                            ('打开所在文件夹', 'fs_open_dir'),
                            ('复制完整路径', 'fs_copy_path')]
        if kind == 'content' and self._selected:
            override = [it[:3] if (isinstance(it, (tuple, list))
                                   and it[1] in ('content_recycle',
                                                 'content_delete'))
                        else it
                        for it in menumod.MENUS['content']['items']]
            # ★ build233：有选中时追加「取消选择 / 反选」，未选中态菜单逐项不变
            if msel.enabled():
                override = list(override) + [
                    ('取消选择', 'select_none'), ('反选', 'select_invert')]
        # 注意：内置卡片(nn: 虚拟路径)右键由 _item_menu_action 的 nn: 守卫判定各项
        # 是否可用（打开→_launch 真能跳站/搜名，删除/属性/回收站→持久隐藏/信息框）。
        # 菜单的【项集合】按原程序实测做上下文裁剪（2026-11-04 活体对比）：
        #   · 文件类条目 → 10 项（含「访问目录」「移动到」）；
        #   · 网址类条目(nn: 且命中 BUILTIN_URLS) → 8 项（无「访问目录」「移动到」，
        #     与原程序完全一致；原程序网址项无本地目录可访问、无同组移动语义）。
        # 上一轮曾把整张菜单砍成 4 项「修复」，结果跟真实原程序对不上（用户报「右边坏」），已还原。
        # 「系统/系统目录」空页右键：追加「一键扫描」（仅在该分类时出现）
        if kind == 'content' and (self.cat, self.tab) == ('系统', '系统目录'):
            base = override if override is not None else list(menumod.MENUS['content']['items'])
            base = [x for x in base
                    if not (isinstance(x, (tuple, list)) and len(x) > 3
                            and x[3] is True and not self._selected)]
            override = base + [('一键扫描', 'sysdir_scan')]
        # 「系统/系统工具」右键：追加「重载插件」（仅在该分类时出现）
        if kind == 'content' and (self.cat, self.tab) == ('系统', '系统工具'):
            base = override if override is not None else list(menumod.MENUS['content']['items'])
            base = [x for x in base
                    if not (isinstance(x, (tuple, list)) and len(x) > 3
                            and x[3] is True and not self._selected)]
            override = base + [('重载插件', 'systool_reload')]
        # 2026-12-13：内容区两张菜单按「分类 + 分组」统一裁剪（只做显隐减法）。
        # 放在所有既有裁剪（网址 8 项 / fs 3 项 / 软件动态插项 / 系统专属项 /
        # 有选中态追加项）之后，确保它们先就位再按分类收口；动作实现一律不动。
        if kind in ('item', 'content'):
            override = menumod.filter_by_category(
                kind, override, self.cat, self.tab)
        m = menumod.PopupMenu(kind, self, items=override)
        _track_popup(m)
        m.picked.connect(
            lambda i, k, t, _kind=kind, _ctx=dict(ctx), _m=m:
            self._on_menu_pick(_kind, i, k, t, _ctx, _m))
        # 2026-12-15 修复「收纳图标右键菜单超出屏幕」：改用统一边界感知
        # 定位，列表滚到底时自动向上翻，不再把底部选项顶出屏幕。
        menumod.place_popup(
            m, self.mapToGlobal(getattr(self, '_raw_pos', None) or pos))
        m.show()

    def _open_site(self, url, title):
        """联网项：用系统默认浏览器打开外链（百科 → 官网）。"""
        if not url:
            self._toast_msg('%s：地址待定（等产品页上线）' % title)
            return
        try:
            import webbrowser
            webbrowser.open(url)
            self._toast_msg('%s：%s' % (title, url))
        except Exception as e:
            self._toast_msg('%s 打开失败：%s' % (title, e))

    def _open_message(self):
        """顶栏「消息」（Skin/imgMessage.png）：可用的本地消息面板。

        原程序是联网消息窗，本机无服务端；此处给真正能用的面板——
        显示当前账号、提供官网公告入口与切换账号，而不是一句「暂时不做」。
        """
        cur = accounts.current() if accounts.logged_in() else ''
        who = ('当前账号：%s' % cur) if cur else '当前未登录（可在主菜单「切换用户」登录）'
        box = QMessageBox(self)
        box.setWindowTitle('亚蓝消息')
        box.setIcon(QMessageBox.Information)
        box.setText('暂无新消息')
        box.setInformativeText('%s\n\n官网公告可在浏览器查看；要更换账号点「切换账号」。' % who)
        b_site = box.addButton('打开官网', QMessageBox.ActionRole)
        b_user = box.addButton('切换账号', QMessageBox.ActionRole)
        box.addButton('关闭', QMessageBox.RejectRole)
        box.exec_()
        clicked = box.clickedButton()
        if clicked is b_site:
            self._open_site(brand.SITE_HOME, '官网')
        elif clicked is b_user:
            self._do_switch_user()

    def _show_desktop(self):
        """「显示桌面」：等价系统 Win+D（等同点任务栏「显示桌面」）。

        首选向 Shell_TrayWnd 发 WM_COMMAND(419)（Win10/11 有效）；
        失败时退化为最小化所有可见顶层窗口，保证按钮永远有反应。
        """
        try:
            import ctypes
            hwnd = ctypes.windll.user32.FindWindowW('Shell_TrayWnd', None)
            if hwnd:
                ctypes.windll.user32.SendMessageW(hwnd, 0x0111, 419, 0)
                self._toast_msg('已显示桌面')
                return
        except Exception:
            pass
        try:
            import ctypes
            from ctypes import wintypes
            user32 = ctypes.windll.user32
            proc_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND,
                                           wintypes.LPARAM)

            def _cb(h, _l):
                try:
                    if user32.IsWindowVisible(h) and not user32.GetWindow(h, 4):
                        user32.ShowWindow(h, 6)      # SW_MINIMIZE
                except Exception:
                    pass
                return True

            user32.EnumWindows(proc_type(_cb), 0)
            self._toast_msg('已最小化所有窗口（显示桌面）')
        except Exception as e:
            self._toast_msg('显示桌面失败：%s' % e)

    def _preload_music_probe(self):
        """后台线程 import music_window + 探网（主线程零占用）。

        music_window 顶层只 import fs_proxy/prefs/PyQt 类，不创建 Qt 对象，
        放到线程里安全；旧版在启动后 12s 于主线程同步 import 要 ~0.7s，
        正好撞在加载期。"""
        def work():
            try:
                import music_window
                music_window.probe_internet_async()
            except Exception:
                pass
        threading.Thread(target=work, daemon=True).start()

    def _align_music_height(self, mw):
        """2026-12-25：音乐窗高度对齐主窗默认高度 H，顶边已与主窗齐平，
        故上下边都齐平；宽度仍按用户上次的宽度保留。"""
        try:
            if mw.height() != H:
                mw.resize(mw.width(), H)
            mw.setMinimumHeight(H)
            mw.setMaximumHeight(H)
        except Exception:
            pass

    def _preload_music(self):
        """后台预热音乐窗（2026-11-04 用户反馈「点音乐启动很慢」）。

        点击时才做的三件慢事——import music_window(~0.7s)、构造窗口、
        QtWebEngine 首次初始化并加载页面(2~4s)——全部提前到主窗稳定后做，
        用户点音乐时只剩 show()，基本秒开。构造必须留在主线程（Qt 限制），
        用 QTimer 延后执行，不拖慢启动首屏。"""
        if getattr(self, '_music', None) is not None:
            return
        try:
            import music_window
            self._music = music_window.MusicWindow(main=self)
            self._align_music_height(self._music)
        except Exception:
            self._music = None      # 失败则退回「点击时再建」

    def _open_music(self):
        """亚蓝云音乐窗口（高度对齐主窗默认高度，工具栏第 3 图标打开）"""
        if not hasattr(self, '_music') or self._music is None:
            music_window = _lazy_import_ui('music_window', '云音乐')
            if music_window is None:
                return
            self._music = music_window.MusicWindow(main=self)
        mw = self._music
        self._align_music_height(mw)
        mw_w, mw_h = mw.width(), mw.height()
        x, y = _place_beside(self, mw_w, mw_h)
        mw.move(x, y)
        if mw.isMinimized():
            mw.showNormal()
        mw.show()
        mw.raise_()
        mw.activateWindow()
        self._ensure_music_source_hint(mw)

    def _ensure_music_source_hint(self, mw):
        """云音乐白板上的一行提示：音源失效时，就地告诉用户换网址。

        只是一个常驻的浅色可点文字，不做检测、不轮询、不自动重载、不记日志；
        页面正常时它很淡，白板/失败页上它就是那句人话。
        """
        from PyQt5.QtCore import Qt
        btn = getattr(mw, '_source_hint_btn', None)
        if btn is not None:
            # 窗口被拖大拖小后，每次打开都摆回内容区底部中间
            btn.setGeometry(max(12, mw.width() // 2 - 160), mw.height() - 64, 320, 26)
            btn.raise_()
            return
        btn = QPushButton('音源失效？点这里换个网址', mw)
        btn.setStyleSheet(
            'QPushButton{background:rgba(255,255,255,200);color:#5a7684;'
            'border:1px solid #d8e2e8;border-radius:4px;'
            'font:10pt "Microsoft YaHei";padding:2px 10px;}'
            'QPushButton:hover{color:#1a8fa8;border-color:#1a8fa8;}')
        btn.setCursor(Qt.PointingHandCursor)
        btn.setGeometry(max(12, mw.width() // 2 - 160), mw.height() - 64, 320, 26)
        btn.clicked.connect(lambda: self._ask_music_source(mw))
        btn.show()
        btn.raise_()
        mw._source_hint_btn = btn

    def _ask_music_source(self, mw):
        """白板上点提示 → 填一个能用的音源网址；留空恢复默认。"""
        cur = str(prefs.get(music_source.KEY, '') or '')
        url, ok = QInputDialog.getText(
            mw, '云音乐音源',
            '音乐打不开/白板，多半是音源失效。\n'
            '把能用的音乐网址粘进来；留空 = 恢复默认。',
            QLineEdit.Normal, cur, placeholder='https:// 开头的音乐网址')
        if not ok:
            return
        good, msg = music_source.set_source(url)
        self._toast_msg(msg)

    def _open_feedback(self):
        """意见反馈窗口 675x477（原程序实测：工具栏第 6 图标打开）。
        每次打开都复位到可用的反馈表单；点「取消」直接关窗。"""
        if not hasattr(self, '_feedback') or self._feedback is None:
            self._feedback = feedback_window.FeedbackWindow(main=self)
        fw = self._feedback
        fw.reset_view()          # 不留「已取消网页导航」错误页状态
        w_w, w_h = fw.width(), fw.height()
        x, y = _place_beside(self, w_w, w_h)
        fw.move(x, y)
        fw.showNormal()
        fw.raise_()
        fw.activateWindow()

    def _open_settings(self):
        """设置中心 479x364（原程序实测：主菜单「设置中心」打开）。
        三页导航（常规/界面/亚蓝信息）；点「确定」后立即生效（见 _apply_prefs）。"""
        settings_window = _lazy_import_ui('settings_window', '设置中心')
        if settings_window is None:     # 程序文件被换版：已给提示，别崩
            return
        # 启动期不加载，点开时才付 ~198ms
        if not hasattr(self, '_settings') or self._settings is None:
            self._settings = settings_window.SettingsWindow(
                main=self, on_saved=lambda: (self._apply_prefs(from_save=True),
                                            self._sync_guard_watch()))
        else:
            self._settings.st = settings_window.load_state()
            self._settings._render()
        sw = self._settings
        w_w, w_h = sw.width(), sw.height()
        x, y = _place_beside(self, w_w, w_h)
        sw.move(x, y)
        sw.showNormal()
        sw.raise_()
        sw.activateWindow()

    def _open_screenlock(self):
        """亚蓝锁屏设置 410x375（原程序实测：工具栏第 4 图标打开）。
        透明度/背景路径/热键/定时/无操作/密码 + 保存/立即锁屏，保存写 _settings/。"""
        if not hasattr(self, '_screenlock') or self._screenlock is None:
            self._screenlock = screenlock_window.ScreenLockWindow(main=self)
        lw = self._screenlock
        w_w, w_h = lw.width(), lw.height()
        x, y = _place_beside(self, w_w, w_h)
        lw.move(x, y)
        lw.showNormal()
        lw.raise_()
        lw.activateWindow()

    def _open_skin_panel(self):
        """换肤浮层（原程序：弹出于工具栏图标下方偏左）。

        再点一次「换肤」即收起（toggle）—— 与原程序一致的浮层手感。
        """
        if _any_visible_popup(skin_panel.SkinPanel):
            _close_popups()     # 已弹出 → 本次点击只做收起
            return
        p = skin_panel.SkinPanel(selected=self._skin, parent=self)
        _track_popup(p)
        p.picked.connect(self._on_skin_pick)
        p.add_clicked.connect(self._on_skin_add)
        p.move(self.mapToGlobal(QPoint(4, 36)))
        p.show()

    # ---------- 换肤（真生效：内容区铺壁纸）----------
    def _load_skin(self):
        """当前皮肤序号；首次运行/读盘失败时默认 2027 新春皮肤（内置第 15 格）。"""
        try:
            import json
            with open(brand.data_path('skin.json'), encoding='utf-8') as f:
                return int(json.load(f).get('index', 14))
        except Exception:
            return 14   # 默认新春皮肤（2026-12-22 用户指定）

    def _save_skin(self, index):
        """保存当前皮肤；写盘失败给可见反馈，不再「换了皮肤重启就丢」。

        build283 / 优化清单 P1：改用原子写，写盘失败时原文件完整保留。
        """
        try:
            import safe_io
            path = brand.data_path('skin.json')
            if safe_io.write_json(path, {'index': int(index)}, indent=1):
                return True
            self._toast_msg('皮肤保存失败（重启后会还原）：写入 %s 失败' % path)
        except Exception as e:
            self._toast_msg('皮肤保存失败（重启后会还原）：%s' % e)
        return False

    def _apply_skin(self, index, silent=False):
        """换肤（2026-10-31 原程序取证后重构）：

        0..12 = 内置皮肤，直接采用原程序 PrintWindow 实拍整帧为基底
        （原程序换肤=整窗换肤），像素级 逐像素；
        内置之后 = 用户「+」添加的自定义壁纸，走 custom_skin_frame 构造的
        「虚拟实拍帧」（cover 壁纸 + 原程序分区白化 K + 学习的前景 alpha），
        与内置皮肤共用同一条 skin_render 合成管线（2026-10-31 重写）。
        注：换另一张自定义图即时生效——_SKIN_BLEND_CACHE/_FGPX_CACHE 的
        key 带 _bg_token（壁纸路径），否则 skin=-1 恒定会命中旧图缓存。"""
        n_builtin = len(skin_panel.thumbs())
        if index < n_builtin:
            paintmod.set_skin_index(index)
            label = '已恢复默认皮肤' if index == 0 else '已换肤：第 %d 张' % (index + 1)
        else:
            wp = skin_panel.wallpaper_of(index)
            paintmod.set_skin_bg(wp)     # 自定义壁纸近似铺底
            label = '已换肤：自定义壁纸' if wp else '已恢复默认皮肤'
        # build128：换肤后同步内嵌面板底色为皮肤同色系（消除白膏药感）
        # build230：聊天/助手/音乐/工具箱统一读 skin_follow.palette()，
        #   换肤即时重染（工具箱是模块级面板，不在 self 上，单独刷新）。
        for _w in (getattr(self, '_assistw', None), getattr(self, '_chatw', None),
                   getattr(self, '_music', None)):
            if _w is not None:
                try:
                    _w.refresh_skin()
                except Exception:
                    pass
        try:
            if _tools_panel is not None and _tools_panel.isVisible():
                _fn = getattr(_tools_panel, '_skin_refresh', None)
                if _fn:
                    _fn()
        except Exception:
            pass
        # ★ build410「更换皮肤要统一展示」：便签面板此前漏刷（它是模块级
        #   单例，隐藏时 self._notes_inline 为 None，遍历成员永远找不到）。
        #   走 notes_inline.refresh_open_panel() 从模块层刷新，与其它内嵌
        #   面板同读 skin_follow.palette()。未创建 / 关闭跟随则静默跳过。
        try:
            _ni = sys.modules.get('notes_inline')
            if _ni is not None:
                _rf = getattr(_ni, 'refresh_open_panel', None)
                if _rf:
                    _rf()
        except Exception:
            pass
        if not silent:
            self._render()
            self._toast_msg(label)
            self._prewarm_skins(self.cat, self.tab)  # 后台预热其余皮肤/分类

    def _on_skin_pick(self, index, filename):
        self._skin = index
        self._save_skin(index)
        self._apply_skin(index)

    def _on_skin_add(self):
        """换肤面板「+」：选一张本地图片加入壁纸列表并立即应用。"""
        path, _ = QFileDialog.getOpenFileName(
            self, '添加壁纸', '',
            '图片文件 (*.jpg *.jpeg *.png *.bmp);;所有文件 (*.*)')
        if not path:
            return
        idx = skin_panel.add_custom_wallpaper(path)
        if idx is None:
            self._toast_msg('壁纸登记失败：无法写入自定义壁纸清单')
            return
        self._skin = idx
        self._save_skin(idx)
        self._apply_skin(idx)
        self._toast_msg('已添加壁纸：' + os.path.basename(path))

    def _new_group_by_plus(self, private=False, target_cat=None):
        """标签行右端绿色「+」（原程序实测 x228-255,y90-130）：新建组。

        与标签行右键「新建公共组」同一动作，仅触发入口不同。
        private=True 时建成私有组（原程序私有组项未登录隐藏）。

        ★ 2026-11-14 对齐原程序「分组是分类的子节点」语义：分组必须落在
        **目标分类**（target_cat，缺省当前分类），不认全局 self.cat 猜。
        用户在自定义分类上右键「在此新建组」时显式传入目标；若目标不是
        当前分类，先切过去，保证「建在哪、显示在哪」。同名自动加序号，
        否则 tab_on_select / tab_offset / 右键反查全按名字定位，几个同名组
        会让选中与滚档落到别的块上（原程序报「在 A 建组，在 C 显示」）。
        """
        target = target_cat or self.cat
        ci = nn_data.cat_index(target)
        if ci < 0:
            self._toast_msg('目标分类不可编辑')
            return
        rec = nn_data.CATS[ci]
        tabs = rec['tabs']
        title = ('新建私有组' if private else '新建组') + '（在【%s】中）' % target
        name, ok = QInputDialog.getText(self, title, '组名称：')
        if not (ok and name and name.strip()):
            return
        nm = name.strip()
        if nm in tabs:
            i = 2
            while '%s(%d)' % (nm, i) in tabs:
                i += 1
            nm = '%s(%d)' % (nm, i)
        # 动结构前先记旧 key：即使指纹口径将来再变，也不会命中旧整帧。
        try:
            old_key = self._render_key()
        except Exception:
            old_key = None
        if target != self.cat:
            self.cat = target
            self.tab = nn_data.tabs_of(target)[0]
            self._selected.clear()
            self._scroll = 0
            paintmod.set_tab_scroll(None, target)
        tabs.append(nm)
        if private:
            nn_data.set_private(target, nm, True)
        nn_data.save_cats()
        # ★ 新建后立刻切到新组并滚到它。条带只容 3 块，不滚过去第 4 个
        #   及以后的组建完就看不见（用户报「只显示三个，实际上有四个」）。
        self.tab = nm
        self._selected.clear()
        paintmod.tab_on_select(target, nm)
        if old_key is not None:
            self._render_cache.pop(old_key, None)
        self.tab_rects = self._compute_tab_rects()
        self._render()
        self._toast_msg('已在【%s】新建%s：%s'
                        % (target, '私有组' if private else '组', nm))

    # 原程序显示方式弹窗三按钮 → paint 内部布局模式
    _DM2PAINT = {'icon_h': '大网格', 'icon_v': '网格', 'list_h': '列表'}
    _PAINT2DM = {v: k for k, v in _DM2PAINT.items()}

    def _open_display_menu(self, pos):
        """右上网格按钮：原程序 tooltip「改变显示方式」，弹出 57x24 三按钮小窗
        （OXRecordArrangementModeChooseWnd），不是菜单。

        仅作用于「系统工具/系统目录」内容；常用/视频/图片/网址为固定布局。
        """
        cur = self._display_mode or paintmod.DISPLAY_MODE
        if _any_visible_popup(menumod.DisplayModePopup):
            _close_popups()     # 已弹出 → 本次点击只做收起
            return
        cur_key = self._PAINT2DM.get(cur, 'icon_h')
        p = menumod.DisplayModePopup(current=cur_key, parent=self)
        _track_popup(p)
        p.picked.connect(self._on_display_mode_pick)
        p.move(self.mapToGlobal(QPoint((getattr(self, '_raw_pos', pos) or pos).x() - 20,
                                       (getattr(self, '_raw_pos', pos) or pos).y() + 18)))
        p.show()

    def _on_display_mode_pick(self, key, tip):
        self._display_mode = self._DM2PAINT.get(key, paintmod.DISPLAY_MODE)
        self._render()
        self._toast_msg('显示方式：' + tip)

    def _pinned_hwnds(self):
        """build260：常驻最顶层的「吸附块」句柄（只含当前可见的）。

        用户定调：「音、聊、团这些弹窗最小化后，这个吸附要最顶层；没有
        最小化的按目前状态」。所以这里**只收把手 + 桌面唤回块**：它们正是
        弹窗收起后的形态。未最小化的音乐/聊天/团队等普通弹窗不在此列，
        依旧走「点别的程序自动降一层」的原逻辑。
        """
        out = []
        widgets = list(getattr(self, '_handles', {}).values())
        r = getattr(self, '_desktop_restore', None)
        if r is not None:
            widgets.append(r)
        for w in widgets:
            try:
                if w.isVisible():
                    out.append(int(w.winId()))
            except Exception:
                # 窗口已销毁 / winId 拿不到：跳过，绝不让巡检炸掉
                pass
        return out

    def _zorder_tick(self):
        """前台窗口轮询：默认最前端，点别的程序降一层，点回本程序恢复。

        只读 GetForegroundWindow + 进程 id / 类名，不改焦点、不激活窗口。
        只有状态真的翻转时才枚举窗口并调 SetWindowPos（低频，不闪）。
        """
        if not zorder.auto_enabled():
            return
        cur = getattr(self, '_zorder_on', True)
        # 手动「取消置顶」是最高优先：保持降级，不因为点回窗口又自动置顶。
        if not getattr(self, '_topmost', True):
            if cur:
                zorder.apply_topmost(zorder.own_hwnds(), False)
                self._zorder_on = False
            return
        info = zorder.foreground_info()
        want = zorder.should_be_topmost(
            fg_pid=info.get('pid'), own_pid=os.getpid(),
            fg_class=info.get('class') or '', fg_hwnd=info.get('hwnd') or 0,
            user_topmost=True, cur_topmost=cur,
            extra_ignore=zorder.ignore_classes())
        if want == cur:
            return
        # 只改 Win32 的 WS_EX_TOPMOST，不动 Qt windowFlags（运行时改会重建
        # 原生窗口，原程序崩过）；_keep_topmost 会读 _zorder_on 配合跳过。
        # ★ 降级时必须插到「用户刚点的前台窗口」后面，不能只切 NOTOPMOST
        #   （那是把窗口放到普通窗口组最上面，反而盖住人家）。
        after = 0
        if not want:
            after = zorder.root_hwnd(info.get('hwnd') or 0)
        zorder.apply_topmost(zorder.own_hwnds(), want, after_hwnd=after)
        self._zorder_on = want

    def _keep_topmost(self):
        """把本进程所有可见顶层窗口维持在 TOPMOST（不激活、不改位置尺寸）。

        Qt 的 WindowStaysOnTopHint 等价于 WS_EX_TOPMOST，一般不会被系统清掉；
        但部分全屏程序会重排 Z 序。这里只在标志位确实丢了时才补，
        避免每 2s 调 SetWindowPos 造成闪烁或抢焦点。
        """
        # 自动降级态（用户正在操作别的程序）时巡检不补 TOPMOST，
        # 否则 2s 一次会把刚降下去的窗口又抬回最前端。
        # ★ build260 例外：收起把手 / 唤回块这类吸附块要常驻最顶层，
        #   降级态或手动取消置顶时仍只补它们，普通窗口一律不抬回来。
        if not sys.platform.startswith('win'):
            return
        pinned = self._pinned_hwnds()
        demoted = (not getattr(self, '_topmost', True)
                   or not getattr(self, '_zorder_on', True))
        if demoted and not pinned:
            return
        try:
            import ctypes
            import ctypes.wintypes as wt
            u = ctypes.WinDLL('user32', use_last_error=True)
            u.IsWindowVisible.argtypes = [wt.HWND]
            u.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
            u.GetWindowLongW.argtypes = [wt.HWND, ctypes.c_int]
            u.GetWindowLongW.restype = ctypes.c_long
            u.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ctypes.c_int,
                                       ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                       wt.UINT]
            GWL_EXSTYLE, WS_EX_TOPMOST, HWND_TOPMOST = -20, 0x00000008, -1
            SWP = 0x0001 | 0x0002 | 0x0010    # NOSIZE | NOMOVE | NOACTIVATE
            me, found = os.getpid(), []

            @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
            def _cb(hwnd, _lparam):
                if u.IsWindowVisible(hwnd):
                    pid = wt.DWORD()
                    u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                    if pid.value == me:
                        found.append(hwnd)
                return True

            if demoted:
                targets = list(pinned)          # 降级态：只补吸附块
            else:
                u.EnumWindows(_cb, 0)
                targets = [zorder._as_int(h) for h in found]
            for h in targets:
                hw = wt.HWND(h)
                if not (u.GetWindowLongW(hw, GWL_EXSTYLE) & WS_EX_TOPMOST):
                    u.SetWindowPos(hw, HWND_TOPMOST, 0, 0, 0, 0, SWP)
        except Exception:
            pass

    def _toggle_topmost(self):
        """原程序原文「置顶 / 取消置顶」：切换窗口总在最前。"""
        self._topmost = not getattr(self, '_topmost', False)
        was_visible = self.isVisible()
        self.setWindowFlag(Qt.WindowStaysOnTopHint, self._topmost)
        if was_visible:
            self.show()
        # 与自动降级状态同步：手动切换后巡检/轮询别把层级又改回去。
        # setWindowFlag 会重建原生窗口，枚举句柄必须放它之后。
        self._zorder_on = bool(self._topmost)
        zorder.apply_topmost(zorder.own_hwnds(), bool(self._topmost))
        self._toast_msg('已置顶' if self._topmost else '已取消置顶')
        # 菜单文案随状态切换（原程序原文即为 置顶 / 取消置顶；置顶项在托盘菜单）
        self._sync_menu_text()

    def _sync_menu_text(self):
        """同步随状态变化的菜单文案（置顶/取消置顶 位于托盘菜单）。"""
        for kind in ('tray', 'main'):
            items = menumod.MENUS.get(kind, {}).get('items', [])
            for i, it in enumerate(items):
                if it[1] == 'topmost':
                    items[i] = (('取消置顶' if getattr(self, '_topmost', False)
                                 else '置顶'), 'topmost', 'topmost_m.png')

    def _open_main_menu(self):
        """底栏牛头主菜单：原程序为向上弹出（底边贴住牛头图标顶边）"""
        # 打开前同步状态相关文案（置顶/取消置顶、显示亚蓝）
        self._sync_menu_text()
        # 原程序未登录态 10 项：切换用户/注销 隐藏，登录后显示（共 12 项）
        raw = menumod.MENUS['main']['items']
        if accounts.logged_in():
            raw = [it[:3] if (isinstance(it, (tuple, list))
                              and it[1] in ('switch_user', 'logout'))
                   else it for it in raw]
        m = menumod.PopupMenu('main', self, items=raw)
        _track_popup(m)
        m.picked.connect(lambda i, k, t: self._on_main_pick(k, t))
        mw, mh = menumod.menu_size(len(m.items),
                                   menumod.MENUS['main']['width'])
        ox = FOOTER['gear']
        m.move(self.mapToGlobal(QPoint(ox.x() - 3, ox.y() - mh - 2)))
        m.show()

    def _on_main_pick(self, key, text):
        if key == 'show_desktop':
            self._show_desktop()
            return
        if key == 'exit':
            self._quit()
            return
        if key == 'restore':
            self._do_restore()
            return
        if key == 'settings':
            self._open_settings()
            return
        if key == 'refresh':
            self._do_refresh()
            return
        if key == 'import_desktop':
            self._do_import_desktop()
            return
        if key == 'clean':
            self._open_clean_icons()
            return
        if key == 'show_ox':
            # 原程序原文「显示原程序」→ 品牌化为「显示亚蓝」：隐藏时唤出，显示时最小化到托盘
            if self._snap_restore():   # 收起态（整窗已 hide、任务栏无占位）先完整唤回
                self._toast_msg('已显示' + brand.NAME)
            elif self.isVisible() and not self.isMinimized():
                self._minimize_to_tray()
                self._toast_msg('已最小化（点「显示亚蓝」唤出）')
            else:
                self.showNormal()
                self.raise_()
                self.activateWindow()
                self._toast_msg('已显示' + brand.NAME)
            return
        if key == 'topmost':
            self._toggle_topmost()
            return
        if key == 'switch_user':
            self._do_switch_user()
            return
        if key == 'logout':
            self._do_logout()
            return
        if key == 'about':
            self._open_about()
            return
        if key == 'check_update':
            self._check_update()
            return
        if key == 'upgrade':
            # build269：一键升级（没查过就先查，查到直接进下载安装）
            self._one_click_upgrade()
            return
        if key == 'check_software_upgrade':
            # build275：检测本机已安装软件的新版本（winget 只读查询）
            self._check_software_upgrade()
            return
        if key == 'import_config':
            self._open_config()
            return
        if key == 'help':
            self._open_help()
            return
        self._toast_msg('%s（待实现）' % text)

    # ---------- 切换用户 / 注销 ----------
    def _do_switch_user(self):
        """原程序原文确认语「您确定要使用其他账号登录吗」→ 登录会员账号。

        云端登录成功后，本地也切到同名账号：条目清单「按账号分文件」的老规矩不变，
        云端只是多一个身份（决定权益），不动已有本地数据。没网/没账号可走「用本机账号」。
        """
        if QMessageBox.question(
                self, '切换用户', '您确定要使用其他账号登录吗？',
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No) != QMessageBox.Yes:
            return
        dlg = MemberLoginDialog(self)
        if dlg.exec_() != QDialog.Accepted:
            return
        if dlg.local_fallback:
            self._switch_local_user()
            return
        name = account.name()
        if name:
            accounts.login(name)
            self._reload_user_data()
            self._toast_msg('已登录：' + (account.nick() or name))
        self._after_member_change()

    def _switch_local_user(self):
        """原有的本机账号切换（不联网，只换条目清单文件）。"""
        names = accounts.users()
        cur = accounts.current() or ''
        name, ok = QInputDialog.getItem(self, '切换用户', '选择账号：',
                                        names + ['（新建账号…）'],
                                        names.index(cur) if cur in names else 0,
                                        False)
        if not ok:
            return
        if name == '（新建账号…）':
            name, ok = QInputDialog.getText(self, '新建账号', '账号名称：')
            if not ok or not name.strip():
                return
        accounts.login(name)
        self._reload_user_data()
        self._toast_msg('已切换到账号：' + accounts.current())

    def _do_logout(self):
        if QMessageBox.question(
                self, '注销', '确定要注销当前账号吗？',
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No) != QMessageBox.Yes:
            return
        try:
            # build132：账号源统一成 chat.eake.cn，注销要连 token 一起清干净，
            # 否则下次启动会拿旧 token 恢复登录态。
            account.logout()
            # build303：退出只清同步版本号；本机歌单/收藏/图标保持原样，
            # 下次启动第一眼就能看到（用户 22:55 明确要求）。
            userdata_sync.on_logout()
        except Exception:
            pass
        accounts.logout()
        self._reload_user_data()
        self._sync_member_entry()
        self._toast_msg('已注销（主菜单恢复未登录态）')

    # ---------- 会员状态：窗口重新获得焦点时刷新 ----------
    def _on_cloud_sync_tick(self):
        """build295：低频检查用户数据文件是否变化，变了就后台推送。"""
        try:
            if not account.logged_in():
                return
            import userdata_sync as _uds
            paths = (_uds._lib_path(),
                     brand.user_path('user_items.json'),
                     brand.user_path('cats_user.json'))
            sig = []
            for p in paths:
                try:
                    st = os.stat(p)
                    sig.append('%s:%s:%s' % (p, st.st_mtime_ns, st.st_size))
                except Exception:
                    sig.append(p + ':missing')
            joined = '|'.join(sig)
            if joined != getattr(self, '_cloud_sync_sig', ''):
                self._cloud_sync_sig = joined
                _uds.push_now('tick')
        except Exception:
            pass

    def _after_member_change(self):
        """登录/登出后让界面跟上（菜单项显隐 + 重绘一次）。"""
        try:
            self._sync_member_entry()
            self._sync_menu_text()
            self._render_cache.clear()
            self._render()
        except Exception:
            pass

    def _on_window_activated(self):
        """窗口重新激活。

        ★ build132：桌面端已全免费、账号统一到 chat.eake.cn，不再有「浏览器付款
        回来刷 VIP」这条链路，这里不做任何同步网络请求（激活时打接口会卡主线程）。
        token 过期由聊天请求自己处理；用户可在账号弹窗里重新登录。
        """
        return

    def _poll_mem_result(self):
        """主线程轮询后台刷新结果（最长等 10 秒）。"""
        r = getattr(self, '_mem_result', None)
        if r is None:
            self._mem_wait_ticks = getattr(self, '_mem_wait_ticks', 0) + 1
            if self._mem_wait_ticks > 50:
                self._mem_timer.stop()
            return
        self._mem_timer.stop()
        self._mem_result = None
        self._mem_wait_ticks = 0
        self._on_member_refreshed(getattr(self, '_mem_before', False), r)

    def _on_member_refreshed(self, before, r):
        """刷新回来：只有等级真的变了才重绘 + 提示，平时完全静默。"""
        try:
            import member
            after = member.is_vip()
        except Exception:
            return
        if not r.get('ok'):
            return                      # 离线/服务端异常：保持旧快照，不打扰用户
        if after == before:
            return
        if after:
            days = int(member.member_info().get('days_left') or 0)
            self._toast_msg('会员已开通，剩 %d 天' % days if days else '会员已开通')
        else:
            self._toast_msg('会员已到期，已恢复免费额度')
        self._after_member_change()

    def changeEvent(self, e):
        """窗口重新拿到焦点 → 刷会员状态（用户从浏览器付款回来就是这条路）。

        build197：减号「最小化到任务栏」也走边缘吸附。收起时置标志并重排，
        从任务栏还原时清标志、把手接回主窗旁。
        """
        try:
            if e.type() == QEvent.ActivationChange and self.isActiveWindow():
                self._on_window_activated()
            if e.type() == QEvent.WindowStateChange:
                if self.isMinimized():
                    self._handles_at_edge = True
                    # build326：状态机触发的最小化同样要摆出「管」字；
                    # 与 _minimize_to_tray / hideEvent 三条路径幂等。
                    self._show_desktop_restore()
                elif self.isVisible() and not self.isMinimized():
                    self._handles_at_edge = False
                self._relayout_handles()
        except Exception:
            pass
        super().changeEvent(e)

    def _search_software(self, query):
        """「搜索软件」：弹出本机软件检索窗（原程序为联网项，先做本机标准版）。"""
        if not hasattr(self, '_softdlg') or self._softdlg is None:
            self._softdlg = SoftSearchDialog(query, self)
        else:
            self._softdlg._edit.setText(query)
            self._softdlg._run()
        d = self._softdlg
        x, y = _place_beside(self, d.width(), d.height())
        d.move(x, y)
        d.show()
        d.raise_()
        d.activateWindow()

    def _reload_user_data(self):
        """账号切换后：条目清单换到该账号的文件，并刷新主菜单（未登录隐藏 2 项）。

        2026-12-21 修复「退出登录后图标空白」：
          原逻辑无条件用 accounts.items_file()；未登录态它指向 data_path/_yal
          下并不存在的 user_items.json，读到空 → 界面全空（数据其实没丢，重启
          又能读回）。改为：未登录时锁定程序根目录那份真实数据文件（与启动
          默认一致），登录态才走账号专属文件。绝不新建/覆盖任何数据文件。
        """
        try:
            if accounts.logged_in():
                nn_data.USER_ITEMS_FILE = accounts.items_file()
            else:
                nn_data.USER_ITEMS_FILE = brand.user_path('user_items.json')
        except Exception:
            # 兜底：拿不准时退回程序根目录的真实数据，绝不让界面读到空
            nn_data.USER_ITEMS_FILE = brand.user_path('user_items.json')
        self._selected.clear()
        self._sync_menu_text()
        self._render()

    # ================= 设置中心 → 运行时行为 =================
    def _init_tray(self):
        """建系统托盘（设置里「关闭到托盘」要有东西可回）。失败则退化为真关闭。"""
        try:
            self._tray = tray_icon.Tray(self)
        except Exception:
            self._tray = None
        if self._tray is not None and not getattr(self._tray, 'ok', False):
            self._tray = None

    def _apply_prefs(self, startup=False, from_save=False):
        """把设置中心的选择真正落到运行时。

        对应关系（与 paint.SET_GEN_* / SET_UI_* 顺序一致）：
          查看类型「图标/列表」+ 记录显示方式「水平/垂直」→ 内容区排列
          关闭设置「托盘/关闭」                → closeEvent
          启用自动检测桌面快捷方式的更新      → QFileSystemWatcher 盯桌面
          开机自动运行                        → HKCU Run（仅点「确定」时写）
        """
        # 1) 查看类型 / 记录显示方式 → 显示方式三态
        if prefs.list_view():
            self._display_mode = '列表'
        else:
            self._display_mode = '网格' if prefs.vertical_records() else '大网格'
        # 2) 自动检测桌面更新
        self._sync_desktop_watch()
        # 3) 主窗口快捷键
        hk_ok, hk_msg = self._hotkey.apply(prefs.hotkey())
        if from_save:
            self._toast_msg(('快捷键：' + hk_msg) if prefs.hotkey()
                            else '主窗口快捷键已清空')
        # 4) 开机自动运行：只在用户按「确定」时改注册表，启动时不擅自写系统
        if from_save:
            want = prefs.autostart_wanted()
            got = maintenance.autostart_set(want)
            self._toast_msg('开机自动运行：' + ('已开启' if got else '已关闭'))
        # 5) 窗口透明度（2026-12-17）：设置中心滑块把值写进 prefs.win_opacity，
        #    启动时与点「确定」后都套用；20~100 钳制，留 20% 下限防止窗口消失。
        try:
            _op = int(prefs.get('win_opacity', 100))
        except (TypeError, ValueError):
            _op = 100
        try:
            self.setWindowOpacity(max(20, min(100, _op)) / 100.0)
        except Exception:
            pass
        # ★ 启动期首屏帧已在 __init__ 登记进 _render_cache，这里再排一次
        #   _render() 只是重复算 key；桌面 watcher 刚挂上、图标轮询也将开始，
        #   少一次调度就少一次启动期抢主线程。用户点「确定」(from_save)
        #   或非启动刷新仍照常重绘。
        if not startup:
            self._render()

    def _sync_desktop_watch(self):
        """按设置开关监视桌面目录（新增/删除/重命名后自动刷新内容区）。

        三条腿一起走，缺一条就会出现「拖进去不显示」：
          ① QFileSystemWatcher 盯**所有**真实桌面目录（用户桌面 + 重定向桌面 + 公共桌面）；
          ② 事件去抖 300ms —— 拖一个大文件会连发几十个 event，不去抖会边拷边重绘，
             画面反复闪、还容易读到半截文件；
          ③ 2s 兜底轮询目录指纹 —— 网盘/同步盘/被占用的目录 watcher 常常不报事件，
             只靠事件会让「拖动完成后仍不刷新」。
        """
        on = prefs.auto_detect_desktop()
        if not on:
            self._stop_desktop_watch()
            return
        if self._watch is None:
            try:
                from PyQt5.QtCore import QFileSystemWatcher
                self._watch = QFileSystemWatcher(self)
                self._watch.directoryChanged.connect(self._on_desktop_changed)
            except Exception:
                self._watch = None
        # 每次同步都重挂一遍目录：桌面目录被重定向/新建时能自愈
        if self._watch is not None:
            import desktop_data
            # 收纳分类目录不进监视器：整理时软件自己往里搬文件，会连续触发
            # directoryChanged → 去抖后反复全表清渲染缓存 / 后台重扫，表现为
            # 「整理完一直卡」。桌面真变化时整理/还原结束会主动刷新一次。
            want = [p for p in desktop_data.desktop_roots(self._root)
                    if os.path.isdir(p) and not desktop_data.is_vault_dir(p)]
            have = list(self._watch.directories())
            for p in [x for x in have if x not in want]:
                self._watch.removePath(p)
            for p in [x for x in want if x not in have]:
                self._watch.addPath(p)
            self._watch_roots = want
        if not hasattr(self, '_desk_debounce') or self._desk_debounce is None:
            self._desk_debounce = QTimer(self)
            self._desk_debounce.setSingleShot(True)
            self._desk_debounce.setInterval(300)
            self._desk_debounce.timeout.connect(self._refresh_desktop_now)
        if not hasattr(self, '_desk_poll') or self._desk_poll is None:
            self._desk_poll = QTimer(self)
            self._desk_poll.setInterval(2000)
            self._desk_poll.timeout.connect(self._poll_desktop)
        self._desk_fp = self._desk_fingerprint()
        self._desk_names = self._desktop_names()
        self._desk_poll.start()

    def _stop_desktop_watch(self):
        for attr in ('_desk_poll', '_desk_debounce'):
            t = getattr(self, attr, None)
            if t is not None:
                try:
                    t.stop()
                except Exception:
                    pass
        if self._watch is not None:
            try:
                self._watch.deleteLater()
            except Exception:
                pass
            self._watch = None

    def _desk_fingerprint(self):
        """桌面目录指纹：目录名 + 目录 mtime + 条目数。变了才重扫（很便宜）。"""
        import desktop_data
        fp = []
        for d in getattr(self, '_watch_roots', None) or [self._root]:
            try:
                st = os.stat(d)
                fp.append((d, round(st.st_mtime, 2), len(os.listdir(d))))
            except OSError:
                fp.append((d, 0, -1))
        return tuple(fp)

    def _poll_desktop(self):
        """兜底轮询：watcher 没报事件（同步盘/被占用）也能发现变化。"""
        fp = self._desk_fingerprint()
        if fp != getattr(self, '_desk_fp', None):
            self._desk_fp = fp
            self._refresh_desktop_now()

    def _show_self(self):
        """热键 / 托盘唤出主窗。"""
        # 任何非"托盘拉出"的唤回（热键 / 单实例双击桌面图标）：
        # 先退出浮窗态（停"点外面收起"轮询），恢复为常驻语义。
        # 托盘入口 _enter_popup_mode 会在调完本方法后重新置位浮窗态。
        if getattr(self, '_popup_mode', False):
            self._exit_popup_mode(hide=False)
        self._snap_restore()          # 收起态（整窗已 hide）先完整唤回
        self.showNormal()
        # build197：Win32 原生最小化还原时 Qt 未必发 showEvent / 状态变化，
        # 显式把手从屏幕边接回主窗旁（重复设置无害）。
        self._handles_at_edge = False
        self._relayout_handles()
        self.raise_()
        self.activateWindow()
        # 托盘 / 热键唤回 = 用户主动要窗口 → 恢复默认最前端。
        # 上次点了别的程序留下的降级态在这里清掉，不然唤回还被别人压着。
        if getattr(self, '_topmost', True):
            self._zorder_on = True
            zorder.apply_topmost(zorder.own_hwnds(), True)

    # ---------- 托盘浮窗态：点软件以外任意地方自动收起 ----------
    # 只从 tray.show_main() 进入；正常启动（含单实例唤回、热键）保持常驻态，
    # 不启用"点外面收起"，否则用户切出去看个网页软件就没了，属严重打扰。
    def _enter_popup_mode(self):
        """从系统托盘拉出：进入临时浮窗态，开始只读轮询全局鼠标。"""
        self._show_self()
        self._popup_mode = True
        self._popup_pressed_at = None
        # 展开悬停：记下本次展开时刻，宽限期内忽略窗外按下，鼠标追不丢窗口。
        # 用 time.time() 与 popup_dismiss 的默认时钟同基准。
        self._popup_shown_at = time.time()
        if not self._popup_timer.isActive():
            self._popup_timer.start()

    def _exit_popup_mode(self, hide=True):
        """退出浮窗态：停轮询；hide=True 时收起回托盘（静默，不弹提示）。"""
        self._popup_mode = False
        self._popup_pressed_at = None
        self._popup_shown_at = None
        try:
            self._popup_timer.stop()
        except Exception:
            pass
        if hide and self.isVisible():
            self.hide()

    def _popup_tick(self):
        """80ms 只读探测：白名单不收；真·窗外按下经确认延时后收起。

        任何异常一律"不收"（宁可不收，不可误收）——判定内核 pop_dismiss
        已把白名单/确认逻辑纯函数化并离屏回归，这里只负责采集 + 执行。
        """
        if not self._popup_mode or not self.isVisible():
            self._exit_popup_mode(hide=False)
            return
        try:
            import popup_dismiss as pdm
            # 主窗屏幕矩形（self.geometry() 已是不含边框的屏幕坐标，无边框窗即整窗）
            g = self.geometry()
            win_rect = (g.left(), g.top(), g.right(), g.bottom())
            # 本进程其它可见顶层窗（右键菜单/换肤面板/音乐窗/设置/通知/登录）
            app_hwnds = set()
            try:
                me = os.getpid()
                for w in QApplication.topLevelWidgets():
                    if w is self or not w.isVisible():
                        continue
                    try:
                        h = int(w.winId())
                        if h:
                            app_hwnds.add(h)
                    except Exception:
                        pass
            except Exception:
                pass
            probe = pdm.win_probe(int(self.winId()), win_rect, app_hwnds)
            should, self._popup_pressed_at = pdm.should_dismiss(
                probe, self._popup_pressed_at,
                shown_at=getattr(self, '_popup_shown_at', None))
            if should:
                self._exit_popup_mode(hide=True)
        except Exception:
            # 探测链路任何异常：本轮不收，且清掉待确认避免累积误触发
            self._popup_pressed_at = None

    def _on_desktop_changed(self, _path=''):
        """桌面有变化：去抖后静默重扫（不抢焦点、不弹框）。"""
        t = getattr(self, '_desk_debounce', None)
        if t is not None:
            t.start()                 # 300ms 内的连续事件合并成一次
        else:
            self._refresh_desktop_now()

    def _icons_ready(self):
        """图标后台预提取进度：攒够变化才重绘一次，不再每 1.2s 抖一次。

        渲染缓存 key 不含图标（图标在绘制时才查 icon_util），所以必须让当前
        key 失效；但整窗重绘是后台 ~80~900ms 的活，启动后 50s 内每 2.5s
        一次就会和用户操作抢渲染线程（2026-11-09 交互模拟实测）。

        2026-11-09 改为：变化期间最多每 6s 刷一次；预取稳定（连续无变化）
        或轮询结束（42 ticks）时补最后一次，保证图标最终全部到位。
        「本页是否真依赖系统图标」的门保留，纯像素页依旧完全不重绘。
        """
        import icon_util
        n = len(icon_util._cache)
        changed = self._icon_cache_n >= 0 and n != self._icon_cache_n
        self._icon_cache_n = n
        self._icon_poll_ticks += 1
        stopping = self._icon_poll_ticks > 42
        if stopping:
            self._icon_poll.stop()
        if not changed:
            if getattr(self, '_icon_repaint_pending', False):
                self._do_icon_repaint()       # 稳定后一次性补齐
            return
        need = any(isinstance(it, dict) and it.get('path')
                   and not it.get('cell') for it in (self._items or []))
        if not need:
            return
        self._icon_repaint_pending = True
        now = time.time()
        if stopping or now - getattr(self, '_icon_repaint_t', 0.0) >= 6.0:
            self._do_icon_repaint()

    def _fav_ready(self):
        """网址页 favicon 到位后重绘一次（只在网址页、只比缓存计数）。"""
        if self.cat != '网址':
            self._fav_n = -1
            return
        try:
            import icon_util
            n = len(icon_util._cache)
            if self._fav_n >= 0 and n != self._fav_n:
                self._render_cache.pop(self._render_key(), None)
                self._render()
            self._fav_n = n
        except Exception:
            pass

    def _do_icon_repaint(self):
        """只让当前 key 失效并重绘一次（图标变化合并后的低频重绘）。"""
        self._icon_repaint_pending = False
        self._icon_repaint_t = time.time()
        try:
            self._render_cache.pop(self._render_key(), None)
        except Exception:
            pass
        self._render()

    def _refresh_desktop_now(self):
        """真正重扫 + 重绘（不弹设置、不动选中，避免打断用户操作）。

        额外做一件事：如果当前页是「内置数据页」（如启动页 软件/常用，它是原程序
        贴帧数据，不展示本机桌面），就把「桌面变了什么」用一条提示说清楚 ——
        否则用户拖完东西盯着默认页，只会觉得「这软件不刷新」。
        """
        old = getattr(self, '_desk_names', None)
        new = self._desktop_names()
        self._desk_names = new
        self._desk_fp = self._desk_fingerprint()
        self._render_cache.clear()
        # 本机语义页的条目走缓存，需后台重扫刷新（不冻结主线程）；
        # 非本机页直接重绘（条目来自内置数据，即时、开销可忽略）。
        for _ct in self._LOCAL_VIEWS:
            self._schedule_items_rescan(*_ct)
        if (self.cat, self.tab) not in self._LOCAL_VIEWS:
            self._render()
        if old is not None and (self.cat, self.tab) not in self._LOCAL_VIEWS:
            add, rm = new - old, old - new
            if add or rm:
                bits = []
                if add:
                    bits.append('新增 %d 项' % len(add))
                if rm:
                    bits.append('减少 %d 项' % len(rm))
                self._toast_msg('桌面已更新：%s（在「文件 / 桌面文件」里查看）'
                                % '、'.join(bits))

    def _desktop_names(self):
        """桌面当前条目名集合（含重定向/公共桌面），只用于提示新增/减少。"""
        try:
            import desktop_data
            roots = getattr(self, '_watch_roots', None) or [self._root]
            return {n for n, _mt, _p in
                    desktop_data.scan_roots(roots, max_items=200, include_dirs=True)}
        except Exception:
            return set()

    def _auto_lock(self, why=''):
        """定时 / 无操作锁屏触发点：盖锁屏遮罩（已在锁屏则只置前）。"""
        try:
            w = screenlock_window.lock_now(self)
            if w is not None and w.isVisible():
                self._toast_msg('已自动锁屏（%s）' % why if why else '已锁屏')
        except Exception as e:
            self._toast_msg('自动锁屏失败：%s' % e)

    # ================= 主菜单里原先「动作不对」的几项 =================
    def _open_clean_icons(self):
        """清理图标：真失效图标清理（不是「去除重复」）。"""
        invalid = maintenance.invalid_entries(self._items)
        w = clean_window.CleanWindow(self, invalid, self.cat, self.tab)
        x, y = _place_beside(self, w.width(), w.height())
        w.move(x, y)
        w.show()
        w.raise_()
        w.activateWindow()
        if invalid:
            w.reload(invalid)
        return w

    def _open_security_scan(self):
        """阶段一：只读安全体检窗。打开只显示说明，点「开始体检」才扫一次；
        不常驻、不后台盯、不弹系统窗、不自动处置。窗口引用挂主窗防被回收。"""
        try:
            import security_window
        except Exception as e:
            self._toast_msg('安全体检不可用：%s' % type(e).__name__)
            return None
        w = security_window.SecurityWindow(self)
        x, y = _place_beside(self, w.width(), w.height())
        w.move(x, y)
        w.show()
        w.raise_()
        w.activateWindow()
        self._security_win = w
        return w

    def _open_ad_popup(self):
        """广告弹窗：列出当前可见窗口，用户自己勾选后温和关闭（WM_CLOSE）。

        2026-12-20 用户拍板：不自动关（会误关正常窗口），不常驻后台、不自动扫描。
        点开列一次，点「刷新」才重列；默认不勾；勾选 + 二次确认才关；只关勾中的
        窗口，绝不杀进程。

        2026-12-20 17:40 修 UI：
          · 补上 lay.addWidget(lst)（此前漏写，列表被挤在左上角一条缝）；
          · 改为非模态 show()，不再用 exec_() 挡住主窗口；
          · 「关闭选中」走回调：确认后关窗口、刷新列表，对话框保持打开。

        2026-12-20 18:30 用户澄清：要关的是软件自带的弹窗广告（活动/红包/推广），
        不是浏览器、微信这类正常窗口。改用 ad_popup.filter_candidates 只列可疑
        广告弹窗候选，正常程序自动排除；最终关不关仍由用户勾选 + 二次确认。
        """
        # 已开着就不再重复建窗口，直接拉回前台
        old = getattr(self, '_ad_popup_dlg', None)
        if old is not None:
            try:
                if old.isVisible():
                    old.raise_()
                    old.activateWindow()
                    return
            except Exception:
                pass

        dlg = QDialog(self)
        dlg.setWindowTitle('广告弹窗 · 勾选关闭')
        dlg.setMinimumWidth(560)
        dlg.setMinimumHeight(460)
        dlg.setAttribute(Qt.WA_DeleteOnClose, True)
        lay = QVBoxLayout(dlg)

        head = QLabel('下面列出的是标题或程序名带「活动 / 红包 / 推广」等特征的'
                      '可疑广告弹窗，浏览器、微信等正常程序已自动排除。'
                      '请你自己核对后勾选要关的，软件不会替你自动关。')
        head.setWordWrap(True)
        lay.addWidget(head)

        lst = QListWidget(dlg)
        lst.setMinimumHeight(300)
        lay.addWidget(lst, 1)          # ★ 修复：此前漏写，列表根本没进布局
        rows = {'items': []}           # 行号 -> (hwnd, title, proc)
        hint = QLabel('')
        hint.setWordWrap(True)

        def fill():
            lst.clear()
            rows['items'] = []
            try:
                all_wins = ad_popup.dedupe(ad_popup.default_enumerator())
            except Exception:
                all_wins = []
            wins = ad_popup.filter_candidates(all_wins)
            hint.setText('已扫描 %d 个窗口，筛出 %d 个可疑广告弹窗。'
                         % (len(all_wins), len(wins)))
            if not wins:
                msg = ('（没发现可疑广告弹窗，正常窗口未被列出）'
                       if all_wins else '（当前没有可列出的窗口）')
                it = QListWidgetItem(msg)
                it.setFlags(it.flags() & ~Qt.ItemIsUserCheckable)
                lst.addItem(it)
                return
            for hwnd, title, pid, proc in wins:
                it = QListWidgetItem(ad_popup.display_label(title, proc))
                it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
                it.setCheckState(Qt.Unchecked)
                lst.addItem(it)
                rows['items'].append((hwnd, title, proc))

        lay.addWidget(hint)
        fill()

        btn_row = QHBoxLayout()
        refresh = QPushButton('刷新列表')
        refresh.clicked.connect(fill)
        btn_row.addWidget(refresh)
        btn_row.addStretch(1)
        lay.addLayout(btn_row)

        tip = QLabel('只对你勾选的窗口发送「关闭」请求，和点窗口右上角 × 一样；'
                     '不会杀进程、不会动文件、不会记住任何窗口。'
                     '本软件自己的窗口、浏览器、聊天办公等正常程序已自动排除。'
                     '如果你要关的广告窗没列出来，点「刷新列表」重试。')
        tip.setWordWrap(True)
        lay.addWidget(tip)

        def do_close():
            picked = []
            for i in range(lst.count()):
                it = lst.item(i)
                if i < len(rows['items']) and it.checkState() == Qt.Checked:
                    picked.append(rows['items'][i][0])
            if not picked:
                self._toast_msg('没有勾选任何窗口')
                return
            box = QMessageBox(dlg)
            box.setWindowTitle('关闭窗口')
            box.setIcon(QMessageBox.Question)
            box.setText('确定关闭选中的 %d 个窗口？' % len(picked))
            box.setInformativeText('等同于逐个点窗口的 ×。未保存的内容可能丢失，'
                                   '请确认这些窗口可以关闭。')
            box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
            box.button(QMessageBox.Yes).setText('关闭')
            box.button(QMessageBox.No).setText('再想想')
            if box.exec_() != QMessageBox.Yes:
                return
            try:
                ok, bad = ad_popup.close_windows(picked)
            except Exception as e:
                self._toast_msg('关闭失败：%s' % type(e).__name__)
                return
            if bad and not ok:
                self._toast_msg('窗口已关闭或无法关闭，未做任何改动')
            elif bad:
                self._toast_msg('已关闭 %d 个，%d 个已不在' % (len(ok), len(bad)))
            else:
                self._toast_msg('已关闭 %d 个窗口' % len(ok))
            fill()   # 关掉后重新列一次，勾选项自动清空

        btns = QDialogButtonBox(dlg)
        btns.setStandardButtons(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.button(QDialogButtonBox.Ok).setText('关闭选中')
        btns.button(QDialogButtonBox.Cancel).setText('关闭窗口')
        btns.accepted.connect(do_close)
        btns.rejected.connect(dlg.close)
        lay.addWidget(btns)

        self._ad_popup_dlg = dlg     # 保活：非模态窗口必须保持引用
        dlg.show()                    # ★ 非模态：不挡主窗口

    def _sync_guard_watch(self):
        """阶段三：按设置项启停后台守护（反捆绑 / 防误删防护）。

        ★ 默认关闭：prefs.get('guard_watch', False) 为 False 时什么也不创建。
          勾上后才建轻量定时器；勾掉立刻 stop()，不留下任何后台任务。
        ★ 不写注册表、不注册开机自启、不建独立进程、不联网上传、
          不弹系统窗、不抢焦点、不替用户处置；只在软件运行期间活着。
        ★ 设置项由「安全体检」窗内的复选框写 prefs，本方法只负责读。
        """
        try:
            on = bool(prefs.get('guard_watch', False))
        except Exception:
            on = False
        if not on:
            if self._guard_watcher is not None:
                try:
                    self._guard_watcher.stop()
                except Exception:
                    pass
            return
        if self._guard_watcher is None:
            try:
                import guard_watcher
                self._guard_watcher = guard_watcher.GuardWatcher(self)
            except Exception:
                self._guard_watcher = None
                return
        try:
            self._guard_watcher.start()
        except Exception:
            pass

    # ------------------------------------------------------------------
    # 检查更新 / 软件端下载（build112）
    #   · 菜单 / 「重新检查」后台强制实时联网，结果刷新在同一张窗
    #   · 有新版时「下载更新」在软件内流式下载：进度、大小、MD5 全在本窗
    #   · 不跳下载页、不启动外部升级器、不自动运行安装包
    #   · 窗口引用挂在主窗上，避免局部 dict 被回收导致窗口凭空消失
    # ------------------------------------------------------------------
    def _update_state(self):
        st = getattr(self, '_update_st', None)
        if st is None:
            st = {'win': None, 'res': None, 'busy': False, 'expect': False,
                  'dl_busy': False, 'dl_cancel': None, 'dl_path': '',
                  'dl_target': '', 'btns': {},
                  # build269 一键升级：auto_upgrade=先查再升；auto_install=下载完
                  # 直接解压替换；installing=正在解压，期间禁止重入
                  'auto_upgrade': False, 'auto_install': False,
                  'installing': False}
            self._update_st = st
        return st

    def _update_buttons(self, st):
        """按初始文字缓存按钮对象（下载中会改文字，之后只按引用操作）。"""
        w = st.get('win')
        btns = st.get('btns') or {}
        if w is None or btns:
            return btns
        for label in UPDATE_BUTTONS:
            b = w.button(label)
            if b is not None:
                btns[label] = b
        st['btns'] = btns
        return btns

    def _ensure_update_window(self, st, html):
        """复用同一张结果窗；窗口已被关掉/销毁时重建（引用始终由主窗持有）。"""
        w = st.get('win')
        if w is not None:
            try:
                if w.isVisible():
                    w.set_html(html)
                    return w
            except RuntimeError:
                pass

        def _pick(lb):
            if lb in ('下载更新', '重新下载'):
                self._start_download(st)
                return 'keep'
            if lb == '取消下载':
                ev = st.get('dl_cancel')
                if ev is not None:
                    ev.set()
                return 'keep'
            if lb == '打开文件夹':
                self._open_update_folder(st)
                return 'keep'
            if lb == '重新检查':
                self._check_update()
                return 'keep'          # 留在原窗显示「正在检查」→ 结果
            if lb == '关闭' and st.get('dl_busy'):
                ev = st.get('dl_cancel')
                if ev is not None:
                    ev.set()          # 关窗不留偷偷下载的后台线程
            return None                # 关闭

        w = notice.notice(self, '检查更新', html,
                          buttons=list(UPDATE_BUTTONS),
                          on_pick=_pick, width=490, height=390)
        st['win'] = w
        st['btns'] = {}
        self._update_buttons(st)
        return w

    def _render_update_waiting(self, st):
        html = ('<h3>正在检查更新…</h3>'
                '<p>正在<b>实时连接更新服务器</b>并校验版本清单，请稍候。</p>'
                '<p>本窗口不会自动关闭；校验不通过时不会报「已是最新版本」。</p>')
        self._ensure_update_window(st, html)
        b = self._update_buttons(st)
        for k in ('下载更新', '打开文件夹', '重新检查'):
            if k in b:
                b[k].setEnabled(False)
        if '下载更新' in b:
            b['下载更新'].setText('下载更新')
        st['expect'] = True

    def _poll_update(self, st, q):
        try:
            kind, data = q.get_nowait()
        except queue.Empty:
            QTimer.singleShot(60, lambda: self._poll_update(st, q))
            return
        st['busy'] = False
        res = data if kind == 'ok' else maintenance.failed_result(data)
        self._show_update_result(res, st)

    def _show_update_result(self, res, st=None):
        st = st or self._update_state()
        html = maintenance.update_report_html(res, brand.APP_BUILD)
        win = st.get('win')
        visible = False
        if win is not None:
            try:
                visible = win.isVisible()
            except RuntimeError:
                visible = False
        if st.get('expect') and not visible:
            # 用户在检查过程中自己关了窗：结果留着，但不再强行弹回来打扰。
            st['res'] = res
            return res
        self._ensure_update_window(st, html)
        st['res'] = res
        b = self._update_buttons(st)
        if '下载更新' in b:
            b['下载更新'].setText('下载更新')
            # 只有「清单校验通过 + 确实有新版 + 有 https 安装包地址」才可下载
            b['下载更新'].setEnabled(bool(res['has_new'] and res['ok']
                                         and res.get('download')))
        if '重新检查' in b:
            b['重新检查'].setEnabled(True)
        if '打开文件夹' in b:
            b['打开文件夹'].setEnabled(bool(st.get('dl_path')))
        # build269：手动检查同样点亮 / 熄灭标题栏徽标。
        # 用 getattr 取而不是直接调：离线回归里用的是只绑了部分方法的精简替身，
        # 缺方法时安静跳过，绝不让一个「亮灯」动作把整张结果窗打断。
        if res.get('ok') and res.get('has_new'):
            _rem = getattr(self, '_remember_update', None)
            if _rem is not None:
                _rem(res)
        elif res.get('ok'):
            _forget = getattr(self, '_forget_update', None)
            if _forget is not None:
                _forget()
        # 徽标或菜单直接发起的「先查再升」：查到就接着升，没查到就明说
        if st.get('auto_upgrade'):
            st['auto_upgrade'] = False
            if res.get('ok') and res.get('has_new') and res.get('download'):
                QTimer.singleShot(0, lambda: self._confirm_upgrade(res))
            else:
                self._toast_msg('当前已是最新版本 %s'
                                % str(res.get('local') or ''))
        st['expect'] = False
        return res

    # ---------- 软件端下载（不跳浏览器） ----------
    def _open_update_folder(self, st):
        p = st.get('dl_path')
        if not p or not os.path.isfile(p):
            self._toast_msg('安装包还没下载完成')
            return
        try:
            os.startfile(os.path.dirname(p))   # 只打开文件夹，绝不运行安装包
        except Exception as ex:
            self._toast_msg('打开文件夹失败：%s' % ex)

    def _render_download_progress(self, st, p):
        w = st.get('win')
        if w is None:
            return
        try:
            if not w.isVisible():
                return
        except RuntimeError:
            return
        got = int(p.get('got') or 0)
        total = int(p.get('total') or 0)
        pct = float(p.get('percent') or 0)
        speed = float(p.get('speed') or 0)
        w.set_html(
            '<h3>正在下载更新… %.1f%%</h3>'
            '<p>已下载 %.1f MB / %.1f MB　·　%.1f MB/s</p>'
            '<p>保存到：<b>%s</b></p>'
            '%s'
            '<p>下载完成会自动核对大小与 MD5，不一致就删除；'
            '点「取消下载」可随时中止。</p>'
            % (pct, got / 1048576.0, total / 1048576.0, speed / 1048576.0,
               _html.escape(str(st.get('dl_target') or '')),
               ('<p><b>已从上次的 %.1f MB 断点继续，不会重新下载。</b></p>'
                % (int(p.get('resumed') or 0) / 1048576.0)
                if p.get('resumed') else '')))

    def _start_download(self, st):
        if st.get('dl_busy'):
            return
        t = updater.download_target(st.get('res') or {})
        w = self._ensure_update_window(st, '')
        if not t['ok']:
            w.set_html('<h3>无法开始下载</h3><p>%s</p>'
                       % _html.escape(t['reason']))
            return
        st['dl_busy'] = True
        st['dl_target'] = t['path']
        ev = threading.Event()
        st['dl_cancel'] = ev
        b = self._update_buttons(st)
        if '下载更新' in b:
            b['下载更新'].setText('取消下载')
            b['下载更新'].setEnabled(True)
        for k in ('打开文件夹', '重新检查'):
            if k in b:
                b[k].setEnabled(False)
        self._render_download_progress(
            st, dict(got=0, total=t['size'], percent=0.0, speed=0.0))

        q = queue.Queue(maxsize=16)

        def _put(item):
            try:
                q.put_nowait(item)
            except queue.Full:
                try:
                    q.get_nowait()      # 进度只保留最新，绝不阻塞下载线程
                except queue.Empty:
                    pass
                try:
                    q.put_nowait(item)
                except queue.Full:
                    pass

        def _work():
            r = updater.download(
                t['url'], t['path'], expected_size=t['size'],
                expected_md5=t['md5'], cancel=ev,
                progress=lambda p: _put(('progress', p)))
            _put(('done', r))

        threading.Thread(target=_work, daemon=True,
                         name='ylan-update-dl').start()
        QTimer.singleShot(100, lambda: self._poll_download(st, q))

    def _poll_download(self, st, q):
        last = None
        while True:
            try:
                last = q.get_nowait()
            except queue.Empty:
                break
        if last is None:
            QTimer.singleShot(100, lambda: self._poll_download(st, q))
            return
        kind, data = last
        if kind == 'progress':
            self._render_download_progress(st, data)
            QTimer.singleShot(100, lambda: self._poll_download(st, q))
            return
        self._finish_download(st, data)

    def _finish_download(self, st, r):
        st['dl_busy'] = False
        st['dl_cancel'] = None
        ok = bool(r.get('ok'))
        if ok:
            st['dl_path'] = r['path']
        b = self._update_buttons(st)
        if '下载更新' in b:
            b['下载更新'].setText('重新下载' if ok else '下载更新')
            b['下载更新'].setEnabled(True)
        if '重新检查' in b:
            b['重新检查'].setEnabled(True)
        if '打开文件夹' in b:
            b['打开文件夹'].setEnabled(ok)
        if ok:
            head = ('<h3>下载完成，校验通过</h3>'
                    '<p>大小 %d 字节、MD5 %s 与云端清单一致。</p>'
                    '<p>保存位置：<b>%s</b></p>'
                    '<p>正在自动安装升级，完成后软件会自动重启…</p>'
                    % (r['size'], _html.escape(r['md5']),
                       _html.escape(r['path'])))
        elif r.get('cancelled'):
            head = ('<h3>下载已取消</h3>'
                    '<p>已下载的进度已保留，再点「下载更新」会接着下，不用重头开始。</p>')
        elif r.get('resumable'):
            head = ('<h3>下载中断（进度已保留）</h3><p>%s</p>'
                    '<p><b>已下载 %.1f MB，点「重新下载」会从断点继续</b>，'
                    '不会浪费已下好的部分。</p>'
                    % (_html.escape(str(r.get('reason') or '网络中断')),
                       int(r.get('size') or 0) / 1048576.0))
        else:
            head = ('<h3>下载失败</h3><p>%s</p>'
                    '<p>可点「重新下载」重试，或「重新检查」刷新清单。</p>'
                    % _html.escape(str(r.get('reason') or '未知原因')))
        w = st.get('win')
        if w is not None:
            try:
                if w.isVisible():
                    w.set_html(head + '<hr/>'
                               + maintenance.update_report_html(
                                   st.get('res') or {}, brand.APP_BUILD))
            except RuntimeError:
                pass
        st['expect'] = False
        # 下载校验通过 → 一律自动安装（EXE 安装包静默安装 / zip 解压替换），
        # 用户要求「检测到新版自动下载、自动安装、自动重启」，不再让用户手动
        if ok:
            path = str(r.get('path') or '')
            QTimer.singleShot(
                0, lambda p=path: self._stage_and_install(st, p))

    # ------------------------------------------------------------------
    # build269：标题栏「可升级」圆圈↑ + 一键升级
    #   · 只新增子控件，不改 paint.py / brand.py → 渲染指纹不变，
    #     首帧缓存继续命中（启动秒出画面不回退）
    #   · 发现渠道：启动 17s 静默检查（已有）+ 每 4 小时复查 + 菜单手动
    #   · 安装：下载 → 校验 MD5 → 解压到 _yal/update_staging，
    #     退出后由一次性 .cmd 覆盖并拉起新版（运行中的 exe/DLL 无法覆盖）
    # ------------------------------------------------------------------
    def _init_update_badge(self):
        # 2026-12-22 防复发：先自愈。新版 exe 已落地但状态文件还停在旧认知时，
        # 清掉状态/失败策略/失败标记，绝不亮「幽灵徽标」或再弹升级失败提示。
        if update_badge.self_heal(brand.DATA_DIR, brand.APP_VERSION):
            try:
                os.remove(os.path.join(brand.DATA_DIR, update_badge.BACKUP_DIR,
                                       'upgrade_failed.flag'))
            except Exception:
                pass
        self._upd_known = update_badge.load_state(brand.DATA_DIR)
        self._badge = None
        try:
            self._badge = update_badge.UpdateBadge(
                self, on_click=self._one_click_upgrade)
            self._badge.move(*update_badge.BADGE_POS)
            self._badge.hide()
        except Exception:
            self._badge = None
        v = (self._upd_known or {}).get('version')
        if update_badge.is_newer(v, brand.APP_VERSION):
            # 连续失败达上限 / 冷却期 / 用户跳过：开机也不亮
            ok, _why = update_badge.should_offer_upgrade(
                update_badge.load_policy(brand.DATA_DIR), v, brand.APP_VERSION)
            if ok:
                self._show_update_badge(v)   # 上次已发现：不用等联网，开机就亮
        if prefs.auto_check_update():
            t = QTimer(self)
            t.setInterval(4 * 3600 * 1000)
            t.timeout.connect(lambda: self._check_update(silent=True))
            t.start()
            self._upd_timer = t

    def _show_update_badge(self, version):
        b = getattr(self, '_badge', None)
        if b is None:
            return
        try:
            b.set_version(version)
            b.move(*update_badge.BADGE_POS)
            b.show()
            b.raise_()
        except RuntimeError:
            pass

    def _hide_update_badge(self):
        b = getattr(self, '_badge', None)
        if b is None:
            return
        try:
            b.hide()
        except RuntimeError:
            pass

    def _has_update(self):
        res = self._update_state().get('res') or {}
        if res.get('ok') and res.get('has_new'):
            return True
        return update_badge.is_newer(
            (getattr(self, '_upd_known', {}) or {}).get('version'),
            brand.APP_VERSION)

    def _remember_update(self, res):
        """记住并亮灯。线上版本不比本机新就什么都不做（绝不误报）。"""
        v = str(res.get('latest') or '')
        if not update_badge.is_newer(v, brand.APP_VERSION):
            return False
        # 2026-12-22 防复发：失败策略说「别再提示」就不亮灯、也不写状态文件。
        # 静默检查和手动检查两条路径都收敛在这里，杜绝兄弟调用方漏网。
        pol = update_badge.load_policy(brand.DATA_DIR)
        ok, _why = update_badge.should_offer_upgrade(pol, v, brand.APP_VERSION)
        if not ok:
            self._forget_update()
            return False
        self._upd_known = {'version': v, 'build': str(res.get('build') or '')}
        update_badge.save_state(brand.DATA_DIR, v,
                                res.get('build') or '', brand.APP_VERSION)
        self._show_update_badge(v)
        return True

    def _forget_update(self):
        self._upd_known = {}
        update_badge.clear_state(brand.DATA_DIR)
        self._hide_update_badge()

    def _one_click_upgrade(self):
        """徽标点击 / 菜单「一键升级」共用入口。没查过就先查，再自动接升级。"""
        st = self._update_state()
        if st.get('busy') or st.get('dl_busy') or st.get('installing'):
            self._toast_msg('升级正在进行，请稍候')
            return
        # 2026-12-22 防复发：被失败策略静默时不再自动下载，给小白一个明确出口
        pol = update_badge.load_policy(brand.DATA_DIR)
        target = str((getattr(self, '_upd_known', {}) or {}).get('version')
                     or pol.get('target') or '')
        ok, why = update_badge.should_offer_upgrade(pol, target,
                                                     brand.APP_VERSION)
        if not ok and why in ('too_many_failures', 'cooldown', 'skipped'):
            self._toast_msg('多次升级未成功，已暂时不再提醒；'
                            '想重试请到设置里手动「检查更新」')
            return
        res = st.get('res') or {}
        if not (res.get('ok') and res.get('has_new') and res.get('download')):
            st['auto_upgrade'] = True
            self._toast_msg('正在检查更新…')
            self._check_update()
            return
        self._confirm_upgrade(res)

    def _confirm_upgrade(self, res):
        ver = str(res.get('latest') or '')
        size = int(res.get('size') or 0)
        mb = ('约 %.0f MB' % (size / 1048576.0)) if size else '大小未知'
        txt = ('发现新版本 %s（安装包 %s）。\n\n'
               '点「是」开始下载并自动安装：下载完成后会校验 MD5，'
               '然后关闭本软件、替换程序文件并自动重新打开。\n\n'
               '桌面条目、设置、歌单都在 _yal / _settings 里，不会被覆盖。'
               % (ver, mb))
        if QMessageBox.question(self, '一键升级', txt,
                                QMessageBox.Yes | QMessageBox.No,
                                QMessageBox.Yes) != QMessageBox.Yes:
            self._update_state()['auto_upgrade'] = False
            return
        st = self._update_state()
        st['auto_upgrade'] = False
        st['auto_install'] = True
        self._toast_msg('开始下载 %s…' % ver)
        self._start_download(st)

    def _stage_and_install(self, st, zip_path):
        """下载并校验完成后：解压到 _yal/update_staging → 退出后替换。"""
        import shutil
        import zipfile
        res = st.get('res') or {}
        ver = str(res.get('latest') or '')
        root = brand.DATA_DIR
        install = brand.APP_ROOT
        st['installing'] = True
        if not zip_path or not os.path.isfile(zip_path):
            st['installing'] = False
            self._toast_msg('安装包不存在，升级已取消')
            return
        # build330：EXE 安装包分支必须先于 zip 的纯 ASCII 门禁。
        # 正式安装版默认目录是「…\亚蓝桌面管家」（中文），can_auto_install
        # 的 ASCII 限制会把它挡掉，结果提示「请手动安装」而不是自动升级。
        # 安装版改走 can_auto_install_setup（Inno 原生 Unicode 路径，中文放行）。
        if str(zip_path).lower().endswith('.exe'):
            if not update_badge.can_auto_install_setup(install):
                st['installing'] = False
                self._toast_msg('程序目录不可写，安装包已下载，请手动安装')
                return
            self._install_setup(st, zip_path)
            return
        if not update_badge.can_auto_install(install):
            st['installing'] = False
            self._toast_msg('程序目录不支持自动替换，安装包在下载文件夹，请手动安装')
            return
        if not zipfile.is_zipfile(zip_path):
            st['installing'] = False
            self._toast_msg('安装包不是 zip 压缩包，已保留文件，请手动安装')
            return
        dest = update_badge.staging_root(root, ver)
        try:
            shutil.rmtree(dest, ignore_errors=True)
            os.makedirs(dest, exist_ok=True)
        except Exception as ex:
            st['installing'] = False
            self._toast_msg('无法创建暂存目录：%s' % ex)
            return
        self._ensure_update_window(
            st, '<h3>正在解压安装包…</h3><p>解压期间请不要关闭软件。</p>')
        q = queue.Queue(maxsize=4)

        def _put(item):
            try:
                q.put_nowait(item)
            except queue.Full:
                try:
                    q.get_nowait()
                except queue.Empty:
                    pass
                try:
                    q.put_nowait(item)
                except queue.Full:
                    pass

        def _work():
            try:
                with zipfile.ZipFile(zip_path) as z:
                    infos = z.infolist()
                    total = sum(max(0, i.file_size) for i in infos) or 1
                    done = 0
                    for n, i in enumerate(infos, 1):
                        z.extract(i, dest)
                        done += max(0, i.file_size)
                        if n % 40 == 0 or n == len(infos):
                            _put(('progress', int(done * 100 / total)))
                _put(('done', dest))
            except Exception as ex:
                _put(('err', str(ex)))

        threading.Thread(target=_work, daemon=True,
                         name='ylan-update-unzip').start()
        QTimer.singleShot(200, lambda: self._poll_extract(st, q, dest))

    def _install_setup(self, st, setup_path):
        """EXE 安装包升级：静默安装到当前程序目录 → 退出后由脚本接管。"""
        install = brand.APP_ROOT
        st['installing'] = True
        script = update_badge.write_setup_script(install, setup_path,
                                                 brand.DATA_DIR)
        if not script:
            st['installing'] = False
            self._toast_msg('无法写入安装脚本，请手动双击：%s' % setup_path)
            return
        self._ensure_update_window(
            st, '<h3>正在启动安装…</h3><p>软件会自动关闭，安装完成后自动重新打开，'
                '期间请不要断电。</p>')
        if not self._launch_apply_script(script):
            st['installing'] = False
            self._toast_msg('无法启动安装程序，请手动双击：%s' % setup_path)
            return
        self._toast_msg('升级已就绪，软件会自动重启…')
        QTimer.singleShot(500, self._quit)

    def _check_upgrade_failed(self):
        """上次自动升级失败：记一次失败、说清原因，再按策略决定是否提示。

        2026-12-22 事故修复：旧实现每次启动都弹「请重新检查更新」，把用户
        推进「提示 → 下载 → 装失败 → 再提示」闭环。现在失败要计数、要退避、
        连续 3 次后该版本静默；提示说原因和下一步，不再催用户原地重试。
        不弹系统窗、不抢焦点、不联网。
        """
        try:
            p = os.path.join(brand.DATA_DIR, update_badge.BACKUP_DIR,
                             'upgrade_failed.flag')
            if not os.path.isfile(p):
                return
            try:
                with open(p, encoding='gbk', errors='replace') as fp:
                    text = fp.read()
            except Exception:
                text = ''
            try:
                os.remove(p)
            except Exception:
                pass
            rc = update_badge.parse_failure_flag(text)
            pol = update_badge.load_policy(brand.DATA_DIR)
            target = str((getattr(self, '_upd_known', {}) or {}).get('version')
                         or pol.get('target') or '')
            if not target:
                try:
                    target = str(maintenance.check_update(refresh=False)
                                 .get('latest') or '')
                except Exception:
                    target = ''
            if target and not update_badge.is_newer(target, brand.APP_VERSION):
                # 其实已经是新版了：清干净，不再提「上次升级未完成」
                update_badge.self_heal(brand.DATA_DIR, brand.APP_VERSION)
                self._forget_update()
                return
            pol = update_badge.record_failure(pol, target, rc)
            # 写不进去不能静默吞：策略没落盘等于防复发失效，明确告知并留手动出口
            if not update_badge.save_policy(brand.DATA_DIR, pol):
                self._toast_msg('升级记录写入失败，已暂时不再自动提醒；'
                                '想重试请到设置里手动「检查更新」')
                return
            _ok, why = update_badge.should_offer_upgrade(
                pol, target, brand.APP_VERSION)
            advice = update_badge.failure_advice(rc)
            if why == 'too_many_failures':
                self._toast_msg('多次升级未成功（%s），已暂时不再提醒；'
                                '想重试请到设置里手动「检查更新」' % advice)
            elif why == 'cooldown':
                self._toast_msg('升级没装成：%s；稍后再自动提醒' % advice)
            else:
                self._toast_msg('升级没装成：%s；旧版本仍在，可稍后重试' % advice)
        except Exception:
            pass

    def _poll_extract(self, st, q, dest):
        last = None
        while True:
            try:
                last = q.get_nowait()
            except queue.Empty:
                break
        if last is None:
            QTimer.singleShot(200, lambda: self._poll_extract(st, q, dest))
            return
        kind, data = last
        if kind == 'progress':
            w = st.get('win')
            if w is not None:
                try:
                    if w.isVisible():
                        w.set_html(
                            '<h3>正在解压安装包… %d%%</h3>'
                            '<p>解压完成后会自动关闭软件、替换程序文件并重新打开，'
                            '期间请不要断电。</p>' % int(data))
                except RuntimeError:
                    pass
            QTimer.singleShot(200, lambda: self._poll_extract(st, q, dest))
            return
        if kind == 'err':
            st['installing'] = False
            self._toast_msg('解压失败：%s' % data)
            return
        self._apply_staged(st, dest)

    def _apply_staged(self, st, dest):
        import shutil
        install = brand.APP_ROOT
        src = update_badge.zip_root_dir(dest)
        # 先留一份旧 exe：替换中途失败时用户手里还有能跑的程序
        try:
            bak = os.path.join(brand.DATA_DIR, update_badge.BACKUP_DIR)
            os.makedirs(bak, exist_ok=True)
            exe = os.path.join(install, 'YlanDM.exe')
            if os.path.isfile(exe):
                shutil.copy2(exe, os.path.join(bak, 'YlanDM.exe.prev'))
        except Exception:
            pass
        script = update_badge.write_apply_script(install, src, brand.DATA_DIR)
        if not script:
            st['installing'] = False
            self._toast_msg('无法写入升级脚本，安装包已解压到：%s' % dest)
            return
        if not self._launch_apply_script(script):
            st['installing'] = False
            self._toast_msg('无法启动升级脚本，请手动解压：%s' % dest)
            return
        self._toast_msg('升级已就绪，软件会自动重启…')
        QTimer.singleShot(500, self._quit)

    def _launch_apply_script(self, script):
        """分离启动 cmd（无控制台窗口），它等本进程退出后再替换文件。"""
        import subprocess
        # 只用 CREATE_NO_WINDOW。此前叠加 DETACHED_PROCESS（二者文档互斥），
        # 批处理反而拿到可见控制台 —— 用户看到黑窗停在等待循环，以为升级失败。
        flags = subprocess.CREATE_NO_WINDOW
        try:
            subprocess.Popen(['cmd.exe', '/c', script],
                             creationflags=flags, close_fds=True,
                             cwd=os.path.dirname(script))
            return True
        except Exception:
            return False

    def _check_update(self, silent=False):
        """检查更新：启动期静默读缓存；菜单 / 重新检查后台强制实时 GET。"""
        if silent:
            res = maintenance.check_update(refresh=False)
            if res.get('ok') and res.get('has_new'):
                # build269：静默检查不再弹窗打断，只在标题栏亮圆圈↑ + 轻提示
                if self._remember_update(res):
                    self._toast_msg('发现新版本 %s，点标题栏 ↑ 可一键升级'
                                    % res.get('latest'))
                return res
            if res.get('ok'):
                self._forget_update()      # 线上已无更新：熄灯，下次启动不再亮
            # 校验失败 / 断网：保留上次已知的新版本，不误清
            return res

        st = self._update_state()
        if st['busy'] or st.get('dl_busy'):
            return None
        st['busy'] = True
        self._render_update_waiting(st)

        q = queue.Queue(maxsize=1)

        def _work():
            try:
                q.put(('ok', maintenance.check_update(refresh=True)))
            except Exception as ex:
                q.put(('err', str(ex)))

        threading.Thread(target=_work, daemon=True,
                         name='ylan-update-ui').start()
        QTimer.singleShot(60, lambda: self._poll_update(st, q))
        return None

    # ---- build275：本机已安装软件升级检测（winget，只读） ----
    def _check_software_upgrade(self):
        """后台跑 winget upgrade --query，结果落盘 + 结果窗；不自动升级任何软件。"""
        if getattr(self, '_sw_upd_busy', False):
            self._toast_msg('正在检测本机软件，请稍候…')
            return
        self._sw_upd_busy = True
        q = queue.Queue(maxsize=1)

        def _work():
            try:
                res = software_update.check()
                software_update.save_result(res)
                q.put(('ok', res))
            except Exception as ex:
                q.put(('err', {'ok': False, 'reason': str(ex), 'items': []}))

        threading.Thread(target=_work, daemon=True,
                         name='ylan-sw-update-check').start()
        self._toast_msg('正在检测本机已安装软件的新版本…')

        def _done(tries=[0]):
            try:
                kind, res = q.get_nowait()
            except queue.Empty:
                tries[0] += 1
                if tries[0] < 600:            # 最多再等 ~60s
                    QTimer.singleShot(100, _done)
                else:
                    self._sw_upd_busy = False
                    self._toast_msg('检测超时，请稍后再试')
                return
            self._sw_upd_busy = False
            self._show_software_upgrade_result(res)

        QTimer.singleShot(300, _done)

    def _show_software_upgrade_result(self, res):
        """结果用普通 QDialog + QLabel 展示（富文本列表），不碰自绘像素。"""
        try:
            html = software_update.report_html(res)
            dlg = QDialog(self)
            dlg.setWindowTitle('本机软件升级检测')
            dlg.setMinimumWidth(460)
            v = QVBoxLayout(dlg)
            lab = QLabel(dlg)
            lab.setTextFormat(Qt.RichText)
            lab.setWordWrap(True)
            lab.setText(html)
            v.addWidget(lab)
            btn = QPushButton('关闭', dlg)
            btn.clicked.connect(dlg.accept)
            v.addWidget(btn)
            dlg.exec_()
        except Exception:
            reason = (res or {}).get('reason') or '检测结果不可用'
            QMessageBox.information(self, '本机软件升级检测', reason)

    def _open_config(self):
        """导入配置：本软件的备份包（.zip），不再启动 OXImport.exe。"""
        if not hasattr(self, '_configw') or self._configw is None:
            self._configw = config_window.ConfigWindow(main=self)
        w = self._configw
        x, y = _place_beside(self, w.width(), w.height())
        w.move(x, y)
        w.show()
        w.raise_()
        w.activateWindow()
        return w

    def _do_import_desktop(self):
        """导入桌面：真的把桌面条目登记进当前分类（原来只弹一句「已导入」）。"""
        try:
            res = maintenance.import_desktop(
                self._root, self._current_items(), self.cat, self.tab)
        except Exception as e:
            self._toast_msg('导入失败：%s' % e)
            return 0
        added = res['added']
        if not added:
            self._toast_msg('桌面没有新条目（已导入 %d 项）' % res['skipped']
                            if res['skipped'] else '桌面是空的，没有可导入的内容')
            return 0
        for e in added:
            nn_data.add_user_item(self.cat, self.tab, e)
        self._render()
        self._toast_msg('已导入桌面 %d 项到「%s / %s」'
                        % (len(added), self.cat, self.tab))
        return len(added)

    def _do_refresh(self):
        """刷新：真的重新扫描（清缓存 → 重读磁盘），不是清一下选中。"""
        self._render_cache.clear()
        self._selected.clear()
        # 手动刷新：同步拿最新条目（用户主动操作，可接受一次扫盘）并写回缓存
        items = self._items_for(self.cat, self.tab)
        if (self.cat, self.tab) in self._LOCAL_VIEWS:
            with self._items_cache_lock:
                self._items_cache[(self.cat, self.tab)] = items
        self._items = items
        self._render()
        self._toast_msg('已刷新「%s / %s」：%d 项'
                        % (self.cat, self.tab, len(self._display_items())))

    def _add_entry(self, path):
        """添加文件/目录：登记进当前分类（原程序语义；不复制、不移动原文件）。"""
        if not path or not os.path.exists(path):
            self._toast_msg('未选择有效文件')
            return
        try:
            mt = os.path.getmtime(path)
        except OSError:
            mt = 0
        nn_data.add_user_item(self.cat, self.tab, {
            'name': os.path.basename(path.rstrip('\\/')) or path,
            'path': path,
            'mtime': mt,
            'kind': 'dir' if os.path.isdir(path) else 'file',
        })
        self._render()
        self._toast_msg('已添加到「%s / %s」：%s'
                        % (self.cat, self.tab, os.path.basename(path)))

    # ---------- 系统目录：一键扫描 / 切到空页自动扫描 ----------
    _SYSTEM_DIR_ROOT = 'C:\\'

    @staticmethod
    def _is_hidden_sys(path):
        """Windows 下判定文件/目录是否带隐藏或系统属性（C 盘根常见受保护项）。"""
        try:
            import ctypes
            attr = ctypes.windll.kernel32.GetFileAttributesW(path)
            if attr < 0:
                return False
            return bool(attr & 0x2) or bool(attr & 0x4)   # HIDDEN | SYSTEM
        except Exception:
            return False

    def _scan_system_root(self):
        """扫描 C:\\ 顶层（文件夹+文件），排除隐藏/系统/回收站/页面文件等，

        返回 [{name, path, mtime, kind}]（目录优先、按名称排序，上限 120 项）。"""
        root = self._SYSTEM_DIR_ROOT
        out = []
        try:
            names = os.listdir(root)
        except (OSError, FileNotFoundError):
            return out
        dirs, files = [], []
        for n in names:
            if n.startswith('.'):
                continue
            if n.lower() in ('desktop.ini', 'pagefile.sys', 'swapfile.sys',
                             'hiberfil.sys', 'bootnxt', 'bootsect.bak'):
                continue
            if n.startswith('$'):        # $Recycle.Bin / $SysReset 等
                continue
            p = os.path.join(root, n)
            if self._is_hidden_sys(p):
                continue
            try:
                st = os.stat(p)
            except OSError:
                continue
            isdir = os.path.isdir(p)
            (dirs if isdir else files).append({
                'name': n, 'path': p, 'mtime': st.st_mtime,
                'kind': 'dir' if isdir else 'file'})
        dirs.sort(key=lambda x: x['name'].lower())
        files.sort(key=lambda x: x['name'].lower())
        return (dirs + files)[:120]

    def _do_scan_system_dir(self, auto=False):
        """把 C:\\ 顶层条目填充进「系统 / 系统目录」并落盘保存。

        auto=True ：仅当该分类尚无任何用户条目时才填充（切到空页自动扫语义），
                    填充后下次非空不再重复扫。
        auto=False：手动「一键扫描」，增量去重添加（已存在的同名项跳过），
                    保留用户手动增删的结果。"""
        cat, tab = '系统', '系统目录'
        existing = {it.get('name') for it in nn_data.user_items(cat, tab)}
        if auto and existing:
            return
        scanned = self._scan_system_root()
        if not scanned:
            self._toast_msg('系统目录：扫描 C:\\ 未找到可添加的条目')
            return
        added = 0
        for it in scanned:
            if it['name'] in existing:
                continue
            nn_data.add_user_item(cat, tab, it)
            existing.add(it['name'])
            added += 1
        self._render()
        if added:
            self._toast_msg('系统目录：已扫描 C:\\ 并添加 %d 项（共 %d 项）'
                            % (added, len(scanned)))
        else:
            self._toast_msg('系统目录：C:\\ 已是最新（%d 项）' % len(scanned))

    def _auto_scan_system_dir(self):
        """切到「系统/系统目录」且当前为空时，自动扫描一次并保存。"""
        if not nn_data.user_items('系统', '系统目录'):
            self._do_scan_system_dir(auto=True)

    # ---------- 系统工具：内置插件注入（一键拉起独立 exe） ----------
    def _do_populate_system_tools(self, force=False):
        """把内置插件（独立 exe）+ GenHub 离线预装项注入「系统 / 系统工具」并落盘。

        force=False：仅当该分类尚无任何用户条目时注入一次（切到空页自动填充语义），
                    保留用户手动增删的结果；但若尚未挂上 GenHub 项则补挂。
        force=True ：手动「重载插件」，忽略现有同名项重新注入（用户删过也能恢复）。"""
        cat, tab = '系统', '系统工具'
        cur = nn_data.user_items(cat, tab)
        if not force and cur and any(it.get('name') == 'GenHub 预装' for it in cur):
            return
        added = 0
        if not cur or force:
            for p in nn_data.PLUGINS:
                path = nn_data.plugin_path(p['exe'])
                if not path:
                    continue
                if any(it.get('name') == p['name'] for it in cur):
                    continue
                nn_data.add_user_item(cat, tab, {
                    'name': p['name'], 'path': path,
                    'kind': 'plugin', 'desc': p.get('desc', ''),
                })
                added += 1
        # GenHub 离线预装项（随包内置，点击经 os.startfile 拉起 .cmd）
        added += self._ensure_genhub_item(cat, tab)
        with self._items_cache_lock:
            self._items_cache.pop((cat, tab), None)
        self._render_cache.pop(self._render_key(), None)
        self._render()
        if added:
            self._toast_msg('系统工具：已加载 %d 个插件/工具' % added)
        elif force:
            self._toast_msg('系统工具：插件已是最新')
        else:
            self._toast_msg('系统工具：已有内容，未重复加载')

    def _ensure_genhub_item(self, cat, tab):
        """在「系统工具」挂上 GenHub 离线预装项（已存在或 .cmd 缺失则跳过）。

        返回新增条数（0/1）。.cmd 与 app.exe 由 PyInstaller 一并打包进
        <app>/_internal/genhub/，双击即从本机 tool-bundles 离线安装 GenHub。
        新增时会顺带失效该页两级缓存并重绘，使条目立即可见。"""
        cmd = nn_data.genhub_cmd_path()
        if not cmd:
            return 0
        cur = nn_data.user_items(cat, tab)
        if any(it.get('name') == 'GenHub 预装' for it in cur):
            return 0
        nn_data.add_user_item(cat, tab, {
            'name': 'GenHub 预装', 'path': cmd,
            'kind': 'genhub', 'desc': '一键离线安装 GenHub（含智能体组件）',
            'icon_asset': nn_data.genhub_icon_path(),
        })
        with self._items_cache_lock:
            self._items_cache.pop((cat, tab), None)
        self._render_cache.pop(self._render_key(), None)
        self._render()
        return 1

    def _auto_populate_system_tools(self):
        """切到「系统/系统工具」时：空页则注入全部内置插件；
        已有内容则仅补挂缺失的 GenHub 预装项（不打扰用户已增删的其它条目）。"""
        cat, tab = '系统', '系统工具'
        if not nn_data.user_items(cat, tab):
            self._do_populate_system_tools(force=False)
        else:
            self._ensure_genhub_item(cat, tab)

    def _open_help(self):
        """帮助：本地帮助窗（不再跳浏览器）。"""
        if not hasattr(self, '_helpw') or self._helpw is None:
            self._helpw = help_window.HelpWindow(main=self)
        w = self._helpw
        x, y = _place_beside(self, w.width(), w.height())
        w.move(x, y)
        w.show()
        w.raise_()
        w.activateWindow()
        return w

    def _open_team_connect(self):
        """企业版 P1：团队服务连接配置窗（手动填地址，测试托管/内网服务）。"""
        if not hasattr(self, '_team_connw') or self._team_connw is None:
            self._team_connw = team_connect_window.TeamConnectWindow(main=self)
        w = self._team_connw
        x, y = _place_beside(self, w.width(), w.height())
        w.move(x, y)
        w.show()
        w.raise_()
        w.activateWindow()
        return w

    def _open_team_files(self):
        """企业版 P2：团队资料窗（发布副本 / 列出 / 下载，按空间权限）。"""
        if not hasattr(self, '_team_files_w') or self._team_files_w is None:
            self._team_files_w = team_files_window.TeamFilesWindow(main=self)
        w = self._team_files_w
        x, y = _place_beside(self, w.width(), w.height())
        w.move(x, y)
        w.show()
        w.raise_()
        w.activateWindow()
        return w

    def _open_team_admin(self):
        """企业版 P6：团队管理窗（放行/账号/空间/公告/审计，仅管理员）。"""
        if not hasattr(self, '_team_admin_w') or self._team_admin_w is None:
            self._team_admin_w = team_admin_window.TeamAdminWindow(main=self)
        w = self._team_admin_w
        x, y = _place_beside(self, w.width(), w.height())
        w.move(x, y)
        w.show()
        w.raise_()
        w.activateWindow()
        return w

    def _start_team_server(self):
        """工具箱「服务器启动器」：确保本机团队服务在跑，并弹出连接信息。

        服务本身已随主窗启动（local_team_service.start_if_possible），这里
        只是给测试一个可见入口：再看一眼确保它在听，然后把地址和管理员
        账号显示出来，方便直接去「团队连接」填。
        """
        import team_client
        ok = False
        try:
            local_team_service.start_if_possible(verbose=True)
            host, port = team_client.endpoint()
            ok = bool(local_team_service._port_in_use(host, port))
        except Exception:
            host, port = team_client.DEFAULT_PORT, team_client.DEFAULT_PORT
        if ok:
            msg = ('本机聊天服务已启动\n\n'
                   '地址：%s\n端口：%s\n\n'
                   '管理员账号：admin\n初始密码：123456\n\n'
                   '到「团队连接」填上面地址即可连上，连好会自动进聊天。'
                   % (host, port))
        else:
            msg = ('本机聊天服务未能启动。\n\n'
                   '可能端口已被占用（你手动起过 --server），'
                   '或服务目录不可写。可到「团队连接」直接连接现有服务。')
        try:
            QMessageBox.information(self, '聊天服务', msg)
        except Exception:
            self._toast_msg('聊天服务：%s' % ('已启动' if ok else '未启动'))
        return ok

    def _open_messages(self):
        """消息：免费走本地消息中心；连了团队服务则显示企业公告（同源不同数据）。"""
        if not hasattr(self, '_msgw') or self._msgw is None:
            self._msgw = message_window.MessageWindow(main=self)
        w = self._msgw
        w.reload()
        x, y = _place_beside(self, w.width(), w.height())
        w.move(x, y)
        w.show()
        w.raise_()
        w.activateWindow()
        self.refresh_message_badge()   # 打开即把首条新版本日志标已读，红点立刻同步
        return w

    # ---------- 免费版「本机助手」聊天（内嵌面板） ----------
    def _chat_content_rect(self):
        """聊天面板几何唯一真源：内容区，避开底栏与左侧分类栏。

        绘制/命中同源原则：面板只盖内容区，底栏『聊天』按钮仍可再点一次收起，
        工具栏/搜索框/侧栏也不被遮挡。resizeEvent 复用本函数。
        """
        # ★ build126：左右缘用「内容区真实边界」CONTENT_AREA_X0/RIGHT_PAD，
        #   不再误用条目网格 CONTENT_X0=37（那个左缘会露 3px 壁纸缝、
        #   右缘盖住窗口边框，换肤后色差一眼看穿）。内容区 x34..(W-1-1)，
        #   下缘贴底栏上沿。上缘仍在标签行之下 y=CONTENT_Y0=130。
        x0 = paintmod.CONTENT_AREA_X0
        y0 = paintmod.CONTENT_Y0
        w = max(120, self.width() - x0 - paintmod.CONTENT_AREA_RIGHT_PAD)
        h = max(120, self.height() - y0 - paintmod.FOOTER_BAR_H)
        return QRect(x0, y0, w, h)

    def _notes_content_rect(self):
        """便签面板几何：上缘抬到标签行之上（y=95），盖住软件分类的旧标签行，
        让用户在「签」里看到的是便签分组行；搜索框（y62..94）与底栏不受影响。

        2026-12-04 build377：右缘直接铺到窗口右缘（pad 9→0）。
        之前 6 版一直在给让出的 9px 带补色（#e7f3f7 → #ffffff → 收 1px
        → 收 23px），但它是一块独立纯色补丁，无论涂什么色都和旁边的
        分组行按钮 / 卡片 / 面板底色拼不齐，原程序上永远是「一条」，
        最后还多出一块纯白「超格」。根治 = 不让这条带存在：面板自己
        铺满，分组行 chip 等分铺到窗口右缘、卡片右边框由面板自己收口。
        build378：连最后那块 9×5 的 _PlusCover 也整个删掉（它盖住蓝放大镜
        按钮下沿，正是「白色超格」本体）；绿+ 改由 _notes_plus_blocked()
        在 hover / cursor / click 三处逻辑屏蔽，右侧零独立色块。

        ★ build379（2026-12-05）用户「滚动条呢？」「全部贴右边了？」：
        铺满右缘把底图手绘滚动条（x=W-9..W-1）整条盖住、分组行/卡片全
        贴死窗口边。恢复让位 9px——滚动条照常露出、内容不再贴右缘；
        让位带里露出的绿+ 由 paint._erase_tab_plus() 从底图源头删除
        （不是补色、不是遮盖控件），配合 _notes_plus_blocked() 三处屏蔽。

        ★ build391（2026-12-07）用户「出现两个滚动条，只需要一个就够了」：
        便签面板自己那条 Qt 滚动条（notes_inline._SlimScrollBar，真能滚）
        和底图手绘那条（paint.draw_scrollbar，反映的是软件分类条目，便签页
        里是死的、点了不动）并排出现。底图那条在便签页毫无意义 → 面板重新
        铺满右缘把它盖住，只留面板自己那条活的。build379 让位的初衷是
        「滚动条没了」，现在有了真滚动条，那条假的没必要再露。
        """
        x0 = paintmod.CONTENT_AREA_X0
        # build380：底色顶缘跟「软件」分类标签带同源取 TAB_Y（98），
        # 不再写死 95——之前比软件高 3px（缩放后即用户说的「高出 0.4px」）。
        # notes_inline 的 root 上边距同步 4→1，分组按钮绝对位置保持不变。
        y0 = paintmod.TAB_Y
        # ★ build408 统一几何契约：右边界一律止于 W-1 那 1px 边框线之左。
        #   build391 为了「盖住底图假滚动条、只留面板自己那条活的」把右缘
        #   一路铺到 self.width()，结果连窗口右边框线一起盖掉 —— 用户看到
        #   「内容区像贴了一层、右边溢出、整体突兀」。改用
        #   paint.panel_right_exclusive()：面板占 x0..W-2，x=W-1 的边框线
        #   永久露出；面板自己的 Qt 滚动条（_sync_vbar_geom 按 r.right()-7
        #   定位）跟着收进框内，底图那条假滚动条 x=W-11..W-3 仍被盖住，
        #   不会重新变成两条。所有分类、所有面板、所有滚动条同一套边界。
        w = max(120, paintmod.panel_right_exclusive(self.width()) - x0)
        h = max(120, self.height() - y0 - paintmod.FOOTER_BAR_H)
        return QRect(x0, y0, w, h)

    def _chat_items_provider(self):
        """给助手的只读清单：当前分类条目 + 全盘命中，不写盘、不扫盘。"""
        out = []
        try:
            out.extend(self._display_items())
        except Exception:
            pass
        for h in (getattr(self, '_fs_hits', None) or []):
            if isinstance(h, dict) and h.get('path'):
                out.append(h)
        return out

    def _assistant_items_provider(self):
        """给本机助手的只读清单：当前分类条目 + 全盘命中，不写盘、不扫盘。"""
        out = []
        try:
            out.extend(self._display_items())
        except Exception:
            pass
        for h in (getattr(self, '_fs_hits', None) or []):
            if isinstance(h, dict) and h.get('path'):
                out.append(h)
        return out

    def _open_assistant(self, question=''):
        """搜索框回车/放大镜 → 在内容区展开本机助手面板并作答。

        与聊天面板互斥：打开助手先收起聊天，避免两块白面板叠在一起。
        """
        chat = getattr(self, '_chatw', None)
        if chat is not None and chat.isVisible():
            chat.hide()
        p = getattr(self, '_assistw', None)
        if p is None:
            try:
                p = assistant_panel.AssistantPanel(main=self)
                p._btn_close.clicked.connect(self._on_overlay_closed)
                self._assistw = p
            except Exception as e:
                self._toast_msg('助手面板打开失败：%s' % e)
                return
        p.reset()
        p.sync_geometry(self._chat_content_rect())
        p.show()
        p.raise_()
        if question:
            p.ask(question)
        else:
            p.focus_input()

    def _chat_allowed(self):
        """build290：聊天功能的企业/团队身份门闩（唯一判定真源）。

        只复用现成机制，不写『if 免费 / if 企业』套餐逻辑：
          1) team_client.connected()：已连团队服务（含托管/私有化）；
          2) team_license.status(brand.DATA_DIR)['valid']：本机有效授权。
        两者都没有 = 个人用户，拦截。异常一律当未授权（不假装成功）。
        """
        try:
            import team_client
            if team_client.connected():
                return True
        except Exception:
            pass
        try:
            import team_license
            st = team_license.status(brand.DATA_DIR)
            if isinstance(st, dict) and st.get('valid'):
                return True
        except Exception:
            pass
        return False

    def _show_chat(self):
        """确保聊天窗显示（build157：团队连接成功后直接跳转用）。

        build290：聊天只给企业/团队用户。build294 按用户反馈改掉系统弹窗：
        个人用户点底栏『聊天』直接打开同一个聊天窗，但只显示官方提示，
        不显示登录按钮；企业/团队用户走正常登录/聊天页。
        企业判定复用现成机制（不新造套餐逻辑）：
          · 已连接团队服务（team_client.connected()）——企业/团队自建或托管；
          · 或本机有有效团队授权（team_license.status()['valid']）。
        团队连接成功后跳聊天走同一入口，那时 connected()=True 自动放行。
        """
        allowed = self._chat_allowed()
        ap = getattr(self, '_assistw', None)
        if ap is not None and ap.isVisible():
            ap.hide()
        p = getattr(self, '_chatw', None)
        if p is None:
            try:
                p = chat_panel.ChatPanel(main=self)
                p._btn_close.clicked.connect(self._on_overlay_closed)
                self._chatw = p
            except Exception as e:
                self._toast_msg('聊天面板打开失败：%s' % e)
                return
        p.set_notice_only(not allowed)
        p.reset()
        p.sync_geometry()          # 独立窗：只定尺寸；位置由下面 _place_beside 吸附
        cx, cy = _place_beside(self, p.width(), p.height())
        p.move(cx, cy)
        p.show()
        p.raise_()
        p.activateWindow()
        if allowed:
            p.focus_input()
        return p

    def _toggle_chat(self):
        """底栏『聊天』：打开/收起独立聊天弹窗（build140 起不再内嵌主窗）。"""
        p = getattr(self, '_chatw', None)
        if p is not None and p.isVisible():
            p.hide()
            return
        return self._show_chat()

    def _open_baike(self):
        """工具栏小房子：打开亚蓝官网首页 www.eake.cn（2026-11-06 用户要求，
        图标由「百科」改为 原版小房子，网址由 agent.eake.cn 改为 www）。"""
        self._open_site(brand.SITE_BAIKE, '亚蓝官网')

    # ---------- 关闭行为 / 退出 ----------
    def _minimize_to_tray(self):
        """标题栏减号：标准「最小化到任务栏」（Windows 常识语义）。

        build119 纠正：build116 曾把减号改成 hide() 藏托盘。原程序 quit_trace.log
        铁证——点减号只走 hide()，既无 closeEvent 也无 _quit，进程根本没退；
        是窗口从屏幕和任务栏一并消失、Win11 又把托盘图标折进「^」，才被误认成
        「软件退出」。减号的正确行为是缩到任务栏、图标还在、点一下就回来。

        防误退双保险：置顶无边框窗上 showMinimized 可能间接触发 closeEvent，
        最小化窗口期内置 _minimizing，closeEvent 见到它直接 ignore，绝不退进程。
        """
        try:
            import quit_trace
            quit_trace.log('_minimize 触发（Win32 原生 SW_MINIMIZE 到任务栏）')
        except Exception:
            pass
        self._exit_popup_mode(hide=False)   # 停"点外面收起"轮询，不隐藏
        self._minimizing = True
        # build197：Win32 原生 SW_MINIMIZE 不经过 Qt 窗口状态机，changeEvent
        # 未必触发；在坐标跳到任务栏之前显式切边缘布局并重排把手。
        self._handles_at_edge = True
        self._relayout_handles()
        # build326：Win32 原生 SW_MINIMIZE 不经过 Qt 状态机，hideEvent/changeEvent
        # 都未必触发 —— 旧版减号收起时「管」字唤回块从来没被摆出来。这里显式
        # 调一次，与 hideEvent 路径幂等；开机自启首次收起正是走这条路。
        self._show_desktop_restore()
        # build121：Qt 的 showMinimized() 在本窗口（FramelessWindowHint +
        #   WindowStaysOnTopHint）原程序直接把进程带崩（trace 有 _minimize 打点，
        #   之后无 closeEvent/_quit 但进程消失）。改用 Win32 原生 ShowWindow，
        #   不经过 Qt 的窗口状态机，任务栏图标保留、点一下照常恢复。
        done = False
        if sys.platform.startswith('win'):
            try:
                import ctypes
                u = ctypes.windll.user32
                u.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
                u.ShowWindow(ctypes.c_void_p(int(self.winId())), 6)  # SW_MINIMIZE
                done = True
            except Exception:
                done = False
        if not done:
            # 非 Windows 或 Win32 失败才回退 Qt（离屏回归也走这条）
            try:
                self.showMinimized()
            except Exception:
                self._minimizing = False
        # 800ms 后解除保护窗，避免残留标志挡住用户后续正常点 X 退出
        QTimer.singleShot(800, self._clear_minimizing)

    def _clear_minimizing(self):
        self._minimizing = False

    def closeEvent(self, ev):
        """按设置「关闭设置」决定：隐藏到系统托盘 / 直接关闭。"""
        try:
            import quit_trace
            quit_trace.log('closeEvent 触发（minimizing=%s）' % getattr(self, '_minimizing', False))
        except Exception:
            pass
        if getattr(self, '_minimizing', False):
            # 标准最小化在无边框+置顶窗上偶发间接触发 closeEvent；此时绝不能退出
            ev.ignore()
            return
        if getattr(self, '_quitting', False):
            ev.accept()
            return
        if prefs.close_to_tray() and self._tray is not None:
            ev.ignore()
            self._exit_popup_mode(hide=False)   # 缩托盘：停"点外面收起"轮询
            self.hide()
            self._tray.message(brand.NAME, '已隐藏到系统托盘，双击图标可重新打开')
            # 第一次收起时给一个明确的去处提示（Win11 新托盘图标默认在「^」里，
            # 只发气泡容易被忽略 → 用户会以为程序被关掉了）
            if not getattr(self, '_tray_hinted', False):
                self._tray_hinted = True
                notice.notice(
                    self, '已收起主窗口',
                    '<p>主窗口已隐藏到<b>右下角系统托盘</b>'
                    '（Win11 可能在「^」展开区里）。</p>'
                    '<p>双击托盘图标即可重新打开；要彻底退出，点下面的「退出程序」，'
                    '或托盘菜单 →「退出」。</p>'
                    '<p style="color:#557">不想收起到托盘：设置中心 → 关闭设置 → '
                    '「关闭亚蓝」。</p>',
                    buttons=['退出程序', '知道了'],
                    on_pick=lambda lb: self._quit() if lb == '退出程序' else None,
                    width=430, height=230)
            return
        ev.accept()
        # 全局 quitOnLastWindowClosed 已关（见 main），非托盘模式下点主窗 X
        # 必须自己退出，否则会变成「没有窗口但进程还在」的后台僵尸。
        QApplication.instance().quit()

    def _quit(self):
        """真正退出（托盘「退出」/ 主菜单「退出」共用）。"""
        try:
            import quit_trace
            quit_trace.log('_quit 触发')
        except Exception:
            pass
        self._quitting = True
        # build295：退出前把本机数据推到云端（后台线程，短超时）
        try:
            userdata_sync.on_exit()
        except Exception:
            pass
        try:
            self._exit_popup_mode(hide=False)   # 退出前停"点外面收起"轮询
            self._snap_timer.stop()
        except Exception:
            pass
        self._cleanup_dock()   # build148：把手/桌面唤回块一起关掉
        try:
            if self._tray is not None:
                self._tray.set_visible(False)
        except Exception:
            pass
        # 便签：退出前把每张贴纸的最新文本 / 位置强制落盘
        # （自动保存有 400ms 防抖，最后一段输入可能还没写）
        try:
            import notes_window
            notes_window.flush_all()
        except Exception:
            pass
        # 便签闹钟：停轮询并关掉常驻签块 / 提示条，避免残留顶层窗
        try:
            import notes_alarm
            notes_alarm.stop()
        except Exception:
            pass
        self._hide_notes_inline()          # 内容区面板随主窗一起收起
        QApplication.instance().quit()

    def _hide_notes_inline(self):
        """收起内容区便签面板（切分类 / 关窗时调用）。"""
        p = getattr(self, '_notes_inline', None)
        if p is not None:
            try:
                p.hide()
            except RuntimeError:
                self._notes_inline = None
            # build379：面板收起 → 底图标签行右端绿+ 恢复（渲染 key 已并入
            # notes_on，重画一次即可换回带绿+ 的帧）。退出流程不重绘。
            if self.isVisible() and not getattr(self, '_quitting', False):
                self._render()
        # ★ 退出流程也会走这里（面板随主窗一起收起）——那不是用户主动关面板，
        #   不能把「下次启动恢复」抹掉。只有用户真收起 / 切走分类才写 False。
        if not getattr(self, '_quitting', False):
            self._remember_notes_open(False)

    def _remember_notes_open(self, on):
        """记住「便签面板是否开着」，下次启动原样恢复。

        ★ 2026-12-07 用户「启动时那个默认又出现了」：首帧缓存存的是**主窗底图
          整帧**，便签面板是 Qt 子控件、不进整帧 —— 启动贴的永远是「软件分类」
          那一帧，面板得等用户点「签」才出来。用户看到的就是「启动先给默认态」。
          这里把开合状态落 prefs，启动时按它直接恢复面板，首屏即用户上次界面。
        """
        try:
            prefs.put('notes_inline_open', bool(on))
        except Exception:
            pass

    def _notes_was_open(self):
        """上次退出时便签面板是否开着。

        优先读 prefs；prefs 里没这个键（老用户升级上来、从未写过）时回退读
        首帧缓存 key 的末段 —— `_frame_key()` 一直把 `_notes_plus_blocked()`
        写在那里，本来就记着面板开合，不用改用户配置文件就能拿到上次状态。
        """
        try:
            v = prefs.get('notes_inline_open', None)
            if v is not None:
                return bool(v)
        except Exception:
            pass
        # prefs 没这个键（老用户升级上来）：用启动时抓下的盘上 key 末段
        return bool(getattr(self, '_boot_notes_hint', False))

    def _restore_notes_inline(self):
        """启动后按上次状态恢复便签面板（不弹提示、失败静默）。"""
        try:
            if os.environ.get('YLAN_NOTES_RESTORE', '1') == '0':
                return
            if not self._notes_was_open():
                return
            mod = _lazy_import_ui('notes_inline', '便签 · 提醒')
            if mod is None:
                return
            p = mod.get_panel(self)
            if p.isVisible():
                return
            p._main = self
            self._notes_inline = p
            p.setGeometry(self._notes_content_rect())
            p.show_notes()
            self._render()
        except Exception:
            pass

    def _toggle_notes_inline(self):
        """左侧「签」→ 主窗内容区显示便签列表，再点一次收起。

        2026-12-02 用户拍板：便签入口从工具箱移到左侧栏、内容直接排在右侧
        功能区，点卡片「编」就地改标题/内容/时间，不再弹独立管理小窗。
        """
        mod = _lazy_import_ui('notes_inline', '便签 · 提醒')
        if mod is None:
            return
        try:
            p = mod.get_panel(self)
            if p.isVisible():
                self._hide_notes_inline()
                return
            p._main = self
            self._notes_inline = p    # ★ 必须回写：resizeEvent / 收起逻辑都靠它跟随
            p.setGeometry(self._notes_content_rect())
            p.show_notes()
            # build379：面板在场 → 底图重画一次（标签行右端绿+ 从源头删除，
            # 让位 9px 里只剩滚动条）。key 含 notes_on，各存一份帧不串味。
            self._render()
            self._remember_notes_open(True)
        except Exception as e:
            self._toast_msg('便签 · 提醒打开失败：%s' % type(e).__name__)

    def _open_notes_panel(self):
        """便签独立管理页（保留给旧入口；左侧「签」已改走内容区面板）。

        贴纸窗本身独立、不吸附；管理页像其它功能弹窗一样贴主窗左侧，
        由 _place_beside 定位，设 _main 后自动纳入 _dock_wins 跟随主窗。
        """
        np_mod = _lazy_import_ui('notes_panel', '便签 · 提醒')
        if np_mod is None:
            return
        try:
            p = np_mod.make_panel(self)
            p._main = self
            p.refresh()
            x, y = _place_beside(self, p.width(), p.height())
            p.move(x, y)
            p.show()
            p.raise_()
            p.activateWindow()
        except Exception as e:
            self._toast_msg('便签 · 提醒打开失败：%s' % type(e).__name__)

    def _open_about(self):
        """关于亚蓝（本地项，原程序素材 about.png + PE 版本资源文案）。"""
        about_window = _lazy_import_ui('about_window', '关于亚蓝')
        if about_window is None:
            return
        if not hasattr(self, '_about') or self._about is None:
            self._about = about_window.AboutWindow(main=self)
        aw = self._about
        x, y = _place_beside(self, aw.width(), aw.height())
        aw.move(x, y)
        aw.show()
        aw.raise_()
        aw.activateWindow()

    def _on_menu_pick(self, kind, index, key, text, ctx=None, menu=None):
        ctx = ctx or {}
        # 2026-11-09 新增：右键「一键整理桌面」。放在最前面统一拦截，
        # 自绘菜单(content/item/side/tab)无论从哪里出现都能触发同一动作。
        if key == 'organize_desktop':
            self._do_organize()
            return
        # 2026-12-19 小功能：按文件类型自动归类（跳过用户手动摆放项）。
        if key == 'auto_classify':
            self._do_auto_classify()
            return
        # 2026-12-15：图标右键也提供「一键去重 / 恢复去重项」，与空白处右键同一动作。
        if key in ('dedup_view', 'dedup_restore'):
            self._content_menu_action(key, text)
            return
        if key in ('fs_open', 'fs_open_dir', 'fs_copy_path'):
            self._fs_menu_action(key, ctx)
            return
        if kind == 'content':
            self._content_menu_action(key, text)
            return
        if kind == 'side':
            self._side_menu_action(key, text, ctx)
            return
        if kind == 'tab':
            # 弹菜单时把所属分类冻结进 ctx：组动作一律落在你右键的那个分类，
            # 不用事后拿全局 self.cat 去猜（切分类/缓存帧时会猜错）。
            ctx.setdefault('cat', self.cat)
            self._tab_menu_action(key, text, ctx)
            return
        if kind == 'item':
            if key == 'item_move_to':
                self._open_move_targets_menu(ctx.get('path', ''), menu)
                return
            self._item_menu_action(key, text, ctx)
            return
        self._toast_msg('%s（待实现）' % text)

    def _show_file_properties(self, path, name):
        """打开 Windows 文件/文件夹「属性」对话框。

        ★ 2026-11-06 修复「图标右键属性无效」：旧实现为
          rundll32.exe shell32.dll,SHObjectProperties <path> 0
          rundll32 入口签名是 (hwnd, hinst, cmdline, nShow)，而
          SHObjectProperties 需要 (hwnd, dwType, szObject, szPage)——
          dwType 被塞进模块句柄、ANSI 命令行指针被当 LPCWSTR、nShow 当
          szPage 指针，实测静默失败、永不弹窗（_probe_props.py 坐实）。
          改用 ShellExecuteExW + SEE_MASK_INVOKEIDLIST + verb='properties'
          （资源管理器同款调用），_probe_props3.py 实测 2.2s 弹出
          「xxx.txt 属性」窗口。
        """
        import ctypes
        from ctypes import wintypes

        label = name or (os.path.basename(path) if path else '该条目')
        if path and os.path.exists(path):
            try:
                class _SEI(ctypes.Structure):
                    _fields_ = [
                        ('cbSize', wintypes.DWORD), ('fMask', wintypes.ULONG),
                        ('hwnd', wintypes.HWND), ('lpVerb', wintypes.LPCWSTR),
                        ('lpFile', wintypes.LPCWSTR),
                        ('lpParameters', wintypes.LPCWSTR),
                        ('lpDirectory', wintypes.LPCWSTR),
                        ('nShow', ctypes.c_int), ('hInstApp', wintypes.HINSTANCE),
                        ('lpIDList', ctypes.c_void_p), ('lpClass', wintypes.LPCWSTR),
                        ('hkeyClass', wintypes.HKEY), ('dwHotKey', wintypes.DWORD),
                        ('hIcon', wintypes.HANDLE), ('hProcess', wintypes.HANDLE)]

                fn = ctypes.WinDLL('shell32', use_last_error=True).ShellExecuteExW
                fn.argtypes = [ctypes.POINTER(_SEI)]
                fn.restype = wintypes.BOOL
                sei = _SEI()
                sei.cbSize = ctypes.sizeof(_SEI)
                sei.fMask = 0x0000000C        # SEE_MASK_INVOKEIDLIST
                sei.lpVerb = 'properties'
                sei.lpFile = os.path.abspath(path)
                sei.nShow = 5                 # SW_SHOW
                if fn(ctypes.byref(sei)):
                    self._toast_msg('已打开属性：' + label)
                    return
            except Exception as e:
                self._toast_msg('属性：' + str(e))
        # 回退：路径失效 / API 失败 → 至少给出可见的属性信息，绝不静默无反应
        info = '名称：%s\n路径：%s' % (label, path or '（无实体文件）')
        try:
            if path and os.path.exists(path):
                st = os.stat(path)
                info += '\n类型：%s' % ('文件夹' if os.path.isdir(path) else '文件')
                if os.path.isfile(path):
                    info += '\n大小：%.1f KB' % (st.st_size / 1024.0)
                info += '\n修改时间：%s' % time.strftime(
                    '%Y-%m-%d %H:%M:%S', time.localtime(st.st_mtime))
        except Exception:
            pass
        QMessageBox.information(self, '属性', info)

    # ---------- 内容区条目右键（原程序原文）----------
    def _item_menu_action(self, key, text, ctx):
        path = ctx.get('path', '')
        name = ctx.get('name', '')
        # 二次保险：即使菜单数据被换过，全盘结果也绝不落到删除/搬运链路
        if self._is_fs_path(path):
            self._toast_msg('全盘搜索结果只可打开，不能在这里删除或移出')
            return
        # 虚拟内置项(nn: 路径，无实体文件)：仅下列动作有效，其余拦在「真实文件」门槛外。
        # 否则「打开」等本应能用的项会被 os.path.isfile 门槛一刀切死 → 右键菜单全变死项。
        if isinstance(path, str) and path.startswith('nn:'):
            # 内置虚拟项（软件/常用、网址/推荐网站）：本机无实体文件，
            # 由各动作自行给出克隆内的合理行为（删除=隐藏持久化、属性=信息框、
            # 快捷方式=生成 .url、还原=取消隐藏…），不再一刀切报「无实体文件」。
            self._nn_item_menu_action(key, text, ctx)
            return
        elif isinstance(path, str) and path.startswith('url:'):
            # 用户添加的网址项（只在清单里，无实体文件）：右键动作按网址语义处理，
            # 不能让下面的 os.path.isfile 门槛把它一刀切成「没有可操作的文件」。
            self._url_item_menu_action(key, text, ctx)
            return
        # ★ 2026-11-09 修「点删除还是无效」：卡片右键「删除」必须统一走
        #   _unmanage（把文件/文件夹/快捷方式放回桌面，按路径移出管理），
        #   不能被下面的旧特判劫持成「只按名称隐藏」。旧特判对文件夹/
        #   软件清单项/用户拖入记录一律命中 _hide_local_item：既躲开
        #   os.path.isfile 门槛，又把文件留在保险箱，用户看到的就是
        #   「点了没反应 / 图标没回桌面」。
        #   虚拟内置项 nn: 与网址项 url: 已在上面分流，语义不变。
        if key == 'item_delete':
            r = self._unmanage(path, name)
            self._render()
            self._toast_msg(self._unmanage_msg(r, name))
            return
        # 「属性」对文件夹、快捷方式、失效路径都应有反馈，故提前到
        # os.path.isfile 门槛之前（旧代码被门槛拦死时静默无反应）。
        if key == 'item_props':
            self._show_file_properties(path, name)
            return
        # 卸载程序 / 直接删除：按软件类型新增的专属动作，优先于下方「真实文件」门槛处理。
        if key == 'item_uninstall':
            self._uninstall_program(name, path, ctx.get('target', ''))
            return
        if key == 'item_open_software_dir':
            self._open_software_folder(name, ctx.get('target', '') or path)
            return
        if key == 'item_delete_pkg':
            tgt = ctx.get('target', '') or path
            parent = os.path.dirname(tgt) if (tgt and os.path.isfile(tgt)) else tgt
            warn = ('确定要直接删除「%s」吗？\n'
                    '将删除其整个文件夹%s及其全部内容，此操作不可恢复。'
                    % (name, '「%s」' % parent if parent else ''))
            if QMessageBox.question(
                    self, '直接删除', warn,
                    QMessageBox.Yes | QMessageBox.No) != QMessageBox.Yes:
                return
            self._delete_packaged(path, name, tgt)
            return
        # 删除/回收站：本机视图(桌面软件等)项来自主机软件清单或扫盘，实体文件已
        # 卸载/移动导致 path 失效、无法送回收站；此时改为按名称持久隐藏，使其从视图
        # 消失（桌面软件的清单是静态的，送回收站本也删不掉，隐藏才是正确语义）。
        if key == 'item_open':
            # build235：提前到 isfile 门槛之前 —— 文件夹、网址项、失效后
            # 在收纳目录自愈的旧条目，统一交给 open_target.resolve()。
            self._launch(path, ctx)
            return
        if key == 'item_recycle':
            # 「放入回收站」对静态软件清单 / 失效路径无实体可送，仍按名称隐藏。
            # 「删除」(item_delete) 已在上面统一走 _unmanage，不再进这个分支。
            if (self.cat, self.tab) == ('软件', '桌面软件') or (
                    (self.cat, self.tab) in self._LOCAL_VIEWS
                    and not (path and os.path.isfile(path))):
                self._hide_local_item(name)
                return
        elif not path or not otarget.is_openable(path, ctx):
            self._toast_msg('该条目没有可操作的文件')
            return
        if key == 'item_open_dir':
            # 原程序原文「访问目录」→ 打开所在文件夹并选中该文件
            folder = os.path.dirname(path)
            try:
                subprocess.Popen(['explorer.exe', '/select,',
                                  os.path.normpath(path)])
                self._toast_msg('已打开目录：' + folder)
            except Exception as e:
                self._toast_msg('打开目录失败：' + str(e))
            return
        if key == 'item_search_soft':
            # 原程序原文「搜索软件」：按原程序标准先做本机检索（开始菜单 + 已安装软件表）
            self._search_software(name or os.path.splitext(
                os.path.basename(path))[0])
            return
        if key == 'item_restore_desktop':
            # 原程序原文「还原到桌面」（XML 默认隐藏：把归档项拷回桌面）
            # 桌面已有同名文件必须加序号，旧版直接 copy2 会覆盖用户桌面上的原件。
            src_abs = os.path.abspath(path)
            if (os.path.normcase(os.path.dirname(src_abs))
                    == os.path.normcase(os.path.abspath(self._root))):
                dst = path                    # 本来就在桌面根，不需要复制
            else:
                dst = desktop_data._uniq(
                    os.path.join(self._root, os.path.basename(path)))
            try:
                if os.path.abspath(dst) != src_abs:
                    shutil.copy2(path, dst)
                self._render()
                self._toast_msg('已还原到桌面：' + os.path.basename(dst))
            except OSError as e:
                self._toast_msg('还原失败：' + str(e))
            return
        if key == 'item_recycle':
            self._trash_path(path, name)
            return
        if key == 'item_set_quicklaunch':
            # 原程序原文「设置快捷访问按钮」→ 固定到底栏快捷区（持久化，重启仍在）
            self._quicklaunch = path
            prefs.put('quicklaunch', path)
            self._toast_msg('已设为快捷访问：' + name + '（重启后仍保留）')
            return
        if key == 'item_create_shortcut':
            # 原程序原文「创建桌面快捷方式」→ 在桌面生成 .lnk
            self._create_desktop_shortcut(path, name)
            return
        # item_props 已在 isfile 门槛之前由 _show_file_properties 处理。
        if key == 'item_copy':
            # 复制的是**清单记录**（虚拟桌面里的图标），不是用户的真实文件。
            # 旧实现会在桌面生成一个「- 副本」实体文件，对用户是意外的写入。
            dup = dict(ctx)
            dup.pop('index', None)
            dup['name'] = (name or os.path.basename(path)) + ' 副本'
            dup['path'] = path
            dup.setdefault('mtime', time.time())
            nn_data.add_user_item(self.cat, self.tab, dup)
            self._render()
            self._toast_msg('已创建副本记录：%s（未复制原文件）' % dup['name'])
            return
        # item_delete 已在本函数开头统一处理（所有条目类型），此处不再重复分支。
        if key == 'item_move_top':
            # 原程序原文「移动到顶部」：只改显示顺序（旧实现改文件 mtime，
            # 会污染用户文件的修改时间，也会打乱别处的按时间排序）
            # 拖拽顺序优先级高于置顶，必须两层一起改，否则不会到顶。
            dkey = dreord_key(self.cat, self.tab)
            np, nd = move_top_apply(
                path, prefs.get('pinned', []) or [], prefs.get(dkey, []) or [])
            prefs.put('pinned', np)
            prefs.put(dkey, nd)
            self._render()
            self._toast_msg('已置顶：' + name)
            return
        self._toast_msg('%s（待实现）' % text)

    # ---------- 内置虚拟项（nn: 路径，无实体文件）右键动作 ----------
    def _nn_item_menu_action(self, key, text, ctx):
        """内置卡片（软件/常用、网址/推荐网站…）右键：在克隆内给出合理行为。

        真实原程序的内置项本就无本机实体文件，删除/属性/快捷方式等本应提示「无实体文件」；
        克隆里改为：删除/回收站=从当前 (分类,子组) 持久隐藏、属性=信息框、访问目录=开网址、
        创建快捷方式=生成 .url、还原到桌面=取消隐藏、移动到=克隆到目标并隐藏源。
        真实文件卡片不进此函数（走下方 isfile 分支，行为不变）。
        """
        name = ctx.get('name', '') or ''
        path = ctx.get('path', '') or ''
        cat, tab = self.cat, self.tab
        hkey = '%s|%s|%s' % (cat, tab, name)
        url = brand.BUILTIN_URLS.get(name)

        def _refresh():
            self._items = self._current_items()
            self._selected.discard(path)
            try:
                self._render_cache.pop(self._render_key(), None)
            except Exception:
                pass
            self._render()

        if key == 'item_open':
            self._launch(path)
        elif key == 'item_open_dir':
            if url:
                webbrowser.open(url)
                self._toast_msg('已打开目录（网址）：' + name)
            else:
                self._toast_msg('内置项无本地目录，可在「打开」中访问网址')
        elif key == 'item_search_soft':
            self._search_software(name)
        elif key == 'item_copy':
            dup = dict(ctx)
            dup.pop('index', None)
            dup['name'] = name + ' 副本'
            nn_data.add_user_item(cat, tab, dup)
            _refresh()
            self._toast_msg('已创建副本记录：%s（未复制原文件）' % dup['name'])
        elif key in ('item_delete', 'item_recycle'):
            s = set(prefs.get('hidden_builtins', []) or [])
            s.add(hkey)
            prefs.put('hidden_builtins', sorted(s))
            _refresh()
            self._toast_msg('已隐藏内置项「%s」（切到别的分类再切回，'
                            '对其右键「还原到桌面」可恢复）' % name)
        elif key == 'item_props':
            info = ('名称：%s\n类型：内置项（无实体文件）' % name)
            info += ('\n网址：%s' % url) if url else '\n网址：无（将按名称搜索）'
            QMessageBox.information(self, '属性', info)
        elif key == 'item_create_shortcut':
            target = url or (brand.BUILTIN_SEARCH_FALLBACK + name)
            self._create_url_shortcut_on_desktop(name, target)
        elif key == 'item_set_quicklaunch':
            self._quicklaunch = path
            prefs.put('quicklaunch', path)
            self._toast_msg('已设为快捷访问：' + name + '（重启后仍保留）')
        elif key == 'item_move_top':
            dkey = dreord_key(self.cat, self.tab)
            np, nd = move_top_apply(
                path, prefs.get('pinned', []) or [], prefs.get(dkey, []) or [])
            prefs.put('pinned', np)
            prefs.put(dkey, nd)
            self._render()
            self._toast_msg('已置顶：' + name)
        elif key == 'item_restore_desktop':
            s = set(prefs.get('hidden_builtins', []) or [])
            if hkey in s:
                s.discard(hkey)
                prefs.put('hidden_builtins', sorted(s))
                _refresh()
                self._toast_msg('已还原内置项：' + name)
            else:
                self._toast_msg('该内置项未隐藏，无需还原')
        else:
            self._toast_msg('%s（内置项不支持）' % text)

    def _create_url_shortcut_on_desktop(self, name, url):
        """在桌面生成 .url 快捷方式（无 pywin32 依赖，纯文本 INI）。"""
        safe = ''.join(c for c in name if c not in '\\/:*?"<>|') or 'link'
        dest = os.path.join(self._root, safe + '.url')
        i = 2
        while os.path.exists(dest):
            dest = os.path.join(self._root, '%s(%d).url' % (safe, i))
            i += 1
        try:
            with open(dest, 'w', encoding='utf-8') as f:
                f.write('[InternetShortcut]\nURL=%s\n' % url)
            self._toast_msg('已创建桌面快捷方式：' + os.path.basename(dest))
        except OSError as e:
            self._toast_msg('创建快捷方式失败：' + str(e))

    # ---------- 右键「移动到」二级菜单（列出所有 分类/子组 目标）----------
    def _open_move_targets_menu(self, src_path, anchor_menu):
        """图标右键「移动到」→ 弹出二级菜单，列出除当前位置外的所有 (分类/子组)。"""
        if not src_path:
            self._toast_msg('该条目无法移动')
            return
        targets = []
        cur = (self.cat, self.tab)
        for c in nn_data.CATS:
            cn = c.get('name')
            if not cn:
                continue
            for tn in (c.get('tabs') or []):
                if (cn, tn) == cur:
                    continue
                targets.append(('%s / %s' % (cn, tn), 'mt\x01%s\x01%s' % (cn, tn)))
        if not targets:
            self._toast_msg('没有其他位置可移动')
            return
        maxw = max((len(t[0]) for t in targets), default=0) * 14 + 34
        m = menumod.PopupMenu('move_target', self, items=targets,
                              width=max(150, maxw))
        # 定位到一级菜单右侧，垂直对齐「移动到」那一行
        if anchor_menu is not None:
            try:
                g = anchor_menu.geometry()
                idx = -1
                for j, it in enumerate(anchor_menu.items):
                    if isinstance(it, (tuple, list)) and len(it) > 1 and it[1] == 'item_move_to':
                        idx = j
                        break
                yoff = menumod.PAD_TOP + (idx if idx >= 0 else 0) * menumod.ROW_H
                m.move(g.right() + 2, g.top() + yoff)
            except Exception:
                m.move(self.mapToGlobal(QPoint(0, 0)))
        _track_popup(m)
        m.picked.connect(
            lambda i, k, t, _p=src_path: self._on_move_target_pick(_p, k, t))
        m.show()

    def _on_move_target_pick(self, src_path, key, text):
        if not key.startswith('mt\x01'):
            return
        _, cat2, tab2 = key.split('\x01')
        self._move_item_to(src_path, cat2, tab2)

    def _move_item_to(self, src_path, cat2, tab2):
        """把当前 (cat,tab) 下的某条目归类到目标 (cat2,tab2)。"""
        if not src_path or (cat2, tab2) == (self.cat, self.tab):
            return
        if isinstance(src_path, str) and src_path.startswith('url:'):
            # 2026-11-10：网址项固定归「网址」分类，不跟着「移动到」乱跑。
            self._toast_msg('网址统一归入「网址」分类，无需移动')
            return
        if isinstance(src_path, str) and src_path.startswith('nn:'):
            # 内置虚拟项：源处隐藏 + 目标处克隆为一条用户项（保留 cell 供渲染）
            name = src_path[3:]
            it = None
            for x in (self._items or []):
                if isinstance(x, dict) and x.get('path') == src_path:
                    it = dict(x)
                    break
            if it is None:
                it = {'name': name, 'path': src_path, 'kind': 'builtin',
                      'mtime': time.time()}
            s = set(prefs.get('hidden_builtins', []) or [])
            s.add('%s|%s|%s' % (self.cat, self.tab, name))
            prefs.put('hidden_builtins', sorted(s))
            it.pop('index', None)
            nn_data.add_user_item(cat2, tab2, it)
            self._items = self._current_items()
            self._render()
            self._toast_msg('已移动到：%s / %s' % (cat2, tab2))
            return
        item = None
        for it in (self._items or []):
            if it.get('path') == src_path:
                item = dict(it)
                break
        if item is None:
            self._toast_msg('找不到该条目，无法移动')
            return
        item.pop('index', None)
        nn_data.remove_user_item(self.cat, self.tab, src_path)
        nn_data.add_user_item(cat2, tab2, item)
        self._items = self._current_items()   # 当前视图的条目已变化，重读
        self._render()
        self._toast_msg('已移动到：%s / %s' % (cat2, tab2))

    # ---------- 「删除→搬回桌面」后台结果：queue + 主线程 QTimer 轮询 ----------
    # 项目既有约定：跨线程一律用 queue.Queue 回传、主线程 QTimer 取回，
    # 不用 pyqtSignal（历史上子线程信号导致过白屏）。轮询器按需启停，空闲零开销。
    def _schedule_unmanage_poll(self):
        if getattr(self, '_unmanage_q', None) is None:
            self._unmanage_q = queue.Queue()
        # 在途计数：连续删多项时，先完成的那次轮询不能把定时器停掉，
        # 否则后完成的结果永远没人取 → 桌面目标没登记 → 重启后图标冒回软件。
        self._unmanage_pending = getattr(self, '_unmanage_pending', 0) + 1
        self._unmanage_deadline = time.time() + 300   # 兜底：不让空轮询常驻
        t = getattr(self, '_unmanage_timer', None)
        if t is None:
            t = QTimer(self)
            t.setInterval(120)
            t.timeout.connect(self._poll_unmanage)
            self._unmanage_timer = t
        if not t.isActive():
            t.start()

    def _poll_unmanage(self):
        q = getattr(self, '_unmanage_q', None)
        if q is None:
            return
        ok_list, fail_list = [], []
        if (q.empty() and getattr(self, '_unmanage_pending', 0) > 0
                and time.time() > getattr(self, '_unmanage_deadline', 0)):
            self._unmanage_pending = 0        # 后台线程意外夭折：停表，不留常驻轮询
            # 结果丢失时宁可让图标重复显示，也不能把清单记录弄丢（黑洞）。
            _pend = getattr(self, '_unmanage_items', None)
            if _pend:
                for _c, _t, _it in list(_pend.values()):
                    try:
                        nn_data.add_user_item(_c, _t, _it)
                    except Exception:
                        pass
                self._unmanage_items = {}
        while True:
            try:
                ok, s, d, nm, err = q.get_nowait()
            except queue.Empty:
                break
            self._unmanage_pending = max(
                0, getattr(self, '_unmanage_pending', 1) - 1)
            # 取出本次留底的原条目；成功则丢弃，失败则加回清单。
            _rec = getattr(self, '_unmanage_items', {}).pop(
                os.path.normcase(os.path.abspath(s)), None)
            rel = set(prefs.get('hidden_paths', []) or [])
            fps = dict(prefs.get('released_fp', {}) or {})
            if ok:
                # 搬运成功后才把桌面目标登记为「已移出管理」，防止重扫冒回软件里。
                rel.discard(os.path.abspath(s))
                rel.add(os.path.abspath(d))
                try:
                    st = os.stat(d)
                    fps[os.path.abspath(d)] = [st.st_mtime, st.st_size]
                except OSError:
                    pass
                ok_list.append(nm)
            else:
                # 搬不动就撤销登记：文件留在原处，图标必须回到软件里，
                # 绝不出现「桌面没有、软件里也看不见」的黑洞。
                rel.discard(os.path.abspath(s))
                rel.discard(os.path.abspath(d))
                fps.pop(os.path.abspath(d), None)
                fail_list.append('%s（%s）' % (nm, err or '未知原因'))
                if _rec is not None:
                    # 旧版只回滚 hidden_paths，用户清单里的记录已被删且没加回，
                    # 自定义拖入项会「桌面没有、软件里也看不见」。这里补上回滚。
                    try:
                        nn_data.add_user_item(_rec[0], _rec[1], _rec[2])
                    except Exception:
                        pass
            prefs.put('hidden_paths', sorted(rel))
            prefs.put('released_fp', fps)
        if not ok_list and not fail_list:
            return
        try:
            with self._items_cache_lock:
                self._items_cache.clear()
        except Exception:
            pass
        try:
            self._render_cache.pop(self._render_key(), None)
        except Exception:
            pass
        self._render()
        if ok_list:
            tail = '等 %d 项' % len(ok_list) if len(ok_list) > 3 else ''
            self._toast_msg('已回到桌面：%s%s（请在桌面上自行操作）'
                            % ('、'.join(ok_list[:3]), tail))
        if fail_list:
            self._toast_msg('搬回桌面失败：%s；文件仍在原处，未删除'
                            % '、'.join(fail_list[:3]))
        if q.empty() and getattr(self, '_unmanage_pending', 0) <= 0:
            t = getattr(self, '_unmanage_timer', None)
            if t is not None:
                t.stop()

    def _unmanage(self, path, name):
        """「删除」= 把文件/文件夹/快捷方式放回桌面，交给用户自己在桌面上操作。

        2026-11-09 用户明确定义：**不是隐藏**。软件只负责「移出管理」，
        绝不删除任何实体文件，也绝不靠名称永久隐藏（那样会误伤同名新文件）。
          · url: 网址记录 —— 无实体文件，直接删记录（唯一真正「删除」的类型）
          · nn:  内置虚拟项 —— 无实体文件，按 (cat,tab,name) 隐藏
          · 实体项 —— 在保险箱/桌面分类子目录里的，移回桌面根目录让图标
            重新出现；本来就在桌面的原封不动；静态软件清单项（指向安装目录）
            不搬动用户的程序，只从软件里移出。
        仅按**绝对路径**登记「已移出管理」，防止桌面根被重扫时图标冒回来；
        文件一旦被用户在桌面删掉，该记录自动失效，同名新文件照常显示。
        真要删文件仍用右键「放入回收站」（带确认、走回收站、可还原），语义不变。

        返回 'deleted' / 'restored'（搬回桌面）/ 'removed'（已在桌面）/ None。
        """
        if not path:
            # 2026-11-26：原程序静态软件清单里存在「lnk 与 target 都没有」的行
            # （卸载后 runinfo.db 仍留着记录）。旧版这里直接 return None，
            # 用户点「删除」毫无反应 —— 与「图标无法删除」同一个体感。
            # 无路径就没有可登记的绝对路径，只能按 (分类,标签,名称) 隐藏；
            # _items_for 的名称兜底只对 builtin/runinfo 生效，不会误伤真实文件。
            hkey = '%s|%s|%s' % (self.cat, self.tab, name or '')
            s = set(prefs.get('hidden_builtins', []) or [])
            s.add(hkey)
            prefs.put('hidden_builtins', sorted(s))
            try:
                with self._items_cache_lock:
                    self._items_cache.pop((self.cat, self.tab), None)
            except Exception:
                pass
            try:
                self._render_cache.pop(self._render_key(), None)
            except Exception:
                pass
            self._selected.discard(path)
            return 'removed'
        p = str(path)
        cat, tab = self.cat, self.tab
        moved = False
        if p.startswith('url:'):
            result = 'deleted' if nn_data.remove_user_item_path(p) else None
        elif p.startswith('nn:'):
            hkey = '%s|%s|%s' % (cat, tab, name or p)
            s = set(prefs.get('hidden_builtins', []) or [])
            s.add(hkey)
            prefs.put('hidden_builtins', sorted(s))
            result = 'removed'
        else:
            # ★ 用户定义：删除 = 文件/文件夹/快捷方式回到桌面，自己在桌面上操作。
            #   「隐藏」只用于无实体文件的内置虚拟项(nn:)；实体项绝不按名称隐藏。
            root = os.path.abspath(self._root)
            src = os.path.abspath(p)
            parent = os.path.dirname(src)
            # 按绝对路径登记「已移出管理」。★ 2026-11-26：旧版这里
            # `if os.path.exists(x)` 一刀切，于是「已卸载」的路径刚登记就被下一次
            # 删除清掉，图标必然复活。现在只清理「文件已回来且不是原来那个」的
            # 失效记录；文件不存在的记录一律保留——卸载残留正是靠它隐藏。
            released = {x for x in (prefs.get('hidden_paths', []) or []) if x}
            fps = {k: v for k, v in (prefs.get('released_fp', {}) or {}).items()
                   if k in released}
            for _rp in list(released):
                if not os.path.exists(_rp):
                    continue                      # 文件不在：保留（卸载残留）
                _rfp = fps.get(_rp)
                if not _rfp:
                    continue
                try:
                    _rst = os.stat(_rp)
                    if not (abs(_rst.st_mtime - float(_rfp[0])) < 2
                            and _rst.st_size == int(_rfp[1])):
                        released.discard(_rp)     # 同名新文件：旧记录作废
                        fps.pop(_rp, None)
                except Exception:
                    pass
            fp = None
            if os.path.exists(src):
                try:
                    st = os.stat(src)
                    fp = [st.st_mtime, st.st_size]
                except OSError:
                    pass
            released.add(src)
            if fp:
                fps[src] = fp

            in_cat_sub = (os.path.normcase(os.path.dirname(parent))
                          == os.path.normcase(root)
                          and os.path.basename(parent) in
                          list(desktop_data.CATEGORIES.keys()) + ['其他'])
            # ★ 2026-11-09 修「删除的文件、图片没落到桌面」：
            #   旧判定只认「保险箱/分类/文件」这一层，原程序整理进去的是整棵
            #   目录树（旧 E: 盘 vault\其他\网站工程\…\*.png、子溪\…），嵌套
            #   图片全被判成「不在保险箱」→ 不搬回，只从界面里消失。
            #   改为任意深度：只要是软件收纳进去的，删除就得回到桌面。
            #   静态软件清单项（安装目录里的 exe）不在树内，绝不搬动用户程序。
            moved = (os.path.exists(src)
                     and (desktop_data.is_vault_tree_path(src) or in_cat_sub)
                     and os.path.normcase(parent) != os.path.normcase(root)
                     and not self._is_protected_path(src))
            if moved:
                dst = desktop_data._uniq(
                    os.path.join(root, os.path.basename(src)))   # 同名加序号，不覆盖

                def _move_back(s=src, d=dst, nm=name or os.path.basename(src)):
                    err = ''
                    try:
                        desktop_data._move_fast(s, d)
                        if not os.path.exists(d):
                            err = '目标文件没有生成'
                    except Exception as e:
                        err = str(e)
                    # 只把结果放进线程安全队列；prefs / 界面 / toast 一律
                    # 由主线程轮询器处理（项目既有约定：绝不用 pyqtSignal）。
                    try:
                        self._unmanage_q.put((not err, s, d, nm, err))
                    except Exception:
                        pass

                self._schedule_unmanage_poll()      # 先建好队列，再放线程
                threading.Thread(target=_move_back, daemon=True).start()
            # 本来就在桌面根的，文件原封不动，图标直接可用。
            # 目标路径等搬运**成功后**才登记，避免「没搬成却已从软件里消失」。
            prefs.put('hidden_paths', sorted(released))
            prefs.put('released_fp', fps)
            if moved:
                # 先把被删的清单条目留底：后台搬运失败时 _poll_unmanage 要把它
                # 加回去，否则「桌面没有、软件里也看不见」就成了黑洞。
                try:
                    _orig = [x for x in (nn_data.user_items(cat, tab) or [])
                             if isinstance(x, dict) and x.get('path') == p]
                except Exception:
                    _orig = []
                if _orig:
                    _pend = getattr(self, '_unmanage_items', None)
                    if _pend is None:
                        _pend = {}
                        self._unmanage_items = _pend
                    _pend[os.path.normcase(os.path.abspath(src))] = (
                        cat, tab, _orig[0])
            nn_data.remove_user_item(cat, tab, p)
            result = 'restored' if moved else 'removed'
        # 统一失效两级缓存，否则界面仍命中旧帧/旧条目
        try:
            with self._items_cache_lock:
                self._items_cache.pop((cat, tab), None)
        except Exception:
            pass
        try:
            self._render_cache.pop(self._render_key(), None)
        except Exception:
            pass
        self._selected.discard(p)
        return result

    @staticmethod
    def _unmanage_msg(result, name):
        if result == 'deleted':
            return '已删除网址记录：%s' % (name or '')
        if result == 'restored':
            # 后台搬运（跨盘大文件夹可能要一会儿），完成前不谎报「已回到桌面」。
            return '正在把「%s」搬回桌面…（完成后会再提示，大文件夹跨盘复制需稍等）' % (name or '')
        if result == 'removed':
            return '已移出软件，文件就在桌面：%s（请在桌面上自行操作）' % (name or '')
        return '该条目没有可操作的记录'

    def _forget(self, path):
        """把条目送入回收站，并从用户拖入清单中移除（内置项无实体文件，直接拒绝）。"""
        if isinstance(path, str) and path.startswith('nn:'):
            return False
        if isinstance(path, str) and path.startswith('url:'):
            # 网址项只在清单里：删记录即可，没有文件可送回收站
            return bool(nn_data.remove_user_item_path(path))
        ok = trash.send_to_trash(path)
        if ok:
            nn_data.remove_user_item(self.cat, self.tab, path)
            # 同 _trash_path：失效当前视图 _items_cache 与 _render_cache，
            # 否则本机视图(桌面软件等)已送回收站的图标仍残留在缓存帧里。
            try:
                with self._items_cache_lock:
                    self._items_cache.pop((self.cat, self.tab), None)
            except Exception:
                pass
            try:
                self._render_cache.pop(self._render_key(), None)
            except Exception:
                pass
        return bool(ok)

    def _hide_local_item(self, name):
        """本机视图项(桌面软件等)按名称持久隐藏：源自主机软件清单/扫盘，无法或无谓
        送回收站（卸载后 path 失效、或清单是静态的），删除改为隐藏使其从视图消失。"""
        cat, tab = self.cat, self.tab
        hkey = '%s|%s|%s' % (cat, tab, name)
        s = set(prefs.get('hidden_builtins', []) or [])
        s.add(hkey)
        prefs.put('hidden_builtins', sorted(s))
        # 失效当前视图两级缓存，否则重绘仍命中旧帧/旧条目缓存
        try:
            with self._items_cache_lock:
                self._items_cache.pop((cat, tab), None)
        except Exception:
            pass
        try:
            self._render_cache.pop(self._render_key(), None)
        except Exception:
            pass
        self._render()
        self._toast_msg('已隐藏「%s」（重启后仍隐藏；如需恢复，'
                        '告诉我清除隐藏记录即可）' % name)

    def _software_classify(self, it):
        """判断一个内容区条目是已安装程序还是打包/便携软件，决定右键追加哪个专属项。

        返回 'installed'（已安装、可卸载）/ 'packaged'（打包/便携）/
        'unknown'（不在卸载表、文件也缺失，按打包处理）/ 'none'（非软件类，不追加）。
        仅对软件清单项(src=runinfo)或可执行文件(.exe/.msi/.bat/.cmd)生效，
        文档/图片等普通文件返回 'none'，保持其原有「删除/放入回收站」语义不变。
        """
        if not isinstance(it, dict):
            return 'none'
        path = it.get('path', '') or ''
        if str(path).startswith(('nn:', 'url:')):
            return 'none'
        name = it.get('name', '') or ''
        target = it.get('target', '') or path
        if not (name or target):
            return 'none'
        src = it.get('src', '')
        ext = os.path.splitext(target or path)[1].lower()
        # 2026-12-14 用户反馈：桌面软件右键没有「卸载」按钮了。
        # 根因：桌面软件页的条目绝大多数是 .lnk 快捷方式，旧逻辑只认
        # .exe/.msi/.bat/.cmd，快捷方式一律判 none，导致永远不追加卸载项。
        # 修法：快捷方式(.lnk/.url)也按名称查系统卸载表，命中给「卸载程序」；
        # 2026-12-15 再修：.lnk 查不到卸载表时按绿色/便携处理，给「打开软件文件夹」，
        # 让用户能直接定位软件位置；.url 仍不追加，避免把网页快捷方式当软件。
        if src != 'runinfo' and ext not in ('.exe', '.msi', '.bat', '.cmd',
                                            '.lnk', '.url'):
            return 'none'
        if ext in ('.lnk', '.url') and src != 'runinfo':
            found, un, _ = desktop_data.software_uninstall_info(name, target)
            if found and un:
                return 'installed'
            return 'packaged' if ext == '.lnk' else 'none'
        return desktop_data.software_kind(name, target)

    def _is_protected_path(self, p):
        """路径护栏：仅禁止删系统盘根 / Windows 目录及其子目录 / 各 Program* 根 /
        用户桌面与用户根目录本身（它们的子目录仍允许，如 Program Files 下的便携软件）。"""
        if not p:
            return True
        p = os.path.normcase(os.path.abspath(p))
        if p in {os.path.normcase(os.path.abspath(d))
                 for d in ('C:\\', 'D:\\', 'E:\\', 'F:\\', 'G:\\')}:
            return True
        cands = []
        for env in ('SystemRoot', 'ProgramFiles', 'ProgramFiles(x86)',
                    'CommonProgramFiles', 'ProgramData', 'USERPROFILE',
                    'APPDATA', 'LOCALAPPDATA'):
            v = os.environ.get(env)
            if v:
                cands.append(os.path.normcase(os.path.abspath(v)))
        for fn in (desktop_data.real_desktop, desktop_data.public_desktop,
                   desktop_data.redirected_desktop):
            try:
                d = fn()
                if d:
                    cands.append(os.path.normcase(os.path.abspath(d)))
            except Exception:
                pass
        if p in set(cands):
            return True
        sysroot = os.path.normcase(os.path.abspath(
            os.environ.get('SystemRoot', r'C:\Windows')))
        if p == sysroot or p.startswith(sysroot + os.sep):
            return True
        return False

    def _uninstall_program(self, name, path, target):
        """「卸载程序」：查卸载注册表拿到卸载命令，独立拉起系统卸载器，
        随后从管理器隐藏该项。2026-12-15 修复：旧版把卸载串拼到
        `cmd /c ` 后以 shell=True 启动，带引号/参数/uninstaller 路径含空格时
        被二次解析导致「点了没反应」。改为直接按卸载串启动：
          - MsiExec.exe /X{GUID} → 列表参数，落到 msiexec 本体；
          - 带引号的可执行文件 → 用 shell=True 原样交给系统，但不额外套 cmd /c。
        卸载器自身的确认/提权由系统处理；这里只负责启动（用户显式触发）。
        """
        if not hasattr(self, '_toast_msg'):
            return
        try:
            import shlex
        except Exception:
            shlex = None
        found, un, disp = desktop_data.software_uninstall_info(name, target or path)
        if not (found and un):
            # 绿色/便携软件没有系统卸载器：按用户定稿，打开软件所在文件夹，
            # 不隐藏图标、不替用户删除任何文件。
            self._open_software_folder(name, target or path)
            return
        u = un.strip()
        # 2026-12-15 二次修复：卸载器本体常装在已拔掉的移动盘（如 E:）上，
        # 此时 shell 静默失败，旧版却谎报「已启动」并隐藏条目，造成「无效」错觉。
        # 先解析卸载串中的 exe 并确认存在，不存在则明确提示、保留条目。
        import re as _re
        uexe = ''
        if u.lower().startswith('msiexec'):
            uexe = 'msiexec'  # 系统组件，视为可用
        else:
            _m = (_re.match(r'\s*"([^"]+\.exe)"', u, _re.I)
                  or _re.match(r'\s*([^\s"]+\.exe)', u, _re.I))
            if _m:
                uexe = _m.group(1)
        if uexe and uexe != 'msiexec' and not os.path.isfile(uexe):
            # 卸载器不在本机，但软件主目录还在：仍按绿色软件兜底打开所在文件夹。
            _soft = target or path
            _real = ''
            try:
                if str(_soft).lower().endswith('.lnk'):
                    _real = (desktop_data.shortcut_info(_soft).get('target') or '')
            except Exception:
                _real = ''
            _real = _real or _soft
            if _real and (os.path.isfile(_real) or os.path.isdir(_real)):
                self._open_software_folder(name, _real)
                self._toast_msg('卸载器已不在本机，已打开「%s」的所在文件夹，请手动处理' % name)
            else:
                self._toast_msg('无法卸载「%s」：卸载器和软件位置都已失效' % name)
            return
        try:
            if u.lower().startswith('msiexec'):
                # MSI：列表参数直传，避免 GUID 花括号被 shell 解析
                parts = u.split()
                subprocess.Popen(parts, creationflags=0x00000008)
            elif (
                '"' in u or "'" in u
            ) or (' ' in u and not u.lower().startswith('"')):
                # 带引号或含空格的卸载串：原样交给系统 shell，不额外套 cmd /c
                subprocess.Popen(u, shell=True, creationflags=0x00000008)
            else:
                subprocess.Popen(u.split(), creationflags=0x00000008)
            self._hide_local_item(name)
            self._toast_msg('已启动卸载程序：' + (disp or name)
                            + '（如需在管理器内恢复，对其右键「还原到桌面」）')
        except Exception as e:
            self._toast_msg('启动卸载失败：' + str(e))

    def _open_software_folder(self, name, target):
        """绿色/便携软件兜底：打开软件所在文件夹，不删除、不隐藏、不假装卸载。

        .lnk 先解析快捷方式目标；目标失效时退回快捷方式自身所在目录，
        至少让用户能看到图标实体在哪里。
        """
        soft = target or ''
        if not soft or soft.startswith(('nn:', 'url:')):
            self._toast_msg('找不到「%s」的软件位置' % name)
            return
        # 快捷方式：优先取真实目标；取不到就退回 .lnk 自身
        if str(soft).lower().endswith('.lnk'):
            try:
                real = (desktop_data.shortcut_info(soft).get('target') or '')
            except Exception:
                real = ''
            if real and (os.path.isfile(real) or os.path.isdir(real)):
                soft = real
        if os.path.isfile(soft):
            folder = os.path.dirname(soft)
            select = soft
        elif os.path.isdir(soft):
            folder = soft
            select = ''
        else:
            self._toast_msg('找不到「%s」的软件位置：%s' % (name, soft))
            return
        try:
            if select:
                subprocess.Popen(['explorer.exe', '/select,',
                                  os.path.normpath(select)])
            else:
                subprocess.Popen(['explorer.exe', os.path.normpath(folder)])
            self._toast_msg('已打开软件所在文件夹：' + folder)
        except Exception as e:
            self._toast_msg('打开软件文件夹失败：' + str(e))

    def _delete_packaged(self, path, name, target):
        """「直接删除」：针对打包/便携软件，整删其所在文件夹（含所有内容），随后从管理器
        隐藏该项。破坏性操作，调用方（_item_menu_action）应先弹确认框。"""
        exe = target or path
        if not exe:
            self._hide_local_item(name)
            self._toast_msg('该条目已不存在，已从列表隐藏：' + name)
            return
        if os.path.isfile(exe):
            parent = os.path.dirname(exe)
        else:
            parent = exe if os.path.isdir(exe) else None
            if parent is None:
                self._hide_local_item(name)
                self._toast_msg('该文件/文件夹已不存在，已从列表隐藏：' + name)
                return
        if not parent or self._is_protected_path(exe) or self._is_protected_path(parent):
            self._toast_msg('该路径受保护，拒绝直接删除：' + (parent or exe))
            return
        try:
            # 整删所在文件夹（含其它文件），打包/便携软件通常独占一整个目录。
            shutil.rmtree(parent, ignore_errors=False)
            self._hide_local_item(name)
            self._toast_msg('已直接删除整个文件夹：' + (parent or exe))
        except OSError as e:
            self._toast_msg('删除失败：' + str(e))

    def _trash_path(self, path, name):
        """送入回收站（带确认，默认「否」）。条目右键与内容区右键共用。"""
        if QMessageBox.question(
                self, '删除',
                '确定要把「%s」送入回收站吗？' % (name or path),
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No) != QMessageBox.Yes:
            self._toast_msg('已取消')
            return False
        okk = trash.send_to_trash(path)
        if okk:
            # 用户拖入项：删掉后也要从 user_items.json 清单移除，否则会残留在内容区
            nn_data.remove_user_item(self.cat, self.tab, path)
            # 失效当前视图两级缓存：本机视图(桌面软件等)走 _items_cache，
            # _render 的像素缓存 _render_cache 命中旧帧都会让已删图标残留不消失。
            try:
                with self._items_cache_lock:
                    self._items_cache.pop((self.cat, self.tab), None)
            except Exception:
                pass
            try:
                self._render_cache.pop(self._render_key(), None)
            except Exception:
                pass
        self._selected.discard(path)
        self._render()
        self._toast_msg(('已送入回收站：' + (name or path)) if okk
                        else ('删除失败（未送入回收站）：' + (name or path)))
        return bool(okk)

    def _create_desktop_shortcut(self, path, name):
        """原程序原文「创建桌面快捷方式」：在桌面生成 .lnk（经 COM，无额外依赖）。"""
        safe = ''.join(c for c in (name or os.path.basename(path))
                       if c not in '\\/:*?"<>|') or 'shortcut'
        dest = os.path.join(self._root, safe + '.lnk')
        i = 2
        while os.path.exists(dest):
            dest = os.path.join(self._root, '%s(%d).lnk' % (safe, i))
            i += 1
        try:
            import win32com.client
            sh = win32com.client.Dispatch('WScript.Shell')
            sc = sh.CreateShortcut(dest)
            sc.TargetPath = path
            sc.WorkingDirectory = os.path.dirname(path) or '.'
            sc.Save()
        except Exception:
            # 无 pywin32 时退回写 .url / 直接复制，保证功能可用
            try:
                shutil.copy2(path, dest.replace('.lnk', '') and
                             os.path.join(self._root, os.path.basename(path)))
            except OSError as e:
                self._toast_msg('创建快捷方式失败：' + str(e))
                return
        self._render()
        self._toast_msg('已创建桌面快捷方式：' + os.path.basename(dest))

    # ---------- 左栏（分类）右键：新建/编辑/移动/删除选项卡 ----------
    def _side_menu_action(self, key, text, ctx):
        di = ctx.get('dock_index', 0)
        ci = dock_cat_index(di)          # dock i → CATS[i]（便签动作返回 -1）
        if not (0 <= ci < len(nn_data.CATS)):
            self._toast_msg('该分类不可编辑')
            return
        cat = nn_data.CATS[ci]
        # ★ 2026-11-14 修复「左侧新建选项卡无效」：旧实现 insert(ci+1) 把新
        #   分类插进固定 6 图标中间（DOCK[i] ↔ CATS[i] 整体错位），而侧栏绘制
        #   与命中都只认 6 项 → 数据写进去了，界面上永远看不见。现改为追加到
        #   末尾 + 动态几何（paint.extra_cat_rects / dock_rects 同源），建完立刻
        #   切到新分类，用户当场就能看到结果。
        _extra_max = getattr(paintmod, 'EXTRA_CAT_MAX', 2)
        _builtin = ci < BASE_CAT_COUNT
        if key in ('new_tab', 'new_pri_tab'):
            if len(nn_data.CATS) - BASE_CAT_COUNT >= _extra_max:
                self._toast_msg('侧栏最多可添加 %d 个自定义选项卡' % _extra_max)
            else:
                _is_pri = key == 'new_pri_tab'
                name, ok = QInputDialog.getText(
                    self, '新建私有选项卡' if _is_pri else '新建选项卡',
                    '选项卡名称：')
                nm = name.strip() if ok else ''
                if nm and any(c.get('name') == nm for c in nn_data.CATS):
                    self._toast_msg('已存在同名选项卡：' + nm)
                elif nm:
                    # eng 必须带上：自定义分类没有原程序整帧，靠 software 基底帧
                    # 走正常渲染（品牌标题 + 当前皮肤）。缺省会让整窗掉进
                    # paint 的降级分支，露出原程序标题与默认浅蓝皮肤。
                    rec = {'name': nm, 'tabs': ['新建组'], 'grid': {},
                           'eng': 'software'}
                    if _is_pri:
                        rec['private'] = True
                    nn_data.CATS.append(rec)     # 绝不 insert，保护前 6 类映射
                    nn_data.CAT_ENG[nm] = 'software'   # 本次运行立即生效
                    nn_data.save_cats()
                    self.cat = nm
                    self.tab = nn_data.tabs_of(nm)[0]
                    paintmod.set_tab_scroll(None, nm)
                    self._toast_msg('已新建选项卡：' + nm)
        elif key == 'set_tab_icon':
            # 自定义分类（非内置）右键「设置图标」：弹出内置图标库网格，
            # 选中即把 key 写入 rec['icon']，绘制/命中随之生效。
            if _builtin:
                self._toast_msg('内置分类图标固定，可新建自定义选项卡')
            else:
                picked = self._pick_icon_dialog(cat.get('icon'))
                if picked:
                    # ★ 动结构前先摘掉旧整帧：_cat_order_fp 已含 icon，key
                    #   本来就会变；这里再兜一层，保证设完当场就能看见图标，
                    #   不用重启程序（原程序报「设置图标无效」）。
                    try:
                        self._render_cache.pop(self._render_key(), None)
                    except Exception:
                        pass
                    cat['icon'] = picked
                    nn_data.save_cats()
                    self._render()
                    self._toast_msg('已设置图标：' + picked)
        elif key == 'new_group_here':
            # ★ 对齐原程序：在哪个分类上右键，组就建在哪个分类下。
            #   自定义分类右键直接给这条入口，不必先切过去再点标签行「+」。
            self._new_group_by_plus(target_cat=cat['name'])
        elif key == 'to_private_tab':
            cat['private'] = True
            nn_data.save_cats()
            self._toast_msg('已转为私有分类：%s（登录后仅本账号可见）' % cat['name'])
        elif key == 'to_public_tab':
            cat['private'] = False
            nn_data.save_cats()
            self._toast_msg('已转为公共分类：' + cat['name'])
        elif key == 'edit_tab':
            # 内置 6 类按名字贴原程序图标 / 选中卡（_SIDE_CENTERS），改名会让
            # 图标与命中脱钩；自定义分类才允许改名。
            if _builtin:
                self._toast_msg('内置分类不可改名，可新建自定义选项卡')
            else:
                name, ok = QInputDialog.getText(self, '编辑选项卡',
                                               '选项卡名称：', text=cat['name'])
                nm = name.strip() if ok else ''
                old = cat['name']
                if nm and nm != old:
                    if any(c.get('name') == nm for c in nn_data.CATS):
                        self._toast_msg('已存在同名选项卡：' + nm)
                    else:
                        cat['name'] = nm
                        if self.cat == old:
                            self.cat = nm
                        # ★ 分类名同样是 '分类|组' 键的前缀，不迁数据
                        #   会和重命名组一样把该分类所有图标弄丢。
                        stat = nn_data.rename_cat(old, nm)
                        nn_data.save_cats()
                        self._purge_view_cache(lambda k: k[0] == old)
                        _n = stat.get('user_items', 0)
                        self._toast_msg('已重命名选项卡：%s%s'
                                        % (nm, ('，%d 项图标已跟随' % _n) if _n else ''))
        elif key == 'move_up':
            if ci <= BASE_CAT_COUNT:
                self._toast_msg('内置分类顺序固定，自定义选项卡不可上移越过')
            else:
                nn_data.CATS[ci - 1], nn_data.CATS[ci] = \
                    nn_data.CATS[ci], nn_data.CATS[ci - 1]
                nn_data.save_cats()
                self._toast_msg('已上移选项卡')
        elif key == 'move_down':
            if _builtin:
                self._toast_msg('内置分类顺序固定')
            elif ci >= len(nn_data.CATS) - 1:
                self._toast_msg('已在最后')
            else:
                nn_data.CATS[ci + 1], nn_data.CATS[ci] = \
                    nn_data.CATS[ci], nn_data.CATS[ci + 1]
                nn_data.save_cats()
                self._toast_msg('已下移选项卡')
        elif key == 'del_tab':
            if _builtin:
                self._toast_msg('内置分类不可删除')
            elif len(nn_data.CATS) <= 1:
                self._toast_msg('至少保留一个分类')
            else:
                removed = nn_data.CATS.pop(ci)
                # 删除分类时 rec 整体移除，自定义 icon 字段随之删除（用户要求连图标一起删）
                if self.cat == removed['name']:
                    self.cat = nn_data.CATS[nn_data.DEFAULT_CAT]['name']
                    self.tab = nn_data.tabs_of(self.cat)[0]
                nn_data.save_cats()
                self._toast_msg('已删除选项卡：' + removed['name'])
        else:
            self._toast_msg(text)
        self.tab_rects = self._compute_tab_rects()
        self._render()

    # ---------- 内置图标库选择弹窗（2026-11-14：自定义选项卡配图标）----------
    def _pick_icon_dialog(self, current=None):
        """弹出网格弹窗，展示 assets_icons 内置图标库，点选返回 key（如 'folder'）。

        返回 None 表示取消。资源缺失不影响弹窗本身（按钮只显示文字名）。"""
        from PyQt5.QtWidgets import (QDialog, QGridLayout, QPushButton,
                                    QLabel)
        from PyQt5.QtGui import QIcon, QPixmap
        from PyQt5.QtCore import Qt, QSize
        ICONS = [
            ('software', '软件'), ('file', '文件'), ('folder', '文件夹'),
            ('video', '视频'), ('pic', '图片'), ('system', '系统'),
            ('web', '网址'), ('favorite', '收藏'), ('game', '游戏'),
            ('music', '音乐'), ('mine', '我的'),
        ]
        dlg = QDialog(self)
        dlg.setWindowTitle('选择选项卡图标')
        dlg.setWindowFlags(dlg.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        dlg.setMinimumWidth(320)
        dlg._picked = None
        root = QGridLayout(dlg)
        title = QLabel('为自定义选项卡选择一个图标：')
        root.addWidget(title, 0, 0, 1, 3)
        icon_dir = getattr(paintmod, 'ASSETS_ICONS', os.path.join(HERE, 'assets_icons'))

        def make_handler(key):
            def _h():
                dlg._picked = key
                dlg.accept()
            return _h
        for i, (key, label) in enumerate(ICONS):
            btn = QPushButton()
            btn.setText(label)
            btn.setMinimumHeight(46)
            p = os.path.join(icon_dir, key + '.png')
            if os.path.isfile(p):
                btn.setIcon(QIcon(p))
                btn.setIconSize(QSize(26, 26))
            btn.clicked.connect(make_handler(key))
            root.addWidget(btn, 1 + i // 3, i % 3)
        if dlg.exec_() == QDialog.Accepted:
            return dlg._picked
        return None

    # ---------- 结构改名后的缓存 / 语义视图同步 ----------
    def _purge_view_cache(self, pred):
        """按 (分类, 组) 谓词清条目缓存 + 整清渲染缓存。

        _items_cache / _render_cache 的键都含组名，改名后旧键作废、新键
        下次重算，避免命中旧帧或旧条目列表。
        """
        try:
            with self._items_cache_lock:
                for k in [k for k in self._items_cache if pred(k)]:
                    self._items_cache.pop(k, None)
        except Exception:
            pass
        try:
            self._render_cache.clear()
        except Exception:
            pass

    def _sync_rename_view(self, cat, old, new):
        """组改名：语义扫盘视图按 (cat,tab) 索引，一并换键 + 缓存作废。"""
        try:
            k = (cat, old)
            if k in self._LOCAL_VIEWS:
                self._LOCAL_VIEWS[(cat, new)] = self._LOCAL_VIEWS.pop(k)
        except Exception:
            pass
        self._purge_view_cache(lambda k: k[0] == cat and k[1] in (old, new))

    # ---------- 标签行（子组）右键：新建/重命名/移动/删除组 ----------
    def _tab_menu_action(self, key, text, ctx):
        ci = nn_data.cat_index(self.cat)
        if ci < 0:
            self._toast_msg('当前分类不可编辑')
            return
        cat = nn_data.CATS[ci]
        tabs = cat['tabs']
        if key == 'sysdir_scan':
            self._do_scan_system_dir(auto=False)
            return
        ti = ctx.get('tab_index', 0)
        # ★ 2026-11-06：tab_index 可能是「可见标签」下标（受滚动偏移影响），
        # 优先按 tab_name 反查真实下标，确保左移/右移作用在你右键点中的那一组。
        _tn = ctx.get('tab_name')
        if _tn and _tn in tabs:
            ti = tabs.index(_tn)
        if not (0 <= ti < len(tabs)):
            ti = 0
        if key == 'new_group':
            self._new_group_by_plus(target_cat=ctx.get('cat') or self.cat)
            return
        elif key == 'new_pri_group':
            self._new_group_by_plus(private=True,
                                    target_cat=ctx.get('cat') or self.cat)
            return
        elif key == 'to_private_group':
            nn_data.set_private(self.cat, tabs[ti], True)
            self._toast_msg('已转为私有组：' + tabs[ti])
        elif key == 'to_public_group':
            nn_data.set_private(self.cat, tabs[ti], False)
            self._toast_msg('已转为公共组：' + tabs[ti])
        elif key == 'rename_group':
            name, ok = QInputDialog.getText(self, '重命名组',
                                           '组名称：', text=tabs[ti])
            nm = name.strip() if ok else ''
            old = tabs[ti]
            if nm and nm != old:
                if nm in tabs:
                    # 选中/滚档/右键反查全按名字定位，同名组必串台（同
                    # 新建组自动加序号的口径），直接拦住、不制造歧义。
                    self._toast_msg('已存在同名组：' + nm)
                else:
                    tabs[ti] = nm
                    if self.tab == old:
                        self.tab = nm
                    # ★ 2026-11-24 修原程序 bug：只改 tabs 不迁数据键，
                    #   user_items/private/隐藏项会全部失联 → 图标全消失。
                    #   这里一次性迁移所有按 '分类|组名' 索引的持久化数据。
                    stat = nn_data.rename_tab(self.cat, old, nm)
                    nn_data.save_cats()
                    self._sync_rename_view(self.cat, old, nm)
                    _n = stat.get('user_items', 0)
                    self._toast_msg('已重命名组：%s%s'
                                    % (nm, ('，%d 项图标已跟随' % _n) if _n else ''))
        elif key == 'move_right':
            if ti >= len(tabs) - 1:
                self._toast_msg('已在最右')
            else:
                tabs[ti], tabs[ti + 1] = tabs[ti + 1], tabs[ti]
                nn_data.save_cats()
                self._toast_msg('已右移分组')
        elif key == 'move_left':
            if ti <= 0:
                self._toast_msg('已在最左')
            else:
                tabs[ti - 1], tabs[ti] = tabs[ti], tabs[ti - 1]
                nn_data.save_cats()
                self._toast_msg('已左移分组')
        elif key == 'del_group':
            if len(tabs) <= 1:
                self._toast_msg('至少保留一个组')
                return
            removed = tabs.pop(ti)
            if self.tab == removed:
                self.tab = tabs[0]
            nn_data.save_cats()
            self._toast_msg('已删除组：' + removed)
        else:
            self._toast_msg(text)
        self.tab_rects = self._compute_tab_rects()
        self._render()

    # ---------- 内容区右键真实动作 ----------
    def _content_menu_action(self, key, text):
        if key == 'diag_export':
            # 1.3.24：出问题能自查 —— 把自动留痕的异常记录一键打包给用户
            r = diagnostics.export()
            if not r.get('ok'):
                self._toast_msg('导出失败：' + str(r.get('reason') or '未知原因'))
                return
            n = int(r.get('count') or 0)
            QMessageBox.information(
                self, '导出诊断信息',
                '已导出 %d 条运行记录到：\n%s\n\n'
                '本文件只含程序异常类型与调用栈，'
                '不含收纳内容、账号或密码。' % (n, r['path']))
            try:
                os.startfile(os.path.dirname(r['path']))
            except Exception:
                pass
            self._toast_msg('诊断信息已导出（%d 条记录）' % n)
            return
        if key == 'refresh':
            self._do_refresh()
            return
        if key in ('sort_name', 'sort_type', 'sort_freq', 'sort_time'):
            self._sort_key = {'sort_name': 'name', 'sort_type': 'type',
                              'sort_freq': 'usage', 'sort_time': 'time'}[key]
            self._render()
            self._toast_msg('已按「' + text.replace('按', '').replace('排序', '') + '」排序')
            return
        if key == 'sort_reset':
            # build440：清掉本分类拖拽顺序 + 恢复系统默认排序
            had = bool(prefs.get(dreord_key(self.cat, self.tab), []) or [])
            prefs.put(dreord_key(self.cat, self.tab), [])
            self._sort_key = None
            self._render()
            self._toast_msg('已恢复默认排列' if had else '已是默认排列')
            return
        if key == 'select_all':
            # 全盘结果不进多选集：它们不是软件纳管项，不能被批量删除 / 搬动
            self._selected = {it.get('path') for it in self._display_items()
                              if isinstance(it, dict) and it.get('path')
                              and not it.get('fs')}
            self._sel_anchor = None
            self._render()
            self._toast_msg('已全选 %d 项' % len(self._selected))
            return
        # ★ build233 多选增强：取消选择 / 反选（与框选、Shift 连选同一选中集）
        if key == 'select_none':
            self._clear_rubber()
            self._selected.clear()
            self._sel_anchor = None
            self._render()
            self._toast_msg('已取消选择')
            return
        if key == 'select_invert':
            disp = self._visible_items() or self._display_items()
            self._selected = msel.invert_selection(self._selected, disp)
            self._sel_anchor = None
            self._clear_rubber()
            self._render()
            self._toast_msg('已反选 %d 项' % len(self._selected))
            return
        if key == 'dedup_view':
            self._do_dedup_view()      # build428：当前页列表去重，只隐藏不删文件
            return
        if key == 'dedup_restore':
            self._do_dedup_restore()   # 恢复全部被一键去重隐藏的卡片
            return
        if key == 'dedup':
            self._do_dedup()      # 带预览确认 + 回收站，不永久删除
            return
        if key == 'content_recycle':
            # 原程序原文「放入回收站」：把当前选中的条目送入回收站
            sel = [p for p in self._selected
                   if p and not self._is_fs_path(p)
                   and (os.path.isfile(p) or p.startswith('url:'))]
            if not sel:
                self._toast_msg('请先单击选中要放入回收站的图标')
                return
            names = '\n'.join(self._show_name(p) for p in sel[:8])
            if len(sel) > 8:
                names += '\n…等共 %d 项' % len(sel)
            if QMessageBox.question(
                    self, '放入回收站',
                    # 原程序原文：确定将这(%d)条记录放入回收站吗?
                    '确定将这(%d)条记录放入回收站吗？\n\n%s' % (len(sel), names),
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No) != QMessageBox.Yes:
                self._toast_msg('已取消')
                return
            n = sum(1 for p in sel if self._forget(p))
            self._selected.clear()
            self._render()
            if all(p.startswith('url:') for p in sel):
                self._toast_msg('已删除 %d 项网址记录' % n)
            else:
                self._toast_msg('已放入回收站 %d 项' % n)
            return
        if key == 'content_delete':
            # 2026-11-09 用户实测要求：删除 = 移出管理，文件/图标回到桌面；
            # 只有网址是直接删除。不再调 _forget（那个会把文件送进回收站）。
            # 真要删文件请走上面的「放入回收站」(content_recycle)。
            # 文件夹也必须能删：旧写法 os.path.isfile() 把桌面上的文件夹全
            # 排除掉，用户点「删除」毫无反应（本机桌面 3 项全是文件夹）。
            sel = [p for p in self._selected
                   if p and not self._is_fs_path(p)
                   and (os.path.exists(p)
                        or p.startswith(('url:', 'nn:')))]
            if not sel:
                self._toast_msg('请先单击选中要删除的图标')
                return
            if QMessageBox.question(
                    self, '删除',
                    '把这(%d)项从软件里移出？\n\n'
                    '文件、文件夹、快捷方式会回到桌面，由你在桌面上自行处理；'
                    '软件不会删除任何文件，也不是隐藏。\n'
                    '网址记录则直接删除。\n'
                    '（如需把文件送进回收站，请用「放入回收站」）' % len(sel),
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No) != QMessageBox.Yes:
                self._toast_msg('已取消')
                return
            rs = [self._unmanage(p, self._show_name(p)) for p in sel]
            n = sum(1 for r in rs if r)
            n_del = sum(1 for r in rs if r == 'deleted')
            n_back = sum(1 for r in rs if r == 'restored')
            self._selected.clear()
            self._render()
            msg = '已移出 %d 项' % n
            if n_del:
                msg += '（网址直接删除 %d 项）' % n_del
            if n_back:
                msg += '，其中 %d 项正在搬回桌面' % n_back
            msg += '；完成后文件/快捷方式都在桌面，请自行操作'
            self._toast_msg(msg)
            return
        if key == 'import_desktop':
            self._do_import_desktop()
            return
        if key == 'import_bookmarks':
            self._do_import_bookmarks()
            return
        if key == 'add_url':
            # 2026-11-10 用户要求：只填网址，名称由系统自动抓网页标题补齐。
            # 标签纯中文、不预填 https://（后端自动补协议）、不再弹第二个输入框。
            url, ok = QInputDialog.getText(
                self, '添加网址', '网址：',
                placeholder='请输入网址，可省略开头的协议')
            if not (ok and url.strip()):
                return
            self._create_url_shortcut('', url.strip())
            return
        if key == 'add_file':
            f, _ = QFileDialog.getOpenFileName(self, '添加文件')
            if f:
                self._add_entry(f)
            return
        if key == 'add_dir':
            d = QFileDialog.getExistingDirectory(self, '添加目录')
            if d:
                self._add_entry(d)
            return
        if key == 'sysdir_scan':
            self._do_scan_system_dir(auto=False)
            return
        if key == 'systool_reload':
            self._do_populate_system_tools(force=True)
            return
        self._toast_msg('%s（待实现）' % text)

    # ---------- 用户添加的网址项（url: 虚拟路径）右键动作 ----------
    @staticmethod
    def _show_name(path):
        """删除确认框里显示的条目名（网址项用清单名，不带 url: 前缀）。"""
        if isinstance(path, str) and path.startswith('url:'):
            return path[4:]
        return os.path.basename(path)

    def _url_of_path(self, path):
        """按虚拟路径取回清单里的网址（找不到返回空串）。"""
        for it in self._display_items():
            if isinstance(it, dict) and it.get('path') == path:
                return it.get('url') or ''
        return ''

    def _url_item_menu_action(self, key, text, ctx):
        """「添加网址」生成的条目：只在 user_items.json 里，没有实体文件。

        删除 = 只删这条清单记录（不动磁盘、不进回收站）；属性 = 名称 + 网址；
        创建快捷方式 = 在桌面生成 .url（用户明确要求的动作，保留）。
        """
        name = ctx.get('name', '') or ''
        path = ctx.get('path', '') or ''
        url = ctx.get('url') or self._url_of_path(path)

        def _refresh():
            self._items = self._current_items()
            self._selected.discard(path)
            try:
                self._render_cache.pop(self._render_key(), None)
            except Exception:
                pass
            self._render()

        if key == 'item_open':
            self._launch(path)
        elif key == 'item_open_dir':
            if url:
                webbrowser.open(url)
                self._toast_msg('已打开网址：' + url)
            else:
                self._toast_msg('网址记录已失效，请删除后重新添加')
        elif key == 'item_copy':
            dup = dict(ctx)
            dup.pop('index', None)
            dup['path'] = 'url:%s' % (name + ' 副本')
            dup['name'] = name + ' 副本'
            dup.setdefault('mtime', time.time())
            cat, tab = nn_data.url_cat_tab()
            nn_data.add_user_item(cat, tab, dup)   # 网址项统一归位
            _refresh()
            self._reveal_user_item(cat, tab, dup['path'])
            self._toast_msg('已创建副本记录：%s（已归入「网址」分类）'
                            % dup['name'])
        elif key in ('item_delete', 'item_recycle'):
            if QMessageBox.question(
                    self, '删除网址',
                    '确定要删除网址「%s」吗？\n\n仅删除这条记录，不会删除任何文件。'
                    % (name or url),
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No) != QMessageBox.Yes:
                self._toast_msg('已取消')
                return
            n = nn_data.remove_user_item_path(path)
            _refresh()
            self._toast_msg('已删除网址：%s' % (name or url) if n
                            else '该网址记录已不存在')
        elif key == 'item_props':
            info = '名称：%s\n类型：网址（仅保存在清单中）' % name
            info += '\n网址：%s' % (url or '无')
            QMessageBox.information(self, '属性', info)
        elif key == 'item_create_shortcut':
            if url:
                self._create_url_shortcut_on_desktop(name or url, url)
            else:
                self._toast_msg('网址记录已失效，请删除后重新添加')
        elif key == 'item_set_quicklaunch':
            self._quicklaunch = path
            prefs.put('quicklaunch', path)
            self._toast_msg('已设为快捷访问：' + name + '（重启后仍保留）')
        elif key == 'item_move_top':
            dkey = dreord_key(self.cat, self.tab)
            np, nd = move_top_apply(
                path, prefs.get('pinned', []) or [], prefs.get(dkey, []) or [])
            prefs.put('pinned', np)
            prefs.put(dkey, nd)
            self._render()
            self._toast_msg('已置顶：' + name)
        elif key == 'item_restore_desktop':
            self._toast_msg('网址项只保存在「网址」分类里，不需要还原到桌面')
        else:
            self._toast_msg('%s（网址项不支持）' % text)

    def _do_import_bookmarks(self):
        """导入浏览器收藏（Chrome/Edge/Firefox/IE 收藏夹）→「网址」分类清单。

        2026-11-06 用户需求：「浏览器的收藏能不能导入网址分类里」。
        只读浏览器数据（Firefox 库会复制到临时目录再只读打开，不动原库），
        按 URL 去重后批量登记为 url: 虚拟条目（与「添加网址」同一契约）。
        """
        import browser_bookmarks
        try:
            items, sources = browser_bookmarks.collect()
        except Exception as e:
            self._toast_msg('读取浏览器收藏失败：' + str(e))
            return
        if not items:
            QMessageBox.information(
                self, '导入浏览器收藏',
                '没有找到任何浏览器收藏。\n\n'
                '支持 Chrome / Edge / QQ 浏览器 / Firefox / IE 收藏夹。\n'
                '请先在浏览器里收藏网址，再执行导入。')
            return
        cat = self._url_cat()
        tab = self._url_tab(cat)
        existing = {str(x.get('url') or '').strip().lower()
                    for x in nn_data.user_items(cat, tab)}
        new = [it for it in items
               if it['url'].strip().lower() not in existing]
        if not new:
            self._reveal_user_item(cat, tab, None)
            self._toast_msg('浏览器收藏 %d 条已全部导入过，无重复添加' % len(items))
            return
        msg = ('发现浏览器收藏 %d 条：%s\n\n'
               '扣除已导入的重复项，本次将新增 %d 条到「%s / %s」。'
               % (len(items), '；'.join(sources) or '未知来源',
                  len(new), cat, tab))
        if QMessageBox.question(self, '导入浏览器收藏', msg,
                                QMessageBox.Yes | QMessageBox.No,
                                QMessageBox.Yes) != QMessageBox.Yes:
            self._toast_msg('已取消')
            return
        used = {str(x.get('name') or '') for x in nn_data.user_items(cat, tab)}
        n, last = 0, None
        for it in new:
            name = (it['name'] or '').strip() or it['url']
            base, k = name, 1
            while name in used:
                k += 1
                name = '%s (%d)' % (base, k)
            used.add(name)
            path = 'url:%s' % name
            nn_data.add_user_item(cat, tab, {
                'name': name, 'path': path, 'url': it['url'],
                'kind': 'url', 'mtime': time.time(),
            })
            n += 1
            last = path
        self._reveal_user_item(cat, tab, last)
        self._toast_msg('已导入 %d 条浏览器收藏到「%s / %s」' % (n, cat, tab))

    def _create_url_shortcut(self, name, url):
        """添加网址：只登记进「网址」分类，名称由系统自动抓网页标题补齐。

        2026-11-10 用户需求：
          · 只填网址，不再问名称；系统后台抓网页 <title> 自动补齐名称；
          · 不管从软件任何入口添加（右键、拖入链接、复制…），都归到「网址」
            分类（数据层 nn_data.add_user_item 已做统一归位）。
        抓标题是联网动作，绝不放在主线程：先以域名登记并立刻显示，后台线程
        取回标题后由主线程轮询器改名；抓不到就保留域名，不打扰用户。
        """
        url = (url or '').strip()
        name = (name or '').strip()
        if not url:
            self._toast_msg('网址不能为空')
            return
        if not url.lower().startswith(('http://', 'https://')):
            url = 'https://' + url
        auto_title = not name
        if auto_title:
            name = self._url_default_name(url)
        cat, tab = nn_data.url_cat_tab()
        # 同名去重：同一分类里不出现两个一模一样的名字
        used = {str(x.get('name') or '') for x in nn_data.user_items(cat, tab)}
        base, n = name, 1
        while name in used:
            n += 1
            name = '%s (%d)' % (base, n)
        item = {
            'name': name,
            'path': 'url:%s' % name,      # 虚拟路径：选中/命中/打开都靠它
            'url': url,
            'kind': 'url',
            'mtime': time.time(),
        }
        try:
            nn_data.add_user_item(cat, tab, item)
        except Exception as e:
            self._toast_msg('添加失败：' + str(e))
            return
        self._reveal_user_item(cat, tab, item['path'])
        if auto_title:
            self._schedule_url_title(url, cat, tab, item['path'])
            self._toast_msg('已添加网址到「%s / %s」：正在自动获取网站标题…'
                            % (cat, tab))
        else:
            self._toast_msg('已添加网址到「%s / %s」：%s' % (cat, tab, name))

    # ---------- 网址标题：后台抓取 + 主线程轮询补齐（绝不阻塞界面）----------
    @staticmethod
    def _fetch_url_title(url, timeout=3.0):
        """只读网页前 128KB 取 <title>；超时 / 无标题 / 中文编码都安全回退。"""
        try:
            import urllib.request
            import re
            import html
            req = urllib.request.Request(
                url, headers={'User-Agent':
                              'Mozilla/5.0 (Windows NT 10.0; Win64; x64)',
                              'Accept': 'text/html,*/*'})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read(131072) or b''
                hdr = getattr(resp, 'headers', {}) or {}
                ctype = str(hdr.get('Content-Type') or '')
            enc = 'utf-8'
            m = re.search(r'charset\s*=\s*([\w-]+)', ctype, re.I)
            if m:
                enc = m.group(1).lower()
            if enc in ('gb2312', 'gbk', 'gb18030'):
                enc = 'gb18030'
            txt = raw.decode(enc, 'ignore')
            meta = re.search(r'<meta[^>]+charset\s*=\s*["\']?\s*([\w-]+)',
                             txt, re.I)
            if meta and meta.group(1).lower() in ('gb2312', 'gbk', 'gb18030'):
                txt = raw.decode('gb18030', 'ignore')
            t = re.search(r'<title[^>]*>(.*?)</title>', txt, re.I | re.S)
            if not t:
                return ''
            s = html.unescape(re.sub(r'<[^>]*>', '', t.group(1)))
            return re.sub(r'\s+', ' ', s).strip()[:60]
        except Exception:
            return ''

    def _schedule_url_title(self, url, cat, tab, old_path):
        if getattr(self, '_url_title_q', None) is None:
            self._url_title_q = queue.Queue()
        self._url_title_pending = getattr(self, '_url_title_pending', 0) + 1
        self._url_title_deadline = time.time() + 60
        t = getattr(self, '_url_title_timer', None)
        if t is None:
            t = QTimer(self)
            t.setInterval(150)
            t.timeout.connect(self._poll_url_title)
            self._url_title_timer = t
        if not t.isActive():
            t.start()
        cls = self.__class__

        def _work():
            try:
                title = cls._fetch_url_title(url)
            except Exception:
                title = ''
            self._url_title_q.put((cat, tab, old_path, title))

        threading.Thread(target=_work, daemon=True).start()

    def _poll_url_title(self):
        q = getattr(self, '_url_title_q', None)
        if q is None:
            return
        got = []
        while True:
            try:
                got.append(q.get_nowait())
            except queue.Empty:
                break
        for cat, tab, old_path, title in got:
            self._url_title_pending = max(
                0, getattr(self, '_url_title_pending', 1) - 1)
            self._apply_url_title(cat, tab, old_path, title)
        if (getattr(self, '_url_title_pending', 0) <= 0
                or time.time() > getattr(self, '_url_title_deadline', 0)):
            self._url_title_pending = 0
            t = getattr(self, '_url_title_timer', None)
            if t is not None:
                t.stop()

    def _apply_url_title(self, cat, tab, old_path, title):
        """标题取回后原地改名；条目若已被用户删掉/移走就安静跳过。"""
        if not title:
            return                       # 抓不到就保留域名，不打扰用户
        rows = nn_data.user_items(cat, tab)
        cur = next((x for x in rows
                    if isinstance(x, dict) and x.get('path') == old_path), None)
        if cur is None:
            return
        used = {str(x.get('name') or '') for x in rows
                if isinstance(x, dict) and x.get('path') != old_path}
        base, name, n = title, title, 1
        while name in used:
            n += 1
            name = '%s (%d)' % (base, n)
        new = dict(cur)
        new['name'] = name
        new['path'] = 'url:%s' % name
        if not nn_data.replace_user_item(cat, tab, old_path, new):
            return
        if old_path in self._selected:
            self._selected.discard(old_path)
            self._selected.add(new['path'])
        pinned = prefs.get('pinned', []) or []
        if old_path in pinned:
            prefs.put('pinned', [new['path'] if p == old_path else p
                                 for p in pinned])
        try:
            with self._items_cache_lock:
                self._items_cache.clear()
        except Exception:
            pass
        try:
            self._render_cache.pop(self._render_key(), None)
        except Exception:
            pass
        self._items = self._current_items()
        self._render()
        self._toast_msg('已自动获取网站标题：%s' % name)

    @staticmethod
    def _url_default_name(url):
        """名称留空时，用域名当名字（例：https://www.eake.cn/a → www.eake.cn）。"""
        try:
            import urllib.parse
            host = urllib.parse.urlsplit(url).netloc or url
            return host or url
        except Exception:
            return url

    @staticmethod
    def _url_cat():
        """兼容旧调用点：网址归属只在 nn_data.url_cat_tab 一处定义。"""
        return nn_data.url_cat_tab()[0]

    @staticmethod
    def _url_tab(cat):
        return nn_data.url_cat_tab()[1]

    def _reveal_user_item(self, cat, tab, path):
        """切到 (cat, tab) 并把 path 滚到可见位置 + 选中（添加后立刻可见）。"""
        try:
            idx = [c['name'] for c in nn_data.CATS].index(cat)
        except ValueError:
            idx = -1
        if idx >= 0 and self.cat != cat:
            self._set_cat(idx)
        if tab and self.tab != tab:
            self._set_tab(tab)
        items = self._display_items()
        pos = -1
        for i, it in enumerate(items):
            if isinstance(it, dict) and it.get('path') == path:
                pos = i
                break
        if pos >= 0:
            cols = paintmod.content_cols(self.width())
            self._scroll = max(0, pos // cols)
            self._selected = {path}
        self._clamp_scroll()
        self._items = self._current_items()
        self._render()

    def _copy_to_desktop(self, src):
        try:
            base = os.path.basename(src)
            dest = os.path.join(self._root, base)
            if os.path.abspath(src) == os.path.abspath(dest):
                self._toast_msg('已在桌面')
                return
            import shutil
            if os.path.isdir(src):
                shutil.copytree(src, dest, dirs_exist_ok=True)
            else:
                shutil.copy2(src, dest)
            self._render()
            self._toast_msg('已添加：' + base)
        except Exception as e:
            self._toast_msg('添加失败：' + str(e))

    def _set_tab(self, name):
        reset = self._reset_transient_state()   # 换组先收浮层/清搜索
        if name == self.tab:
            if reset:
                self._render()
            return
        self.tab = name
        self._selected.clear()   # 选中集按 (分类,子组) 隔离：换页不残留
        self._sel_anchor = None  # build233：连选锚点同样按页隔离
        self._clear_rubber()
        paintmod.tab_on_select(self.cat, name)  # 原程序：选中块成为第一个可见块
        self._render()
        self._update_audio_panel()
        self._prewarm_skins(self.cat, self.tab)  # 后台预热该页各皮肤
        # 切到「系统/系统目录」且当前为空 → 自动扫描 C:\\ 并保存（仅一次）
        if (self.cat, name) == ('系统', '系统目录'):
            try:
                from PyQt5.QtCore import QTimer
                QTimer.singleShot(160, self._auto_scan_system_dir)
            except Exception:
                pass
        # 切到「系统/系统工具」且当前为空 → 自动注入内置插件（仅一次）
        if (self.cat, name) == ('系统', '系统工具'):
            try:
                from PyQt5.QtCore import QTimer
                QTimer.singleShot(160, self._auto_populate_system_tools)
            except Exception:
                pass

    def _auto_scan_system_dir(self):
        if not nn_data.user_items('系统', '系统目录'):
            self._do_scan_system_dir(auto=True)

    def _set_cat(self, index):
        """切换左栏分类：标签组随之更新（原程序实测行为），默认选中第一个子组"""
        if not (0 <= index < len(nn_data.CATS)):
            return
        self._hide_notes_inline()          # 切回普通分类：便签面板让出内容区
        cat = nn_data.CATS[index]['name']
        reset = self._reset_transient_state()   # 换分类先收浮层/清搜索
        if cat == self.cat:
            if reset:
                self._render()
            return
        self.cat = cat
        self.tab = nn_data.tabs_of(cat)[0]
        self._selected.clear()   # Ctrl+A 全选按分类生效：切分类清掉旧选中
        self._sel_anchor = None  # build233：连选锚点同样按分类隔离
        self._clear_rubber()
        self._scroll = 0
        paintmod.set_tab_scroll(None, cat)      # 切分类清除滚动状态
        self.tab_rects = self._compute_tab_rects()
        self._render()
        self._update_audio_panel()
        self._toast_msg('分类：' + cat)
        # 私有分类（右键「转为私有选项」）：未登录时提示归属，行为可见
        if nn_data.CATS[index].get('private'):
            if accounts.logged_in():
                self._toast_msg('私有分类：%s（仅 %s 可见）'
                                % (cat, accounts.current() or '本账号'))
            else:
                self._toast_msg('私有分类：%s（登录后可见）' % cat)
        self._prewarm_skins(self.cat, self.tab)  # 后台预热该页各皮肤

    def _update_audio_panel(self):
        """内容区媒体列表面板（未来功能）：当前 6 分类均走原程序整帧渲染，
        内容区已由 draw_window 直接贴 live_real_* 帧，故面板默认隐藏。"""
        self._media.hide()

    def _toast_msg(self, text):
        # 2026-12-25：字号 8pt，短句一排、长句最多两排（超出省略号），
        # 绝不出现三排以上或左右溢出；不算提示词本身的文案改动。
        text = str(text)
        maxw = max(140, self.width() - 12)
        try:
            from PyQt5.QtGui import QFontMetrics
            fm = QFontMetrics(self._toast.font())
            inner = max(80, maxw - 18)       # 扣除 padding 3px 8px
            lines = []
            for para in text.split('\n'):
                cur = ''
                for ch in para:
                    if cur and fm.horizontalAdvance(cur + ch) > inner:
                        lines.append(cur)
                        cur = ch
                    else:
                        cur += ch
                lines.append(cur)
            if len(lines) > 2:
                lines = lines[:2]
                last = lines[-1]
                while last and fm.horizontalAdvance(last + '…') > inner:
                    last = last[:-1]
                lines[-1] = last + '…'
            text = '\n'.join(lines)
            self._toast.setWordWrap(False)
            self._toast.setMaximumWidth(maxw)
        except Exception:
            self._toast.setWordWrap(True)
            self._toast.setMaximumWidth(maxw)
        self._toast.setText(text)
        self._toast.adjustSize()
        tw = min(self._toast.width(), maxw)
        th = self._toast.height()
        x = max(4, (self.width() - tw) // 2)
        y = self.height() - 50 - th
        self._toast.move(x, y)
        self._toast.show()
        self._toast_timer.start(2200 if th > 30 else 1200)

    # ---------- 系统工具：Windows 自带工具一键打开（2026-12-14） ----------
    # 用户要求把「控制面板 / 远程连接 / Windows PowerShell 等」收纳进工具箱。
    # 全部是系统自带命令，只读打开对应工具窗口：不删系统项、不改注册表、
    # 不常驻，用户不点就不启动。用 Popen + CREATE_NO_WINDOW 避免黑色控制台闪窗。
    SYSTEM_TOOLS = {
        'control': ('control.exe', ''),          # 控制面板
        'mstsc': ('mstsc.exe', ''),              # 远程桌面连接
        'powershell': ('powershell.exe', '-NoExit'),  # 命令行/PowerShell
        'cmd': ('cmd.exe', '/k'),                # 命令提示符
        'taskmgr': ('taskmgr.exe', ''),          # 任务管理器
        'devmgmt': ('devmgmt.msc', ''),          # 设备管理器
        'diskmgmt': ('diskmgmt.msc', ''),        # 磁盘管理
        'services': ('services.msc', ''),        # 服务
        'notepad': ('notepad.exe', ''),          # 记事本
        'calc': ('calc.exe', ''),                # 计算器
    }

    # 控制台类必须让用户看见窗口；.msc 不是 PE 可执行文件，
    # CreateProcess 直启会报 WinError 193，必须交给 mmc.exe。
    _CONSOLE_TOOL_KEYS = {'powershell', 'cmd'}
    _MSC_TOOL_KEYS = {'devmgmt', 'diskmgmt', 'services'}

    def _open_system_tool(self, key):
        """打开一张系统工具卡片对应的 Windows 自带工具。用户点击才运行。"""
        row = self.SYSTEM_TOOLS.get(key)
        if not row:
            self._toast_msg('系统工具未找到：%s' % key)
            return
        exe, arg = row
        try:
            cmd = [exe] + ([arg] if arg else [])
            if key in self._MSC_TOOL_KEYS:
                cmd = ['mmc.exe', exe]
            if key in self._CONSOLE_TOOL_KEYS:
                # PowerShell / CMD：另开可见控制台，不用 CREATE_NO_WINDOW 藏窗口
                subprocess.Popen(cmd, creationflags=subprocess.CREATE_NEW_CONSOLE)
            else:
                # GUI 类：不创建控制台窗口（防黑框），但绝不隐藏主窗口
                subprocess.Popen(cmd, creationflags=subprocess.CREATE_NO_WINDOW)
            self._toast_msg('已打开：%s' % key)
        except Exception as e:
            self._toast_msg('打开失败：%s' % e)

    # ---------- 整理 / 还原：工具箱（3 列卡片网格，2026-11-10 重做） ----------
    # ★ 后期扩展只改这里：往某个分组的 items 里追加一项即可，满 3 个自动
    #   多一行、面板高度按条目数算，绘制/命中都读同一份 TOOL_GROUPS。
    #   单项格式：(名称, 一句话说明, 图标底色, 徽章两字, 动作 key)
    # ★ 2026-11-17 用户要求：工具箱卡片图标统一蓝色。以前每卡片一色
    #   （橙/蓝/绿/紫/红）显得乱，现全部统一为 TOOL_ICON_COLOR 这个蓝。
    TOOL_ICON_COLOR = (70, 160, 220)
    TOOL_GROUPS = [
        ('桌面整理', [
            ('一键整理', '桌面文件收进软件', TOOL_ICON_COLOR, '整理', 'org'),
            ('一键还原', '文件全部放回桌面', TOOL_ICON_COLOR, '还原', 'res'),
            ('清理图标', '找出打不开的图标', TOOL_ICON_COLOR, '清理', 'clean'),
            ('归类文档', '表格文档按项目归好', TOOL_ICON_COLOR, '文档', 'docs'),
            # 2026-12-02 用户要求：便签入口移到主窗左侧菜单，不再占工具箱卡片
        ]),
        ('配置与目录', [
            ('备份与恢复', '导出 / 导入配置包', TOOL_ICON_COLOR, '备份', 'bak'),
            ('数据目录', '打开软件数据文件夹', TOOL_ICON_COLOR, '数据', 'data'),
            ('桌面目录', '打开系统桌面文件夹', TOOL_ICON_COLOR, '桌面', 'desk'),
        ]),
        ('团队', [
            ('团队连接', '连接企业团队服务', TOOL_ICON_COLOR, '团队', 'team'),
            ('团队资料', '发布 / 下载团队文件', TOOL_ICON_COLOR, '资料', 'files'),
            ('团队管理', '放行 / 账号 / 公告', TOOL_ICON_COLOR, '管理', 'admin'),
            ('聊天服务', '启动本机聊天服务', TOOL_ICON_COLOR, '服务', 'srv'),
        ]),
        ('实用修复', [
            ('ACE 卡加载修复', '一键修复游戏卡加载', TOOL_ICON_COLOR, '修复', 'ace'),
            ('清除垃圾', '勾选清理缓存/日志/临时/回收站', TOOL_ICON_COLOR, '清理', 'junk'),
            # 阶段一（反捆绑 / 防误删防护）：只读安全体检，用户点了才扫，
            # 不常驻、不弹系统窗、只出报告不自动处置（任务 #22）。
            ('安全体检', '只读查启动项/推广痕迹', TOOL_ICON_COLOR, '体检', 'sec'),
            # 2026-12-20 用户要求：列出当前窗口，自己勾选关掉广告弹窗（不自动判断/不常驻）
            ('广告弹窗', '列出窗口，勾选关闭', TOOL_ICON_COLOR, '弹窗', 'adpop'),
        ]),
        # 2026-12-14 用户要求：把控制面板/远程连接/命令行等系统工具收纳到工具箱。
        ('系统工具', [
            ('控制面板', '打开 Windows 控制面板', TOOL_ICON_COLOR, '控制', 'control'),
            ('远程连接', '打开远程桌面连接', TOOL_ICON_COLOR, '远程', 'mstsc'),
            ('PowerShell', '打开命令行工具', TOOL_ICON_COLOR, '命令', 'powershell'),
            ('命令提示符', '打开 CMD 命令行', TOOL_ICON_COLOR, 'CMD', 'cmd'),
            ('任务管理器', '查看进程与性能', TOOL_ICON_COLOR, '任务', 'taskmgr'),
            ('设备管理器', '查看硬件设备', TOOL_ICON_COLOR, '设备', 'devmgmt'),
            ('磁盘管理', '查看与调整磁盘分区', TOOL_ICON_COLOR, '磁盘', 'diskmgmt'),
            ('服务', '查看系统服务', TOOL_ICON_COLOR, '服务', 'services'),
            ('记事本', '打开记事本', TOOL_ICON_COLOR, '记事', 'notepad'),
        ]),
    ]
    TOOL_W = 468
    TOOL_COLS = 3
    TOOL_PAD = 12
    TOOL_GAP = 8
    TOOL_CARD_W = (TOOL_W - 2 * TOOL_PAD - (TOOL_COLS - 1) * TOOL_GAP) // TOOL_COLS
    TOOL_CARD_H = 74          # 含卡片之间 8px 的间隙
    TOOL_TITLE_H = 34
    TOOL_GUIDE_H = 38
    TOOL_GROUP_H = 20
    TOOL_ROW_GAP = 6
    TOOL_FOOT_H = 34

    def _tools_groups(self):
        """按连接状态给工具箱分组（build166：个人/企业同一套软件各看各的）。

        个人（未连团队服务）：「团队」组只留「团队连接」这一张入口卡——不
        显示资料/管理/聊天服务，避免一台电脑的用户被企业功能干扰，同时保留
        入口让企业员工能连上。企业（已连接）：团队组 4 张全显示。
        ★ 只过滤显示，TOOL_GROUPS 全量表与 _actions 一张不删；绘制与命中
        都走 _tools_layout，仍同源。
        """
        try:
            import team_client
            connected = team_client.connected()
        except Exception:
            connected = False
        if connected:
            return self.TOOL_GROUPS
        groups = []
        for gname, items in self.TOOL_GROUPS:
            if gname == '团队':
                items = [it for it in items if it[4] == 'team']
                if not items:
                    continue
            groups.append((gname, items))
        return groups

    def _tools_layout(self, groups=None):
        """工具箱唯一布局真源：返回 (面板尺寸, 卡片矩形表, 分组标题表)。

        ★ build77 的教训：绘制和命中必须读同一份表，否则会「看上去点 A
        却执行了 B」。这里一次算好，绘制与鼠标事件都只用它。
        """
        groups = self.TOOL_GROUPS if groups is None else groups
        cards, labels = [], []
        y = self.TOOL_TITLE_H + self.TOOL_GUIDE_H
        for gname, items in groups:
            labels.append((gname, y))
            y += self.TOOL_GROUP_H
            for idx, (name, desc, col, badge, key) in enumerate(items):
                c, r = idx % self.TOOL_COLS, idx // self.TOOL_COLS
                cards.append({
                    'x': self.TOOL_PAD + c * (self.TOOL_CARD_W + self.TOOL_GAP),
                    'y': y + r * self.TOOL_CARD_H,
                    'w': self.TOOL_CARD_W,
                    'h': self.TOOL_CARD_H - self.TOOL_GAP,
                    'key': key, 'name': name, 'desc': desc,
                    'col': col, 'badge': badge,
                })
            rows = (len(items) + self.TOOL_COLS - 1) // self.TOOL_COLS
            y += rows * self.TOOL_CARD_H + self.TOOL_ROW_GAP
        return (self.TOOL_W, y + self.TOOL_FOOT_H), cards, labels

    def _tools_draw(self, size, cards, labels, hover_key=None):
        """离线 PIL 画整张工具箱面板（含卡片文字），不弹任何真实对话框。

        build230：配色统一走 skin_follow.palette()（跟主窗/音乐页/聊天窗
        同一套皮肤），并可铺主窗当前壁纸 + 半透明白罩保文字可读。
        YLAN_PANEL_SKIN=0 时 palette() 返回旧写死色，观感零变化。
        """
        from PIL import Image, ImageDraw
        w, h = size
        img = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        pal = skin_follow.palette()

        def C(k, a=255):
            return tuple(skin_follow.rgb(k, pal)) + (a,)

        # 铺主窗壁纸（cover）再盖一层白罩：既跟随又不让深色字糊在壁纸上。
        # ★ paste 必须给 RGBA，否则贴进全透明底图时 alpha 仍是 0，壁纸看不见；
        #   ★ 铺了壁纸后面板底只能描边、不能填充不透明色，否则又把壁纸盖死
        #     （音乐页 build227 踩过同一个坑）。卡片/引导条仍不透明保可读。
        wall_ok = False
        wp = skin_follow.wallpaper()
        if wp:
            try:
                base = Image.open(wp).convert('RGB')
                sw, sh = base.size
                sc = max(w / float(sw or 1), h / float(sh or 1))
                base = base.resize((max(1, int(sw * sc)),
                                    max(1, int(sh * sc))), Image.LANCZOS)
                bw, bh = base.size
                x0, y0 = max(0, (bw - w) // 2), max(0, (bh - h) // 2)
                img.paste(base.crop((x0, y0, x0 + w, y0 + h)).convert('RGBA'),
                          (0, 0))
                veil = Image.new('RGBA', (w, h),
                                 C('soft', int(255 * skin_follow.veil_alpha())))
                img = Image.alpha_composite(img, veil)
                wall_ok = True
            except Exception:
                pass
        d = ImageDraw.Draw(img)
        ft = paintmod.font

        def rr(box, r, fill, outline=None):
            d.rounded_rectangle(box, radius=r, fill=fill, outline=outline,
                                width=1)

        def fit_desc(s, font, max_w):
            """2026-12-24：卡片说明按宽度均衡折成最多两行，杜绝越界压卡。"""
            if d.textlength(s, font=font) <= max_w:
                return [s]
            best = None
            sep = ' /、，,；;'
            for i in range(1, len(s)):
                a, b = s[:i], s[i:].lstrip()
                wa, wb = d.textlength(a, font=font), d.textlength(b, font=font)
                if wa <= max_w and wb <= max_w:
                    # 优先在空格/斜杠等自然断点断开，不把词劈成两半
                    penalty = 0 if (s[i - 1] in sep or s[i] in sep) else 40
                    score = max(wa, wb) + penalty
                    if best is None or score < best[0]:
                        best = (score, a, b)
            if best:
                return [best[1], best[2]]
            a = ''
            for ch in s:
                if d.textlength(a + ch + '…', font=font) > max_w:
                    break
                a += ch
            return [a + '…']

        if wall_ok:
            d.rounded_rectangle([0, 2, w - 1, h - 1], radius=9,
                                outline=C('line'), width=1)
        else:
            rr([0, 2, w - 1, h - 1], 9, C('soft'), outline=C('line'))
        # 标题栏：皮肤主色渐变（关跟随时 = 旧原程序蓝渐变）
        m = skin_follow.rgb('main', pal)
        e = skin_follow.rgb('title_end', pal)
        for yy in range(self.TOOL_TITLE_H):
            t = yy / float(self.TOOL_TITLE_H - 1)
            c = tuple(int(m[i] + (e[i] - m[i]) * t) for i in range(3)) + (255,)
            d.line([(1, 1 + yy), (w - 2, 1 + yy)], fill=c)
        d.text((12, 7), '工具箱', font=ft('msyhbd', 13), fill=C('fg_title'))
        d.text((w - 116, 9), '点一下就用', font=ft('msyh', 10),
               fill=C('fg_title'))
        # build214：减号（收成把手），画在 X 左边；YLAN_TOOLS_MIN=0 时不画。
        if tools_min_enabled():
            d.line([(w - 46, 16), (w - 36, 16)],
                   fill=C('fg_title'), width=2)
        d.line([(w - 24, 12), (w - 16, 20)], fill=C('fg_title'), width=2)
        d.line([(w - 16, 12), (w - 24, 20)], fill=C('fg_title'), width=2)
        # 引导条：一句话讲清「怎么用」+「不会删文件」
        gy = self.TOOL_TITLE_H
        rr([self.TOOL_PAD, gy + 4, w - self.TOOL_PAD,
            gy + self.TOOL_GUIDE_H - 3], 6, C('guide'))
        d.text((self.TOOL_PAD + 9, gy + 7), '每张卡片都写了作用，点一下就执行',
               font=ft('msyhbd', 11), fill=C('fg'))
        d.text((self.TOOL_PAD + 9, gy + 22), '整理只是收纳，不删文件，随时可还原',
               font=ft('msyh', 10), fill=C('fg_dim'))
        # 分组标题
        for gname, y0 in labels:
            d.text((self.TOOL_PAD + 2, y0 + 3), gname,
                   font=ft('msyhbd', 11), fill=C('fg_dim'))
            d.line([(self.TOOL_PAD + 70, y0 + self.TOOL_GROUP_H - 8),
                    (w - self.TOOL_PAD - 2, y0 + self.TOOL_GROUP_H - 8)],
                   fill=C('line_soft'), width=1)
        # 卡片（图标色 c['col'] 保持：用户 2026-11-17 定调「统一蓝色」，别动）
        for c in cards:
            x0, y0 = c['x'], c['y']
            on = (c['key'] == hover_key)
            rr([x0, y0, x0 + c['w'], y0 + c['h']], 8,
               C('card_hover') if on else C('card'),
               outline=C('line') if on else C('line_soft'))
            rr([x0 + 9, y0 + 9, x0 + 35, y0 + 35], 6,
               tuple(c['col']) + (255,))
            fb = ft('msyhbd', 9)
            bb = d.textbbox((0, 0), c['badge'], font=fb)
            d.text((x0 + 9 + (26 - (bb[2] - bb[0])) / 2.0 - bb[0],
                    y0 + 9 + (26 - (bb[3] - bb[1])) / 2.0 - bb[1] - 1),
                   c['badge'], font=fb, fill=(255, 255, 255))
            d.text((x0 + 42, y0 + 12), c['name'], font=ft('msyhbd', 11),
                   fill=C('fg'))
            # 2026-12-24：卡片说明按可用宽度均衡折行（最多两行，超长加省略号），
            # 杜绝「清除垃圾」等较长说明越界压到相邻卡片；不改任何源文案。
            fd = ft('msyh', 10)
            lines = fit_desc(c['desc'], fd, c['w'] - 10 - 24)
            if len(lines) == 1:
                d.text((x0 + 10, y0 + 42), lines[0], font=fd, fill=C('fg_dim'))
            else:
                d.text((x0 + 10, y0 + 40), lines[0], font=fd, fill=C('fg_dim'))
                d.text((x0 + 10, y0 + 52), lines[1], font=fd, fill=C('fg_dim'))
            d.text((x0 + c['w'] - 18, y0 + 42), '›', font=ft('msyh', 14),
                   fill=C('fg_dim'))
        # 底部安心提示
        fy = h - self.TOOL_FOOT_H
        rr([self.TOOL_PAD, fy + 1, w - self.TOOL_PAD, fy + self.TOOL_FOOT_H - 5],
           6, C('card'))
        d.text((self.TOOL_PAD + 9, fy + 9),
               '放心点：整理后想恢复，点「一键还原」即可',
               font=ft('msyhbd', 10), fill=C('fg_dim'))
        return img

    def _open_tools_menu(self, pos):
        """底栏「工具箱」→ 3 列卡片网格面板（2026-11-10 用户拍板重做）。

        旧版 218x150 只有 6 个单字方块（整/原/清/备/数/桌），没有名称也没有
        说明，用户点进去一头雾水。现改为分组 + 卡片：图标、完整名称、一句话
        说明，顶部一句引导、底部一句安心提示，鼠标悬停整卡高亮。
        布局由 _tools_layout() 统一算，绘制和命中读同一份表（build77 教训）；
        后期加工具只需往 TOOL_GROUPS 追加一项，满 3 个自动多一行。
        """
        global _tools_panel
        try:
            if _tools_panel is not None and _tools_panel.isVisible():
                _tools_panel.close()
                _tools_panel = None
                return
            # build214：面板已收成把手（减号）→ 点底栏入口=展开它，不新建。
            # 展开走 _expand_popup（showEvent 会顺手收掉把手，不留双份）。
            if (_tools_panel is not None
                    and _tools_panel in getattr(self, '_handles', {})):
                self._expand_popup(_tools_panel)
                return
        except RuntimeError:
            _tools_panel = None

        size, cards, labels = self._tools_layout(self._tools_groups())
        # 2026-12-24：面板高度对齐主窗（顶边/底边齐平），内容超出时滚动查看。
        full_size = size                       # 内容完整尺寸（含标题/引导/底栏）
        panel_h = max(self.TOOL_TITLE_H + self.TOOL_FOOT_H + 80,
                      self.height())
        view_top = self.TOOL_TITLE_H
        view_bottom = panel_h - self.TOOL_FOOT_H
        view_h = view_bottom - view_top
        content_h = full_size[1]
        max_scroll = max(0, content_h - panel_h)
        sb_x = full_size[0] - 10               # 滚动条：不压卡片（卡片右缘 = w-12）
        sb_w = 6
        sb_y0, sb_y1 = view_top + 4, view_bottom - 4
        sb_h = max(1, sb_y1 - sb_y0)
        thumb_h = max(28, int(sb_h * view_h / float(max(1, content_h
                                                       - self.TOOL_TITLE_H
                                                       - self.TOOL_FOOT_H))))

        def thumb_y(sy):
            return sb_y0 + int((sb_h - thumb_h) * sy / float(max_scroll or 1))

        panel = QWidget(None, Qt.Tool | Qt.FramelessWindowHint)
        panel.setWindowTitle('工具箱')
        panel.setFixedSize(full_size[0], panel_h)
        panel.setMouseTracking(True)
        panel._actions = {}          # key -> callable
        panel._actions['org'] = self._do_organize
        panel._actions['res'] = self._do_restore
        panel._actions['clean'] = self._open_clean_icons
        panel._actions['docs'] = self._do_classify_docs
        panel._actions['note'] = self._open_notes_panel
        panel._actions['bak'] = self._open_config
        panel._actions['data'] = lambda: self._tools_open_dir(brand.DATA_DIR,
                                                              '数据目录')
        panel._actions['desk'] = lambda: self._tools_open_dir(self._root,
                                                              '桌面目录')
        panel._actions['ace'] = self._run_ace_fix
        panel._actions['junk'] = self._run_junk_clean
        panel._actions['sec'] = self._open_security_scan
        panel._actions['adpop'] = self._open_ad_popup
        panel._actions['team'] = self._open_team_connect
        panel._actions['files'] = self._open_team_files
        panel._actions['admin'] = self._open_team_admin
        panel._actions['srv'] = self._start_team_server
        # 2026-12-14 系统工具组：每张卡片绑定对应系统自带工具（显式列出，
        # 与既有 action 风格一致，便于包内静态校验逐项确认无漏绑）。
        panel._actions['control'] = lambda: self._open_system_tool('control')
        panel._actions['mstsc'] = lambda: self._open_system_tool('mstsc')
        panel._actions['powershell'] = lambda: self._open_system_tool('powershell')
        panel._actions['cmd'] = lambda: self._open_system_tool('cmd')
        panel._actions['taskmgr'] = lambda: self._open_system_tool('taskmgr')
        panel._actions['devmgmt'] = lambda: self._open_system_tool('devmgmt')
        panel._actions['diskmgmt'] = lambda: self._open_system_tool('diskmgmt')
        panel._actions['services'] = lambda: self._open_system_tool('services')
        panel._actions['notepad'] = lambda: self._open_system_tool('notepad')
        panel._layout_cards = cards       # 回归用：绘制/命中同源断言
        panel._hover = None
        panel._scroll_y = 0
        panel._sb_drag = False
        panel._owner = self
        # build150：工具箱面板也纳入吸附跟随。吸附登记唯一判据是
        # eventFilter 里的 `_main is self`——以前只设 _owner 没设 _main，
        # 面板从不进 _dock_wins，所以没吸附、不随主窗移动。
        panel._main = self

        def refresh(hover_key=None, panel=panel):
            panel._pm = QPixmap.fromImage(
                _qimage(self._tools_draw(full_size, cards, labels, hover_key)))
            panel.update()

        # build230：换肤时主窗调它即时重绘（不关闭、不重建、不丢吸附位置）。
        panel._skin_refresh = refresh
        refresh()

        def card_at(x, y):
            if y < view_top or y >= view_bottom:
                return None
            yy = y + getattr(panel, '_scroll_y', 0)
            for c in cards:
                if (c['x'] <= x <= c['x'] + c['w']
                        and c['y'] <= yy <= c['y'] + c['h']):
                    return c
            return None

        def is_scrollbar(x, y):
            return (max_scroll > 0 and sb_x - 2 <= x <= sb_x + sb_w + 2
                    and view_top <= y < view_bottom)

        def scroll_to(sy):
            sy = max(0, min(max_scroll, int(sy)))
            if sy != panel._scroll_y:
                panel._scroll_y = sy
                panel.update()

        def is_close(x, y):
            return (size[0] - 24 <= x <= size[0] - 16) and (12 <= y <= 20)

        def is_min(x, y):
            # build214：减号命中区（X 左边 36..46，y=16 一条），可整体关。
            return (tools_min_enabled()
                    and (size[0] - 46 <= x <= size[0] - 36)
                    and (11 <= y <= 21))

        def paint_event(ev, panel=panel):
            p = QPainter(panel)
            full = panel._pm
            fw, fh = full_size
            sy = getattr(panel, '_scroll_y', 0)
            # 标题栏与底部安心提示固定，只裁剪中间内容区
            p.drawPixmap(QRect(0, 0, fw, view_top), full,
                         QRect(0, 0, fw, view_top))
            p.drawPixmap(QRect(0, view_top, fw, view_h), full,
                         QRect(0, view_top + sy, fw, view_h))
            p.drawPixmap(QRect(0, view_bottom, fw, self.TOOL_FOOT_H), full,
                         QRect(0, fh - self.TOOL_FOOT_H,
                               fw, self.TOOL_FOOT_H))
            if max_scroll > 0:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(0, 0, 0, 45))
                p.drawRoundedRect(sb_x, sb_y0, sb_w, sb_h, 3, 3)
                try:
                    mc = skin_follow.rgb('main', skin_follow.palette())
                    tc = QColor(mc[0], mc[1], mc[2], 190)
                except Exception:
                    tc = QColor(160, 120, 120, 190)
                p.setBrush(tc)
                p.drawRoundedRect(sb_x, thumb_y(sy), sb_w, thumb_h, 3, 3)
            p.end()

        def press_event(ev, panel=panel):
            if ev.button() != Qt.LeftButton:
                return
            x, y = ev.x(), ev.y()
            # 滚动条：拖滑块 / 点槽跳页
            if is_scrollbar(x, y):
                ty = thumb_y(getattr(panel, '_scroll_y', 0))
                panel._sb_drag = True
                panel._sb_drag_start_y = y
                panel._sb_drag_start_scroll = getattr(panel, '_scroll_y', 0)
                if not (ty <= y <= ty + thumb_h):
                    ratio = ((y - sb_y0 - thumb_h / 2.0)
                             / float(max(1, sb_h - thumb_h)))
                    scroll_to(ratio * max_scroll)
                return
            # 2026-12-24：标题栏按住可自由拖动（不碰卡片、× 与减号）。
            # 拖走后从 _dock_wins 摘除，主窗移动不再把它拉回吸附位。
            if (0 <= y < self.TOOL_TITLE_H
                    and not is_close(x, y) and not is_min(x, y)):
                panel._drag_origin = ev.globalPos() - panel.pos()
                panel._dragging = True
                panel.setCursor(Qt.OpenHandCursor)

        def mouse_event(ev, panel=panel):
            if getattr(panel, '_sb_drag', False):
                panel._sb_drag = False
                return
            if getattr(panel, '_dragging', False):
                panel._dragging = False
                panel._drag_origin = None
                panel.setCursor(Qt.ArrowCursor)
                self._dock_wins.pop(panel, None)
                return
            if ev.button() != Qt.LeftButton:
                return
            x, y = ev.x(), ev.y()
            if is_close(x, y):
                panel.close()
                return
            if is_min(x, y):
                self._collapse_popup(panel, '工具箱')
                return
            c = card_at(x, y)
            if c:
                panel.close()
                fn = panel._actions.get(c['key'])
                if fn:
                    fn()
                else:
                    # build109：以后新增卡片漏绑定时不再「点了没反应也没提示」。
                    self._toast_msg('工具未绑定：%s' % c['key'])

        def move_event(ev, panel=panel):
            if getattr(panel, '_sb_drag', False):
                dy = ev.y() - panel._sb_drag_start_y
                scroll_to(panel._sb_drag_start_scroll
                          + dy * max_scroll / float(max(1, sb_h - thumb_h)))
                return
            if getattr(panel, '_dragging', False):
                panel.move(ev.globalPos() - panel._drag_origin)
                panel.setToolTip('')
                return
            x, y = ev.x(), ev.y()
            c = card_at(x, y)
            key = c['key'] if c else None
            if key != panel._hover:
                panel._hover = key
                refresh(key)
            if c:
                panel.setToolTip('%s\n%s' % (c['name'], c['desc']))
            else:
                panel.setToolTip('')
            panel.setCursor(Qt.PointingHandCursor
                            if (c or is_close(x, y) or is_min(x, y))
                            else Qt.ArrowCursor)

        def wheel_event(ev, panel=panel):
            if max_scroll <= 0:
                return
            dy = ev.angleDelta().y()
            if dy:
                step = 60 if dy > 0 else -60
                scroll_to(getattr(panel, '_scroll_y', 0) - step)

        panel.paintEvent = paint_event
        panel.mousePressEvent = press_event
        panel.mouseReleaseEvent = mouse_event
        panel.mouseMoveEvent = move_event
        panel.wheelEvent = wheel_event
        # build150：工具箱面板改成吸附主窗左侧、顶边齐平（与音乐/设置等
        # 所有弹窗一致），位置一处真源走 _place_beside；左侧不够自动退右。
        px, py = _place_beside(self, panel.width(), panel.height())
        panel.move(px, py)
        panel.show()
        # build209：工具箱是吸附主窗的常驻面板（同音乐/聊天），默认不进
        # 「点外面关闭」名单——点主窗不再自动关，拖主窗仍跟着走（_dock_wins）。
        # 关闭仍走：点卡片 / 面板 × / 再点一次底栏工具箱。旧行为可用环境变量切回。
        if tools_click_close():
            _track_popup(panel)
        _tools_panel = panel

    def _show_tools_menu(self):
        """build210：子窗「返回工具箱」的统一入口——只开不关。

        _open_tools_menu 是切换语义（已开就关），从子窗返回时若工具箱
        恰好还开着会被误关。这里先看全局面板：可见就 raise，否则才开。
        """
        global _tools_panel
        try:
            if _tools_panel is not None and _tools_panel.isVisible():
                _tools_panel.raise_()
                _tools_panel.activateWindow()
                return _tools_panel
        except RuntimeError:
            _tools_panel = None
        return self._open_tools_menu(None)

    def _tools_open_dir(self, path, label):
        try:
            os.startfile(path)
        except Exception as e:
            self._toast_msg('打开%s失败：%s' % (label, e))

    # ---------- 工具箱：ACE 卡加载一键修复（build87 → build159 重做） ----------
    # build159 / 2026-11-20 用户要求：腾讯 ACE 狂扫盘，机械硬盘上卡到进不了
    # 游戏；桌面旧脚本（net stop 停服务 / taskkill 杀进程 / 搬 .dat / 重启服务）
    # 不理想，联网查方案后改成「限制而非禁用」并替换工具箱这项。
    # 现在脚本内置于 ace_limiter（随包发布，唯一真源）：点卡片 → 写到数据目录
    # → 启动。不再依赖桌面上那个文件（被一键整理收进保险箱也不怕丢）。
    # 回归里 _run_ace_fix 换成记录桩，绝不真启动脚本。
    def _ace_fix_path(self):
        """把内置改良脚本落到数据目录，返回路径；失败返回 ''。"""
        try:
            return ace_limiter.ensure(brand.DATA_DIR)
        except Exception:
            return ''

    def _run_ace_fix(self):
        """build442：弹可视化窗口，不再启动满屏滚动的黑命令行窗口。

        窗口只做显示与按钮编排；点「开始限速」才由 ace_limiter 以隐藏窗口
        方式启动提权后台脚本，状态写小 JSON 定时刷新，关窗即停。
        """
        try:
            w = ace_window.AceWindow(self)
            x, y = _place_beside(self, w.width(), w.height())
            w.move(x, y)
            w.show()
            w.raise_()
            w.activateWindow()
            self._ace_win = w          # 挂引用防回收（对齐 _junk_win）
            return w
        except Exception:
            self._toast_msg('打开 ACE 限速窗口失败')
            return None

    def _run_junk_clean(self):
        """清除系统垃圾（build435 图形化）：弹出可视化窗口，只读扫描后勾选清理。

        旧版（build174）写 bat/ps1 到数据目录让用户在黑窗口里输 Y，交互原始、
        清理点少（只有临时目录 + 回收站）。本版改为 SkinnedWindow：
        列出各类垃圾项数与大小、默认不勾、勾选 + 二次确认才删、只删白名单位置。
        junk_cleaner 保留作旧脚本兼容，不再从这里启动。
        """
        try:
            w = junk_window.JunkWindow(self)
            w.show()
            self._place_beside(w)
            self._junk_win = w          # 挂引用防回收（对齐 _security_win）
        except Exception as e:
            self._toast_msg('打开清理窗口失败：%s' % type(e).__name__)

    def _run_bg(self, work, done, progress_q=None, total=0, label='处理'):
        """后台线程跑文件搬运，主线程 250ms 轮询进度/结果。

        work() 只在后台线程做文件 IO，绝不碰 Qt；done(status, payload) 在
        主线程收尾。杜绝「1GB 文件跨盘复制时整个界面冻住」。
        """
        result_q = queue.Queue()

        def runner():
            try:
                result_q.put(('ok', work()))
            except Exception as e:
                result_q.put(('err', str(e)))

        threading.Thread(target=runner, daemon=True).start()
        poll = QTimer(self)
        poll.setInterval(250)
        st = {'n': 0, 't': 0.0}

        def tick():
            if progress_q is not None:
                while True:
                    try:
                        st['n'] = progress_q.get_nowait()
                    except queue.Empty:
                        break
            fin = None
            try:
                fin = result_q.get_nowait()
            except queue.Empty:
                pass
            now = time.time()
            if fin is None and now - st['t'] >= 0.8:
                st['t'] = now
                self._toast_msg('%s %d/%d 项…' % (label, st['n'], total))
            if fin is None:
                return
            poll.stop()
            poll.deleteLater()
            done(*fin)

        poll.timeout.connect(tick)
        poll.start()
        return poll

    def _do_classify_docs(self):
        """归类文档：桌面上散着的办公文档按「项目 / 年月」收进保险箱。

        只收 Excel/Word/PPT/PDF/CSV；文件名里有【项目】[客户]（部门）#标签
        的按标记归到对应项目，提取不到归「未命名项目」，绝不猜内容。
        dry-run 出清单给用户过目 → 确认后才搬 → 原路可还原（一键还原）。
        """
        if getattr(self, '_bg_busy', False):
            self._toast_msg('正在处理，请稍候…')
            return
        try:
            # 递归扫描桌面（含文件夹），原程序文档多散在文件夹里，只扫顶层会漏光
            scan = classify_docs.collect_desktop_docs(
                self._root, exclude_dirs=[desktop_data.vault_path()])
            plan = classify_docs.plan_docs(scan)
        except ValueError as e:
            self._toast_msg(str(e))
            return
        if not plan:
            # 用能停住的对话框说清楚，而不是一闪而过的气泡
            box = QMessageBox(self)
            box.setWindowTitle('归类文档')
            box.setIcon(QMessageBox.Information)
            box.setText('桌面上没有找到需要归类的办公文档。')
            box.setInformativeText(
                '只归类 Excel / Word / PPT / PDF / CSV 这几类表格文档。\n'
                '会连同文件夹里的文档一起找。若确实没有，属正常情况。')
            box.exec_()
            return
        summary = classify_docs.plan_summary(plan)
        detail = '\n'.join('· %s：%s' % (
            proj, '、'.join('%s %d 份' % (ym, n) for ym, n in sorted(years.items())))
            for proj, years in sorted(summary.items()))

        # 能停住、能看清的清单窗：逐份列出「文件 → 归到哪」，不再一闪而过
        dlg = QDialog(self)
        dlg.setWindowTitle('归类文档 · 先看清单')
        dlg.setMinimumWidth(560)
        lay = QVBoxLayout(dlg)
        head = QLabel('找到 %d 份办公文档，准备按项目 / 年月收进软件：'
                      % len(plan))
        head.setWordWrap(True)
        lay.addWidget(head)
        lst = QListWidget(dlg)
        for r in plan:
            where = os.path.relpath(os.path.dirname(r['src']), self._root)
            where = '' if where == '.' else where + '\\'
            lst.addItem('%s  →  %s / %s%s' %
                        (r['name'], r['project'], r['ym'], '   （原在：%s）' % where
                         if where else ''))
        lst.setMinimumHeight(240)
        lay.addWidget(lst)
        tip = QLabel('只动上面列出的表格/文档，其余一概不碰。\n'
                     '文件不删除，随时可用「一键还原」放回原位。')
        tip.setWordWrap(True)
        lay.addWidget(tip)
        btns = QDialogButtonBox(dlg)
        btns.setStandardButtons(QDialogButtonBox.Yes | QDialogButtonBox.No)
        btns.button(QDialogButtonBox.Yes).setText('确认归类')
        btns.button(QDialogButtonBox.No).setText('先不归类')
        btns.accepted.connect(dlg.accept)
        btns.rejected.connect(dlg.reject)
        lay.addWidget(btns)
        if dlg.exec_() != QDialog.Accepted:
            return
        self._bg_busy = True
        prog_q = queue.Queue()

        def work():
            return desktop_data.organize_docs(
                plan, on_progress=lambda n, _name: prog_q.put(n))

        def done(status, payload):
            self._bg_busy = False
            if status == 'err':
                self._toast_msg('归类失败：%s' % payload)
                return
            moved, _rows, errs = payload
            with self._items_cache_lock:
                self._items_cache.clear()
            self._render_cache.clear()
            self._refresh_desktop_now()
            self._render()
            msg = '已归好 %d 份文档' % moved
            if errs:
                msg += '，%d 份失败（详见数据目录日志）' % len(errs)
            self._toast_msg(msg)

        self._toast_msg('正在归类 0/%d 份…' % len(plan))
        self._run_bg(work, done, progress_q=prog_q,
                     total=len(plan), label='正在归类')

    def _do_organize(self):
        """一键整理：dry-run → 确认 → 后台线程搬运 → 主线程收尾（可逆）。

        2026-11-09 实测：桌面约 1GB 文件夹，收纳目录却在 E: 盘，shutil.move
        跨盘复制把主线程冻死几十秒。现收纳目录改到桌面同盘（os.rename 瞬时），
        且搬运全在后台线程，界面全程可操作。
        """
        if getattr(self, '_bg_busy', False):
            self._toast_msg('正在处理，请稍候…')
            return
        try:
            plan, _ = desktop_data.organize(self._root, dry_run=True)
        except ValueError as e:
            self._toast_msg(str(e))
            return
        cats = {k: len(v) for k, v in plan.items() if k != '__err__'}
        total = sum(cats.values())
        if total == 0:
            self._toast_msg('桌面上没有需要整理的图标')
            return
        detail = '、'.join('%s %d' % (k, v) for k, v in sorted(cats.items()))
        box = QMessageBox(self)
        box.setWindowTitle('一键整理')
        box.setIcon(QMessageBox.Warning)
        box.setText('将把桌面 %d 个图标收进软件（按类型分类），整理后桌面只剩系统图标。\n\n%s'
                    % (total, detail))
        box.setInformativeText('收纳目录：%s\n文件不删除，可用「一键还原」全部移回原位。'
                               % desktop_data.vault_path())
        box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        box.setDefaultButton(QMessageBox.No)
        if box.exec_() != QMessageBox.Yes:
            return
        # 新一轮整理 = 全部重新纳管，清掉此前「删除」留下的移出管理记录
        try:
            prefs.put('hidden_names', [])
            prefs.put('hidden_paths', [])
            prefs.put('released_fp', {})
        except Exception:
            pass
        self._bg_busy = True
        prog_q = queue.Queue()

        def work():
            return desktop_data.organize(
                self._root, on_progress=lambda n, _name: prog_q.put(n))

        def done(status, payload):
            self._bg_busy = False
            if status == 'err':
                self._toast_msg('整理失败：%s' % payload)
                return
            plan2, moved = payload
            errs = plan2.get('__err__') or []
            with self._items_cache_lock:
                self._items_cache.clear()
            self._render_cache.clear()
            self._refresh_desktop_now()
            self._render()
            msg = '已收进软件 %d 项，桌面已清空' % moved
            if errs:
                msg += '，%d 项失败（详见工具箱数据目录）' % len(errs)
            self._toast_msg(msg)

        self._toast_msg('正在收纳 0/%d 项…' % total)
        self._run_bg(work, done, progress_q=prog_q, total=total, label='正在收纳')

    def _do_auto_classify(self):
        """2026-12-19 小功能：把「当前这个收纳」里明显放错类的图标归到对应分类。

        与「一键整理」（搬桌面文件进保险箱）完全不同：这里只改软件内条目的
        分类归属，不碰实体文件、不碰桌面。铁律：用户手动摆过的（置顶 / 拖过
        顺序）条目一律跳过，绝不覆盖。流程：出计划 → 确认 → 逐条移动（可逆）。

        ★ 只整理当前页（2026-12-19 用户报「文件和收纳名称不匹配」后收紧）：
          全量跨分类扫描会把「工作表 / 开发 / 系统工具」等用户自建收纳里的
          文档和工具一并搬走，等于清空用户手工整理好的分组。右键在哪个收纳
          里点，就只整理哪个收纳，别的一律不动。
        """
        try:
            import auto_classify as ac
        except Exception as e:
            self._toast_msg('自动归类模块未就绪：%s' % e)
            return
        # 只取当前页的图标
        items = []
        try:
            for x in (nn_data.user_items(self.cat, self.tab) or []):
                if isinstance(x, dict):
                    it = dict(x)
                    it['cat'], it['tab'] = self.cat, self.tab
                    items.append(it)
        except Exception as e:
            self._toast_msg('读取图标列表失败：%s' % e)
            return
        if not items:
            self._toast_msg('这个收纳里还没有可归类的图标')
            return
        # 手动摆放保护集：置顶 + 当前页的 drag_order
        # 真实分类表一并交给纯逻辑层：目标标签只能取自这里，绝不凭空新建标签。
        pinned = prefs.get('pinned', []) or []
        drag_orders = {dreord_key(self.cat, self.tab):
                       prefs.get(dreord_key(self.cat, self.tab), []) or []}
        cats = []
        try:
            for c in nn_data.CATS:
                cats.append({'name': c.get('name'),
                             'tabs': [tab if isinstance(tab, str) else tab.get('name')
                                      for tab in (c.get('tabs') or [])]})
        except Exception:
            pass
        moves, skipped = ac.build_plan(items, pinned, drag_orders, cats=cats)
        if not moves:
            self._toast_msg('这个收纳里没有需要归类的图标（其余已手动摆放或已在正确分类）')
            return
        box = QMessageBox(self)
        box.setWindowTitle('自动归类')
        box.setIcon(QMessageBox.Question)
        box.setText(ac.plan_summary(moves, skipped) + '\n\n是否按此计划移动？')
        box.setInformativeText('将移动：' + ac.plan_names(moves) + '\n\n'
                               '只整理当前这个收纳，别的不动；不搬文件、不改桌面。\n'
                               '手动摆放过的图标已自动跳过；移动后仍可用右键「移动到」改回。')
        box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        box.setDefaultButton(QMessageBox.No)
        if box.exec_() != QMessageBox.Yes:
            return
        done_n, fail_n = 0, 0
        for m in moves:
            try:
                nn_data.remove_user_item(m['from_cat'], m['from_tab'], m['path'])
                nn_data.add_user_item(m['to_cat'], m['to_tab'], {
                    'name': m['name'], 'path': m['path'], 'mtime': time.time()})
                done_n += 1
            except Exception:
                fail_n += 1
        with self._items_cache_lock:
            self._items_cache.clear()
        self._render_cache.clear()
        self._items = self._current_items()
        self._render()
        msg = '自动归类完成：已移动 %d 项' % done_n
        if fail_n:
            msg += '，%d 项失败' % fail_n
        self._toast_msg(msg)

    def _do_dedup_view(self):
        """build428 右键「一键去重」：当前页里指向同一对象的重复卡片只留一张。

        「桌面文件」等页会同时扫用户桌面 / 重定向桌面 / 公共桌面 / 收纳库，
        同一个文件可能因路径写法不同、或已登记在 user_items 里而出现两张卡片。

        ★ 只改显示：重复项路径记进 prefs.dedup_hidden，绝不删除/移动文件、
          绝不改写 user_items.json（红线 2）。右键「恢复去重项」可全部还原。
        """
        try:
            items = [it for it in
                     (getattr(self, '_items', None)
                      or self._items_for(self.cat, self.tab))
                     if isinstance(it, dict)]
        except Exception:
            items = []
        keep, dups = desktop_data.dedup_items(items)
        if not dups:
            self._toast_msg('当前页未发现重复项（共 %d 项）' % len(keep))
            return
        preview = '\n'.join('· ' + str(it.get('name') or '') for it in dups[:12])
        if len(dups) > 12:
            preview += '\n… 其余 %d 项' % (len(dups) - 12)
        box = QMessageBox(self)
        box.setWindowTitle('一键去重')
        box.setIcon(QMessageBox.Information)
        box.setText('当前页发现 %d 条重复内容，是否去除重复显示？' % len(dups))
        box.setInformativeText(
            '只隐藏重复卡片，不删除、不移动任何文件；每组保留最先显示的一条。\n'
            '如需还原，右键「恢复去重项」。')
        box.setDetailedText(preview)
        box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        box.setDefaultButton(QMessageBox.Yes)
        if box.exec_() != QMessageBox.Yes:
            return
        old = set(prefs.get('dedup_hidden', []) or [])
        added = 0
        for it in dups:
            p = str(it.get('path') or '')
            if p and p not in old:
                old.add(p)
                added += 1
        if not prefs.put('dedup_hidden', sorted(old)):
            self._toast_msg('去重记录写入失败，未改动任何内容')
            return
        self._do_refresh()          # 清缓存 → 重算 _items → 重绘（隐藏生效）
        self._toast_msg('已去重 %d 项，当前页 %d 项（文件未删除）'
                        % (added, len(self._display_items())))

    def _do_dedup_restore(self):
        """右键「恢复去重项」：清空 dedup_hidden，还原全部被隐藏的重复卡片。"""
        old = list(prefs.get('dedup_hidden', []) or [])
        if not old:
            self._toast_msg('没有被去重隐藏的项')
            return
        if QMessageBox.question(
                self, '恢复去重项',
                '将恢复 %d 条被「一键去重」隐藏的卡片，确定？' % len(old),
                QMessageBox.Yes | QMessageBox.No) != QMessageBox.Yes:
            return
        if not prefs.put('dedup_hidden', []):
            self._toast_msg('写入失败，未改动任何内容')
            return
        self._do_refresh()
        self._toast_msg('已恢复 %d 项' % len(old))

    def _do_dedup(self):
        """去除重复：先预览待移除清单，确认后送回收站（不永久删除）。"""
        try:
            targets = desktop_data.dedup_targets(self._root, keep='oldest')
        except Exception as e:
            self._toast_msg('扫描失败：' + str(e))
            return
        will_remove = [p for _, dups in targets for p in dups]
        if not will_remove:
            self._toast_msg('未发现重复文件')
            return
        preview = '\n'.join('· ' + os.path.basename(p)
                            for p in will_remove[:12])
        if len(will_remove) > 12:
            preview += '\n… 其余 %d 个' % (len(will_remove) - 12)
        box = QMessageBox(self)
        box.setWindowTitle('去除重复')
        box.setIcon(QMessageBox.Warning)
        # 原程序原文：有(%d)条重复数据，是否去除重复记录?
        box.setText('有 %d 条重复数据，是否去除重复记录？'
                    % len(will_remove))
        box.setInformativeText(
            '共 %d 组，将把 %d 个副本送入回收站（保留每组最早的一份）。\n目录：%s'
            % (len(targets), len(will_remove), self._root))
        box.setDetailedText(preview)
        box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        box.setDefaultButton(QMessageBox.No)
        if box.exec_() != QMessageBox.Yes:
            return
        deleted, errs, removed = desktop_data.dedup(self._root, keep='oldest',
                                                    use_trash=True)
        self._selected.clear()
        self._render()
        msg = '已送入回收站 %d 项（可自行还原）' % deleted
        if errs:
            msg += '，%d 项失败' % len(errs)
        self._toast_msg(msg)

    def _do_restore(self):
        if getattr(self, '_bg_busy', False):
            self._toast_msg('正在处理，请稍候…')
            return
        if QMessageBox.question(
                self, '一键还原',
                '将把软件内收纳的桌面图标全部移回原位置，确定？',
                QMessageBox.Yes | QMessageBox.No) != QMessageBox.Yes:
            return
        # 还原 = 桌面回到原状，移出管理记录一并复位
        try:
            prefs.put('hidden_names', [])
            prefs.put('hidden_paths', [])
            prefs.put('released_fp', {})
        except Exception:
            pass
        self._bg_busy = True

        def done(status, payload):
            self._bg_busy = False
            if status == 'err':
                self._toast_msg('还原失败：%s' % payload)
                return
            with self._items_cache_lock:
                self._items_cache.clear()
            self._render_cache.clear()
            self._refresh_desktop_now()
            self._render()
            self._toast_msg('已还原 %d 项' % payload)

        self._toast_msg('正在还原…')
        self._run_bg(lambda: desktop_data.restore(self._root), done,
                     label='正在还原')


_MUTEX_NAME = 'NiuniuReplicaSingletonMutex'
_MUTEX_HANDLE = None


def _focus_existing_replica():
    """单实例守卫：把已在运行的本程序主窗唤回到桌面。

    2026-11-12 修复「缩到托盘后双击桌面图标唤不回」：
      · 首选 __跨进程消息广播__：不靠标题猜窗口，旧实例收到后走自己的
        _show_self()（含 _snap_restore 清收起态 + showNormal + raise + activate），
        能正确处理「托盘 hide」「贴边收起 _snap」两种隐藏态。
      · 兜底仍用 FindWindow + SW_RESTORE（老版本行为），万一旧实例没装
        消息监听器也不至于比原来差。
    """
    try:
        import single_instance
        if single_instance.notify_existing():
            return True
    except Exception:
        pass
    # ---- 兜底：旧 Win32 方式（对普通隐藏窗有效，对 _snap 收起态无能为力）----
    import ctypes
    u = ctypes.windll.user32
    h = u.FindWindowW(None, brand.NAME)
    if not h:
        return False
    u.ShowWindow(h, 9)               # SW_RESTORE
    u.SetForegroundWindow(h)
    return True


def main(qapp=None, boot_splash=None, native_splash=None):
    global _MUTEX_HANDLE
    import ctypes
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.CreateMutexW.restype = ctypes.c_void_p
    _MUTEX_HANDLE = k.CreateMutexW(None, False, _MUTEX_NAME)
    already = ctypes.get_last_error() == 183    # ERROR_ALREADY_EXISTS
    # build283 / 优化清单 P1：互斥体可能因「旧进程未持锁 / 命名差异」漏拦
    # （清单记录过原程序并存两个进程）。补一次窗口级兜底：只有找到确实属于
    # 另一个 YlanDM.exe 的主窗才判为第二实例，避免按标题误伤同名窗口。
    # 任何异常都退回原来的互斥体判定，绝不因兜底失败把正常启动挡掉。
    should_exit = already
    try:
        import single_instance as si
        other = 0 if already else si.find_existing_main_window(brand.NAME)
        should_exit = si.should_exit_as_secondary(already, other)
    except Exception:
        pass
    if should_exit:
        _focus_existing_replica()
        sys.exit(0)
    # 复用已存在的 QApplication（run.py 入口会先建好再 import 本模块）。
    # 自 2026-11-01 起渲染已改为纯主线程（无跨线程信号、无导入顺序陷阱），
    # 无论入口是 run.py 还是直接 `python app.py`，首屏渲染都必定回传主线程，不会白板。
    app = qapp or QApplication.instance() or QApplication(sys.argv)
    # 2026-11-09 用户实测：「偶尔关闭音乐窗口会连主窗口一起关闭」。
    # 根因：主窗「关闭到托盘」只 hide() 不 close()，此时任何子窗（音乐/设置/关于）
    # 都是最后一个可见顶层窗，关掉它就触发 Qt 默认 quitOnLastWindowClosed=True
    # → 整个 app 退出，看起来像「主窗一起被关掉」。关掉自动退出，改为全程显式退出：
    #   · 托盘/主菜单「退出」→ _quit() → app.quit()
    #   · 非托盘模式点主窗 X → closeEvent 的 ev.accept() 分支 → app.quit()
    # 这样任何子窗关闭都不会连累主窗，也不会留下「无窗口的僵尸进程」。
    app.setQuitOnLastWindowClosed(False)

    # build157：本机团队服务随主窗启动（用户要求「不用再手动开黑窗口」）。
    # daemon 线程、端口占用自动让位、offscreen 回归跳过——失败绝不影响主窗启动。
    try:
        local_team_service.start_if_possible()
    except Exception:
        pass

    # build117：原程序退出 trace —— 只 enable，不包裹任何 Qt 方法。
    # 教训：build117 曾把 win.hide/close 换成 Python 包装函数，PyQt 对实例方法
    # 重绑定极敏感，可能本身就是 t+12s 退出的元凶。改用纯埋点（退出路径手动
    # 打点），零运行时行为改变，避免"加日志反而搞崩"。
    try:
        import quit_trace
        if os.environ.get('YLAN_NO_TRACE') != '1':
            quit_trace.enable()
            quit_trace.log('BOOT main 入口（窗口尚未构造）')
    except Exception:
        pass
    win = MainWindow()
    try:
        import quit_trace
        if quit_trace._ENABLED:
            quit_trace.log('BOOT MainWindow 构造完成')
    except Exception:
        pass
    # ★ 2026-11-12 单实例唤回：装原生消息监听器。缩到托盘/贴边收起后，
    #   再次双击桌面图标触发的新实例会广播 WM_APP，本实例收到后走
    #   win._show_self() 完整唤回（清 _snap 态 + 显示 + 激活）。
    try:
        import single_instance
        _restore_listener = single_instance.RestoreListener(win, app)
        _restore_listener.install()
        win._restore_listener = _restore_listener   # 保活，防止被 GC
    except Exception:
        pass
    # 任务栏/标题栏图标：正式亚蓝 logo（孔雀，assets_real/footer_peacock.png），缺失回退 about.png
    ico = None
    for cand in (os.path.join(HERE, 'assets_real', 'footer_peacock.png'),
                 os.path.join(HERE, 'real_skin', 'about.png')):
        if os.path.exists(cand):
            ico = cand
            break
    if ico:
        app.setWindowIcon(QIcon(ico))
        win.setWindowIcon(QIcon(ico))
    # 2026-11-04 需求：启动默认在桌面（主屏可用区域，排除任务栏）居中。
    # 之前固定 move(400,200)，换分辨率/多屏时位置随意。
    try:
        _scr = app.primaryScreen() or (app.screens() or [None])[0]
        _g = _scr.availableGeometry() if _scr is not None else None
        if _g is not None and _g.width() > 0 and _g.height() > 0:
            win.move(_g.left() + (_g.width() - win.width()) // 2,
                     _g.top() + (_g.height() - win.height()) // 2)
        else:
            win.move(400, 200)
    except Exception:
        win.move(400, 200)
    # ★ 2026-12-07 用户「启动时那个默认又出现了」：首帧缓存存的是主窗底图整帧，
    #   便签面板是 Qt 子控件、不进整帧 —— 不恢复的话首屏永远是「软件分类」默认态，
    #   得等用户点「签」才出面板。这里在 show() 之前按上次状态把面板摆好，
    #   窗口第一次绘制就是用户上次的界面。env YLAN_NOTES_RESTORE=0 可关。
    try:
        win._restore_notes_inline()
    except Exception:
        pass
    win.show()
    try:
        import quit_trace
        if quit_trace._ENABLED:
            quit_trace.log('BOOT win.show 完成（窗口已上屏）')
    except Exception:
        pass
    # ★ 2026-11-06 启动提速：主窗已上屏，立刻摘掉 run.py 的极轻量首屏闪窗。
    #   先 processEvents 让真窗完成第一次绘制，再 hide，中间不留白帧。
    # ★ 2026-11-11：原生 ctypes 启动窗同理，真窗首帧画完再关，画面无缝衔接。
    if boot_splash is not None:
        try:
            app.processEvents()
            boot_splash.hide()
            boot_splash.deleteLater()
        except Exception:
            pass
    if native_splash is not None:
        try:
            if boot_splash is None:
                app.processEvents()   # 没有 QLabel splash 时也要让真窗先画首帧
            from native_splash import close as _ns_close
            _ns_close(native_splash)
        except Exception:
            pass
        # 兜底：万一上面的 processEvents 没触发真窗首帧，事件循环第一帧再关一次，
        # 保证原生窗不会残留遮挡主窗（close 内部幂等）。
        try:
            def _late_close_ns(_ns=native_splash):
                try:
                    from native_splash import close as _ns_close2
                    _ns_close2(_ns)
                except Exception:
                    pass
            QTimer.singleShot(120, _late_close_ns)
        except Exception:
            pass
    # ★ 第 41 轮：_preload_music 会在主线程构造含 Chromium 的隐藏窗口
    #   （实测 2~4s 冻结），原来 20s 一到就冻，正是「启动后过一会儿突然卡」。
    #   探网改后台线程 40s 后做；窗口构造只在「90s 后 + 用户 20s 无操作」
    #   的空闲时段做，用户一有操作就再顺延，绝不打断正在用的界面。
    win._last_user_t = time.time()
    # ★ build256：输入法接收器（首个 QLineEdit，原程序冷盘实测 1.1~4s 的
    #   Windows TSF 初始化）已从 MainWindow 构造里摘出。窗口上屏后不立刻补，
    #   等用户空闲 3s 再静默建好；用户一有操作就顺延，绝不打断正在用的界面。
    #   若用户在预热前直接点搜索框，_focus_search_edit() 会即时补建，
    #   中文组字/候选窗功能完全不变。
    def _warm_search_edit():
        try:
            if time.time() - getattr(win, '_last_user_t', 0.0) < 3.0:
                QTimer.singleShot(2000, _warm_search_edit)
                return
            win._ensure_search_edit()
        except Exception:
            pass
    QTimer.singleShot(6000, _warm_search_edit)
    # ★ build258：旧版落盘的首帧 PNG 里没有会员卡片。等启动期彻底过去（8s）
    #   再异步把当前卡片补进已有 last_frame*.png，下一次双击时启动闪窗第一眼
    #   就是完整画面。纯后台 PIL 合成，不占窗口出现路径、不改缓存 key。
    QTimer.singleShot(8000, win._patch_boot_frame_badge)
    QTimer.singleShot(40000, win._preload_music_probe)

    def _idle_preload_music():
        try:
            if time.time() - getattr(win, '_last_user_t', 0.0) < 20:
                QTimer.singleShot(30000, _idle_preload_music)
                return
            win._preload_music()
        except Exception:
            pass
    QTimer.singleShot(90000, _idle_preload_music)
    # 后台预提取桌面全部图标（磁盘缓存冷启动时切页不再各卡 0.3~1.6s）。
    # import icon_util 本身要 ~0.11s，放到事件循环之后，不占「窗口出现」路径。
    def _kick_icon_preload():
        try:
            import icon_util
            icon_util.preload_roots(desktop_data.desktop_roots())
        except Exception:
            pass
    # ★ build255：从 4s 挪到 12s。import icon_util(~0.11s) + 后台提图标
    #   原与 4s 索引重建、2.5s 更新检查挤在同一拍；错峰后启动前 10s 安静。
    QTimer.singleShot(12000, _kick_icon_preload)
    sys.exit(app.exec_())


if __name__ == '__main__':
    # 直接 `python app.py` 也可正常运行；渲染为纯主线程，不存在跨线程信号失效问题。
    main()
