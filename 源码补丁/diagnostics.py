# -*- coding: utf-8 -*-
"""亚蓝桌面管家 —— 运行诊断（1.3.24，纯逻辑、可离线单测）

用户可见目标：软件万一报错 / 后台线程崩了，能自己留下线索；右键「导出诊断信息」
一键打包给客服排查，不用再靠「截图 + 回忆当时点了什么」。

设计约束（发布铁律，改动前必读）：
  · 只写用户数据目录 brand.DATA_DIR 下的 diagnostics\\，
    绝不写进安装目录；公开包里零诊断文件（_yal 本就在排除表内）。
  · 只记异常类型 / 摘要 / 调用栈 / 版本 / 线程名，不记录收纳内容、
    图标路径列表、账号、密码、网址内容。
  · 调用栈里的用户主目录替换成 ~，避免把本机用户名带出去。
  · 单条上限 8KB、每次运行上限 200 条、目录总量上限 5MB，绝不刷爆磁盘。
  · 钩子自身任何异常都吞掉，绝不影响主程序。

本模块不依赖 PyQt，便于纯逻辑验收直接 import。
"""
import io
import json
import os
import sys
import threading
import time
import traceback
import zipfile

import brand

MAX_RECORDS = 200
MAX_TRACE = 8000
MAX_DIR_BYTES = 5 * 1024 * 1024
_LOCK = threading.Lock()
_INSTALLED = False
_COUNT = 0
_ORIG_MAIN_HOOK = None
_ORIG_THREAD_HOOK = None


def diag_dir():
    return os.path.join(brand.DATA_DIR, 'diagnostics')


def log_path():
    return os.path.join(diag_dir(), 'errors.jsonl')


def default_export_dir():
    d = os.path.join(os.path.expanduser('~'), 'Downloads')
    return d if os.path.isdir(d) else brand.DATA_DIR


def _mask(text):
    """把本机用户目录抹成 ~，栈里可能带 C:\\Users\\<name>。"""
    s = str(text or '')
    home = os.path.expanduser('~')
    for x in (home, home.replace('\\', '/')):
        if x:
            s = s.replace(x, '~')
    return s


def _prune():
    """总量超 5MB 时按 mtime 删最旧的 jsonl（不动今天的）。"""
    try:
        d = diag_dir()
        fs = [os.path.join(d, n) for n in os.listdir(d)
              if n.endswith('.jsonl') and os.path.isfile(os.path.join(d, n))]
        total = sum(os.path.getsize(p) for p in fs)
        if total <= MAX_DIR_BYTES:
            return
        for p in sorted(fs, key=lambda x: os.path.getmtime(x)):
            if total <= MAX_DIR_BYTES:
                break
            if os.path.basename(p) == os.path.basename(log_path()):
                continue                      # 当天日志留着，先删历史
            try:
                total -= os.path.getsize(p)
                os.remove(p)
            except Exception:
                pass
    except Exception:
        pass


def record(where, exc_type=None, exc=None, tb=None, thread_name=''):
    """写一条 JSONL。返回 dict，任何失败都不抛异常。"""
    global _COUNT
    with _LOCK:
        if _COUNT >= MAX_RECORDS:
            return dict(ok=False, reason='本次运行诊断记录已达上限')
        _COUNT += 1
        try:
            et = type(exc).__name__ if exc is not None else str(exc_type or 'Exception')
            msg = _mask(str(exc))[:1000]
            if tb is not None:
                stack = ''.join(traceback.format_exception(exc_type, exc, tb))
            elif exc is not None:
                stack = ''.join(traceback.format_exception(type(exc), exc,
                                                           exc.__traceback__))
            else:
                stack = ''
            stack = _mask(stack)[:MAX_TRACE]
            row = dict(time=time.strftime('%Y-%m-%d %H:%M:%S'),
                       version=getattr(brand, 'APP_VERSION', ''),
                       where=str(where or '')[:80],
                       thread=str(thread_name or '')[:80],
                       type=str(et)[:120], message=msg, traceback=stack)
            os.makedirs(diag_dir(), exist_ok=True)
            with io.open(log_path(), 'a', encoding='utf-8') as f:
                f.write(json.dumps(row, ensure_ascii=False) + '\n')
            _prune()
            return dict(ok=True, path=log_path())
        except Exception as ex:
            return dict(ok=False, reason='%s: %s' % (type(ex).__name__, str(ex)[:160]))


def _hook_main(t, v, tb):
    try:
        record('main', t, v, tb, 'MainThread')
    except Exception:
        pass
    try:
        # 链式保留 run.py 原有的 _excepthook（写 crash.log + 弹错误框），
        # 不能只调 sys.__excepthook__，否则老的诊断能力会悄悄退化。
        hook = _ORIG_MAIN_HOOK or sys.__excepthook__
        hook(t, v, tb)
    except Exception:
        pass


def _hook_thread(args):
    try:
        th = getattr(args, 'thread', None)
        record('thread', getattr(args, 'exc_type', None),
               getattr(args, 'exc_value', None),
               getattr(args, 'exc_traceback', None),
               getattr(th, 'name', ''))
    except Exception:
        pass
    try:
        hook = _ORIG_THREAD_HOOK or getattr(threading, '__excepthook__', None)
        if hook is not None:
            hook(args)
    except Exception:
        pass


def install():
    """安装全局异常钩子。幂等；链式保留原钩子，任何失败都不阻断程序启动。"""
    global _INSTALLED, _ORIG_MAIN_HOOK, _ORIG_THREAD_HOOK
    with _LOCK:
        if _INSTALLED:
            return True
        _INSTALLED = True
    try:
        _ORIG_MAIN_HOOK = sys.excepthook
        if hasattr(threading, 'excepthook'):
            _ORIG_THREAD_HOOK = threading.excepthook
        sys.excepthook = _hook_main
        if hasattr(threading, 'excepthook'):
            threading.excepthook = _hook_thread
    except Exception:
        pass
    return True


def errors(limit=200):
    """返回最近 limit 条记录（最新在前），供导出 / 单测用。"""
    try:
        rows = []
        with io.open(log_path(), encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rows.append(json.loads(line))
                except Exception:
                    continue
        return rows[-limit:][::-1]
    except Exception:
        return []


def export(dest=None):
    """把诊断记录 + 环境摘要打成一个 zip，返回结构化 dict。"""
    try:
        rows = errors()
        d = dest or default_export_dir()
        os.makedirs(d, exist_ok=True)
        name = 'YlanDM_诊断_%s.zip' % time.strftime('%Y%m%d_%H%M%S')
        path = os.path.join(d, name)
        summary = (
            '亚蓝桌面管家 诊断信息\n'
            '导出时间：%s\n'
            '程序版本：%s\n'
            '记录条数：%d\n'
            '系统：%s / Python %s\n\n'
            '说明：本文件只含程序异常类型与调用栈，不含收纳内容、账号、'
            '密码或网址记录；路径中的用户目录已替换为 ~。\n'
            % (time.strftime('%Y-%m-%d %H:%M:%S'),
               getattr(brand, 'APP_VERSION', ''), len(rows),
               sys.platform, sys.version.split()[0]))
        with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
            z.writestr('诊断说明.txt', summary)
            z.writestr('errors.jsonl', ''.join(
                json.dumps(r, ensure_ascii=False) + '\n' for r in rows))
        return dict(ok=True, path=path, count=len(rows), reason='')
    except Exception as ex:
        return dict(ok=False, path='', count=0,
                    reason='%s: %s' % (type(ex).__name__, str(ex)[:160]))
