# -*- coding: utf-8 -*-
"""亚蓝桌面管家 —— 维护类功能（纯逻辑，不依赖 PyQt，可单测）

这里放的是「主菜单 / 右键菜单里那些原本只弹一句提示的按钮」真正该做的事：

  · invalid_entries()   扫描失效图标（清单里登记了、文件却已经不在）
  · automatch()         按名称在开始菜单 / Program Files 里找回同名程序
  · import_desktop()    真把桌面上的文件/文件夹登记进当前分类（不是弹提示）
  · export_config()     把分类/条目/皮肤/设置打成一个 .zip 备份包
  · import_config()     读回备份包（先自动备份现有数据，再覆盖）
  · check_update()      版本自检（在线清单优先、本地兜底；绝不启动外部升级器）
  · autostart_get/set   开机自动运行（HKCU\\...\\Run）

设计原则：任何写操作都先备份、失败不留半成品；对外只返回结构化结果，
UI 层（app.py）负责展示，方便无头测试直接断言。
"""
import datetime
import html as _html
import json
import os
import re
import shutil
import tempfile
import threading
import time
import zipfile
from urllib.parse import urlsplit

import brand
import changelog          # build110：逐版更新日志唯一真源（纯数据，随包进 PYZ）

HERE = os.path.dirname(os.path.abspath(__file__))
SETTINGS_DIR = os.path.join(brand.APP_ROOT, '_settings')
CONFIG_ZIP_MAGIC = 'yalan-config'
CONFIG_ZIP_VERSION = 1

# 备份包要收的文件（相对 HERE 或相对 brand.DATA_DIR）
_CONFIG_FILES = [
    ('cats_user.json', 'cats_user.json'),            # 左栏分类 / 标签组
    ('user_items.json', 'user_items.json'),          # 拖入 / 导入的条目
    ('_settings/niuniu_settings.json', 'niuniu_settings.json'),
    ('_settings/usage.json', 'usage.json'),          # 使用次数（按使用次数排序用）
    ('_settings/messages.json', 'messages.json'),
]


def _yal(name):
    return brand.data_path(name)


def _extra_config_files():
    """账号/皮肤/私有组等运行时数据（在 _yal 下）。"""
    out = []
    for n in ('skin.json', 'private_groups.json', 'accounts.json'):
        out.append((os.path.join('_yal', n), n))
    return out


# ---------------------------------------------------------------------------
# 1. 失效图标
# ---------------------------------------------------------------------------
def is_builtin(item):
    p = (item or {}).get('path') or ''
    return isinstance(p, str) and p.startswith('nn:')


def entry_alive(item):
    """条目是否还活着：内置项永远算活；实体路径看是否存在。"""
    if not isinstance(item, dict):
        return False
    if is_builtin(item):
        return True
    p = item.get('path') or ''
    return bool(p) and os.path.exists(p)


def invalid_entries(items):
    """从条目清单里挑出「登记了但文件已不在」的项（保持原顺序）。"""
    return [it for it in (items or [])
            if isinstance(it, dict) and not entry_alive(it)]


def _walk_limited(root, exts, max_depth=4, budget=40000):
    """有限深度/有限条目的遍历，避免在 Program Files 上卡死。"""
    root = os.path.abspath(root)
    base_depth = root.rstrip('\\').count('\\')
    stack = [root]
    seen = 0
    while stack:
        cur = stack.pop()
        try:
            if cur.rstrip('\\').count('\\') - base_depth >= max_depth:
                continue
            for n in os.listdir(cur):
                p = os.path.join(cur, n)
                seen += 1
                if seen > budget:
                    return
                try:
                    if os.path.isdir(p):
                        stack.append(p)
                    elif os.path.splitext(n)[1].lower() in exts:
                        yield p
                except OSError:
                    continue
        except OSError:
            continue


def _lnk_target(lnk):
    try:
        import win32com.client
        sh = win32com.client.Dispatch('WScript.Shell')
        return sh.CreateShortcut(lnk).TargetPath or ''
    except Exception:
        pass
    try:
        import comtypes.client
        sh = comtypes.client.CreateObject('WScript.Shell')
        return sh.CreateShortcut(lnk).TargetPath or ''
    except Exception:
        return ''


def _norm(s):
    return (s or '').strip().lower().replace(' ', '')


def automatch(name, hint=''):
    """按名称找一个同名的可执行文件/快捷方式作为替代，找不到返回 ''。

    搜索顺序（先近后远）：
      1. hint 所在目录里的同名文件
      2. 开始菜单（用户 + 公共）下的 .lnk，名称包含目标名
      3. Program Files / Program Files (x86) / LocalAppData 下的同名 .exe
    """
    key = _norm(os.path.splitext(os.path.basename(name or ''))[0])
    if not key:
        return ''
    # 1) 原目录
    if hint:
        d = hint if os.path.isdir(hint) else os.path.dirname(hint)
        if os.path.isdir(d):
            for n in os.listdir(d):
                stem = _norm(os.path.splitext(n)[0])
                if stem == key:
                    return os.path.join(d, n)

    # 2) 开始菜单快捷方式
    roots = []
    for env in ('ProgramData', 'APPDATA'):
        base = os.environ.get(env)
        if base:
            roots.append(os.path.join(base, 'Microsoft', 'Windows',
                                      'Start Menu', 'Programs'))
    best = ''
    for r in roots:
        if not os.path.isdir(r):
            continue
        for lnk in _walk_limited(r, {'.lnk'}, max_depth=5):
            stem = _norm(os.path.splitext(os.path.basename(lnk))[0])
            if stem == key:
                return _lnk_target(lnk) or lnk
            if key in stem and not best:
                best = _lnk_target(lnk) or lnk
    if best:
        return best

    # 3) 常见安装目录里的同名 exe
    dirs = [os.environ.get('ProgramFiles'),
            os.environ.get('ProgramFiles(x86)'),
            os.environ.get('LOCALAPPDATA')]
    for d in dirs:
        if not d or not os.path.isdir(d):
            continue
        for exe in _walk_limited(d, {'.exe'}, max_depth=4, budget=20000):
            if _norm(os.path.splitext(os.path.basename(exe))[0]) == key:
                return exe
    return ''


# ---------------------------------------------------------------------------
# 2. 导入桌面（真做）
# ---------------------------------------------------------------------------
def desktop_entries(root, max_items=300, include_dirs=True):
    """桌面顶层条目 → [{name, path, mtime, kind}]，按修改时间倒序。"""
    out = []
    try:
        names = os.listdir(root)
    except OSError:
        return out
    for n in names:
        if n.startswith('.'):
            continue
        p = os.path.join(root, n)
        try:
            isdir = os.path.isdir(p)
            if isdir and not include_dirs:
                continue
            out.append({'name': n, 'path': p, 'mtime': os.path.getmtime(p),
                        'kind': 'dir' if isdir else
                                (os.path.splitext(n)[1].lstrip('.').lower()
                                 or 'file')})
        except OSError:
            continue
    out.sort(key=lambda x: x['mtime'], reverse=True)
    return out[:max_items]


def import_desktop(root, existing, cat, tab):
    """把桌面条目并入清单。

    existing：当前 (cat, tab) 已有的条目列表（含内置项），用于去重。
    返回 {'added': [...], 'skipped': n}；调用方负责写 nn_data.add_user_item。
    """
    seen = {os.path.normcase(os.path.abspath(it.get('path') or ''))
            for it in (existing or []) if isinstance(it, dict)}
    seen |= {(it.get('name') or '').lower() for it in (existing or [])
             if isinstance(it, dict)}
    added, skipped = [], 0
    for e in desktop_entries(root):
        k_path = os.path.normcase(os.path.abspath(e['path']))
        if k_path in seen or e['name'].lower() in seen:
            skipped += 1
            continue
        seen.add(k_path)
        added.append(e)
    return {'added': added, 'skipped': skipped}


# ---------------------------------------------------------------------------
# 3. 配置备份 / 恢复
# ---------------------------------------------------------------------------
def config_sources():
    """返回 [(绝对路径, 包内名)]，只包含真实存在的文件。"""
    pairs = []
    for rel, arc in _CONFIG_FILES + _extra_config_files():
        p = (os.path.join(brand.APP_ROOT, rel) if not rel.startswith('_yal')
             else _yal(os.path.basename(rel)))
        if os.path.isfile(p):
            pairs.append((p, arc))
    return pairs


def export_config(dest=None):
    """打包配置为 zip，返回 (路径, 包含文件数)。"""
    if dest is None:
        stamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        dest = os.path.join(_yal('backup'), 'yalan_config_%s.zip' % stamp)
    os.makedirs(os.path.dirname(dest) or '.', exist_ok=True)
    pairs = config_sources()
    with zipfile.ZipFile(dest, 'w', zipfile.ZIP_DEFLATED) as z:
        manifest = {
            'magic': CONFIG_ZIP_MAGIC,
            'version': CONFIG_ZIP_VERSION,
            'app': brand.NAME,
            'app_version': brand.APP_VERSION,
            'created': time.strftime('%Y-%m-%d %H:%M:%S'),
            'files': [arc for _p, arc in pairs],
        }
        z.writestr('manifest.json', json.dumps(manifest, ensure_ascii=False,
                                               indent=1))
        for p, arc in pairs:
            z.write(p, arc)
    return dest, len(pairs)


def read_config_manifest(path):
    """读备份包清单（不落地）。非法包抛 ValueError。"""
    if not zipfile.is_zipfile(path):
        raise ValueError('不是有效的备份包（zip）')
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        if 'manifest.json' not in names:
            raise ValueError('备份包里没有 manifest.json')
        try:
            man = json.loads(z.read('manifest.json').decode('utf-8'))
        except Exception:
            raise ValueError('manifest.json 损坏')
        if man.get('magic') != CONFIG_ZIP_MAGIC:
            raise ValueError('不是亚蓝桌面管家的备份包')
        man['_files'] = [n for n in names if n != 'manifest.json']
        return man


def import_config(path):
    """恢复备份包：先把现有数据整体备份到 _yal/_bak_import_<ts>/，再覆盖。

    返回 {'restored': n, 'backup_dir': 备份目录, 'files': [...]}。
    """
    man = read_config_manifest(path)
    stamp = time.strftime('%Y%m%d_%H%M%S')
    backup_dir = _yal(os.path.join('_bak_import', stamp))
    os.makedirs(backup_dir, exist_ok=True)

    # 1) 现有数据先备份（可直接回退）
    for p, arc in config_sources():
        dst = os.path.join(backup_dir, arc.replace('/', '_'))
        try:
            shutil.copy2(p, dst)
        except OSError:
            pass

    # 2) 解包覆盖
    restored = []
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            if n == 'manifest.json' or n.endswith('/'):
                continue
            base = os.path.basename(n)
            if not base:
                continue
            # 包内名 → 真实落地路径（_yal/* 落在数据目录，其余落在程序目录）
            if n.startswith('_yal/'):
                dst = _yal(base)
            elif base in ('cats_user.json', 'user_items.json'):
                dst = os.path.join(brand.APP_ROOT, base)
            else:
                dst = os.path.join(SETTINGS_DIR, base)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with z.open(n) as src, open(dst, 'wb') as fp:
                shutil.copyfileobj(src, fp)
            restored.append(dst)
    return {'restored': len(restored), 'backup_dir': backup_dir,
            'files': restored, 'manifest': man}


# ---------------------------------------------------------------------------
# 4. 版本自检（在线清单优先，本地兜底）
# ---------------------------------------------------------------------------
UPDATE_URL = getattr(brand, 'SITE_UPDATE_MANIFEST',
                     'https://agent.eake.cn/wp-content/downloads/'
                     'YlanDM_update.json')
_ONLINE = {'man': None, 'ts': 0.0, 'busy': False, 'err': ''}
_ONLINE_TTL = 1800          # 在线清单缓存 30 分钟（菜单点击强制绕过）
_MD5_RE = re.compile(r'^[0-9a-fA-F]{32}$')
_VER_RE = re.compile(r'^\d+(?:\.\d+){1,3}$')


def verify_manifest(man):
    """校验版本清单结构自洽，返回 (通过?, 原因)。

    build110：客户端以前只比 version 字符串，拿到什么清单都信 —— 字段缺失、
    被改过的下载地址、非法 md5 一律照单全收。现在先校验再用：
      · version 必须是 1.2.3 这类数字点分格式
      · file / download / size / md5 必须齐全且格式合法
      · download 必须是 https，且文件名与 file 一致（防指向别的包）
    注意：这是「清单合法性校验」，不是「600MB 安装包逐字节校验」——
    后者要用户下载完才能做，md5/size 会在弹窗里给出供人工核对。
    """
    if not isinstance(man, dict):
        return False, '清单不是 JSON 对象'
    v = str(man.get('version') or '')
    if not _VER_RE.fullmatch(v):
        return False, '版本号格式非法：%s' % (v or '(空)')
    f = man.get('file')
    if not isinstance(f, str) or not f or '/' in f or '\\' in f:
        return False, '安装包文件名缺失或非法'
    d = man.get('download')
    if not isinstance(d, str) or not d.startswith('https://'):
        return False, '下载地址缺失或非 https'
    if os.path.basename(urlsplit(d).path) != f:
        return False, '下载地址与安装包文件名不一致'
    size = man.get('size')
    if isinstance(size, bool) or not isinstance(size, int) or size <= 0:
        return False, '安装包大小缺失或非正整数'
    m = man.get('md5')
    if not isinstance(m, str) or not _MD5_RE.fullmatch(m):
        return False, '安装包 md5 缺失或不是 32 位十六进制'
    return True, '校验通过'


def fetch_update_manifest(url=None, timeout=3.0, ttl=None, force=False):
    """抓线上版本清单（同步、短超时、绝不抛异常）。

    build110：菜单点「检查更新」用 force=True 绕过 30 分钟缓存**实时重新抓**；
    旧实现只在启动期后台抓一次，菜单点击永远读缓存，抓失败就一路退化到
    「离线」却照样报「已是最新版本」。失败原因记在 _ONLINE['err'] 供弹窗显示。
    """
    now = time.time()
    ttl = _ONLINE_TTL if ttl is None else ttl
    if not force and _ONLINE['man'] is not None and now - _ONLINE['ts'] < ttl:
        return _ONLINE['man']
    try:
        import urllib.request
        req = urllib.request.Request(
            url or UPDATE_URL,
            headers={'User-Agent': 'YlanDM/%s' % brand.APP_VERSION,
                     'Cache-Control': 'no-cache'})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read(65536)
        man = json.loads(raw.decode('utf-8-sig'))
        if not isinstance(man, dict) or not man.get('version'):
            _ONLINE['err'] = '云端返回内容不是有效版本清单'
            return None
        _ONLINE.update(man=man, ts=now, err='')
        return man
    except Exception as e:
        _ONLINE['err'] = '%s: %s' % (type(e).__name__, str(e)[:120])
        return None


def prefetch_update(url=None, timeout=3.0):
    """后台预取在线清单：启动期调用，绝不阻塞主线程；重复调用不重复起线程。"""
    if _ONLINE['busy']:
        return False
    if (_ONLINE['man'] is not None
            and time.time() - _ONLINE['ts'] < _ONLINE_TTL):
        return False

    def _run():
        try:
            fetch_update_manifest(url, timeout)
        finally:
            _ONLINE['busy'] = False

    _ONLINE['busy'] = True
    threading.Thread(target=_run, daemon=True,
                     name='ylan-update-check').start()
    return True


def version_tuple(v):
    out = []
    for part in str(v or '').replace('-', '.').split('.'):
        try:
            out.append(int(part))
        except ValueError:
            out.append(0)
    return tuple(out)


def check_update(local_version=None, manifest=None, refresh=False):
    """版本自检（build110）：实时云端 → 云端缓存 → 本地清单 → 明确失败。

    refresh=True（菜单点「检查更新」）：强制实时 GET，不再只读启动期缓存。
    False（启动期自动检查）：用缓存、静默、不打扰用户。
    清单必须通过 verify_manifest 才参与版本判定；拿不到或校验失败一律
    ok=False，UI 不得再写「当前已是最新版本」。
    旧字段 local/latest/has_new/notes/url/checked_at/offline/source 全部保留，
    新增 ok/verified/reason/fresh/changelog/size/md5/file。
    绝不启动任何外部升级器（历史实现会去拉 原程序 的 OXUpdate.exe）。
    """
    local = local_version or brand.APP_VERSION
    man = None
    source = '离线（未取到清单）'
    fresh = False
    reason = ''

    if manifest is not None:
        man, source = manifest, '传入清单'
    elif refresh:
        got = fetch_update_manifest(force=True, timeout=5.0)
        if got is not None:
            man, source, fresh = got, '云端实时', True
        else:
            reason = '实时检查失败（%s）' % (_ONLINE['err'] or '网络不可达')
            if _ONLINE['man'] is not None:
                man, source = _ONLINE['man'], '云端缓存'
    if man is None and _ONLINE['man'] is not None:
        man = _ONLINE['man']
        source = source if source != '离线（未取到清单）' else '在线清单'
    if man is None:
        for p in (os.path.join(HERE, 'update.json'), _yal('update.json')):
            if os.path.isfile(p):
                try:
                    with open(p, encoding='utf-8') as fp:
                        man = json.load(fp)
                    source = '本地清单'
                    break
                except Exception as ex:
                    man = None
                    reason = '本地清单读取失败：%s' % ex

    offline = man is None
    vok, vreason = (verify_manifest(man) if not offline
                    else (False, '未取到任何版本清单'))
    verified = bool(vok)
    if offline:
        reason = reason or '未连接更新服务器，也没有可用的本地清单'
    elif not verified:
        reason = '云端清单校验失败：%s' % vreason

    latest = local
    has_new = False
    if verified:
        latest = str(man.get('version') or local)
        if version_tuple(latest) < version_tuple(local):
            latest = local        # 线上清单落后时不显示「最新版本比当前还旧」
        has_new = version_tuple(latest) > version_tuple(local)

    hist = (man or {}).get('changelog')
    if not isinstance(hist, list) or not hist:
        hist = list(changelog.HISTORY)   # 离线也有全部逐版更新日志
    else:
        # ★ 2026-12-16（1.3.23）：云端清单历史上只带最近 10 条，
        #   而 changelog.HISTORY 是「唯一真源」，含全部已发布版本。
        #   云端已有条目保留云端文案，缺的版本由本地 HISTORY 按版本号补齐，
        #   保证「检查更新」窗在任何情况下都能看到所有更新日志。
        seen = {str(x.get('version')) for x in hist if isinstance(x, dict)}
        hist = hist + [x for x in changelog.HISTORY
                       if x.get('version') not in seen]
    return {
        'ok': bool(verified and not offline),
        'local': local,
        'latest': latest,
        'has_new': has_new,
        'notes': (man or {}).get('notes') or '',
        'url': ((man or {}).get('url') or (man or {}).get('download')
                or brand.SITE_HOME),
        # build112：软件端直接下载必须用真正的安装包地址，
        # 不能拿清单里的产品页 url（旧「打开下载页」跳的就是它）。
        'download': (man or {}).get('download') or '',
        'checked_at': time.strftime('%Y-%m-%d %H:%M:%S'),
        'offline': offline,
        'source': source,
        'verified': verified,
        'reason': reason or ('校验通过' if verified else ''),
        'fresh': fresh,
        'changelog': hist,
        'size': (man or {}).get('size') or 0,
        'md5': (man or {}).get('md5') or '',
        'file': (man or {}).get('file') or '',
    }


def failed_result(reason, local_version=None):
    """检查动作本身抛异常时的统一「失败」结果（build111，纯函数可单测）。

    UI 后台线程里任何异常都必须落成一张能显示的失败态结果窗，
    绝不能因为异常就把窗口关掉、更不能假报「已是最新版本」。
    字段与 check_update() 返回值完全同构，update_report_html 可直接渲染。
    """
    return {
        'ok': False,
        'local': local_version or brand.APP_VERSION,
        'latest': '',
        'has_new': False,
        'notes': '',
        'url': brand.SITE_HOME,
        'checked_at': time.strftime('%Y-%m-%d %H:%M:%S'),
        'offline': True,
        'source': '本次检查失败',
        'verified': False,
        'reason': str(reason or '检查更新失败'),
        'fresh': False,
        'changelog': list(changelog.HISTORY),
        'size': 0,
        'md5': '',
        'file': '',
    }


def update_report_html(res, build=''):
    """把 check_update 结果渲染成弹窗 HTML（纯函数，离线可直接断言）。

    三态：发现新版 / 已是最新（仅当 ok=True）/ 无法确认（离线或校验失败）。
    无论哪态都显示**全部**逐版更新日志（1.3.23 起不再截断为 5 条）；
    云端文本一律 escape，避免清单内容注入。
    """
    def e(s):
        return _html.escape(str(s if s is not None else ''), quote=True)

    ok, has = bool(res.get('ok')), bool(res.get('has_new'))
    if not ok:
        title = '无法确认是否有新版本'
        lead = ('本次没有拿到通过校验的版本清单，<b>不据此判断是否为最新版本</b>。'
                '请检查网络后点「重新检查」。')
    elif has:
        title = '发现新版本 %s' % e(res.get('latest'))
        lead = ('云端有比本机更新的版本，点下方「下载更新」即可在软件内直接下载；'
                '下载完自动核对大小与 MD5，不跳下载页。')
    else:
        stale = (not res.get('fresh')) and bool(res.get('reason'))
        title = ('按上次云端结果：当前已是最新版本' if stale
                 else '当前已是最新版本')
        lead = ('本次实时联网未成功，以下为最近一次通过校验的云端结果。'
                if stale else '云端版本清单已校验，与本机版本一致。')

    md5 = str(res.get('md5') or '')
    short_md5 = ((md5[:8] + '…' + md5[-4:]) if len(md5) == 32
                 else ('（未提供）' if not md5 else e(md5[:24])))
    size = res.get('size') or 0
    size_txt = ('%.1f MB' % (size / 1048576.0)
                if isinstance(size, int) and size > 0 else '（未提供）')
    rows = [
        ('当前版本', '%s%s' % (e(res.get('local')),
                            (' · ' + e(build)) if build else '')),
        ('云端版本', e(res.get('latest') or '—') if ok else '—'),
        ('检查时间', e(res.get('checked_at'))),
        ('检查方式', e(res.get('source'))
         + ('（本次实时联网）' if res.get('fresh') else '')),
        ('清单校验', '通过' if res.get('verified')
         else '未通过：' + e(res.get('reason'))),
        ('安装包', e(res.get('file') or '—')),
        ('大小 / MD5', '%s / %s' % (size_txt, short_md5)),
    ]
    out = ['<h3>%s</h3><p>%s</p>' % (title, lead)]
    out.append('<p>' + '<br/>'.join('%s：%s' % (k, v) for k, v in rows) + '</p>')
    if res.get('reason') and res.get('reason') != '校验通过':
        out.append('<p><b>%s：</b>%s</p>'
                   % ('原因' if not ok else '说明', e(res.get('reason'))))
    if has and res.get('notes'):
        out.append('<p>版本说明：%s</p>' % e(res.get('notes')))
    hist = res.get('changelog') or []
    out.append('<hr/><h3>更新日志（全部 %d 个版本）</h3>' % len(hist))
    if not hist:
        out.append('<p>（暂无更新日志）</p>')
    else:
        out.append('<ul>')
        for it in hist:
            if not isinstance(it, dict):
                continue
            out.append('<li><b>%s · %s</b>　%s'
                       % (e(it.get('version')), e(it.get('date')),
                          e(it.get('summary'))))
            items = it.get('items')
            if isinstance(items, list) and items:
                out.append('<ul>'
                           + ''.join('<li>%s</li>' % e(x) for x in items)
                           + '</ul>')
            out.append('</li>')
        out.append('</ul>')
    out.append('<p>本程序不使用任何外部升级器；'
               '软件端下载的安装包会自动按上面大小 / MD5 校验，'
               '不跳转下载页、不自动运行安装包。</p>')
    return ''.join(out)


# ---------------------------------------------------------------------------
# 5. 开机自动运行
# ---------------------------------------------------------------------------
_RUN_KEY = r'Software\Microsoft\Windows\CurrentVersion\Run'
_RUN_NAME = 'YalanDesktopManager'


def autostart_command():
    """当前进程对应的启动命令（打包后是 exe，源码运行是 python run.py）。"""
    import sys
    if getattr(sys, 'frozen', False):
        return '"%s"' % sys.executable
    exe = sys.executable
    entry = os.path.join(HERE, 'run.py')
    return '"%s" "%s"' % (exe, entry)


def autostart_get():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as k:
            try:
                val, _ = winreg.QueryValueEx(k, _RUN_NAME)
                return bool(val)
            except FileNotFoundError:
                return False
    except Exception:
        return False


def autostart_set(enable):
    """写/删 HKCU Run 项。返回最终状态（True/False）。"""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0,
                            winreg.KEY_SET_VALUE) as k:
            if enable:
                winreg.SetValueEx(k, _RUN_NAME, 0, winreg.REG_SZ,
                                  autostart_command())
            else:
                try:
                    winreg.DeleteValue(k, _RUN_NAME)
                except FileNotFoundError:
                    pass
        return autostart_get()
    except Exception:
        return autostart_get()


# ---------------------------------------------------------------------------
# 6. 使用次数（按使用次数排序的真实数据）
# ---------------------------------------------------------------------------
def usage_map(items):
    """给条目补 usage 字段（无记录为 0），供排序。"""
    out = []
    for it in items or []:
        d = dict(it)
        try:
            import desktop_data
            d['usage'] = desktop_data.usage_of(d.get('path'))
        except Exception:
            d.setdefault('usage', 0)
        out.append(d)
    return out


if __name__ == '__main__':
    td = tempfile.mkdtemp(prefix='yal_maint_')
    for n in ('a.txt', 'b.png'):
        open(os.path.join(td, n), 'w').close()
    print('桌面条目:', [e['name'] for e in desktop_entries(td)])
    print('导入:', import_desktop(td, [], '文件', '桌面文件'))
    print('失效:', invalid_entries([{'name': 'x', 'path': 'Z:\\nope.exe'}]))
    print('自启:', autostart_get())
    print('版本:', check_update())
    p, n = export_config(os.path.join(td, 'bk.zip'))
    print('导出:', p, n, '文件')
    print('清单:', read_config_manifest(p)['app_version'])
    shutil.rmtree(td, ignore_errors=True)
