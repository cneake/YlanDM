# -*- coding: utf-8 -*-
"""消息源可插拔：按账号形态切数据源，不混源、不改布局几何。

用户 2026-11-18 定调：测试期连托管服务，正式交付回归本地一套。
本模块只负责「给消息窗喂什么数据」：

  · 未连企业团队服务（默认）—— 走现有 message_window，免费运营消息一律不动；
  · 已连企业团队服务 —— 拉服务端公告，标题/正文/时间/已读都来自服务端；
  · 企业公告拉不到 —— 如实返回「暂未获取到企业通知」，**绝不回退**成免费消息。

这样企业员工不会看到亚蓝自己的运营内容，又不改任何面板布局（绘制/命中同源）。
"""
import team_client

FREE = 'free'
TEAM = 'team'


def mode():
    """当前消息源：连接了团队服务就走企业公告，否则免费本地消息。"""
    return TEAM if team_client.connected() else FREE


def load():
    """返回 (kind, items, error)。

    kind  : FREE / TEAM
    items : [{id, title, time, body, read}, ...]，统一结构喂给消息窗
    error : TEAM 且拉取失败时的原因文字；FREE 恒为 ''
    """
    if mode() == FREE:
        import message_window
        return FREE, message_window.messages(), ''

    ok, res = team_client.announcements()
    if not ok:
        return TEAM, [], (res.get('error') or '暂未获取到企业通知')

    items = []
    for a in res.get('announcements', []):
        body = str(a.get('body', '') or '')
        # 服务端存的是纯文本，做最基本的 HTML 转义，避免正文里的尖括号破坏 QTextBrowser。
        body = body.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
        body = body.replace('\n', '<br/>')
        items.append({
            'id': 'ann-%s' % a.get('id'),
            'title': str(a.get('title', '') or ''),
            'time': str(a.get('created_at', '') or ''),
            'body': '<p>%s</p>' % body,
            'read': bool(a.get('is_read')),
        })
    return TEAM, items, ''


def mark_read(mid=None):
    """按源标已读；企业档上报服务端，免费档照旧写本地。返回是否成功。"""
    if mode() == FREE:
        import message_window
        return message_window.mark_read(mid)

    if mid is not None and str(mid).startswith('ann-'):
        try:
            ann_id = int(str(mid)[4:])
        except ValueError:
            return False
        ok, _ = team_client.mark_read(ann_id)
        return ok
    # 「全部已读」：逐条上报，任一条失败即返回 False（不谎报成功）。
    _kind, items, err = load()
    if err:
        return False
    ok = True
    for it in items:
        if not it.get('read'):
            try:
                one, _ = team_client.mark_read(int(str(it['id'])[4:]))
                ok = ok and one
            except (ValueError, KeyError):
                ok = False
    return ok
