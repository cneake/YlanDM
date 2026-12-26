# -*- coding: utf-8 -*-
"""亚蓝桌面管家 —— 软件端更新包下载器（build112；1.3.24 起支持断点续传）

用户要求「不要下载页，有更新直接在软件端下载」：
  · 从已校验的版本清单取 https 下载地址，绝不跳浏览器、绝不启动外部升级器
  · 流式下载到用户 Downloads 目录下的 <file>，先写 .part 再原子替换
  · 下载中逐块回调进度，可随时取消
  · 完成后按清单的 size + md5 逐字节校验，不通过就删掉，绝不当成功
  · 全程不抛异常到 UI 线程，返回结构化结果 dict

1.3.24 断点续传（用户：500 多 MB 的包断一次就白下）：
  · 已有 .part 时先把已有字节累计进 MD5，再带 Range: bytes=N- 续下
  · 服务器回 206 且 Content-Range 起点吻合才追加；回 200（忽略 Range）、
    416 或起点错位，一律丢弃 .part 重头下，绝不拼出错位的包
  · 取消 / 网络中断不再删 .part，返回 resumable=True，下次自动接着下
  · 大小 / MD5 校验失败仍删 .part（错包不能留着反复续传）

本模块不依赖 PyQt；URL 合法性由 download_target() 统一把关，
download() 本身只管「把字节搬到磁盘」，便于本地 HTTP 服务做真实离线回归。
"""
import hashlib
import os
import re
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit

import brand

CHUNK = 256 * 1024
_MD5_RE = re.compile(r'^[0-9a-fA-F]{32}$')


class _Cancelled(Exception):
    pass


def default_dir():
    """默认下载目录：当前用户的 Downloads（找不到就退回 DATA_DIR）。"""
    d = os.path.join(os.path.expanduser('~'), 'Downloads')
    if os.path.isdir(d):
        return d
    return os.path.join(brand.DATA_DIR, 'downloads')


def safe_name(name):
    """只取纯文件名，拒绝路径穿越 / 空名 / 盘符。"""
    s = str(name or '').replace('\\', '/').split('/')[-1]
    if not s or s in ('.', '..') or ':' in s or '\x00' in s:
        return ''
    return s


def download_target(info, dest_dir=None):
    """把「清单 / check_update 结果」翻译成可信下载任务。

    info 里的 download 必须是 https 且 URL 末段与 file 完全一致（防换包），
    size 必须是正整数、md5 必须是 32 位十六进制。任一不满足 → ok=False，
    UI 只显示原因，绝不发起请求。
    """
    bad = dict(ok=False, url='', path='', name='', size=0, md5='', reason='')
    if not isinstance(info, dict):
        return dict(bad, reason='没有可用的版本清单')
    url = str(info.get('download') or '')
    if not url.startswith('https://'):
        return dict(bad, reason='下载地址缺失或非 https（只允许软件端直连 https）')
    name = safe_name(info.get('file'))
    if not name:
        return dict(bad, reason='安装包文件名缺失或非法')
    if os.path.basename(urlsplit(url).path) != name:
        return dict(bad, reason='下载地址与安装包文件名不一致')
    size = info.get('size')
    if isinstance(size, bool) or not isinstance(size, int) or size <= 0:
        return dict(bad, reason='安装包大小缺失或非法，无法校验')
    md5 = str(info.get('md5') or '')
    if not _MD5_RE.fullmatch(md5):
        return dict(bad, reason='安装包 MD5 缺失或非法，无法校验')
    path = os.path.join(dest_dir or default_dir(), name)
    return dict(ok=True, url=url, path=path, name=name,
                size=size, md5=md5, reason='')


def _emit(progress, data):
    if progress is None:
        return
    try:
        progress(data)
    except Exception:
        pass                      # UI 回调异常不能拖垮下载线程


def _cleanup(part):
    try:
        if os.path.isfile(part):
            os.remove(part)
    except Exception:
        pass


def resume_size(path):
    """当前已保留的断点字节数（没有 .part 则为 0）。"""
    try:
        return int(os.path.getsize(path + '.part'))
    except Exception:
        return 0


def download(url, path, expected_size=0, expected_md5='', progress=None,
             cancel=None, timeout=30, chunk=CHUNK, _allow_resume=True):
    """流式下载 + 断点续传 + 大小/MD5 校验；返回结构化 dict，任何失败都不抛异常。

    progress 收到 dict(phase, got, total, percent, speed, path, resumed)；
    cancel 是 threading.Event，置位后在当前块结束时中止并**保留** .part。
    """
    part = path + '.part'
    started = time.time()
    got = 0            # 文件总字节（含本次续传前已有的部分）
    resumed = 0        # 本次从多少字节处续下
    md5 = hashlib.md5()
    try:
        os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
        # ① 断点准备：已有 .part 先把旧字节算进 MD5，保证最终摘要覆盖全文件
        if _allow_resume and os.path.isfile(part):
            sz = os.path.getsize(part)
            if sz > 0 and (not expected_size or sz < expected_size):
                with open(part, 'rb') as pf:
                    for buf in iter(lambda: pf.read(chunk), b''):
                        md5.update(buf)
                got = resumed = sz
            else:
                _cleanup(part)                 # 已满 / 超长：旧进度作废
        headers = {'User-Agent': 'YlanDM/%s' % brand.APP_VERSION,
                   'Accept': '*/*'}
        if resumed:
            headers['Range'] = 'bytes=%d-' % resumed
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            status = getattr(r, 'status', None) or r.getcode()
            if resumed:
                cr = str(r.headers.get('Content-Range') or '')
                if status != 206 or not cr.startswith('bytes %d-' % resumed):
                    # 服务器忽略 Range / 区间错位 → 丢弃进度重头下，绝不拼接
                    _cleanup(part)
                    return download(url, path, expected_size, expected_md5,
                                    progress, cancel, timeout, chunk, False)
            try:
                clen = int(r.headers.get('Content-Length') or 0)
            except (TypeError, ValueError):
                clen = 0
            total = (resumed + clen) if (status == 206 and clen) else \
                    (clen or int(expected_size or 0))
            if resumed:
                _emit(progress, dict(
                    phase='progress', got=got, total=total,
                    percent=(min(100.0, 100.0 * got / total) if total else 0.0),
                    speed=0.0, path=path, resumed=resumed))
            with open(part, 'ab' if resumed else 'wb') as f:
                while True:
                    if cancel is not None and cancel.is_set():
                        raise _Cancelled()
                    buf = r.read(chunk)
                    if not buf:
                        break
                    f.write(buf)
                    md5.update(buf)
                    got += len(buf)
                    elapsed = max(time.time() - started, 0.001)
                    _emit(progress, dict(
                        phase='progress', got=got, total=total,
                        percent=(min(100.0, 100.0 * got / total) if total else 0.0),
                        speed=(got - resumed) / elapsed, path=path,
                        resumed=resumed))
        digest = md5.hexdigest()
        if expected_size and got != expected_size:
            _cleanup(part)
            return dict(ok=False, cancelled=False, path='', size=got, md5=digest,
                        resumable=False,
                        reason='大小不符：清单 %d 字节，实际 %d 字节'
                               % (expected_size, got))
        if expected_md5 and digest.lower() != str(expected_md5).lower():
            _cleanup(part)
            return dict(ok=False, cancelled=False, path='', size=got, md5=digest,
                        resumable=False,
                        reason='MD5 校验不通过，已删除不完整/被篡改的安装包')
        os.replace(part, path)
        _emit(progress, dict(phase='progress', got=got, total=total or got,
                             percent=100.0,
                             speed=(got - resumed) / max(time.time() - started, 0.001),
                             path=path, resumed=resumed))
        return dict(ok=True, cancelled=False, path=path, size=got, md5=digest,
                    resumed=resumed, seconds=round(time.time() - started, 2),
                    reason='')
    except _Cancelled:
        # 断点保留：下次点「下载更新」自动接着下，不浪费已下好的部分
        return dict(ok=False, cancelled=True, path='', size=got, md5='',
                    resumable=bool(got), reason='下载已取消，已保留下载进度')
    except Exception as ex:
        code = getattr(ex, 'code', None)
        if code == 416 and got:
            # Range 越界（服务端文件已变）：丢弃旧进度重头下
            _cleanup(part)
            return download(url, path, expected_size, expected_md5,
                            progress, cancel, timeout, chunk, False)
        return dict(ok=False, cancelled=False, path='', size=got, md5='',
                    resumable=bool(got),
                    reason='%s: %s' % (type(ex).__name__, str(ex)[:160]))


def verify_download(path, expected_md5='', expected_size=0):
    """独立复核已下载文件（供闸门 / 人工复跑用，不产生副作用）。"""
    try:
        size = os.path.getsize(path)
    except Exception as ex:
        return False, '文件不存在或不可读：%s' % ex
    if expected_size and size != expected_size:
        return False, '大小不符：期望 %d，实际 %d' % (expected_size, size)
    if not expected_md5:
        return False, '未提供期望 MD5'
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for buf in iter(lambda: f.read(CHUNK), b''):
            h.update(buf)
    if h.hexdigest().lower() != str(expected_md5).lower():
        return False, 'MD5 不符：%s' % h.hexdigest()
    return True, '大小与 MD5 均校验通过'
