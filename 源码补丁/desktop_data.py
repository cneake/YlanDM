# -*- coding: utf-8 -*-
"""原程序重制：真实桌面数据层（扫描 / 分类 / 一键整理 / 还原）。

纯逻辑、可单测，不依赖 PyQt/PIL。真实运行默认扫描真实桌面；测试时通过
NN_DESKTOP_ROOT 环境变量或函数参数传入合成目录，避免污染真实环境。

安全：organize/restore 拒绝在系统盘根目录上操作，且只在本 root 内部移动文件。
"""
import os
import json
import shutil
import threading
import time
import re

try:
    import winreg
except Exception:                       # 非 Windows 平台（仅测试时）也能 import
    winreg = None

import brand

# 6 大分类（与左侧 dock 对齐）
CATEGORIES = {
    '文档': ('.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx', '.pdf',
             '.txt', '.md', '.csv', '.rtf', '.wps', '.ppt', '.pps'),
    '图片': ('.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp', '.tif', '.tiff'),
    '音乐': ('.mp3', '.wav', '.flac', '.wma', '.ape', '.ogg', '.m4a'),
    '视频': ('.mp4', '.avi', '.mkv', '.mov', '.wmv', '.flv', '.rmvb', '.ts'),
    '桌面软件': ('.lnk', '.url'),
    '可执行文件': ('.exe', '.bat', '.cmd', '.msi'),
}

# 分类 -> 徽章主题色（用于图标角标）
CAT_COLOR = {
    '文档': (90, 150, 200),
    '图片': (120, 180, 90),
    '音乐': (200, 130, 80),
    '视频': (180, 100, 160),
    '桌面软件': (90, 170, 180),
    '可执行文件': (200, 140, 60),
    '其他': (150, 150, 150),
}

# ---- 原程序「导入桌面 / 一键整理」：隐藏保险箱 vault ----
# 原文：「导入完成后，您的桌面将被转移到桌面管理程序」。
# 即整理不是「在桌面建分类文件夹」，而是把桌面图标搬进软件自己的收纳目录，
# 桌面只剩系统图标；软件内容区仍按分类显示这些文件（见 desktop_roots），
# 「一键还原」按 manifest 把每个文件移回**原来的桌面路径**。
VAULT_DIRNAME = 'vault'
VAULT_MANIFEST = 'vault_manifest.json'
_CAT_DIRS = list(CATEGORIES.keys()) + ['其他']


def vault_path():
    """收纳目录：必须与桌面**同一个盘**，否则 shutil.move 跨盘会退化成
    「复制整棵目录树 + 删原件」——桌面 1GB 文件夹实测要几十秒且冻结界面。
    同盘时 os.rename 只是改元数据，1GB 也是瞬间完成。

    优先 LOCALAPPDATA（与皮肤缓存同目录，AppData 默认隐藏且不在桌面）；
    桌面被重定向到别的盘时退回桌面父目录下的隐藏目录。
    ★ 目录名必须是 ylan_vault：AppData\\DesktopManager\\vault 是 10-26 早期
      原型留下的，里面有 7 个超长文件名 .htm（os.stat 都报 WinError 3/206），
      复用会把陈旧数据混进软件内容区、并让扫描踩长路径异常。
    测试根 NN_DESKTOP_ROOT 下仍用 brand.data_path，保证用例不碰真实目录。
    """
    if os.environ.get('NN_DESKTOP_ROOT'):
        return brand.data_path(VAULT_DIRNAME)
    desk = os.path.abspath(real_desktop())
    la = os.environ.get('LOCALAPPDATA') or os.path.expanduser('~')
    cand = os.path.abspath(os.path.join(la, 'DesktopManager', 'ylan_vault'))
    if os.path.splitdrive(cand)[0].upper() == os.path.splitdrive(desk)[0].upper():
        return cand
    return os.path.join(os.path.dirname(desk), '.ylandm_vault')


def _vault_bases():
    """新收纳目录 + 旧版 E:\\...\\_yal\\vault（兼容性：老数据不迁移也能看/还原）。"""
    out = [vault_path()]
    legacy = brand.data_path(VAULT_DIRNAME)
    if os.path.normcase(os.path.abspath(legacy)) != os.path.normcase(os.path.abspath(out[0])):
        out.append(legacy)
    return out


def vault_dir():
    p = vault_path()
    try:
        os.makedirs(p, exist_ok=True)
    except OSError:
        pass
    return p


def _manifest_path():
    return brand.data_path(VAULT_MANIFEST)


def _load_manifest():
    try:
        with open(_manifest_path(), encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, list) else []
    except Exception:
        return []


def _save_manifest(rows):
    try:
        with open(_manifest_path(), 'w', encoding='utf-8') as f:
            json.dump(rows, f, ensure_ascii=False, indent=1)
    except OSError:
        pass


# 「一键整理」在后台线程、拖入收纳在主线程，两处都读→追加→写 manifest，
# 不用锁会互相覆盖丢记录。统一走 _add_manifest_rows 这一个出口。
_MANIFEST_LOCK = threading.Lock()


def _add_manifest_rows(rows):
    """线程安全追加 manifest 记录（organize / organize_docs / stash_file 共用）。"""
    if not rows:
        return
    with _MANIFEST_LOCK:
        _save_manifest(_load_manifest() + rows)


def vault_roots():
    """整理后供内容区扫描的分类目录（文件进了软件，界面里仍看得到）。

    新旧两处收纳目录都要扫：build68 用户已经整理过的数据仍在旧 E: 盘 vault，
    不迁移 1GB 也能继续显示 / 一键还原 / 右键移回桌面。
    """
    return [os.path.join(b, c) for b in _vault_bases() for c in _CAT_DIRS
            if os.path.isdir(os.path.join(b, c))]


def is_vault_dir(path):
    """该目录是否是收纳分类目录（桌面监视器要排除，避免自触发反复全表重绘）。"""
    try:
        p = os.path.abspath(path)
        return (os.path.basename(p) in _CAT_DIRS
                and any(os.path.normcase(os.path.dirname(p))
                        == os.path.normcase(os.path.abspath(b))
                        for b in _vault_bases()))
    except Exception:
        return False


def is_vault_path(path):
    """判断文件是否躺在保险箱的某个分类目录里（右键「删除」时移回桌面用）。"""
    try:
        p = os.path.abspath(path)
        parent = os.path.dirname(p)
        return (os.path.basename(parent) in _CAT_DIRS
                and any(os.path.normcase(os.path.dirname(parent))
                        == os.path.normcase(os.path.abspath(b))
                        for b in _vault_bases()))
    except Exception:
        return False


def is_vault_tree_path(path):
    """是否在任一收纳目录**内部（任意深度）**。

    2026-11-09 用户报「删除的文件、图片没落到桌面」：旧判定只认
    「vault/分类/文件」这一层，而原程序旧 E: 盘保险箱里整理进去的是整棵
    目录树（vault/其他/网站工程/…/*.png、vault/其他/子溪/…），嵌套图片
    一律判成「不在保险箱」→ 不搬回桌面，只从界面里消失。
    删除的语义是「文件回到桌面」，所以只要是软件收纳进去的，都得能回来。
    """
    try:
        p = os.path.abspath(path)
        for b in _vault_bases():
            b = os.path.abspath(b)
            if os.path.normcase(os.path.commonpath([p, b])) == os.path.normcase(b):
                return True
    except (ValueError, OSError, TypeError):
        # commonpath 跨盘符会抛 ValueError：不同盘本来就不可能是包含关系
        pass
    return False


def _uniq(dest):
    """目标已存在时加序号，绝不覆盖。"""
    if not os.path.exists(dest):
        return dest
    base, ext = os.path.splitext(dest)
    i = 1
    while os.path.exists('%s_%d%s' % (base, i, ext)):
        i += 1
    return '%s_%d%s' % (base, i, ext)

# 标签行视图（常用=全部按修改时间；其余按分类）
TAB_VIEWS = ['常用', '桌面软件', '可执行文件']

# 受保护根目录（拒绝在其上执行整理/还原，防误删系统）
_FORBIDDEN_ROOTS = {os.path.abspath(os.sep), 'C:\\', 'D:\\', 'E:\\', 'F:\\'}

# ---- 图标数据：唯一真源 = 静态文件，启动零扫描（build430）----
# 双红线（用户 2026-12-09 / 12-10 定为不可逾越）：
#   1. 全新安装到新电脑：「软件 / 桌面软件」页必须干净，不出现别人的软件；
#   2. 老机器（本机）升级：已收纳的图标与软件一条不能少，显示与升级前一致。
#
# ★ build430 产品判断（用户 12-10 质问「每次启动要加载图标？启动卡几秒、
#   启动好了加载又是几秒，谁会用？」）：
#   图标不是「启动时算出来的」，是「收纳时存好的」。软件页只认
#   nn_data.user_items() 读的 user_items.json —— 一个静态 JSON，25KB，
#   json.load < 1ms；零 os.walk、零 SHGetFileInfoW、零图标逐个提取。
#     · 全新安装 → 用户数据目录里没有 user_items.json → 该页天然空白（红线 1）；
#     · 老机器   → 原样读，131 条一条不少，绝不改写（红线 2）。
#   想加图标就拖进去：一次收纳、永久静态，启动永远不「加载」。
#
# 演变史（别再重蹈覆辙）：
#   build420 前  读随包 runinfo_live.db（42 条开发机数据）→ 新机显示别人的软件；
#   build425     改扫开始菜单 → 「卸载/兼容模式/帮助」196 条重复图标；
#   build426/427 一刀切关数据源 → 本机图标被清空（红线 2 破）；
#   build428/429 运行时每次启动扫本机软件 → 图标回来了，但 os.walk 422ms +
#                68 个新图标逐个提图标约 3.4s，启动卡几秒（用户明确否决）；
# ★ build430    做减法：删掉整套运行时扫描 / 安装模式分流 / 垃圾词黑名单 /
#               TTL 缓存，回到静态数据。启动零扫描；新机干净；老机原样；
#               重复内容由列表层「一键去重」处理，不扫盘、不删文件。

# 「桌面文件 / 文件夹 / 可执行文件」是产品本来就要的「显示本机真实内容」页，
# 由 app 后台线程扫盘并带缓存，不在启动同步路径上；与软件图标无关。
AUTO_SCAN_VIEWS = {
    ('软件', '可执行文件'): '可执行文件',
    ('文件', '桌面文件'): '桌面文件',
    ('文件', '文件夹'): '文件夹',
}


def local_view_for(cat, tab):
    """(分类, 标签) 是否属于「显示本机真实文件」页；软件图标恒 None。"""
    return AUTO_SCAN_VIEWS.get((cat, tab))


def _norm_name(s):
    """显示名归一化：去空格/标点/版本号，仅留字母数字（供列表判重用）。"""
    return ''.join(ch for ch in (s or '').lower() if ch.isalnum())


def software_list(limit=None):
    """兼容旧调用方：软件页绝不扫本机，恒空。图标只来自静态 user_items。"""
    return []


def start_menu_roots():
    """兼容旧调用方：不再扫开始菜单，恒空。"""
    return []


def items_for_view_software():
    """软件页静态数据标记（供契约 / 自检读取，恒空）。"""
    return []


def classify(name):
    """返回文件名的分类名（含'其他'）。"""
    ext = os.path.splitext(name)[1].lower()
    for cat, exts in CATEGORIES.items():
        if ext in exts:
            return cat
    return '其他'


# ---- 软件项「是否已安装程序」判定（右键「卸载程序」/「直接删除」用）----
# 只读查询 Windows 卸载注册表，绝不修改/弹窗/启动卸载器。
_UNINSTALL_KEYS = [
    (winreg.HKEY_LOCAL_MACHINE,
     r'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall'),
    (winreg.HKEY_LOCAL_MACHINE,
     r'SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall'),
    (winreg.HKEY_CURRENT_USER,
     r'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall'),
]


def _norm(s):
    """归一化：去空格/标点，仅留字母数字，便于模糊匹配（VLC media player ↔ vlc）。"""
    return ''.join(ch for ch in (s or '').lower() if ch.isalnum())


def software_uninstall_info(name, target='', sname=''):
    """查询卸载注册表，判断 name/target 是否对应一个已安装程序。

    返回 (found: bool, uninstall_string: str, display_name: str)。
    - found=False 表示卸载表里没找到（视为「打包/便携」或残留项）。
    - uninstall_string 为空字符串表示「找到了但无卸载命令」（极少见）。
    纯函数、只读注册表；不弹窗、不启动卸载器、不修改任何东西。
    """
    if winreg is None:
        return (False, '', '')
    if not (name or target or sname):
        return (False, '', '')
    # 候选关键字：软件名、简称、目标 exe 文件名（均归一化）
    tokens = [_norm(name), _norm(sname),
              _norm(os.path.basename(target or ''))]
    tokens = [t for t in tokens if t]
    target_dir = os.path.dirname(target) if target else ''
    ndir = _norm(target_dir)
    best = None  # (score, uninstall, display)
    for hive, sub in _UNINSTALL_KEYS:
        try:
            k = winreg.OpenKey(hive, sub)
        except OSError:
            continue
        try:
            n = winreg.QueryInfoKey(k)[0]
        except OSError:
            continue
        for i in range(n):
            sk = None
            try:
                sk_name = winreg.EnumKey(k, i)
                sk = winreg.OpenKey(k, sk_name)

                def _qv(v):
                    try:
                        return winreg.QueryValueEx(sk, v)[0]
                    except OSError:
                        return ''

                disp = _qv('DisplayName') or ''
                un = _qv('UninstallString') or ''
                loc = _qv('InstallLocation') or ''
                winreg.CloseKey(sk)
            except OSError:
                if sk is not None:
                    try:
                        winreg.CloseKey(sk)
                    except OSError:
                        pass
                continue
            if not disp and not un:
                continue
            nd = _norm(disp)
            score = 0
            for t in tokens:
                if t and t in nd:
                    score = max(score, 3)
                elif t and nd and t in nd:
                    score = max(score, 3)
            # 安装目录或卸载串指向 target 所在目录 → 强信号
            if target_dir and loc and ndir and _norm(loc) in ndir:
                score = max(score, 2)
            if un and ndir and ndir in _norm(un):
                score = max(score, 2)
            if score and un:
                if best is None or score > best[0]:
                    best = (score, un, disp)
    if best and best[1]:
        return (True, best[1], best[2])
    return (False, '', '')


def software_kind(name, target='', sname=''):
    """返回软件项类型：'installed'（已安装、可卸载）/ 'packaged'（打包/便携）/
    'unknown'（既不在卸载表、文件也缺失，按打包处理）。"""
    found, un, _ = software_uninstall_info(name, target, sname)
    if found and un:
        return 'installed'
    if target and os.path.isfile(target):
        return 'packaged'
    return 'unknown'


def real_desktop():
    return os.path.join(os.path.expanduser('~'), 'Desktop')


def _shell_folder(name, hive):
    """读注册表里「桌面」的真实位置（被重定向/OneDrive 搬家时 ~\\Desktop 是空的）。"""
    try:
        import winreg
        k = winreg.OpenKey(
            hive, r'Software\Microsoft\Windows\CurrentVersion'
                 r'\Explorer\User Shell Folders')
        v, _ = winreg.QueryValueEx(k, name)
        winreg.CloseKey(k)
        return os.path.expandvars(v) if v else ''
    except Exception:
        return ''


def public_desktop():
    """公共桌面：安装程序往这里放快捷方式，原程序桌面上也看得见。"""
    p = _shell_folder('Common Desktop', 0x80000002)      # HKLM
    if p and os.path.isdir(p):
        return p
    for c in (os.path.join(os.environ.get('PUBLIC', r'C:\Users\Public'), 'Desktop'),
              r'C:\Users\Public\Desktop'):
        if os.path.isdir(c):
            return c
    return ''


def redirected_desktop():
    """用户桌面被重定向（OneDrive/改盘/中文「桌面」目录）时的真实位置。"""
    p = _shell_folder('Desktop', 0x80000001)             # HKCU
    if p and os.path.isdir(p):
        return p
    home = os.path.expanduser('~')
    for c in (os.path.join(home, '桌面'),
              os.path.join(home, 'OneDrive', '桌面'),
              os.path.join(home, 'OneDrive', 'Desktop')):
        if os.path.isdir(c):
            return c
    return ''


def desktop_roots(root=None):
    """内容区实际要扫的桌面目录（用户桌面优先，其次重定向目录、公共桌面）。

    注：测试/自定义根（NN_DESKTOP_ROOT）只返回它自己 —— 否则用例会被本机
    公共桌面的真实快捷方式污染。
    """
    root = root or real_desktop()
    roots = [root]
    if os.environ.get('NN_DESKTOP_ROOT'):
        return roots
    seen = {os.path.normcase(os.path.abspath(root))}
    for p in (redirected_desktop(), public_desktop()):
        if not p:
            continue
        k = os.path.normcase(os.path.abspath(p))
        if k not in seen and os.path.isdir(p):
            seen.add(k)
            roots.append(p)
    # 原程序语义：整理后桌面已清空，但文件搬进了软件，内容区仍要按分类显示它们。
    roots.extend(vault_roots())
    return roots


def scan_roots(roots, max_items=300, include_dirs=False):
    """多桌面目录合并扫描 → [(name, mtime, fullpath)]，按时间倒序、同名只留第一个。"""
    out = []
    seen = set()
    for root in roots or []:
        try:
            names = os.listdir(root)
        except (OSError, FileNotFoundError):
            continue
        for n in names:
            if n.startswith('.') or n.lower() == 'desktop.ini':
                continue
            p = os.path.join(root, n)
            if include_dirs:
                ok = os.path.isdir(p) or os.path.isfile(p)
            else:
                ok = os.path.isfile(p)
            if not ok:
                continue
            low = n.lower()
            if low in seen:          # 用户桌面优先，公共桌面同名的不重复列
                continue
            try:
                mt = os.path.getmtime(p)
            except OSError:
                continue
            seen.add(low)
            out.append((n, mt, p))
    out.sort(key=lambda x: x[1], reverse=True)
    return out[:max_items]


def scan(root, max_items=300, include_dirs=False):
    """返回 [(name, mtime), ...] 按修改时间倒序（最近在前）。

    include_dirs=False（默认）：仅顶层**文件**，保持原有行为。
    include_dirs=True：顶层**文件夹也计入**。
      必需场景：用户桌面上往往只有文件夹没有文件（实测本机桌面 5 项全是文件夹），
      只收文件会让「文件/桌面文件」拿到 0 条目 → 内容区空、点击/排序全部无效。
    """
    return [(n, mt) for n, mt, _p in
            scan_roots([root], max_items=max_items, include_dirs=include_dirs)]


def items_for_view(root, view, max_items=300, include_dirs=False):
    """view ∈ TAB_VIEWS ∪ CATEGORIES.keys()。返回 [{name, mtime, url, target, kind}]。

    url/target 供内容区第二行显示（原程序基准：名称黑字 + URL/路径灰字两行）。
    include_dirs=True 时把顶层文件夹也纳入（见 scan 的说明）。

    ★ build430：「软件 / 桌面软件」页恒空 —— 图标只来自静态 user_items
    （由 app._items_for 的 base 读出），此处绝不扫盘、绝不读任何 .db。
    此分支仅兜底 smoke_test / 启动帧等旧调用方。
    """
    if view == '桌面软件':
        return []
    allf = scan_roots(desktop_roots(root), max_items=max_items,
                      include_dirs=include_dirs)
    out = []
    for n, mt, full in allf:
        if view == '常用':
            pass
        elif view == '桌面文件':
            # 12-06 用户报「软件和文件里面功能重复」：桌面文件过去不在 CATEGORIES
            # 表里，want=None 导致完全不过滤，.lnk/.exe 全塞进来，和「软件/桌面软件」
            # 显示同一批图标。文件页只留数据文件 + 文件夹，软件快捷方式归软件页。
            ext = os.path.splitext(n)[1].lower()
            if ext in CATEGORIES['桌面软件'] or ext in CATEGORIES['可执行文件']:
                continue
        elif view in CATEGORIES:
            if classify(n) != view:
                continue
        else:
            want = CATEGORIES.get(view)
            if want and os.path.splitext(n)[1].lower() not in want:
                continue
        info = shortcut_info(full)
        info.update({'name': n, 'mtime': mt, 'path': full})
        out.append(info)
    return out


_WSH = None          # WScript.Shell COM 单例（每个 .lnk 都新建一次要 10~50ms）
_WSH_FAILED = False
_SI_CACHE = {}       # (path, mtime_ns, size) -> info，桌面扫描每次都调，必须缓存


def _wsh():
    """取 WScript.Shell COM 单例。首次会连带导入 comtypes（约 0.13s），
    之后复用同一个对象——原先每个 .lnk 都 CreateObject 一次，16 个条目就要
    2s 级开销（用户报「切到桌面文件页卡住」的根因）。"""
    global _WSH, _WSH_FAILED
    if _WSH is not None or _WSH_FAILED:
        return _WSH
    try:
        import comtypes.client
        _WSH = comtypes.client.CreateObject('WScript.Shell')
    except Exception:
        _WSH_FAILED = True
        _WSH = None
    return _WSH


def _lnk_cstr(b, off, uni=False):
    """从 .lnk 字节流读一个以 NUL 结尾的字符串（ANSI/UTF-16LE）。"""
    if off <= 0 or off >= len(b):
        return ''
    if uni:
        end = off
        while end + 1 < len(b) and (b[end] or b[end + 1]):
            end += 2
        return b[off:end].decode('utf-16le', errors='ignore')
    end = b.find(b'\x00', off)
    if end < 0:
        end = len(b)
    return b[off:end].decode('mbcs', errors='ignore')


def _lnk_target_pure(path):
    """纯 Python 解析 .lnk 的 TargetPath（2026-12-15）。

    ★ 为什么必须自己解析：打包后的程序里没有 comtypes（_internal/PYZ 均无），
      旧 shortcut_info() 走 WScript.Shell 必然失败返回空串 —— 于是「快捷方式
      目标解析」「卸载器判断」「启动失败原因说明」在正式包里全拿不到目标。
    支持：LinkInfo（LocalBasePath + CommonPathSuffix，含 Unicode 偏移）
          与 StringData 里的 RelativePath（相对 .lnk 所在目录）；失败返回 ''。
    """
    try:
        with open(path, 'rb') as f:
            b = f.read()
    except OSError:
        return ''
    try:
        if len(b) < 0x4C:
            return ''
        flags = int.from_bytes(b[0x14:0x18], 'little')
        p = 0x4C
        if flags & 0x01:                       # HasLinkTargetIDList
            if p + 2 > len(b):
                return ''
            sz = int.from_bytes(b[p:p + 2], 'little')
            p += 2 + sz
            if p > len(b):
                return ''
        tgt = ''
        if flags & 0x02:                       # HasLinkInfo
            li = p
            if li + 28 > len(b):
                return ''
            li_size = int.from_bytes(b[li:li + 4], 'little')
            hdr = int.from_bytes(b[li + 4:li + 8], 'little')
            lflags = int.from_bytes(b[li + 8:li + 12], 'little')
            lbp = int.from_bytes(b[li + 16:li + 20], 'little')
            cps = int.from_bytes(b[li + 24:li + 28], 'little')
            base = ''
            suf = ''
            if hdr >= 0x24 and li + 36 <= len(b):
                lbpu = int.from_bytes(b[li + 28:li + 32], 'little')
                cpsu = int.from_bytes(b[li + 32:li + 36], 'little')
                if (lflags & 0x01) and lbpu:
                    base = _lnk_cstr(b, li + lbpu, True)
                    if cpsu:
                        suf = _lnk_cstr(b, li + cpsu, True)
                elif lbp:
                    base = _lnk_cstr(b, li + lbp, False)
                    if cps:
                        suf = _lnk_cstr(b, li + cps, False)
            else:
                if lbp:
                    base = _lnk_cstr(b, li + lbp, False)
                if cps:
                    suf = _lnk_cstr(b, li + cps, False)
            if base:
                tgt = base + suf
            p = li + li_size
        if not tgt and (flags & 0x08) and p + 2 <= len(b):
            uni = bool(flags & 0x80)

            def _rd(pos):
                cnt = int.from_bytes(b[pos:pos + 2], 'little')
                pos += 2
                if uni:
                    n = cnt * 2
                    s = b[pos:pos + n].decode('utf-16le', errors='ignore')
                    pos += n
                else:
                    s = b[pos:pos + cnt].decode('mbcs', errors='ignore')
                    pos += cnt
                return s, pos

            if flags & 0x04:                   # HasName
                _nm, p = _rd(p)
            rel, p = _rd(p)
            if rel:
                rel = os.path.expandvars(rel)
                if not os.path.isabs(rel):
                    rel = os.path.normpath(
                        os.path.join(os.path.dirname(path), rel))
                tgt = rel
        if not tgt:
            return ''
        return os.path.expandvars(tgt.replace('\x00', ''))
    except Exception:
        return ''


def shortcut_info(path, use_cache=True):
    """提取快捷方式元信息：.url → URL；.lnk → 目标路径。失败返回空串。

    2026-11-03：加 (path, mtime, size) 结果缓存 —— items_for_view 每次渲染都会
    对整个桌面调一遍，原先等于每次重扫都要读文件/跑 COM。
    """
    try:
        st = os.stat(path)
        key = (path, st.st_mtime_ns, st.st_size)
    except OSError:
        key = None
    if use_cache and key is not None:
        hit = _SI_CACHE.get(key)
        if hit is not None:
            return dict(hit)
    ext = os.path.splitext(path)[1].lower()
    info = {'url': '', 'target': '', 'kind': ext.lstrip('.'), 'icon': ''}
    if ext == '.url':
        try:
            raw = open(path, 'rb').read()
            for enc in ('utf-8', 'mbcs', 'gbk'):
                try:
                    txt = raw.decode(enc)
                    break
                except (UnicodeDecodeError, LookupError):
                    continue
            else:
                txt = raw.decode('utf-8', errors='replace')
            for line in txt.splitlines():
                s = line.strip()
                if s.upper().startswith('URL='):
                    info['url'] = s.split('=', 1)[1].strip()
                elif s.upper().startswith('ICONFILE='):
                    info['icon'] = s.split('=', 1)[1].strip()
        except OSError:
            pass
    elif ext == '.lnk':
        # 2026-12-15：先走纯 Python 解析（正式包内没有 comtypes，旧 COM 路径必败），
        # 解析不到再退回 WScript.Shell（开发环境兼容）。
        try:
            info['target'] = _lnk_target_pure(path) or ''
        except Exception:
            info['target'] = ''
        if not info['target']:
            wsh = _wsh()
            if wsh is not None:
                try:
                    sc = wsh.CreateShortcut(path)
                    info['target'] = sc.TargetPath or ''
                except Exception:
                    pass
    if key is not None:
        if len(_SI_CACHE) > 800:        # 防无限增长（桌面条目一般远小于此）
            _SI_CACHE.clear()
        _SI_CACHE[key] = dict(info)
    return info


def _safe_root(root):
    rp = os.path.abspath(root)
    if rp in _FORBIDDEN_ROOTS:
        raise ValueError('拒绝在系统盘根目录上操作：' + rp)
    return rp


def _move_fast(src, dst):
    """同盘优先 os.rename（1GB 目录也只是改元数据，毫秒级）；跨盘才退回
    shutil.move 的复制+删除。调用方已在后台线程，不会冻结界面。"""
    try:
        os.rename(src, dst)
    except OSError:
        shutil.move(src, dst)


def organize(root, dry_run=False, include_dirs=True, include_public=None,
             on_progress=None):
    """原程序「一键整理」：把桌面文件/文件夹搬进软件隐藏保险箱，桌面清空。

    · include_dirs=True：连桌面上的文件夹一起收，否则桌面仍留着文件夹图标。
    · include_public：连公共桌面的 .lnk/.url 一起收（桌面才可能只剩系统图标）；
      默认 True，但测试根（NN_DESKTOP_ROOT）下强制 False，绝不碰原程序公共桌面。
    · on_progress(moved, name)：每搬成一项回调一次（后台线程里调，只准投递
      队列，不准碰 Qt）。界面据此显示进度。
    · 每个文件在 vault_manifest.json 记下原始路径，restore() 依此移回原位。
    返回 (plan, moved)：plan={cat:[names]}，__err__ 记失败项；只移不删。
    """
    root = _safe_root(root)
    if include_public is None:
        include_public = not bool(os.environ.get('NN_DESKTOP_ROOT'))
    vault = vault_path()
    plan, moved, rows = {}, 0, []

    targets = [(os.path.join(root, n), n)
               for n, _ in scan(root, max_items=100000, include_dirs=include_dirs)]
    if include_public:
        pub = public_desktop()
        if pub and os.path.normcase(os.path.abspath(pub)) != os.path.normcase(root):
            for n, _ in scan(pub, max_items=100000):
                if n.lower().endswith(('.lnk', '.url')):
                    targets.append((os.path.join(pub, n), n))

    for src, name in targets:
        # ★ 保留断言：系统文件 / 隐藏项 / 保险箱自身 绝不搬
        if name.lower() == 'desktop.ini' or name.startswith('.'):
            continue
        if os.path.normcase(os.path.abspath(src)).startswith(
                os.path.normcase(os.path.abspath(vault))):
            continue
        cat = classify(name)
        target_dir = os.path.join(vault, cat)
        if dry_run:
            plan.setdefault(cat, []).append(name)
            continue
        try:
            os.makedirs(target_dir, exist_ok=True)
            dest = _uniq(os.path.join(target_dir, name))
            _move_fast(src, dest)
            rows.append({'src': src, 'dst': dest, 'cat': cat})
            plan.setdefault(cat, []).append(os.path.basename(dest))
            moved += 1
            if on_progress:
                try:
                    on_progress(moved, name)
                except Exception:
                    pass
        except (OSError, shutil.Error) as e:
            plan.setdefault('__err__', []).append('%s:%s' % (name, e))
    if not dry_run and rows:
        _add_manifest_rows(rows)
    return plan, moved


def stash_file(src, root=None):
    """build221：「拖进软件」= 把桌面文件搬进保险箱，桌面不再留原件。

    与一键整理共用同一套收纳：classify 分类目录 + _uniq 防覆盖 + _move_fast
    同盘瞬间搬 + vault_manifest.json 记 src/dst，「一键还原」能移回原位；
    右键「删除」也会按 is_vault_tree_path 把它放回桌面。

    · 只收桌面（用户桌面/重定向/公共桌面）的**直接子项**：从别处拖来的文件
      仍只登记路径，绝不擅自搬用户别处的东西。
    · 系统项 / 隐藏项 / 已在保险箱内的 / 搬不动的一律返回 None，调用方按
      「只登记」处理 —— 绝不吞文件、绝不因搬失败就让条目从软件里消失。
    返回收纳后的绝对路径 dest；不搬或失败返回 None。
    """
    try:
        src = os.path.abspath(src)
        name = os.path.basename(src)
        if not name or name.lower() == 'desktop.ini' or name.startswith('.'):
            return None
        if not os.path.exists(src):
            return None
        if is_vault_path(src) or is_vault_tree_path(src):
            return None
        # 纯桌面根：desktop_roots() 原程序含 vault 分类目录，要排除掉，
        # 否则已收纳的文件会被当成桌面文件再搬一次（套娃）。
        parent = os.path.normcase(os.path.dirname(src))
        desks = {os.path.normcase(os.path.abspath(p))
                 for p in desktop_roots(root) if not is_vault_dir(p)}
        if parent not in desks:
            return None
        cat = classify(name)
        target_dir = os.path.join(vault_path(), cat)
        os.makedirs(target_dir, exist_ok=True)
        dest = _uniq(os.path.join(target_dir, name))
        _move_fast(src, dest)
        if not os.path.exists(dest):
            return None
        _add_manifest_rows([{'src': src, 'dst': dest, 'cat': cat}])
        return dest
    except (OSError, shutil.Error, ValueError):
        return None


def organize_docs(plan, dry_run=False, on_progress=None):
    """企业版 P0：按 classify_docs.plan_docs() 的计划把办公文档搬进 vault/按项目/。

    · plan 每项含 src / rel（vault 内相对路径，形如 按项目/项目/年月/名.ext）。
    · 只搬真实存在的文件；同名加序号绝不覆盖（_uniq）。
    · 写入 vault_manifest.json 时 cat 记 '按项目'，restore() 据此原路放回。
    · dry_run 时不搬不写，只回传计划供预览。
    返回 (moved, rows, errs)：rows 是本次成功搬运的 manifest 记录。
    """
    if dry_run:
        return len(plan), [], []
    vault = vault_path()
    rows, errs, moved = [], [], 0
    for item in plan:
        src = item.get('src')
        rel = item.get('rel')
        if not src or not rel or not os.path.isfile(src):
            errs.append('%s:源文件不存在' % (item.get('name') or src))
            continue
        dest = os.path.join(vault, rel)
        try:
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            dest2 = _uniq(dest)
            _move_fast(src, dest2)
            rows.append({'src': src, 'dst': dest2, 'cat': '按项目'})
            moved += 1
            if on_progress:
                try:
                    on_progress(moved, item.get('name') or os.path.basename(src))
                except Exception:
                    pass
        except (OSError, shutil.Error) as e:
            errs.append('%s:%s' % (os.path.basename(src), e))
    if rows:
        _add_manifest_rows(rows)
    return moved, rows, errs


def restore(root):
    """「一键还原」：按 manifest 把保险箱里的文件移回各自原来的桌面路径。

    manifest 丢失时兜底把保险箱剩余文件移回 root；只移不删、同名不覆盖。
    """
    root = _safe_root(root)
    restored, left, handled = 0, [], set()
    for r in _load_manifest():
        dst, origin = r.get('dst'), r.get('src')
        if not dst:
            continue
        handled.add(os.path.normcase(os.path.abspath(dst)))
        if not os.path.exists(dst):
            continue
        parent = os.path.dirname(origin) or root
        try:
            os.makedirs(parent, exist_ok=True)
        except OSError:
            parent = root
        try:
            # 用**原文件名**还原：整理时若因同名冲突改名成 a_1.txt，
            # 还原后仍应叫 a.txt（原名被占用才由 _uniq 加序号，绝不覆盖）。
            name = os.path.basename(origin) or os.path.basename(dst)
            _move_fast(dst, _uniq(os.path.join(parent, name)))
            restored += 1
        except (OSError, shutil.Error):
            left.append(r)
    # manifest 丢失/损坏时的兜底：保险箱里剩下的都移回桌面
    for d in vault_roots():
        try:
            names = os.listdir(d)
        except OSError:
            continue
        for n in names:
            p = os.path.join(d, n)
            if os.path.normcase(os.path.abspath(p)) in handled:
                continue
            try:
                _move_fast(p, _uniq(os.path.join(root, n)))
                restored += 1
            except (OSError, shutil.Error):
                # 搬不动就保留记录：下次「一键还原」还会再试。旧版这里 pass，
                # 而 _save_manifest(left) 会用 left 覆盖清单，文件既没回到桌面、
                # 也从 manifest 里消失 —— 正是用户禁止的「黑洞」。
                left.append({'src': os.path.join(root, n), 'dst': p})
    _save_manifest(left)
    for b in _vault_bases():                    # 新旧收纳目录都清一遍空壳
        for cat in _CAT_DIRS:
            d = os.path.join(b, cat)
            try:
                if os.path.isdir(d) and not os.listdir(d):
                    os.rmdir(d)
            except OSError:
                pass
    return restored


# ---- 使用次数统计（右键「按使用次数排序」数据来源）----
_USAGE_FILE = brand.user_path('_settings', 'usage.json')


def _load_usage():
    try:
        with open(_USAGE_FILE, encoding='utf-8') as fp:
            return json.load(fp)
    except Exception:
        return {}


def _save_usage(d):
    try:
        os.makedirs(os.path.dirname(_USAGE_FILE), exist_ok=True)
        with open(_USAGE_FILE, 'w', encoding='utf-8') as fp:
            json.dump(d, fp, ensure_ascii=False)
    except Exception:
        pass


def usage_of(path):
    if not path:
        return 0
    return int(_load_usage().get(os.path.abspath(path), 0))


def bump_usage(path):
    if not path:
        return 0
    d = _load_usage()
    k = os.path.abspath(path)
    d[k] = int(d.get(k, 0)) + 1
    _save_usage(d)
    return d[k]


# ---- 去重（右键「去除重复」= 磁盘文件 / 「一键去重」= 当前页列表）----
def dedup_key(it):
    """列表层判重键（右键「一键去重」用）。

    指向同一个对象的卡片 = 重复：优先真实路径，其次快捷方式目标路径；
    nn:/url: 虚拟项按显示名；都没有时退回显示名。大小写/正反斜杠归一化。
    纯函数，不碰磁盘、不改数据。
    """
    if not isinstance(it, dict):
        return ''
    p = str(it.get('path') or '')
    if p.startswith(('nn:', 'url:')):
        return 'v:' + _norm_name(it.get('name') or '')
    if p:
        try:
            return 'p:' + os.path.normcase(os.path.normpath(p))
        except (OSError, ValueError, TypeError):
            return 'p:' + p.lower()
    t = str(it.get('target') or '')
    if t:
        try:
            return 't:' + os.path.normcase(os.path.normpath(t))
        except (OSError, ValueError, TypeError):
            return 't:' + t.lower()
    n = _norm_name(it.get('name') or '')
    return 'n:' + n if n else ''


def _strip_copy_suffix(name):
    """去掉 Windows 复制产生的后缀：xxx_1 / xxx(2) / xxx - 副本 / xxx - Copy。

    只剥「明确是副本」的形态，不会误伤名字里本来带数字的软件（Office 2016、
    PotPlayer 64 bit 等结尾数字前没有 _ 或括号，不受影响）。
    """
    base, ext = os.path.splitext(name or '')
    base = re.sub(r'[\s_\-]*(\(\d+\)|_\d+|副本|\-\s*Copy|\-\s*copy)$',
                  '', base).strip(' _-')
    return base + ext


def dedup_items(items):
    """返回 (保留列表, 重复项列表)：每组保留显示顺序里的第一条。

    「桌面文件」等页会同时扫用户桌面/重定向桌面/公共桌面/收纳库，同一个文件
    可能因路径写法不同（正反斜杠、大小写）、已登记在 user_items 里，或是
    Windows 自动改名的副本（果核看图.lnk / 果核看图_1.lnk）而出现两张卡片。
    判重键 = 归一化路径 OR 归一化显示名（去副本后缀）。
    本函数只做**列表层**判定，不删文件、不移动文件、不写任何数据。
    """
    seen_keys, seen_names, keep, dups = set(), set(), [], []
    for it in items or []:
        k = dedup_key(it)
        nm = _norm_name(_strip_copy_suffix(it.get('name') or '')) \
            if isinstance(it, dict) else ''
        if (k and k in seen_keys) or (nm and nm in seen_names):
            dups.append(it)
            continue
        if k:
            seen_keys.add(k)
        if nm:
            seen_names.add(nm)
        keep.append(it)
    return keep, dups


def _file_hash(path, limit=8 * 1024 * 1024):
    """小文件整文件 sha256；大文件取头 8MB + 大小。空文件返回 None（不计重复）。"""
    try:
        sz = os.path.getsize(path)
    except OSError:
        return None
    if sz == 0:
        return None
    import hashlib
    h = hashlib.sha256()
    try:
        with open(path, 'rb') as fp:
            if sz <= limit:
                h.update(fp.read())
            else:
                h.update(fp.read(limit))
    except OSError:
        return None
    return h.hexdigest(), sz


def find_duplicates(root):
    """返回重复组：{key: [abs_paths]}。key=内容哈希+大小（按内容判重，
    兼容 Windows 复制自动改名场景）。单文件或空文件不计入。"""
    groups = {}
    try:
        for n in os.listdir(root):
            p = os.path.join(root, n)
            if not os.path.isfile(p):
                continue
            key = _file_hash(p)
            if key is None:
                continue
            groups.setdefault(key, []).append(p)
    except (OSError, FileNotFoundError):
        pass
    return {k: v for k, v in groups.items() if len(v) > 1}


def dedup_targets(root, keep='oldest'):
    """返回「去除重复」将要处理的路径列表（只读预览，用于确认对话框）。

    返回 [(保留路径, [待移除路径...]), ...]，每组保留 keep 指定的一份。
    """
    groups = find_duplicates(root)
    out = []
    for key, paths in groups.items():
        ordered = sorted(paths, key=lambda p: os.path.getmtime(p),
                         reverse=(keep == 'newest'))
        out.append((ordered[0], ordered[1:]))
    return out


def dedup(root, keep='oldest', use_trash=True):
    """删除重复项多余副本，每组保留 keep='oldest'|'newest' 一份。

    安全约定：默认 use_trash=True 送入回收站（用户可自行还原），绝不永久删除。
    返回 (deleted_count, errors, removed_paths)。
    """
    deleted = 0
    errs = []
    removed = []
    for keep_path, dups in dedup_targets(root, keep):
        for p in dups:
            try:
                if use_trash:
                    import trash
                    ok = trash.send_to_trash(p)
                else:
                    os.remove(p)
                    ok = True
                if ok:
                    deleted += 1
                    removed.append(p)
                else:
                    errs.append('%s:送入回收站失败' % os.path.basename(p))
            except OSError as e:
                errs.append('%s:%s' % (os.path.basename(p), e))
    return deleted, errs, removed


if __name__ == '__main__':
    import tempfile
    td = tempfile.mkdtemp(prefix='nn_test_')
    for n in ['报告.docx', '风景.png', '歌.mp3', '视频.mp4', '微信.lnk', 'setup.exe',
              '笔记.txt', '照片.jpg', '音乐.flac']:
        open(os.path.join(td, n), 'w').close()
    print('初始桌面:', [f for f, _ in scan(td)])
    plan, moved = organize(td)
    print('整理计划:', {k: len(v) for k, v in plan.items() if k != '__err__'}, 'moved=', moved)
    print('整理后顶层:', [f for f, _ in scan(td)])
    n = restore(td)
    print('还原数量:', n, '| 还原后顶层:', [f for f, _ in scan(td)])
    shutil.rmtree(td, ignore_errors=True)
