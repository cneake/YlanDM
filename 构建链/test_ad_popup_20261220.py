# -*- coding: utf-8 -*-
"""广告弹窗工具本地验收（2026-12-20）。

只测 ad_popup 纯逻辑层：注入假枚举器/关闭器，不枚举真实窗口、不关任何
系统窗口、不联网、不写真机数据。同时静态核对 app.py 的接入点
（卡片 / 动作绑定 / 面板方法 / 二次确认 / 温和关闭），确保源码层接线完整。
"""
import os
import sys
import ast

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, '源码补丁'))

import ad_popup as ad

PASS = FAIL = 0


def check(name, cond, extra=''):
    global PASS, FAIL
    if cond:
        PASS += 1
        print('PASS', name)
    else:
        FAIL += 1
        print('FAIL', name, extra)


# ---- 1. display_label 格式与转义 ----
check('标签含程序名', '[WeGame.exe]' in ad.display_label('活动中心', 'WeGame.exe'))
check('标签含标题', '活动中心' in ad.display_label('活动中心', 'WeGame.exe'))
check('无进程名用未知程序', '未知程序' in ad.display_label('某窗口', ''))
check('换行被抹平', '\n' not in ad.display_label('a\nb', 'p.exe'))
long_t = '很长' * 100
check('超长标题截断', '…' in ad.display_label(long_t, 'p.exe', max_title=20))
check('截断不超上限', len(ad.display_label(long_t, 'p.exe', max_title=20)) <= 20 + 20)

# ---- 2. dedupe 按 hwnd 去重、保序 ----
rows = [(1, 'A', 10, 'a.exe'), (2, 'B', 11, 'b.exe'), (1, 'A2', 10, 'a.exe')]
d = ad.dedupe(rows)
check('去重后条数', len(d) == 2, 'got=%d' % len(d))
check('去重保留首次', d[0][1] == 'A')
check('去重保持顺序', [x[0] for x in d] == [1, 2])

# ---- 3. close_windows 注入关闭器：成功/失败分流 ----
closed = []


def closer_ok(h):
    closed.append(h)
    return True


def closer_flaky(h):
    if h == 2:
        return False
    closed.append(h)
    return True


def closer_raises(h):
    if h == 3:
        raise RuntimeError('boom')
    closed.append(h)
    return True


ok, bad = ad.close_windows([1, 2, 3], closer_ok)
check('全成功：成功3', ok == [1, 2, 3], 'ok=%r' % ok)
check('全成功：失败0', bad == [])
check('全成功：确实都关了', closed == [1, 2, 3])

closed = []
ok, bad = ad.close_windows([1, 2, 3], closer_flaky)
check('有失败：成功2', ok == [1, 3], 'ok=%r' % ok)
check('有失败：失败1', bad == [2], 'bad=%r' % bad)

closed = []
ok, bad = ad.close_windows([1, 2, 3], closer_raises)
check('抛异常也算失败分流', ok == [1, 2] and bad == [3], 'ok=%r bad=%r' % (ok, bad))

# ---- 4. WM_CLOSE 常量：温和关闭，不是杀进程 ----
check('WM_CLOSE 值正确', ad.WM_CLOSE == 0x0010)
check('模块无 TerminateProcess', 'TerminateProcess' not in open(
    os.path.join(ROOT, '源码补丁', 'ad_popup.py'), encoding='utf-8').read())
check('模块无 taskkill', 'taskkill' not in open(
    os.path.join(ROOT, '源码补丁', 'ad_popup.py'), encoding='utf-8').read())

# ---- 5. 默认枚举器排除自身进程 ----
me = os.getpid()
src = open(os.path.join(ROOT, '源码补丁', 'ad_popup.py'), encoding='utf-8').read()
check('枚举器排除自身 pid', 'pid.value == me' in src)
check('枚举器过滤不可见窗', 'IsWindowVisible' in src)
check('枚举器过滤空标题', 'GetWindowTextLengthW' in src and 'if n < 2' in src)

# ---- 6. 纯逻辑层零 Qt 依赖 ----
check('模块不 import PyQt5', 'PyQt5' not in src)

# ---- 6b. 广告弹窗候选筛选（2026-12-20 18:30：只列广告窗，不列正常窗口）----
check('有 is_ad_candidate 函数', hasattr(ad, 'is_ad_candidate'))
check('有 filter_candidates 函数', hasattr(ad, 'filter_candidates'))
# 广告窗口：标题含推广词 → 候选
check('活动弹窗被列为候选', ad.is_ad_candidate('活动中心', 'WeGame.exe'))
check('红包弹窗被列为候选', ad.is_ad_candidate('限时红包领取', 'SomeSoft.exe'))
check('恭喜中奖被列为候选', ad.is_ad_candidate('恭喜您中奖了', 'adpop.exe'))
check('广告组件进程被列为候选', ad.is_ad_candidate('', 'promo_service.exe'))
# 正常窗口：无推广词 → 不列
check('普通文档窗不列', not ad.is_ad_candidate('无标题文档 - 记事本', 'notepad.exe'))
check('空白标题不列', not ad.is_ad_candidate('', 'explorer.exe'))
# 正常程序下的网页/聊天：弱词不列（如浏览器里自己开的活动页标题）
check('浏览器弱活动词不列', not ad.is_ad_candidate('双十一活动页', 'chrome.exe'))
# 正常程序下含强广告词（网页广告弹窗）→ 保留
check('浏览器强领取词保留', ad.is_ad_candidate('点击领取红包', 'chrome.exe'))
check('微信强中奖词保留', ad.is_ad_candidate('恭喜您中奖', 'wechat.exe'))
# 注入自定义词表（证明可测、不写死）
check('注入词表生效', ad.is_ad_candidate('限时特卖会', 'x.exe',
                                     title_hints=['特卖']))
check('注入正常进程表生效', not ad.is_ad_candidate('会员活动中心', 'mysafe.exe',
                                             normal_hints=['mysafe']))
# filter_candidates 保序、只留候选
frows = [
    (1, '活动中心', 10, 'WeGame.exe'),     # 候选
    (2, '普通网页', 11, 'chrome.exe'),      # 排除
    (3, '限时红包', 12, 'soft.exe'),        # 候选
    (4, '记事本', 13, 'notepad.exe'),       # 排除
]
fc = ad.filter_candidates(frows)
check('筛选后只留2个候选', [r[0] for r in fc] == [1, 3], 'got=%r' % [r[0] for r in fc])
check('筛选保序', fc[0][0] < fc[1][0])
check('筛选不改原始行', len(frows) == 4)

# ---- 7. 静态核对 app.py 接入点 ----
app_src = open(os.path.join(ROOT, '源码补丁', 'app.py'), encoding='utf-8').read()
check('app 已 import ad_popup', 'import ad_popup' in app_src)
check('工具箱卡片已加', "('广告弹窗'" in app_src and "'adpop'" in app_src)
check('动作已绑定', "panel._actions['adpop'] = self._open_ad_popup" in app_src)
check('面板方法存在', 'def _open_ad_popup(self):' in app_src)
check('默认不勾选', 'setCheckState(Qt.Unchecked)' in app_src)
check('有二次确认', '确定关闭选中的 %d 个窗口' in app_src)
check('确认可取消', 'QMessageBox.Yes | QMessageBox.No' in app_src)
# 2026-12-20 17:40 UI 修复断言（截图：列表挤成一条 + 模态挡主窗）
check('列表已加入布局(lay.addWidget)', 'lay.addWidget(lst' in app_src)
check('非模态show(不exec_)', 'dlg.show()' in app_src and 'dlg.exec_()' not in app_src.split('def _open_ad_popup(self):')[1].split('def _sync_guard_watch')[0])
check('非模态窗口保活引用', 'self._ad_popup_dlg = dlg' in app_src)
check('重复打开拉回前台', 'old.raise_()' in app_src and 'old.activateWindow()' in app_src)
check('关闭后刷新列表', app_src.split('def do_close():')[1].split('btns = QDialogButtonBox')[0].count('fill()') >= 1)
check('枚举回调保活', '_ENUM_CB = _cb' in src and '_ENUM_CB = None' in src)
check('枚举API补全restype', 'EnumWindows.restype' in src and 'IsWindowVisible.restype' in src)
check('只关勾选的', 'checkState() == Qt.Checked' in app_src)
check('走温和关闭出口', 'ad_popup.close_windows(picked)' in app_src)
# 018:30 筛选接入断言
check('app用filter_candidates筛选', 'ad_popup.filter_candidates(all_wins)' in app_src)
check('区分无广告窗与无窗口', '没发现可疑广告弹窗' in app_src and '当前没有可列出的窗口' in app_src)
check('显示扫描/筛出统计', '已扫描 %d 个窗口' in app_src and '筛出 %d 个可疑广告弹窗' in app_src)
check('不自动扫描（无定时器）',
      'ad_popup' not in app_src.split('def _open_ad_popup(self):')[1].split('def _sync_guard_watch')[0]
      or 'QTimer' not in app_src.split('def _open_ad_popup(self):')[1].split('def _sync_guard_watch')[0])

# app.py 语法可解析
try:
    ast.parse(app_src)
    check('app.py 语法 OK', True)
except SyntaxError as e:
    check('app.py 语法 OK', False, str(e))

# ---- 8. changelog 一致 ----
sys.modules.pop('changelog', None)
import changelog
h = changelog.HISTORY[0]
check('版本仍 1.3.25（未升号）', h['version'] == '1.3.25')
check('日志含广告弹窗说明', any('广告弹窗' in x for x in h['items']))

print('\nRESULT: %d PASS, %d FAIL' % (PASS, FAIL))
sys.exit(0 if FAIL == 0 else 1)
