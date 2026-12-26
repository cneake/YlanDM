# -*- coding: utf-8 -*-
"""构建路径单一真源（2026-12-16 建立）。

所有构建脚本从这里取路径，不再各自写死盘符。
可用环境变量覆盖：
  YLAN_BUILD_ROOT   活跃工作区根（默认 = 本文件所在目录的上级，即 G:/_从坏盘救回/_重建_1.3.15）
  YLAN_ARCHIVE_ROOT 历史存档根（默认 = G:\\_从坏盘救回\\_重建_1.3.15）
"""
import os

_HERE = os.path.dirname(os.path.abspath(__file__))          # <root>/构建链
BUILD_ROOT = os.environ.get('YLAN_BUILD_ROOT', os.path.dirname(_HERE))

CHAIN_DIR = os.path.join(BUILD_ROOT, '构建链')
SOURCE_DIR = os.path.join(BUILD_ROOT, 'YlanDM')             # 构建源（ISS 的 SourceDir）
PATCH_DIR = os.path.join(BUILD_ROOT, '源码补丁')
ASSETS_DIR = os.path.join(BUILD_ROOT, 'assets')             # 向导素材 ico/bmp/isl/license
OUT_DIR = os.path.join(BUILD_ROOT, 'out')                   # 安装包输出（健康盘）

ARCHIVE_ROOT = os.environ.get('YLAN_ARCHIVE_ROOT', r'G:\_从坏盘救回\_重建_1.3.15')
ARCHIVE_CHAIN = os.path.join(ARCHIVE_ROOT, '构建链')        # 构建完成弹窗打开的目录

ISCC = r'C:\Program Files (x86)\Inno Setup 6\ISCC.exe'


def iss_path(version):
    """当前工作区里某版本的 ISS 路径。"""
    return os.path.join(CHAIN_DIR, 'YlanDM_G盘重建_%s.iss' % version)


def setup_path(version, prefer_out=True):
    """找安装版：优先工作区 out，其次 G 盘存档。"""
    cands = [os.path.join(OUT_DIR, 'YlanDM_Setup_%s.exe' % version),
             os.path.join(ARCHIVE_ROOT, 'YlanDM_Setup_%s.exe' % version)]
    if not prefer_out:
        cands.reverse()
    for p in cands:
        if os.path.isfile(p):
            return p
    return cands[0]


def sha256(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def md5(path):
    import hashlib
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()
