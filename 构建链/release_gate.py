# -*- coding: utf-8 -*-
"""发版闸门：测试成功才允许构建 / 上线。

用户 2026-12-16 新增规则（长期遵守）：
    「每次测试成功再构建上线」——测试未全 PASS，不得编译、不得上线。

用法：
  python release_gate.py 1.3.23            # 跑全套验收，全 PASS 才落 TEST_REPORT_<版本>.json
  python release_gate.py 1.3.23 --check    # 只校验报告（compile_setup.py / 上线前调用）

报告与产物 md5 绑定：产物一变，旧报告立即失效，必须重跑测试。
"""
import argparse
import hashlib
import io
import json
import os
import subprocess
import sys
import time

import build_paths as P


def short(v):
    return v.replace('.', '')


def report_path(v):
    return os.path.join(P.CHAIN_DIR, 'TEST_REPORT_%s.json' % v)


def md5(path):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def run(cmd, cwd=None):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                       encoding='utf-8', errors='replace')
    out = ((r.stdout or '') + (r.stderr or '')).strip().splitlines()
    return r.returncode == 0, out[-8:]


def check(v):
    """只校验已有报告，供 compile_setup.py 与上线前调用。返回 0 表示放行。"""
    rp = report_path(v)
    setup = os.path.join(P.ARCHIVE_ROOT, 'YlanDM_Setup_%s.exe' % v)
    if not os.path.isfile(setup):
        print('门禁不通过：缺少产物 %s' % setup)
        return 2
    setup_md5, setup_size = md5(setup), os.path.getsize(setup)
    if not os.path.isfile(rp):
        print('门禁不通过：无测试报告，先跑 python release_gate.py %s' % v)
        return 3
    d = json.load(io.open(rp, encoding='utf-8'))
    bad = []
    if d.get('version') != v: bad.append('报告版本不符')
    if not d.get('pass'): bad.append('报告结论为 FAIL')
    if d.get('setup_md5') != setup_md5: bad.append('报告 md5 与当前产物不符（产物已变，需重测）')
    if d.get('setup_size') != setup_size: bad.append('报告 size 与当前产物不符')
    if bad:
        print('门禁不通过：' + '；'.join(bad))
        return 4
    print('门禁通过：%s 测试全 PASS（%s，%d 项）' %
          (v, d.get('time'), len(d.get('checks', []))))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('version', help='版本号，如 1.3.23')
    ap.add_argument('--check', action='store_true', help='只校验已有测试报告')
    a = ap.parse_args()
    v = a.version
    rp = report_path(v)

    setup = os.path.join(P.ARCHIVE_ROOT, 'YlanDM_Setup_%s.exe' % v)
    zipf = os.path.join(P.ARCHIVE_ROOT, 'YlanDM_%s_win64.zip' % v)
    manifest = os.path.join(P.CHAIN_DIR, 'YlanDM_update_%s.json' % v)
    base_exe = os.path.join(P.CHAIN_DIR, 'YlanDM_%s.exe' % v)
    for p in (setup, zipf, manifest, base_exe):
        if not os.path.isfile(p):
            print('门禁不通过：缺少产物 %s' % p)
            return 2

    setup_md5 = md5(setup)
    setup_size = os.path.getsize(setup)

    if a.check:
        return check(v)

    s = short(v)
    checks = []
    def add(name, ok, out):
        checks.append({'name': name, 'pass': bool(ok), 'output': out})
        print('%-40s %s' % (name, 'PASS' if ok else 'FAIL'))
        for line in out[-3:]:
            print('    ' + line)
        if not ok:
            for line in out:
                print('    | ' + line)

    # 1. PYZ 补丁探针（必须用 run_patch.py 的嵌入 python312）
    vfy = 'verify_%s.py' % s
    ok, out = run([sys.executable, 'run_patch.py', 'py', vfy, base_exe], cwd=P.CHAIN_DIR) \
        if os.path.isfile(os.path.join(P.CHAIN_DIR, vfy)) else (False, ['缺少 ' + vfy])
    add('PYZ 补丁探针 ' + vfy, ok and any('VERIFY PASS' in x for x in out), out)

    # 2. 纯逻辑验收
    tst = 'test_changelog_%s.py' % s
    ok, out = run([sys.executable, tst], cwd=P.CHAIN_DIR) \
        if os.path.isfile(os.path.join(P.CHAIN_DIR, tst)) else (False, ['缺少 ' + tst])
    add('纯逻辑验收 ' + tst, ok and any('RESULT PASS' in x for x in out), out)

    # 3. 更新清单体检（版本 / size / md5 / 全量日志 / url 保持）
    d = json.load(io.open(manifest, encoding='utf-8'))
    hist_versions = []
    try:
        sys.path.insert(0, P.PATCH_DIR)
        import changelog
        hist_versions = [x['version'] for x in changelog.HISTORY]
    except Exception as e:
        add('读取唯一真源 HISTORY', False, [str(e)])
    cl = d.get('changelog', [])
    c3 = (d.get('version') == v and d.get('size') == setup_size and
          d.get('md5') == setup_md5 and
          [x['version'] for x in cl] == hist_versions and
          all(x.get('date') and x.get('summary') and x.get('items') for x in cl))
    add('更新清单体检', c3, ['version=%s size=%s md5=%s changelog=%d 版' %
                              (d.get('version'), d.get('size'), d.get('md5'), len(cl))])

    # 4. 绿色包存在且 CRC 完好（不解压用户状态，只校验压缩包结构）
    import zipfile
    try:
        with zipfile.ZipFile(zipf) as z:
            bad = z.testzip()
            names = z.namelist()
        state = [n for n in names if os.path.basename(n) in
                 ('user_items.json', 'cats_user.json', 'ui_prefs.json',
                  'userdata_rev.json', 'music_lib.json')]
        ok4 = bad is None and not state and len(names) > 1000
        out4 = ['file=%d CRC=%s 用户状态=%d' % (len(names), bad or 'OK', len(state))]
    except Exception as e:
        ok4, out4 = False, [str(e)]
    add('绿色包 CRC / 零用户状态', ok4, out4)

    passed = all(c['pass'] for c in checks)
    rep = {'version': v, 'time': time.strftime('%Y-%m-%d %H:%M:%S'),
           'pass': passed, 'setup_md5': setup_md5, 'setup_size': setup_size,
           'checks': checks}
    with io.open(rp, 'w', encoding='utf-8') as f:
        f.write(json.dumps(rep, ensure_ascii=False, indent=2))
    print('GATE', 'PASS' if passed else 'FAIL', '报告:', rp)
    if passed:
        # 同步报告到 G 盘存档，便于事后按版本复盘
        dst = os.path.join(P.ARCHIVE_CHAIN, os.path.basename(rp))
        try:
            import shutil
            shutil.copy2(rp, dst)
        except Exception:
            pass
    return 0 if passed else 5


if __name__ == '__main__':
    sys.exit(main())
