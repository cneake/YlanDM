# -*- coding: utf-8 -*-
"""构建收尾：用资源管理器弹窗打开构建目录（带防抖，避免重复打开同一目录卡死 explorer）。

用法：构建流程最后一步调用本脚本
    python open_build_dir.py
或指定其它目录：
    python open_build_dir.py <目录路径>
"""
import os
import subprocess
import sys
import time

BUILD_DIR = os.path.dirname(os.path.abspath(__file__))  # 默认=本脚本所在目录（构建链）
FLAG = os.path.join(os.environ.get('TEMP', '.'), '_ylan_build_dir_last_open.txt')


def _recently_opened(target):
    """若 90 秒内已打开过同一目录，则跳过（防重复弹窗卡死资源管理器）。"""
    try:
        with open(FLAG, 'r', encoding='utf-8') as f:
            prev_t, prev_p = f.read().strip().split('\n', 1)
        return (time.time() - float(prev_t) < 90) and (prev_p == target)
    except Exception:
        return False


def _mark_opened(target):
    try:
        with open(FLAG, 'w', encoding='utf-8') as f:
            f.write('%.0f\n%s' % (time.time(), target))
    except Exception:
        pass


def main():
    target = sys.argv[1] if len(sys.argv) > 1 else BUILD_DIR
    target = os.path.abspath(target)
    if not os.path.isdir(target):
        print('目录不存在: %s' % target)
        return 1
    if _recently_opened(target):
        print('90 秒内已打开过该目录，跳过重复弹窗: %s' % target)
        return 0
    if sys.platform.startswith('win'):
        os.startfile(target)          # 等价于 explorer <dir>
    elif sys.platform == 'darwin':
        subprocess.Popen(['open', target])
    else:
        subprocess.Popen(['xdg-open', target])
    _mark_opened(target)
    print('已打开构建目录: %s' % target)
    return 0


if __name__ == '__main__':
    sys.exit(main())
