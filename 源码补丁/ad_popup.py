# -*- coding: utf-8 -*-
"""广告弹窗管理 —— 纯逻辑层（零 Qt 依赖，可独立测试）。

2026-12-20 用户拍板的设计原则：
  · 只列出当前可见窗口、用户自己勾选关，绝不自动判断「哪个是广告」；
  · 温和关闭（WM_CLOSE），不杀进程、不碰文件、不常驻后台、不自动扫描；
  · 排除程序自身窗口，避免把自己关掉；无标题 / 不可见窗口不列。

真实实现走 Windows API；测试时注入 enumerator / closer 即可脱离系统运行。
"""
import os

WM_CLOSE = 0x0010
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000

_me_pid = None


def _my_pid():
    global _me_pid
    if _me_pid is None:
        _me_pid = os.getpid()
    return _me_pid


def _proc_name(pid):
    """进程名（如 WeGame.exe）；取不到返回空串，绝不抛异常。"""
    try:
        import ctypes
        from ctypes import wintypes as wt
        k = ctypes.windll.kernel32
        k.OpenProcess.restype = wt.HANDLE
        k.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
        h = k.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not h:
            return ''
        try:
            size = wt.DWORD(260)
            buf = ctypes.create_unicode_buffer(260)
            ok = k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size))
            return os.path.basename(buf.value) if ok else ''
        finally:
            k.CloseHandle(h)
    except Exception:
        return ''


def default_enumerator():
    """列出可见、有标题的顶层窗口。

    返回 [(hwnd:int, title:str, pid:int, proc_name:str), ...]；
    排除自身进程、空标题、无标题栏窗口；系统 API 不可用时返回 []。
    """
    try:
        import ctypes
        from ctypes import wintypes as wt
        u = ctypes.windll.user32
        u.IsWindowVisible.argtypes = [wt.HWND]
        u.IsWindowVisible.restype = wt.BOOL
        u.GetWindowTextLengthW.argtypes = [wt.HWND]
        u.GetWindowTextLengthW.restype = ctypes.c_int
        u.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
        u.GetWindowTextW.restype = ctypes.c_int
        u.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
        u.GetWindowThreadProcessId.restype = wt.DWORD
        u.EnumWindows.argtypes = [ctypes.c_void_p, wt.LPARAM]
        u.EnumWindows.restype = wt.BOOL
        out = []
        me = _my_pid()

        @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
        def _cb(hwnd, _lp):
            try:
                if not u.IsWindowVisible(hwnd):
                    return True
                n = u.GetWindowTextLengthW(hwnd)
                if n < 2:                       # 无标题 / 单字，多为系统内部窗
                    return True
                buf = ctypes.create_unicode_buffer(n + 1)
                u.GetWindowTextW(hwnd, buf, n + 1)
                title = buf.value.strip()
                if not title:
                    return True
                pid = wt.DWORD()
                u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                if not pid.value or pid.value == me:   # 排除自身，避免自杀
                    return True
                out.append((int(hwnd), title, int(pid.value),
                            _proc_name(pid.value)))
            except Exception:
                pass
            return True

        # 回调必须保活到 EnumWindows 返回，否则可能被 GC 导致枚举静默返回空
        global _ENUM_CB
        _ENUM_CB = _cb
        u.EnumWindows(_cb, 0)
        return out
    except Exception:
        return []


_ENUM_CB = None   # EnumWindows 回调保活引用


def default_closer(hwnd):
    """温和关闭单个窗口：投递 WM_CLOSE，给程序保存机会；返回是否投递成功。"""
    try:
        import ctypes
        from ctypes import wintypes as wt
        u = ctypes.windll.user32
        u.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
        u.PostMessageW.restype = wt.BOOL
        return bool(u.PostMessageW(wt.HWND(int(hwnd)), WM_CLOSE, 0, 0))
    except Exception:
        return False


def close_windows(handles, closer=None):
    """逐个温和关闭；返回 (成功列表, 失败列表)。绝不杀进程、不重试、不等待。"""
    fn = closer or default_closer
    ok, bad = [], []
    for h in handles:
        try:
            (ok if fn(h) else bad).append(h)
        except Exception:
            bad.append(h)
    return ok, bad


def display_label(title, proc_name, max_title=42):
    """清单里一行的显示文字：程序名 + 窗口标题（过长截断）。"""
    t = str(title or '').replace('\n', ' ').replace('\r', ' ')
    if len(t) > max_title:
        t = t[:max_title - 1] + '…'
    p = str(proc_name or '') or '未知程序'
    return '[%s]  %s' % (p, t)


def dedupe(rows):
    """按 hwnd 去重，保持原顺序（枚举一般已唯一，兜底用）。"""
    seen, out = set(), []
    for row in rows:
        h = row[0]
        if h in seen:
            continue
        seen.add(h)
        out.append(row)
    return out


# ---- 2026-12-20 18:30 新增：只列「广告弹窗候选」，不列正常窗口 ----
# 用户澄清：要关的是软件自带的弹窗广告（活动/红包/推广窗口），不是浏览器、
# 微信这类正常程序。这里只做启发式「挑候选」，绝不自动关；最终由用户勾选
# + 二次确认。词表可注入，方便本地验收，不枚举真机、不联网。

# 标题里的推广/活动特征词（弱信号：命中即可能是广告弹窗）
AD_TITLE_HINTS = (
    '广告', '推广', '活动', '优惠', '促销', '红包', '领取', '领奖', '抽奖',
    '中奖', '恭喜', '福利', '礼包', '好礼', '惊喜', '免费领', '限时', '秒杀',
    '特价', '折扣', '返利', '返现', '签到', '会员', '开通', '续费', '升级',
    '推荐', '导航', '主页', '锁屏', '壁纸', '热点', '资讯', '精选',
    '幸运', '夺宝', '助力', '砍价', '弹窗', '赞助', '领取中心', '福利中心',
    '安装到', '立即安装', '一键安装', '马上领', '点击领', '下载领',
    # 2026-12-21 补：搜狗/搜狐/360 自带资讯弹窗的产品名（用户点名）
    '今日搜狗', '搜狗头条', '搜狐微门户', '微门户', '今日优品', '每日趣玩',
    '清理报告', '开机耗时', '漏洞修复', '360画报',
)

# 强信号：即使挂在浏览器等正常进程下，标题含这些词也保留（多为网页广告弹窗）
STRONG_AD_HINTS = (
    '广告', '推广', '领取', '中奖', '免费领', '立即安装', '一键安装',
    '红包', '抽奖', '恭喜您', '免费送', '马上领', '领奖',
)

# 进程名里的广告组件特征（命中即候选，收紧到明确的广告推送组件）
AD_PROC_HINTS = (
    'adpopup', 'adpop', 'promo', 'advert', 'adservice', 'pushad',
    'adpush', 'gdt', 'banner',
)

# 已知正常程序（进程名小写片段）：默认排除，避免把浏览器/微信等列进来
NORMAL_PROC_HINTS = (
    'explorer', 'chrome', 'msedge', 'firefox', 'iexplore', 'opera',
    'wechat', 'weixin', 'qq', 'tim', 'dingtalk', 'wecom', 'wxwork',
    'outlook', 'winword', 'excel', 'powerpnt', 'notepad', 'devenv',
    'yladm', 'python', 'cmd', 'powershell', 'conhost', 'svchost', 'dwm',
    'taskmgr', 'regedit', 'mmc', 'control', 'rundll32', 'ctfmon',
)


def is_ad_candidate(title, proc_name='', title_hints=None, proc_hints=None,
                    strong_hints=None, normal_hints=None):
    """启发式判断某窗口是否「可疑广告弹窗候选」。

    纯函数、零 API 依赖；词表可注入便于测试。
      · 标题/进程名命中广告特征 → 候选；
      · 挂在正常程序（浏览器/微信等）下，仅当标题含强广告词才保留；
      · 其余（无广告特征）→ 不列。
    只挑候选、不自动关；最终由用户勾选 + 二次确认。
    """
    th = AD_TITLE_HINTS if title_hints is None else title_hints
    ph = AD_PROC_HINTS if proc_hints is None else proc_hints
    sh = STRONG_AD_HINTS if strong_hints is None else strong_hints
    nh = NORMAL_PROC_HINTS if normal_hints is None else normal_hints
    t = str(title or '').lower()
    p = str(proc_name or '').lower()

    hit_title = any(str(k).lower() in t for k in th)
    hit_proc = any(str(k).lower() in p for k in ph)
    if not hit_title and not hit_proc:
        return False
    # 正常程序下的窗口：只有标题含强广告词才保留，避免列出用户自己开的网页/聊天窗
    if any(str(k).lower() in p for k in nh):
        return any(str(k).lower() in t for k in sh)
    return True


def filter_candidates(rows, title_hints=None, proc_hints=None,
                      strong_hints=None, normal_hints=None):
    """从 [(hwnd,title,pid,proc),...] 里筛出广告弹窗候选，保持原顺序。"""
    return [r for r in rows
            if is_ad_candidate(r[1], r[3] if len(r) > 3 else '',
                               title_hints, proc_hints, strong_hints, normal_hints)]
