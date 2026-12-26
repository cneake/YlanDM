# -*- coding: utf-8 -*-
"""上线 1.3.26 同版本封存版（防复发 + 设置中心跳过版本 + 13类垃圾规则 + 说明区/卡片修复）。

沿用 deploy_1326.py 的原子替换策略：.new 上传(断点续传) → 远程 md5/size 校验
→ rm 旧版 + mv 原子替换 → chown www:www → HTTP 复核；不留 .bak、不上传绿色 zip。
版本号不改（仍 1.3.26），清单 url/download/file/changelog 保持原值，仅更新 size/md5。
凭据从 .ylan_server_cred 按行解析，不回显、不写任何日志。

用法：python deploy_1326_policy_20261224.py [--check]
"""
import hashlib
import io
import json
import os
import subprocess
import sys
import time

import deploy_1326 as D

ROOT = r'G:/_从坏盘救回/_重建_1.3.15'
CHAIN = os.path.join(ROOT, '构建链')
PATCH = os.path.join(ROOT, '源码补丁')
LOCAL_SETUP = os.path.join(ROOT, 'YlanDM_Setup_1.3.26_防复发_20261223.exe')
LOCAL_ZIP = os.path.join(ROOT, 'YlanDM_1.3.26_防复发_20261223_win64.zip')
SRC_MANIFEST = os.path.join(CHAIN, 'YlanDM_update_1.3.26.json')
LOCAL_MANIFEST = os.path.join(CHAIN, 'YlanDM_update_1.3.26_防复发_20261223.json')
REPORT = os.path.join(CHAIN, 'TEST_REPORT_1.3.26_policy_20261224.json')
EXPECT_SIZE = 550043253
EXPECT_MD5 = '759ca379cee0957eaa31043b1f0b4857'
EXPECT_ZIP_MD5 = '6eaec3c537bf81759b414e34b3284918'
VERSION = '1.3.26'


def run(cmd, cwd=None, timeout=600):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                       encoding='utf-8', errors='replace', timeout=timeout)
    return r.returncode == 0, ((r.stdout or '') + (r.stderr or '')).strip().splitlines()


def local_checks():
    checks = []

    def add(name, ok, out=''):
        checks.append({'name': name, 'pass': bool(ok), 'output': out})
        print('%-42s %s' % (name, 'PASS' if ok else 'FAIL'), flush=True)
        if not ok:
            for line in out.splitlines()[-6:]:
                print('    | ' + line, flush=True)

    size = os.path.getsize(LOCAL_SETUP)
    md5 = D.md5_local(LOCAL_SETUP)[0]
    add('封存安装包 md5/size', size == EXPECT_SIZE and md5 == EXPECT_MD5,
        '%d %s' % (size, md5))
    zsize = os.path.getsize(LOCAL_ZIP)
    zmd5 = D.md5_local(LOCAL_ZIP)[0]
    add('封存绿色包 md5/size', zmd5 == EXPECT_ZIP_MD5, '%d %s' % (zsize, zmd5))

    # 清单：仅 size/md5 变更，其余字段与线上原版清单完全一致
    src = json.load(io.open(SRC_MANIFEST, encoding='utf-8'))
    d = dict(src)
    d['size'] = size
    d['md5'] = md5
    with io.open(LOCAL_MANIFEST, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
        f.write('\n')
    same = all(src.get(k) == d.get(k) for k in src if k not in ('size', 'md5'))
    add('清单仅更新 size/md5', same and d['version'] == VERSION and
        d['size'] == size and d['md5'] == md5 and len(d['changelog']) == 36,
        'version=%s size=%d md5=%s url=%s' % (d['version'], d['size'], d['md5'], d['url']))

    # 绿色包 CRC / 零用户状态
    import zipfile
    with zipfile.ZipFile(LOCAL_ZIP) as z:
        bad = z.testzip()
        names = z.namelist()
        inner = hashlib.md5(z.read('YlanDM/YlanDM.exe')).hexdigest()
    state = [n for n in names if os.path.basename(n) in
             ('user_items.json', 'cats_user.json', 'ui_prefs.json',
              'userdata_rev.json', 'music_lib.json', 'chat.db', 'users.json')]
    add('绿色包 CRC / 零用户状态', bad is None and not state and len(names) > 1000,
        'files=%d CRC=%s state=%d inner_exe=%s' % (len(names), bad or 'OK', len(state), inner))

    # 全套探针（嵌入 python312）
    for name, expect in [
        ('verify_1326.py', 'VERIFY PASS'),
        ('verify_update_policy_pkg_20261223.py', 'VERIFY POLICY PASS'),
        ('verify_junk_ext_pkg_20261223.py', 'VERIFY JUNK EXT PASS'),
    ]:
        ok, out = run([sys.executable, 'run_patch.py', 'py', name,
                       os.path.join(ROOT, 'YlanDM', 'YlanDM.exe')], cwd=CHAIN)
        add('探针 ' + name, ok and any(expect in x for x in out), '\n'.join(out[-3:]))

    ok, out = run([sys.executable, 'verify_junk_window_intro_20261224.py',
                   os.path.join(ROOT, 'YlanDM', 'YlanDM.exe')], cwd=CHAIN)
    add('说明区完整显示验收', ok and any('PASS' in x for x in out), '\n'.join(out[-3:]))

    # 纯逻辑单测
    for name in [
        'test_update_policy_20261222.py',
        'test_update_policy_flow_20261222.py',
        'test_skip_version_ui_20261223.py',
        'test_junk_scan_ext_20261223.py',
        'test_toolcard_desc_20261224.py',
        'test_changelog_1326.py',
        'test_tools_drag_20261224.py',
        'test_tools_scroll_20261224.py',
        'test_boot_placeholder_20261224.py',
    ]:
        ok, out = run([sys.executable, name], cwd=CHAIN)
        tail = '\n'.join(out[-3:])
        good = ok and ('0 FAIL' in tail or 'RESULT PASS' in tail or
                       ('PASS' in tail and 'FAIL' not in tail))
        add('单测 ' + name, good, tail)

    passed = all(c['pass'] for c in checks)
    rep = {'version': VERSION, 'time': time.strftime('%Y-%m-%d %H:%M:%S'),
           'pass': passed, 'setup_md5': md5, 'setup_size': size,
           'zip_md5': zmd5, 'manifest_md5': D.md5_local(LOCAL_MANIFEST)[0],
           'checks': checks}
    with io.open(REPORT, 'w', encoding='utf-8') as f:
        f.write(json.dumps(rep, ensure_ascii=False, indent=2))
    print('LOCAL_GATE', 'PASS' if passed else 'FAIL', '报告:', REPORT, flush=True)
    return passed


def main():
    check_only = '--check' in sys.argv
    if not local_checks():
        print('!! 本地全量自检未通过，停止上线', flush=True)
        return 1
    if check_only:
        return 0

    pwd = D.load_pwd()
    # 预检服务器空间与 .new 残留
    rc, out, err = D.ssh(pwd, 'df -k /www | tail -1; echo ---; '
                         'ls -l %s/*.new 2>/dev/null || echo NO_NEW; echo ---; '
                         'md5sum %s; stat -c %%s %s'
                         % (D.REMOTE_DIR, D.R_SETUP, D.R_SETUP), timeout=120)
    print('服务器预检:\n' + out.strip()[:800], flush=True)
    parts = out.splitlines()[0].split() if out.strip() else []
    avail_kb = int(parts[3]) if len(parts) >= 4 else 0
    need = EXPECT_SIZE * 2 + 100 * 1024 * 1024
    print('/www 可用 %.2f G，双包需要 %.2f G' % (avail_kb / 1048576.0, need / 1073741824.0), flush=True)
    assert avail_kb * 1024 > need, '服务器空间不足，停止'
    D.ssh(pwd, 'rm -f ' + D.R_SETUP_NEW + ' ' + D.R_MAN_NEW)

    # 1. 安装包上传到 .new（断点续传）
    if not D.upload_resume(pwd, LOCAL_SETUP, D.R_SETUP_NEW, EXPECT_SIZE, EXPECT_MD5, '安装包'):
        print('!! 安装包上传/校验失败，停止，不替换', flush=True)
        return 1
    rc, out, err = D.ssh(pwd, 'md5sum %s; stat -c %%s %s' % (D.R_SETUP_NEW, D.R_SETUP_NEW), timeout=300)
    print('远程最终校验:', out.strip()[:300], flush=True)
    if EXPECT_MD5 not in out or str(EXPECT_SIZE) not in out:
        print('!! 远程 md5/size 不符，停止，不替换', flush=True)
        return 1

    # 2. 原子替换安装包（删旧不留 bak）
    rc, out, err = D.ssh(pwd, 'cd %s && rm -f YlanDM_Setup.exe && '
                         'mv YlanDM_Setup.exe.new YlanDM_Setup.exe && '
                         'chown www:www YlanDM_Setup.exe && chmod 644 YlanDM_Setup.exe && '
                         'ls -l YlanDM_Setup.exe' % D.REMOTE_DIR, timeout=60)
    print('安装包替换:', out.strip()[:300], 'rc', rc, flush=True)
    if rc:
        return 1

    # 3. 清单上传 .new → 校验 → 替换
    man_size = os.path.getsize(LOCAL_MANIFEST)
    man_md5 = D.md5_local(LOCAL_MANIFEST)[0]
    if not D.upload_resume(pwd, LOCAL_MANIFEST, D.R_MAN_NEW, man_size, man_md5, '清单'):
        print('!! 清单上传/校验失败，停止', flush=True)
        return 1
    rc, out, err = D.ssh(pwd, 'cd %s && mv -f YlanDM_update.json.new YlanDM_update.json && '
                         'chown www:www YlanDM_update.json && chmod 644 YlanDM_update.json && '
                         'ls -l YlanDM_update.json' % D.REMOTE_DIR, timeout=60)
    print('清单替换:', out.strip()[:300], 'rc', rc, flush=True)
    if rc:
        return 1

    # 4. HTTP 复核
    base = 'http://agent.eake.cn/wp-content/downloads/'
    rc, out, err = D.ssh(pwd,
        "echo '=== HEAD setup ==='; curl -sI %sYlanDM_Setup.exe | head -8; "
        "echo '=== Range 206 ==='; curl -s -o /dev/null -w '%%{http_code}\\n' -r 0-1023 %sYlanDM_Setup.exe; "
        "echo '=== manifest ==='; curl -s %sYlanDM_update.json | head -c 420; echo"
        % (base, base, base), timeout=120)
    print('HTTP 复核:\n' + out.strip()[:1200], flush=True)
    if rc:
        return 1
    print('DEPLOY DONE', flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
