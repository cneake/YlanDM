# -*- coding: utf-8 -*-
"""亚蓝消息（本地版）

原程序是联网消息窗；本机没有服务端，历史实现弹出的是「暂无新消息」的原生
消息框——既割裂又什么都做不了。这里给一个真正的消息中心：
更新说明 / 使用提示 / 常见问题，已读状态持久化，并能直接跳去检查更新或反馈。

★ 2026-12-16（1.3.23）：消息中心新增「全部逐版更新日志」——
  由 changelog.HISTORY（唯一真源）生成，每个已发布版本一条，
  与「检查更新」窗口同一份数据，不再只显示最近几版。
★ 2026-12-20：云端发布了比本机更新的版本时，消息中心也要能看到那一版的
  更新日志。数据源改用 maintenance.check_update() 合并后的 changelog
  （云端全量 + 本地 HISTORY 补齐，与「检查更新」窗同源）：新版本那条标题
  标「有新版本」，正文先说清改了什么并给出更新入口，让用户看完再决定。
  只读缓存/本地清单，不联网、不弹窗；云端清单未通过校验则回退本地 HISTORY。
"""
import html as _html
import json
import os
import time

from PyQt5.QtWidgets import QListWidget, QListWidgetItem, QTextBrowser
from PyQt5.QtCore import Qt

import brand
import changelog
import maintenance
import message_source
import skinui

MSG_FILE = brand.user_path('_settings', 'messages.json')


def _esc(s):
    return _html.escape(str(s if s is not None else ''), quote=True)


def _ver_tuple(v):
    """把 1.3.25 这类版本号转成可比较的数字元组（纯函数，不依赖其他模块）。"""
    out = []
    for part in str(v or '').replace('-', '.').split('.'):
        try:
            out.append(int(part))
        except ValueError:
            out.append(0)
    return tuple(out)


def _history_messages():
    """全部逐版更新日志，每版一条（最新在前）。

    数据源与「检查更新」窗口同源：maintenance.check_update() 合并后的
    changelog（云端清单全量 + 本地 changelog.HISTORY 补齐）。云端有比本机
    更新的版本时，那条标题标「有新版本」、正文先讲清这一版改了什么并给出
    更新入口，让用户看完再决定要不要更新；它作为未读消息出现，消息红点/
    角标会自动亮起。只读 30 分钟缓存或本地清单，绝不联网、绝不弹窗；
    云端清单未通过校验或取不到时回退本地 HISTORY，行为与旧版一致。

    id 带 log- 前缀，沿用现有已读持久化机制，不改动任何布局与按钮。
    """
    try:
        res = maintenance.check_update()
        hist = res.get('changelog') if res.get('verified') else None
    except Exception:
        hist = None
    if not isinstance(hist, list) or not hist:
        hist = list(changelog.HISTORY)

    local_v = str(brand.APP_VERSION)
    out = []
    for it in hist:
        if not isinstance(it, dict):
            continue
        v, d = _esc(it.get('version')), _esc(it.get('date'))
        is_new = _ver_tuple(it.get('version')) > _ver_tuple(local_v)
        body = ['<h3>版本 %s · %s</h3>' % (v, d)]
        if is_new:
            body.append(
                '<p><b>云端已发布新版本 %s（你当前是 %s）。</b>'
                '下面列的是这一版改了什么，看完再决定要不要更新；'
                '想更新就点主菜单「检查更新」→「下载更新」。</p>'
                % (v, _esc(local_v)))
        if it.get('summary'):
            body.append('<p><b>%s</b></p>' % _esc(it.get('summary')))
        items = it.get('items')
        if isinstance(items, list) and items:
            body.append('<ul>' + ''.join('<li>%s</li>' % _esc(x)
                                         for x in items) + '</ul>')
        out.append({
            'id': 'log-%s' % it.get('version'),
            'title': '更新日志 · %s（%s）%s'
                     % (v, d, '· 有新版本' if is_new else ''),
            'time': d,
            'body': ''.join(body),
        })
    return out


def _default_messages():
    # 更新日志置顶（最新在前），其后是原有的运营消息与使用提示。
    return _history_messages() + [
        {'id': 'v%s' % brand.APP_VERSION,
         'title': '%s %s 已更新：按钮功能修复' % (brand.NAME, brand.APP_VERSION),
         'time': brand.APP_BUILD,
         'body': (
             '<h3>这一版修的是「点了不对」的按钮</h3>'
             '<ul>'
             '<li><b>清理图标</b>：原来接到「去除重复」，现在是真的失效图标清理'
             '（仅定位 / 直接删除 / 自动匹配）。</li>'
             '<li><b>导入配置</b>：原来是启动别的软件的导入程序，现在改为本软件'
             '的 .zip 备份包导入导出，导入前自动备份。</li>'
             '<li><b>检查更新</b>：不再启动外部升级程序，改为本地版本自检。</li>'
             '<li><b>导入桌面</b>：从「弹一句提示」改为真的把桌面条目登记进当前分类。</li>'
             '<li><b>帮助</b>：不再跳浏览器，改为本地帮助窗（界面速查 / 快捷键 / FAQ）。</li>'
             '<li><b>消息</b>：从原生提示框改为本地消息中心。</li>'
             '<li><b>设置中心</b>：打开方式、关闭到托盘、开机自启、自动检测桌面更新、'
             '查看类型等开关现在会真正生效。</li>'
             '<li><b>立即锁屏</b>：改为真的盖全屏遮罩（设了密码要输密码）。</li>'
             '<li><b>移动到顶部</b>：只改显示顺序，不再去改文件的修改时间。</li>'
             '<li><b>复制</b>：复制图标记录，不再往桌面写「- 副本」实体文件。</li>'
             '<li><b>设置快捷访问按钮</b>：写入配置，重启后仍保留。</li>'
             '</ul>')},
        {'id': 'tip-import',
         'title': '使用提示：让内容区有东西可点',
         'time': brand.APP_BUILD,
         'body': (
             '<p>内容区是软件自己的清单，不是直接铺系统桌面。两条路填充：</p>'
             '<ul><li>主菜单 →「导入桌面」：一次性把桌面上的文件与文件夹登记进来；</li>'
             '<li>把文件 / 文件夹直接拖进窗口：只登记到当前分类，不动原文件。</li></ul>'
             '<p>有内容之后，右键的排序、全选、放入回收站才会有效果。</p>')},
        {'id': 'tip-clean',
         'title': '使用提示：清理图标不会删你的文件',
         'time': brand.APP_BUILD,
         'body': (
             '<p>「清理图标」里的「直接删除」只删除<b>清单记录</b>，'
             '不会删除硬盘上的任何文件；「自动匹配」会按名称在开始菜单与 '
             'Program Files 里找回同名程序。</p>')},
    ]


def _load():
    try:
        with open(MSG_FILE, encoding='utf-8') as fp:
            d = json.load(fp)
        if not isinstance(d, dict):
            d = {}
    except Exception:
        d = {}
    d.setdefault('read', [])
    return d


def _save(d):
    """写盘并返回是否成功（build109：不再静默失败、不再假报「已标为已读」）。"""
    try:
        os.makedirs(os.path.dirname(MSG_FILE), exist_ok=True)
        with open(MSG_FILE, 'w', encoding='utf-8') as fp:
            json.dump(d, fp, ensure_ascii=False, indent=1)
        return True
    except Exception:
        return False


def messages():
    """返回消息列表，每条带 read 标记（新的在前）。"""
    st = _load()
    read = set(st.get('read') or [])
    out = []
    for m in _default_messages():
        d = dict(m)
        d['read'] = m['id'] in read
        out.append(d)
    return out


def unread_count():
    return sum(1 for m in messages() if not m['read'])


def mark_read(mid=None):
    """标记单条 / 全部已读。"""
    st = _load()
    read = set(st.get('read') or [])
    if mid is None:
        read |= {m['id'] for m in _default_messages()}
    else:
        read.add(mid)
    st['read'] = sorted(read)
    return _save(st)


class MessageWindow(skinui.SkinnedWindow):
    W, H = 500, 360

    def __init__(self, main=None):
        super().__init__('亚蓝消息', self.W, self.H, main=main)
        x, y, w, h = self.body_rect()
        self._list = QListWidget(self)
        self._list.setGeometry(x + 8, y + 8, 210, h - 52)
        self._list.setStyleSheet(skinui.LIST_CSS)
        self._text = QTextBrowser(self)
        self._text.setGeometry(x + 226, y + 8, w - 234, h - 52)
        self._text.setStyleSheet(skinui.TEXT_CSS)
        self._list.currentRowChanged.connect(self._on_pick)

        by = y + h - 38
        self.add_button(self, '全部已读', x + 8, by, 78, 22, self._read_all)
        self._btn_check = self.add_button(self, '检查更新', x + 92, by, 78, 22, self._check)
        self._btn_feedback = self.add_button(self, '意见反馈', x + 176, by, 78, 22, self._feedback)
        self.add_button(self, '关闭', x + w - 78, by, 70, 22, self.close)
        self.reload()

    # ---------- 数据 ----------
    def reload(self):
        # ★ 2026-11-18：消息源可插拔。免费档走本地运营消息（行为不变）；
        #   企业档走团队服务公告，拉不到如实显示，不回退免费文案；也只换数据源与
        #   按钮显隐，面板几何/绘制命中一个像素都不动。
        self._kind, self._msgs, self._err = message_source.load()
        enterprise = (self._kind == message_source.TEAM)
        self._btn_check.setVisible(not enterprise)
        self._btn_feedback.setVisible(not enterprise)
        self._list.clear()
        for m in self._msgs:
            it = QListWidgetItem(('● ' if not m['read'] else '   ') + m['title'])
            it.setData(Qt.UserRole, m['id'])
            self._list.addItem(it)
        if self._msgs:
            self._list.setCurrentRow(0)
            self._show(0)
        elif self._err:
            # 企业档拉取失败：如实提示，绝不混进亚蓝免费消息。
            self._text.setHtml(
                '<p style="font-family:宋体;color:#a33">暂未获取到企业通知</p>'
                '<p style="font-family:宋体;color:#778">%s</p>'
                % self._err.replace('<', '&lt;').replace('>', '&gt;'))
        else:
            self._text.setHtml('<p style="font-family:宋体">暂无消息</p>')

    def _show(self, row):
        if not (0 <= row < len(getattr(self, '_msgs', []))):
            return
        m = self._msgs[row]
        self._text.setHtml(
            '<body style="font-family:宋体;font-size:12px">'
            '<h3>%s</h3><p style="color:#557">%s</p>%s</body>'
            % (m['title'], m['time'], m['body']))
        if not m['read']:
            message_source.mark_read(m['id'])
            self._msgs[row]['read'] = True
            it = self._list.item(row)
            if it is not None:
                it.setText('   ' + m['title'])

    def _on_pick(self, row):
        self._show(row)

    # ---------- 按钮 ----------
    def _read_all(self):
        ok = message_source.mark_read(None)
        self.reload()
        self.toast('全部消息已标为已读' if ok
                   else '标记已读失败：消息状态未能保存')

    def _check(self):
        res = maintenance.check_update()
        if res['has_new']:
            self.toast('发现新版本 %s（当前 %s）' % (res['latest'], res['local']))
        else:
            self.toast('当前已是最新版本 %s（%s 自检）'
                       % (res['local'], '离线' if res['offline'] else '在线'))

    def _feedback(self):
        if self._main is not None:
            self._main._open_feedback()
            self.close()
