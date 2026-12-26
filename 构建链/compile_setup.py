# -*- coding: utf-8 -*-
"""在当前活跃工作区编译安装版，并把产物归档回 G 盘。

用法：
  python compile_setup.py 1.3.22              # 编译 + 校验 + 归档 + 打开构建目录
  python compile_setup.py 1.3.22 --no-open    # 不弹窗（批量验证时用）

流程：ISCC 注入三个根（/D）→ 校验产物 size/md5 → 与 G 盘存档比对后同步
      → 调用 G 盘构建链的 open_build_dir.py（遵守用户既定规则）。
存档默认不覆盖：同名存档存在且 md5 相同则跳过，不同则报错停下（--force 才覆盖）。
"""
import argparse
import os
import shutil
import subprocess
import sys

import build_paths as P


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('version', help='版本号，如 1.3.22')
    ap.add_argument('--force', action='store_true', help='允许覆盖不同的同名存档')
    ap.add_argument('--no-open', action='store_true', help='不弹窗打开构建目录')
    ap.add_argument('--no-archive', action='store_true', help='不回写 G 盘存档')
    a = ap.parse_args()

    iss = P.iss_path(a.version)
    if not os.path.isfile(iss):
        print('ISS 不存在: %s' % iss)
        return 2
    for d in (P.SOURCE_DIR, P.ASSETS_DIR, P.OUT_DIR):
        if not os.path.isdir(d):
            print('目录不存在: %s' % d)
            return 2
    os.makedirs(P.OUT_DIR, exist_ok=True)

    # 发版闸门（用户 2026-12-16 规则）：测试未全 PASS 不得编译
    import release_gate
    if release_gate.check(a.version) != 0:
        print('已阻止编译：先跑 python release_gate.py %s' % a.version)
        return 6

    cmd = [P.ISCC,
           '/DBuildRoot=' + P.BUILD_ROOT,
           '/DAssetsDir=' + P.ASSETS_DIR,
           '/DOutputRoot=' + P.OUT_DIR,
           iss]
    print('工作区: %s' % P.BUILD_ROOT)
    print('命令  : %s' % ' '.join(cmd))
    r = subprocess.run(cmd, capture_output=True, text=True)
    tail = (r.stdout or '').strip().splitlines()[-6:]
    for line in tail:
        print('  ' + line)
    if r.returncode != 0:
        print('ISCC 失败，退出码 %d' % r.returncode)
        print((r.stderr or '')[-2000:])
        return r.returncode

    exe = os.path.join(P.OUT_DIR, 'YlanDM_Setup_%s.exe' % a.version)
    if not os.path.isfile(exe):
        print('未找到产物: %s' % exe)
        return 3
    size, md5, sha = os.path.getsize(exe), P.md5(exe), P.sha256(exe)
    print('产物  : %s' % exe)
    print('size  : %d' % size)
    print('md5   : %s' % md5)
    print('sha256: %s' % sha)

    if not a.no_archive:
        dst = os.path.join(P.ARCHIVE_ROOT, os.path.basename(exe))
        if os.path.isfile(dst):
            old_md5 = P.md5(dst)
            if old_md5 == md5:
                print('存档已存在且 md5 一致，跳过: %s' % dst)
            elif not a.force:
                print('存档同名但内容不同，已停下（--force 才覆盖）: %s' % dst)
                return 4
            else:
                shutil.copy2(exe, dst)
                print('已强制覆盖存档: %s' % dst)
        else:
            shutil.copy2(exe, dst)
            print('已归档: %s' % dst)
        if P.md5(dst) != md5:
            print('归档后校验失败！')
            return 5
        # 构建收尾：把本次产物增量并入校验清单（秒级，不扫全库）
        try:
            import build_manifest
            build_manifest.update(dst)
        except Exception as e:
            print('写校验清单失败(不阻断): %s' % e)

    if not a.no_open:
        opener = os.path.join(P.ARCHIVE_CHAIN, 'open_build_dir.py')
        if os.path.isfile(opener):
            subprocess.run([sys.executable, opener], check=False)
    return 0


if __name__ == '__main__':
    sys.exit(main())
