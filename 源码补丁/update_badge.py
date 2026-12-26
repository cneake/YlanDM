# -*- coding: utf-8 -*-
"""build269：标题栏「可升级」徽标（圆圈内 ↑）+ 一键升级的纯逻辑。

为什么单独成模块、且不动 paint.py：
  · 徽标是主窗的**子控件**，实时画在首帧缓存 PNG 之上 —— 不碰 paint.py /
    brand.py，渲染指纹不变，首帧缓存继续命中（启动秒出画面不回退）。
  · 「已发现的新版本」落盘到 _yal/update_state.json，下次启动不必等 17s
    的静默联网检测才亮徽标；清单里版本不比本机新就自动熄灯。
  · Windows 下运行中的 exe 与已加载 DLL 不能被覆盖，替换只能放在程序退出
    之后做：这里只负责生成一段 .cmd，由主窗在退出前分离启动。
    路径含非 ASCII 字符时 bat 会被 cmd 按 GBK 读坏，故一律拒绝自动安装、
    退回「下载完成，请手动解压」，绝不赌。
"""
import json
import os
import re
import time

STATE_NAME = 'update_state.json'
BADGE_SIZE = 18
BADGE_POS = (136, 2)      # 标题栏：品牌名右侧、最小化按钮左侧的纯皮肤空白
STAGING_DIR = 'update_staging'
BACKUP_DIR = 'update_backup'


# ---------------------------------------------------------------- 版本状态
def _vt(v):
    """'1.2.10' → (1,2,10)；非法串按 (0,) 处理（永不判定为更新）。"""
    out = []
    for part in str(v or '').replace('-', '.').split('.'):
        try:
            out.append(int(part))
        except (TypeError, ValueError):
            break
    return tuple(out) if out else (0,)


def is_newer(remote, local):
    """线上版本是否严格高于本机。空串/乱码一律 False，绝不误报「有新版本」。"""
    r, l = _vt(remote), _vt(local)
    return bool(r) and r > l


def state_path(root):
    return os.path.join(str(root), STATE_NAME)


def load_state(root):
    """读「已发现的新版本」；坏文件返回空字典，绝不影响启动。"""
    try:
        with open(state_path(root), encoding='utf-8') as fp:
            d = json.load(fp)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def save_state(root, version, build='', local=''):
    """原子写：tmp + os.replace。写不进去也不抛（只是下次启动少一次秒亮）。"""
    p = state_path(root)
    tmp = p + '.tmp'
    data = {'version': str(version or ''),
            'build': str(build or ''),
            'local': str(local or ''),
            'seen_at': int(time.time())}
    try:
        os.makedirs(os.path.dirname(p) or '.', exist_ok=True)
        with open(tmp, 'w', encoding='utf-8') as fp:
            json.dump(data, fp, ensure_ascii=False)
        os.replace(tmp, p)
        return True
    except Exception:
        try:
            os.path.exists(tmp) and os.remove(tmp)
        except Exception:
            pass
        return False


def clear_state(root):
    try:
        os.remove(state_path(root))
    except Exception:
        pass


def badge_tip(version):
    v = str(version or '').strip()
    return ('发现新版本 %s · 点击一键升级' % v) if v else '发现新版本 · 点击一键升级'


# ------------------------------------------------------- 升级失败策略（防复发）
# 2026-12-22 事故：静默安装被第三方进程占用 DLL，rc=5 回滚；脚本既无失败
# 次数也无冷却，状态文件一直记着「发现新版本」，于是每次启动都亮徽标 +
# 提示「上次升级未完成，请重新检查更新」，用户反复点、反复失败，形成闭环。
# 这里把「什么时候还允许提示/一键升级」收敛成纯函数，可独立单测：
#   目标版本变了（新版发布）→ 重新给机会；连续 3 次失败 → 该版本静默；
#   本机版本已达到目标 → 自愈清状态，绝不亮幽灵徽标。
POLICY_NAME = 'update_policy.json'
MAX_FAILS = 3                       # 同一版本连续失败上限，达到后不再提示
COOLDOWN_STEPS = (0, 3600, 21600)  # 第 1/2 次失败后的退避秒数（1h / 6h）
SUPPRESS_SECONDS = 7 * 86400       # 达上限后的长期静默（仍留手动检查出口）


def policy_path(root):
    return os.path.join(str(root), POLICY_NAME)


def load_policy(root):
    """读失败策略；不存在/坏文件一律返回空字典，绝不影响启动。"""
    try:
        with open(policy_path(root), encoding='utf-8') as fp:
            d = json.load(fp)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def save_policy(root, policy):
    """原子写（tmp + os.replace）；写不进去返回 False，不抛。"""
    p = policy_path(root)
    tmp = p + '.tmp'
    try:
        os.makedirs(os.path.dirname(p) or '.', exist_ok=True)
        with open(tmp, 'w', encoding='utf-8') as fp:
            json.dump(policy or {}, fp, ensure_ascii=False)
        os.replace(tmp, p)
        return True
    except Exception:
        try:
            os.path.exists(tmp) and os.remove(tmp)
        except Exception:
            pass
        return False


def clear_policy(root):
    try:
        os.remove(policy_path(root))
    except Exception:
        pass


def _int(v, default=0):
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def should_offer_upgrade(policy, target, local, now=None):
    """是否还允许「亮徽标 / 轻提示 / 一键升级」。返回 (bool, 原因)。

    原因取值：current（本机已达标，应自愈）、skipped、too_many_failures、
    cooldown、ok。期望由需求推导，不看实现内部字段以外的任何东西。
    """
    now = (int(time.time()) if now is None else _int(now, int(time.time())))
    p = policy if isinstance(policy, dict) else {}
    t = str(target or '')
    if not is_newer(t, str(local or '')):
        return False, 'current'
    if str(p.get('skip_version') or '') == t:
        return False, 'skipped'
    if _int(p.get('fail_count')) >= MAX_FAILS:
        return False, 'too_many_failures'
    if now < _int(p.get('suppressed_until')):
        return False, 'cooldown'
    return True, 'ok'


def record_failure(policy, target, rc=None, now=None):
    """记一次安装失败，返回新策略字典（不改入参）。换目标版本即重置计数。"""
    now = (int(time.time()) if now is None else _int(now, int(time.time())))
    t = str(target or '')
    p = dict(policy) if isinstance(policy, dict) else {}
    if str(p.get('target') or '') != t:
        p = {'target': t, 'fail_count': 0, 'skip_version': ''}
    n = _int(p.get('fail_count')) + 1
    p['target'] = t
    p['fail_count'] = n
    p['last_fail_at'] = now
    p['last_rc'] = rc
    secs = (SUPPRESS_SECONDS if n >= MAX_FAILS
            else COOLDOWN_STEPS[min(n, len(COOLDOWN_STEPS) - 1)])
    p['suppressed_until'] = now + secs
    return p


def record_success(policy, target):
    """装成功（或已在目标版本）→ 清空失败记录，保留用户手动跳过项之外的一切。"""
    return {}


def skip_version(policy, target):
    p = dict(policy) if isinstance(policy, dict) else {}
    p['skip_version'] = str(target or '')
    return p


def failure_advice(rc):
    """把 Inno 返回码翻成小白能照做的一句话（面向小白：说原因 + 下一步）。"""
    r = _int(rc, -1)
    if r == 5:
        return ('有别的程序占用了程序文件（常见于游戏、安全软件），'
                '关掉它之后再试')
    if r == 1:
        return '安装包写入失败，可手动双击安装包安装'
    if r == 2:
        return '安装被取消，可稍后重试'
    return '升级未完成，旧版本已保留，可稍后手动检查更新'


def parse_failure_flag(text):
    """从升级脚本写的 upgrade_failed.flag 里取出 rc；没有则 None。"""
    m = re.search(r'rc\s*=\s*(\d+)', str(text or ''))
    return int(m.group(1)) if m else None


def self_heal(root, local):
    """启动自愈：本机已达到（或超过）记录的目标版本 → 清状态与失败策略。

    覆盖今晚真实情形：新版 exe 其实已落地，但 update_state.json 还停在
    「本机 1.3.25 / 发现 1.3.26」，upgrade_failed.flag 也还在。
    返回是否真的清理过（幂等）。
    """
    healed = False
    st = load_state(root)
    if st and not is_newer(str(st.get('version') or ''), str(local or '')):
        clear_state(root)
        healed = True
    p = load_policy(root)
    if p and not is_newer(str(p.get('target') or ''), str(local or '')):
        clear_policy(root)
        healed = True
    return healed


# ---------------------------------------------------------------- 安装脚本
def path_is_ascii(p):
    try:
        str(p).encode('ascii')
        return True
    except (UnicodeEncodeError, AttributeError):
        return False


def can_auto_install(install_dir):
    """自动替换的两个硬前提：路径纯 ASCII、目录可写。"""
    if not install_dir or not path_is_ascii(install_dir):
        return False
    return os.path.isdir(install_dir) and os.access(install_dir, os.W_OK)


def apply_script(install_dir, src_dir, log_path, exe_name='YlanDM.exe'):
    """生成「等本进程退出 → robocopy 覆盖 → 拉起新版」的批处理正文。

    只做**合并覆盖**（/E，不加 /MIR）：用户数据 _yal / _settings 不在包里，
    永远不会被删；旧版残留的多余文件留着也无害。
    """
    q = '"%s"'
    return '\r\n'.join([
        '@echo off',
        'setlocal',
        'set "SRC=%s"' % src_dir,
        'set "DST=%s"' % install_dir,
        'set "LOG=%s"' % log_path,
        'set "EXE=%s"' % exe_name,
        '>>"%LOG%" echo [%date% %time%] 等待旧进程退出',
        'set /a TRIES=0',
        ':wait',
        'tasklist /FI "IMAGENAME eq %EXE%" 2>nul | find /I "%EXE%" >nul',
        'if not errorlevel 1 (',
        '  set /a TRIES+=1',
        '  if %TRIES% geq 20 (',
        '    >>"%LOG%" echo [%date% %time%] 等待超时，强制结束旧进程',
        '    taskkill /F /IM %EXE% >nul 2>&1',
        '    timeout /t 2 /nobreak >nul',
        '  ) else (',
        '    timeout /t 1 /nobreak >nul',
        '    goto wait',
        '  )',
        ')',
        # 2026-12-15 事故修复：升级前先备份用户数据，替换时再硬排除。
        # 历史事故：发布包误带 user_items.json={}，robocopy /E 覆盖后
        # 用户多年收纳的图标全没了，且当时没有任何备份可回滚。
        '>>"%LOG%" echo [%date% %time%] 备份用户数据',
        'if not exist "%DST%\\_yal\\update_backup\\data_before_upgrade" mkdir "%DST%\\_yal\\update_backup\\data_before_upgrade"',
        'robocopy "%DST%" "%DST%\\_yal\\update_backup\\data_before_upgrade" user_items.json cats_user.json ui_prefs.json userdata_rev.json /R:1 /W:1 /NFL /NDL /NJH /NJS >>"%LOG%" 2>&1',
        '>>"%LOG%" echo [%date% %time%] 开始替换',
        'robocopy "%SRC%" "%DST%" /E /R:2 /W:1 /NFL /NDL /NJH /NJS /XF user_items.json cats_user.json ui_prefs.json userdata_rev.json *.bak_* /XD _yal _settings ylan_team_data >>"%LOG%" 2>&1',
        'if errorlevel 8 (',
        '  >>"%LOG%" echo [%date% %time%] robocopy 失败，保留旧版',
        '  >>"%LOG%" echo 失败：文件未替换，请手动解压安装包。',
        # 与 exe 安装分支统一留标记，软件启动后走同一套失败计数/冷却/人话提示
        '  >>"%DST%\\_yal\\update_backup\\upgrade_failed.flag" echo 升级未完成（rc=8），旧版本已保留；日志：_yal\\update_backup\\apply_update.log',
        ') else (',
        '  >>"%LOG%" echo [%date% %time%] 替换完成',
        '  if exist "%DST%\\_yal\\update_policy.json" del "%DST%\\_yal\\update_policy.json"',
        ')',
        'start "" "%DST%\\%EXE%"',
        'endlocal',
        'del "%~f0"',
        '',
    ])


def write_apply_script(install_dir, src_dir, root, exe_name='YlanDM.exe'):
    """把批处理写到 _yal 下并返回路径；编码失败/路径不可写时返回 ''。"""
    if not can_auto_install(install_dir):
        return ''
    d = os.path.join(str(root), BACKUP_DIR)
    try:
        os.makedirs(d, exist_ok=True)
    except Exception:
        return ''
    p = os.path.join(d, 'apply_update.cmd')
    log = os.path.join(d, 'apply_update.log')
    body = apply_script(install_dir, src_dir, log, exe_name)
    try:
        with open(p, 'w', encoding='gbk', newline='\r\n') as fp:
            fp.write(body)
        return p
    except Exception:
        try:
            os.remove(p)
        except Exception:
            pass
        return ''


def staging_root(root, version):
    """解压暂存目录：_yal/update_staging/<version>/ 。"""
    return os.path.join(str(root), STAGING_DIR, str(version or 'new'))


# 2026-12-01 参考 GenHub 备份（installer.nsi 的 PassiveMode）改：
# 升级时用 /SILENT —— 显示 Inno 自己的进度窗口、用户零点击、装完自动关，
# 而不是 /VERYSILENT 全程隐形 + 一个隐藏 cmd 脚本死等（今早「无法安装」的体感来源）。
# /SUPPRESSMSGBOXES 不弹确认框，/NORESTART 不重启系统。
SETUP_SILENT_ARGS = '/SILENT /SUPPRESSMSGBOXES /NORESTART'


def can_auto_install_setup(install_dir):
    """静默安装门禁：目录存在且可写即可。

    不沿用 can_auto_install 的纯 ASCII 限制 —— 正式安装版目录是
    {localappdata}\\亚蓝桌面管家（中文），Inno Setup 原生支持 Unicode
    路径，批处理按 gbk 写出可完整编码中文目标目录；ASCII 门禁会把
    全部安装版用户挡在自动升级外。
    """
    if not install_dir:
        return False
    return os.path.isdir(install_dir) and os.access(install_dir, os.W_OK)


def setup_script(install_dir, setup_path, log_path, exe_name='YlanDM.exe'):
    """生成「等本进程退出 → 静默运行安装包(/DIR=当前目录) → 拉起新版」正文。

    Inno Setup 6 静默参数：/VERYSILENT 不出向导、/SUPPRESSMSGBOXES 不弹框、
    /NORESTART 不重启系统；/DIR 把安装目标钉死在当前程序目录，桌面快捷
    方式与用户数据全部原地不动。
    """
    q = '"%s"'
    return '\r\n'.join([
        '@echo off',
        'setlocal',
        'set "SETUP=%s"' % setup_path,
        'set "DST=%s"' % install_dir,
        'set "LOG=%s"' % log_path,
        'set "EXE=%s"' % exe_name,
        '>>"%LOG%" echo [%date% %time%] 等待旧进程退出',
        'set /a TRIES=0',
        ':wait',
        'tasklist /FI "IMAGENAME eq %EXE%" 2>nul | find /I "%EXE%" >nul',
        'if not errorlevel 1 (',
        '  set /a TRIES+=1',
        '  if %TRIES% geq 20 (',
        '    >>"%LOG%" echo [%date% %time%] 等待超时，强制结束旧进程',
        '    taskkill /F /IM %EXE% >nul 2>&1',
        '    timeout /t 2 /nobreak >nul',
        '  ) else (',
        '    timeout /t 1 /nobreak >nul',
        '    goto wait',
        '  )',
        ')',
        # 2026-12-15：安装版升级同样先备份用户数据，防止发布包误带
        # 用户状态文件时被 Inno 覆盖（与 zip 分支同一事故）。
        '>>"%LOG%" echo [%date% %time%] 备份用户数据',
        'if not exist "%DST%\\_yal\\update_backup\\data_before_upgrade" mkdir "%DST%\\_yal\\update_backup\\data_before_upgrade"',
        'robocopy "%DST%" "%DST%\\_yal\\update_backup\\data_before_upgrade" user_items.json cats_user.json ui_prefs.json userdata_rev.json /R:1 /W:1 /NFL /NDL /NJH /NJS >>"%LOG%" 2>&1',
        '>>"%LOG%" echo [%date% %time%] 开始安装（显示进度、无需点击）',
        # 2026-12-22：必须带 /LOG。Inno 静默安装失败时 stdout 是空的，只写
        # 「安装失败」永远查不出原因（今晚 rc=5：RestartManager 关不掉占用
        # VCRUNTIME140.dll 的第三方进程，抑制弹窗后默认 Abort → 回滚 → 徽标常亮）。
        '"%SETUP%" ' + SETUP_SILENT_ARGS + ' /DIR="%DST%" /LOG="%LOG%.inno" >>"%LOG%" 2>&1',
        'set "RC=%ERRORLEVEL%"',
        '>>"%LOG%" echo [%date% %time%] 安装结束 rc=%RC%',
        # GenHub 备份里的升级设计：失败要看得见、旧版要留得住。
        # Inno 安装失败自身会回滚；这里只留中文标记，下次启动由软件提示一次。
        'if errorlevel 1 (',
        '  >>"%LOG%" echo [%date% %time%] 安装失败，保留旧版；详见 %LOG%.inno',
        '  >>"%DST%\\_yal\\update_backup\\upgrade_failed.flag" echo 升级未完成（rc=%RC%），旧版本已保留；日志：_yal\\update_backup\\apply_setup_update.log.inno',
        ') else (',
        '  >>"%LOG%" echo [%date% %time%] 安装完成',
        '  if exist "%DST%\\_yal\\update_backup\\upgrade_failed.flag" del "%DST%\\_yal\\update_backup\\upgrade_failed.flag"',
        # 装成功就把失败计数清零，避免下一版本被旧失败记录误锁
        '  if exist "%DST%\\_yal\\update_policy.json" del "%DST%\\_yal\\update_policy.json"',
        ')',
        'start "" "%DST%\\%EXE%"',
        'endlocal',
        'del "%~f0"',
        '',
    ])


def write_setup_script(install_dir, setup_path, root, exe_name='YlanDM.exe'):
    """把静默安装批处理写到 _yal 下并返回路径；不可写时返回 ''。"""
    if not can_auto_install_setup(install_dir):
        return ''
    if not setup_path or not os.path.isfile(setup_path):
        return ''
    d = os.path.join(str(root), BACKUP_DIR)
    try:
        os.makedirs(d, exist_ok=True)
    except Exception:
        return ''
    p = os.path.join(d, 'apply_setup_update.cmd')
    log = os.path.join(d, 'apply_setup_update.log')
    body = setup_script(install_dir, setup_path, log, exe_name)
    try:
        with open(p, 'w', encoding='gbk', newline='\r\n') as fp:
            fp.write(body)
        return p
    except Exception:
        try:
            os.remove(p)
        except Exception:
            pass
        return ''


def zip_root_dir(extract_dir):
    """发布包内层是 YlanDM/ 前缀（真实 703 条：YlanDM/... + 使用说明.txt）。

    优先返回 <extract>/YlanDM；没有这一层就退回解压根目录。
    """
    inner = os.path.join(str(extract_dir), 'YlanDM')
    if os.path.isdir(inner):
        return inner
    return str(extract_dir)


# ---------------------------------------------------------------- Qt 徽标
try:
    from PyQt5.QtCore import QRectF, Qt
    from PyQt5.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPen, QPolygonF
    from PyQt5.QtCore import QPointF
    from PyQt5.QtWidgets import QWidget
except Exception:                                   # 无头/纯逻辑环境可只 import 函数
    QWidget = object


class UpdateBadge(QWidget):
    """标题栏上的圆圈 ↑：18px，鼠标悬停变亮，点击触发一键升级。"""

    def __init__(self, parent=None, on_click=None):
        QWidget.__init__(self, parent)
        self._on_click = on_click
        self._hover = False
        self.setFixedSize(BADGE_SIZE, BADGE_SIZE)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setToolTip(badge_tip(''))

    def set_version(self, version):
        self.setToolTip(badge_tip(version))

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        w = float(self.width())
        box = QRectF(0.5, 0.5, w - 1.0, w - 1.0)
        g = QLinearGradient(0.0, 0.0, 0.0, w)
        if self._hover:
            g.setColorAt(0.0, QColor(96, 186, 252))
            g.setColorAt(1.0, QColor(26, 132, 214))
        else:
            g.setColorAt(0.0, QColor(72, 172, 246))
            g.setColorAt(1.0, QColor(20, 116, 202))
        p.setBrush(QBrush(g))
        p.setPen(QPen(QColor(255, 255, 255, 235), 1.0))
        p.drawEllipse(box)
        # 上箭头：杆 3.6px、头 8px，几何取整避免 18px 下发虚
        cx = w / 2.0
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(QColor(255, 255, 255)))
        head = QPolygonF([QPointF(cx, 4.2), QPointF(cx - 4.6, 9.2),
                          QPointF(cx + 4.6, 9.2)])
        p.drawPolygon(head)
        p.drawRect(QRectF(cx - 1.7, 8.4, 3.4, 5.4))

    def enterEvent(self, ev):
        self._hover = True
        self.update()
        ev.accept()

    def leaveEvent(self, ev):
        self._hover = False
        self.update()
        ev.accept()

    def mousePressEvent(self, ev):
        ev.accept()
        if ev.button() == Qt.LeftButton and self._on_click is not None:
            try:
                self._on_click()
            except Exception:
                pass
