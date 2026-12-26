# -*- coding: utf-8 -*-
"""Verify 1.3.27 patched modules inside YlanDM_1.3.27.exe (runs under python312)."""
import marshal, sys, zlib

sys.path.insert(0, '.')
from pyz_patch import _carchive, _entry_data, _pyz

exe = sys.argv[1]
data = open(exe, 'rb').read()
arch = _carchive(data)
e = next(x for x in arch['entries'] if x['typecode'] == 'z')
blob = bytes(_entry_data(data, arch, e))
p = _pyz(blob)
toc = dict(p['toc'])


def scan(name):
    meta = toc[name]
    typ, off, length = meta
    raw = blob[off:off + length]
    try:
        raw = zlib.decompress(raw)
    except zlib.error:
        pass
    co = marshal.loads(raw)
    strs, names, codes = [], set(), []
    stack, seen = [co], set()
    while stack:
        top = stack.pop()
        if id(top) in seen:
            continue
        seen.add(id(top))
        if hasattr(top, 'co_consts'):
            names.update(top.co_names)
            names.update(top.co_varnames)
            codes.append(top)
            work = list(top.co_consts)
        elif isinstance(top, (tuple, list, frozenset)):
            work = list(top)
        else:
            continue
        for k in work:
            if isinstance(k, str):
                strs.append(k)
            elif (hasattr(k, 'co_consts') or isinstance(k, (tuple, list, frozenset))):
                stack.append(k)
    return strs, names, codes


def hit(name, needle):
    strs, names, codes = scan(name)
    return (needle in names or any(needle in s for s in strs)
            or any(c.co_name == needle for c in codes))


ok = True
checks = [
    # ---- 2026-12-22 11:25 顶部竖线抹除（挂绳 + brand_title 平铺复制）----
    ('paint', '_spring_kill_vertical_lines'),
    ('paint', 'v8-spring-no-vertical-lines-20261222'),
    # ---- 版本真源 ----
    ('brand', '1.3.27'),
    ('changelog', '1.3.27'),
    ('changelog', '1.3.26'),
    ('changelog', '1.3.25'),
    # 2026-12-19 16:18 用户要求退回启动核验（WeGame 误报「没有启动成功」），探针已移除
    # ---- 本次新增：音源白板提示 + 改名模块 ----
    ('app', '_ensure_music_source_hint'),
    ('app', '_ask_music_source'),
    ('app', '音源失效？点这里换个网址'),
    ('app', 'music_source_hint'),
    ('music_source_hint', 'set_source'),
    ('music_source_hint', 'apply'),
    ('music_source_hint', 'DEFAULT'),
    # ---- 关键回归：原音源适配器必须完好（54 函数，未被覆盖） ----
    ('music_source', 'load_sources'),
    ('music_source', 'mount_script'),
    ('music_source', 'import_url'),
    ('music_source', 'set_preferred'),
    ('music_source', 'music_sources.json'),
    # ---- 本次新增：信息页改版 ----
    ('paint', 'SET_ABOUT_BTNS'),
    ('paint', '_set_about_btn'),
    ('paint', '复制路径'),
    ('paint', '打开目录'),
    ('settings_window', 'ABOUT_BTNS'),
    ('settings_window', '_open_dir'),
    ('settings_window', 'SOURCE_INPUT'),
    # ---- 本次新增：拖动守卫 ----
    ('anywhere_drag', 'isActiveWindow'),
    ('anywhere_drag', 'activeWindow'),
    # ---- 回归：1.3.24 关键项 ----
    ('app', 'diag_export'),
    ('diagnostics', '_hook_main'),
    ('updater', 'resumable'),
    ('app', 'move_top_apply'),
    ('paint', 'SET_OPACITY_TRACK'),
    ('settings_window', 'win_opacity'),
    ('app', 'dreord_key'),
    ('menu', 'sort_reset'),
    ('app', 'place_popup'),
    ('builtin_music', '聚合搜索'),
    # ---- 2026-12-19 二次叠包新增：自动归类 ----
    ('auto_classify', 'build_plan'),
    ('auto_classify', 'target_for_path'),
    ('auto_classify', 'is_protected'),
    ('auto_classify', 'plan_summary'),
    # 2026-12-19 17:45 修正：目标标签取自真实分类表、确认框列文件名
    ('auto_classify', 'resolve_target'),
    ('auto_classify', 'plan_names'),
    ('app', '只整理当前这个收纳'),
    ('app', '_do_auto_classify'),
    ('menu', 'auto_classify'),
    ('changelog', '自动归类'),
    # 2026-12-19 16:06 用户决定砍掉灵动岛，源码与验收脚本已一并移除
    # ---- 2026-12-20 新增：消息中心显示云端新版本更新日志 ----
    ('message_window', '_ver_tuple'),
    ('message_window', '有新版本'),
    ('message_window', '云端已发布新版本'),
    ('message_window', '你当前是'),
    # ---- 2026-12-20 新增：工具箱「广告弹窗」勾选关闭 ----
    ('ad_popup', 'default_enumerator'),
    ('ad_popup', 'default_closer'),
    ('ad_popup', 'close_windows'),
    ('ad_popup', 'WM_CLOSE'),
    ('app', '_open_ad_popup'),
    ('app', '广告弹窗 · 勾选关闭'),
    ('app', 'adpop'),
    ('changelog', '广告弹窗'),
    # 2026-12-20 17:40 UI 修复：非模态 + 列表进布局 + 回调保活
    ('app', '_ad_popup_dlg'),
    ('ad_popup', '_ENUM_CB'),
    # 2026-12-20 18:30 筛选候选：只列广告弹窗，排除正常窗口
    ('ad_popup', 'is_ad_candidate'),
    ('ad_popup', 'filter_candidates'),
    ('ad_popup', 'AD_TITLE_HINTS'),
    ('ad_popup', 'NORMAL_PROC_HINTS'),
    ('app', 'filter_candidates'),
    ('app', '没发现可疑广告弹窗'),
    # 2026-12-21 补词表：今日搜狗/搜狗头条/搜狐微门户等
    ('ad_popup', '今日搜狗'),
    ('ad_popup', '搜狗头条'),
    ('ad_popup', '搜狐微门户'),
    # 2026-12-21 退出登录后图标不再空白：未登录读真实 user_items.json
    ('app', 'logged_in'),
    ('app', 'user_path'),
    # 2026-12-21 重置密码：二次确认（找回弹窗旧字段已注释，以下特征在账号中心改密对话框仍在）
    # 2026-12-22 用户改主意「每敲一个字立刻变圆点」：所有密码框统一 QLineEdit.Password
    ('app', 'Password'),
    ('app', '两次输入的新密码不一致'),
    ('app', '_new2'),
    # 2026-12-21 注册强制邮箱
    ('app', '邮箱必填，用于找回密码和接收通知'),
    ('app', '必填，用于找回密码和接收通知'),
    # 2026-12-21 找回密码：临时密码文案 + 按钮紧跟邮箱输入框
    ('app', '发临时密码到邮箱'),
    ('app', 'email_row'),
    # 2026-12-22 提示语对齐新找回流程（临时密码 + 改密链接）
    ('app', '系统会发临时密码和改密链接到邮箱'),
    ('app', '可收临时密码邮件自助改密'),
    ('app', '忘记密码可收临时密码和改密链接自助改密'),
    ('app', '收不到临时密码和改密链接'),
    # ---- 1.3.27 本次新增：toast / 音乐窗高度 / 卡片折行 / 工具箱 ----
    ('app', '_toast_msg'),
    ('app', 'fit_desc'),
    ('app', '_align_music_height'),
    # ---- 1.3.27 本次新增：音乐网页拖排序不带动窗口 ----
    ('anywhere_drag', '_web_dragging'),
    ('anywhere_drag', '__YLAND_DRAG__'),
    # ---- 1.3.27 本次新增：防复发策略 / 13 类垃圾 ----
    ('update_badge', 'skip_version'),
    ('junk_scan', 'categories'),
    ('junk_scan', 'recycle_count'),
]
for mod, needle in checks:
    if mod not in toc:
        print('%-20s %-32s MISSING(MODULE)' % (mod, needle))
        ok = False
        continue
    r = hit(mod, needle)
    print('%-20s %-32s %s' % (mod, needle, 'OK' if r else 'MISSING'))
    if not r:
        ok = False
print('PYZ modules', len(toc), 'music_source_hint in toc', 'music_source_hint' in toc)
# 649=砍掉灵动岛后基线；650=或含 island_window 旧包 / 或含单个新增模块；651=再加 ad_popup
if len(toc) not in (649, 650, 651):
    print('MODULE COUNT EXPECTED 649/650/651, GOT', len(toc))
    ok = False
for mod in ('auto_classify', 'music_source_hint', 'ad_popup'):
    if mod not in toc:
        print('NEW MODULE MISSING', mod)
        ok = False
# 负向：剔除牛牛文字后，这些模块不应再出现中文「牛牛 / 真机 / 复刻 / OX.exe」
for mod in ('app', 'paint', 'menu', 'brand', 'changelog', 'desktop_data',
            'message_window', 'maintenance', 'anywhere_drag'):
    strs, _names, _codes = scan(mod)
    bad = [w for w in ('牛牛', '真机', '复刻', '1:1', 'OX.exe')
           if any(w in s for s in strs)]
    if bad:
        print('LEGACY TEXT LEFT', mod, bad)
        ok = False
# 负向：灵动岛（16:06 砍掉）与启动核验（16:18 退回）不得再进包
if 'island_window' in toc:
    print('ISLAND MODULE STILL IN PYZ')
    ok = False
legacy = {
    'app': ('_toggle_island', '_start_and_verify', '_offer_launch_no_process_dialog',
            '没有启动成功', '灵动岛'),
    'menu': ('灵动岛', 'island'),
    'changelog': ('灵动岛', '启动成功'),
}
for mod, words in legacy.items():
    strs, names, _codes = scan(mod)
    left = [w for w in words if w in names or any(w in s for s in strs)]
    if left:
        print('REMOVED FEATURE LEFT', mod, left)
        ok = False
# 2026-12-22 密码框不再用 PasswordEchoOnEdit（每敲一字立刻圆点）
_strs_app, _names_app, _codes_app = scan('app')
if 'PasswordEchoOnEdit' in _names_app or any('PasswordEchoOnEdit' in s for s in _strs_app):
    print('LEGACY PASSWORD ECHO MODE LEFT')
    ok = False
print('VERIFY', 'PASS' if ok else 'FAIL')
sys.exit(0 if ok else 1)
