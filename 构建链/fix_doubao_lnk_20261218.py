# -*- coding: utf-8 -*-
"""修复亚蓝收纳目录里指向 D 盘旧版（资源包缺失）的豆包快捷方式。

- 先备份两条原 lnk 到 backup_doubao_lnk_20261218_0825/，确认备份成功后才覆盖。
- 用开始菜单里指向 C 盘 2.40.20 正式版的 豆包.lnk 覆盖，保持文件名不变。
- 用法：python fix_doubao_lnk_20261218.py [apply|restore|status]
"""
import os, sys, shutil, hashlib, re

VAULT = os.path.join(os.environ['LOCALAPPDATA'], 'DesktopManager', 'ylan_vault', '桌面软件')
START = os.path.join(os.environ['APPDATA'], 'Microsoft', 'Windows', 'Start Menu', 'Programs', '豆包.lnk')
BAK = r'G:/_从坏盘救回/_重建_1.3.15\构建链\backup_doubao_lnk_20261218_0825'
NAMES = ['豆包.lnk', '豆包_1.lnk']
GOOD_TARGET = os.path.join(os.environ['LOCALAPPDATA'], 'Doubao', 'Application', 'Doubao.exe')


def target_of(lnk):
    b = open(lnk, 'rb').read().decode('latin1', 'ignore')
    hits = re.findall(r'[A-Za-z]:\\[ -~]{4,160}?\.exe', b)
    return hits[0] if hits else '(no ascii target)'


def status():
    good = open(START, 'rb').read()
    print('START LNK:', START, len(good), 'md5=', hashlib.md5(good).hexdigest())
    print('  target:', target_of(START))
    print('GOOD EXE EXISTS:', os.path.isfile(GOOD_TARGET))
    for fn in NAMES:
        p = os.path.join(VAULT, fn)
        if os.path.isfile(p):
            b = open(p, 'rb').read()
            print('VAULT', fn, len(b), 'md5=', hashlib.md5(b).hexdigest(),
                  'MATCH=' + str(b == good), 'target:', target_of(p))
        else:
            print('VAULT', fn, 'MISSING')


def apply():
    good = open(START, 'rb').read()
    assert os.path.isfile(GOOD_TARGET), 'good target exe missing'
    assert GOOD_TARGET.lower() in open(START, 'rb').read().decode('latin1', 'ignore').lower(), \
        'start menu lnk does not point to good target'
    os.makedirs(BAK, exist_ok=True)
    for fn in NAMES:
        p = os.path.join(VAULT, fn)
        b = os.path.join(BAK, fn)
        assert os.path.isfile(p), 'missing ' + p
        if not os.path.isfile(b):
            shutil.copy2(p, b)
        assert os.path.getsize(b) == os.path.getsize(p), 'backup size mismatch ' + b
        print('BACKUP OK:', p, '->', b)
    for fn in NAMES:
        p = os.path.join(VAULT, fn)
        shutil.copyfile(START, p)
        assert open(p, 'rb').read() == good, 'verify failed ' + p
        print('REPLACED OK:', p)


def restore():
    for fn in NAMES:
        b = os.path.join(BAK, fn)
        p = os.path.join(VAULT, fn)
        assert os.path.isfile(b), 'missing backup ' + b
        shutil.copyfile(b, p)
        assert open(p, 'rb').read() == open(b, 'rb').read(), 'restore verify failed'
        print('RESTORED:', p)


def test_launch():
    """按亚蓝相同的 os.startfile 路径实测一次启动，观察 6 秒内是否出现豆包进程/窗口。"""
    import subprocess, time
    p = os.path.join(VAULT, '豆包.lnk')
    os.startfile(p)
    for i in range(6):
        time.sleep(1)
        out = subprocess.check_output(
            ['tasklist', '/FO', 'CSV', '/NH'], text=True, encoding='gbk', errors='replace')
        rows = [l for l in out.splitlines() if 'Doubao.exe' in l or 'DoubaoLinkRouter.exe' in l]
        if rows:
            print('LAUNCH OK after %ds:' % (i + 1))
            for r in rows[:6]:
                print('  ', r.strip())
            return
    print('NO DOUBAO PROCESS AFTER 6s')


if __name__ == '__main__':
    {'status': status, 'apply': apply, 'restore': restore, 'test': test_launch}.get(
        sys.argv[1] if len(sys.argv) > 1 else 'status', status)()
