# -*- coding: utf-8 -*-
"""云音乐音源：只有一件事——用户填了就用用户的，没填就用默认。

云音乐本质就是打开一个网页。打不开/白板/歌放不了，多半是这个网址（音源）
失效了，不是程序坏了，所以不做检测、不重试、不记日志、不弹自检窗：
在设置中心填一个能用的音乐网址、重启软件即可。
"""
import brand
import prefs

KEY = 'music_source'
DEFAULT = 'https://www.freesound.cn/?ref=pidoutv.com'


def current():
    """当前生效的音源网址。"""
    try:
        v = prefs.get(KEY, '') or ''
    except Exception:
        v = ''
    return str(v).strip() or DEFAULT


def is_valid(url):
    u = str(url or '').strip()
    return u.startswith('http://') or u.startswith('https://')


def set_source(url):
    """填入音源（留空 = 恢复默认）。返回 (是否成功, 一句话提示)。"""
    u = str(url or '').strip()
    if u and not is_valid(u):
        return False, '音源要填 http:// 或 https:// 开头的网址'
    prefs.put(KEY, u)
    brand.SITE_MUSIC = u or DEFAULT
    return True, ('已恢复默认音源，重启软件后生效' if not u
                  else '音源已换好，重启软件后生效')


def apply():
    """启动时把用户音源同步给 brand。

    fs_proxy 是 music_window 构造时才惰性导入的，程序启动到这里还没导入，
    所以此刻覆盖 brand.SITE_MUSIC 一定能在代理启动时生效。
    """
    try:
        brand.SITE_MUSIC = current()
    except Exception:
        pass
