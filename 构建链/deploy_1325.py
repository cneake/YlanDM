# -*- coding: utf-8 -*-
"""上线 1.3.25：.new 上传(断点续传) → 远程 md5/size 校验 → 原子替换 → chown → HTTP 复核。

规则：不上 ZIP、不留 .bak、url 保持原样；凭据从用户主目录 .ylan_server_cred 读，不回显。
用法：python deploy_1325.py [--check]   --check 只做预检，不改动服务器
"""
import hashlib
import io
import json
import os
import subprocess
import sys
import time

CRED = r'C:/Users/Administrator/.ylan_server_cred'
PLINK = r'C:/Windows/System32/plink.exe'
HOST = '103.52.153.201'
REMOTE_DIR = '/www/wwwroot/agent.eake.cn/wp-content/downloads'
LOCAL_SETUP = r'G:/_从坏盘救回/_重建_1.3.15/YlanDM_Setup_1.3.25.exe'
LOCAL_MANIFEST = r'G:/_从坏盘救回/_重建_1.3.15/构建链/YlanDM_update_1.3.25.json'
R_SETUP = REMOTE_DIR + '/YlanDM_Setup.exe'
R_SETUP_NEW = R_SETUP + '.new'
R_MAN = REMOTE_DIR + '/YlanDM_update.json'
R_MAN_NEW = R_MAN + '.new'
EXPECT_MD5 = '0a3592e89150d34e0d3d0a71f4ad8f7c'
EXPECT_SIZE = 549750349
VERSION = '1.3.25'


def load_pwd():
    d = {}
    for line in io.open(CRED, encoding='utf-8'):
        if '=' in line:
            k, v = line.rstrip('\n').split('=', 1)
            d[k] = v
    return d['pwd']


def ssh(pwd, script, timeout=120):
    # 二进制捕获再宽松解码：远程回显含中文时 text=True 会抛
    # UnicodeDecodeError 把整段复核吞掉（2026-12-19 上线踩过）。
    r = subprocess.run([PLINK, '-ssh', '-pw', pwd, '-batch', '-T',
                        'root@' + HOST, script],
                       capture_output=True, timeout=timeout)
    return (r.returncode,
            (r.stdout or b'').decode('utf-8', 'replace'),
            (r.stderr or b'').decode('utf-8', 'replace'))


def md5_local(p, limit=None):
    h = hashlib.md5()
    n = 0
    with open(p, 'rb') as f:
        while True:
            want = 1 << 20
            if limit is not None:
                want = min(want, limit - n)
                if want <= 0:
                    break
            b = f.read(want)
            if not b:
                break
            h.update(b)
            n += len(b)
    return h.hexdigest(), n


def remote_stat(pwd, path):
    rc, out, err = ssh(pwd, 'if [ -f %s ]; then stat -c %%s %s; else echo MISSING; fi' % (path, path))
    s = out.strip().splitlines()
    s = s[-1].strip() if s else 'MISSING'
    return int(s) if s.isdigit() else 0


def remote_md5(pwd, path, limit=None):
    cmd = ('head -c %d %s | md5sum' % (limit, path)) if limit else ('md5sum ' + path)
    rc, out, err = ssh(pwd, cmd, timeout=300)
    for line in out.splitlines():
        t = line.strip().split()
        if t and len(t[0]) == 32:
            return t[0]
    return ''


def upload_resume(pwd, local, remote, expect_size, expect_md5, tag):
    """上传/续传到 .new，逐段校验前 N 字节，成功后整体 md5/size 校验。"""
    for attempt in range(1, 7):
        cur = remote_stat(pwd, remote)
        if cur > expect_size:
            print('%s: 远程 .new 比本地大(%d)，删除重传' % (tag, cur), flush=True)
            ssh(pwd, 'rm -f ' + remote)
            cur = 0
        if cur == expect_size:
            h = remote_md5(pwd, remote)
            print('%s: .new 已完整, md5=%s' % (tag, h), flush=True)
            if h == expect_md5:
                return True
            print('%s: md5 不符，删除重传' % tag, flush=True)
            ssh(pwd, 'rm -f ' + remote)
            cur = 0
        if cur > 0:
            lh, _ = md5_local(local, cur)
            rh = remote_md5(pwd, remote, cur)
            print('%s: 断点 %d 字节, 本地前段 %s / 远程前段 %s' % (tag, cur, lh, rh), flush=True)
            if lh != rh:
                print('%s: 断点前段不一致，删除重传' % tag, flush=True)
                ssh(pwd, 'rm -f ' + remote)
                cur = 0
        mode = 'cat >> ' if cur else 'cat > '
        print('%s: 第 %d 次传输，从 %d 开始，剩余 %d 字节 ...'
              % (tag, attempt, cur, expect_size - cur), flush=True)
        t0 = time.time()
        try:
            with open(local, 'rb') as f:
                if cur:
                    f.seek(cur)
                r = subprocess.run([PLINK, '-ssh', '-pw', pwd, '-batch', '-T',
                                    'root@' + HOST, mode + remote],
                                   stdin=f, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, timeout=3600)
            rc = r.returncode
            err = (r.stderr or b'')[-300:]
        except subprocess.TimeoutExpired:
            rc, err = -1, b'TIMEOUT'
        after = remote_stat(pwd, remote)
        print('%s: 传输 rc=%s err=%r 用时 %.1fs, 远程现为 %d 字节'
              % (tag, rc, err, time.time() - t0, after), flush=True)
        if after == expect_size:
            h = remote_md5(pwd, remote)
            if h == expect_md5:
                print('%s: 整体 md5 校验通过' % tag, flush=True)
                return True
            print('%s: 整体 md5 不符 %s，删除重传' % (tag, h), flush=True)
            ssh(pwd, 'rm -f ' + remote)
    return False


def precheck(pwd):
    print('=== 预检：本地产物 ===', flush=True)
    size = os.path.getsize(LOCAL_SETUP)
    md5 = md5_local(LOCAL_SETUP)[0]
    print('setup size=%d md5=%s' % (size, md5), flush=True)
    assert size == EXPECT_SIZE and md5 == EXPECT_MD5, '本地安装包不符'
    d = json.load(open(LOCAL_MANIFEST, encoding='utf-8'))
    print('清单 version=%s md5=%s size=%s changelog=%d版 url=%s'
          % (d['version'], d['md5'], d['size'], len(d['changelog']), d['url']), flush=True)
    assert d['version'] == VERSION and d['md5'] == md5 and d['size'] == size, '清单与包不一致'
    print('=== 预检：服务器 ===', flush=True)
    rc, out, err = ssh(pwd, 'df -h /www; echo ---; '
                       'if [ -f %s ]; then stat -c %s %s; else echo NO_NEW; fi; echo ---;'
                       'md5sum %s; stat -c %s %s; echo ---;'
                       'head -c 120 %s'
                       % (R_SETUP_NEW, '%s', R_SETUP_NEW, R_SETUP, '%s', R_SETUP, R_MAN))
    print(out.strip()[:1200], flush=True)
    if err.strip():
        print('stderr:', err.strip()[:300], flush=True)
    # 可用空间必须 > 包体积*2
    rc2, out2, _ = ssh(pwd, 'df -k /www | tail -1')
    parts = out2.strip().split()
    avail_kb = int(parts[3]) if len(parts) >= 4 else 0
    print('/www 可用 %d KB (%.2f G), 双包需要 %.2f G'
          % (avail_kb, avail_kb / 1048576.0, EXPECT_SIZE * 2 / 1073741824.0), flush=True)
    assert avail_kb * 1024 > EXPECT_SIZE * 2 + 100 * 1024 * 1024, '/www 空间不足，停止'
    print('=== 预检通过 ===', flush=True)


def main():
    check_only = '--check' in sys.argv
    pwd = load_pwd()
    precheck(pwd)
    if check_only:
        return 0

    # 1. 安装包上传到 .new（断点续传）
    if not upload_resume(pwd, LOCAL_SETUP, R_SETUP_NEW, EXPECT_SIZE, EXPECT_MD5, '安装包'):
        print('!! 安装包上传/校验失败，停止，不替换', flush=True)
        return 1

    # 2. 最终远程校验（双重保险）
    rc, out, err = ssh(pwd, 'md5sum %s; stat -c %%s %s' % (R_SETUP_NEW, R_SETUP_NEW), timeout=300)
    print('远程校验:', out.strip()[:300], flush=True)
    if EXPECT_MD5 not in out or str(EXPECT_SIZE) not in out:
        print('!! 远程 md5/size 不符，停止，不替换', flush=True)
        return 1

    # 3. 原子替换 + chown（删旧不留 bak）
    rc, out, err = ssh(pwd, 'cd %s && rm -f YlanDM_Setup.exe && '
                       'mv YlanDM_Setup.exe.new YlanDM_Setup.exe && '
                       'chown www:www YlanDM_Setup.exe && chmod 644 YlanDM_Setup.exe && '
                       'ls -l YlanDM_Setup.exe' % REMOTE_DIR, timeout=60)
    print('安装包替换:', out.strip()[:300], 'rc', rc, flush=True)
    if rc:
        return 1

    # 4. 清单：上传 .new → 校验 → 替换
    man_size = os.path.getsize(LOCAL_MANIFEST)
    man_md5 = md5_local(LOCAL_MANIFEST)[0]
    print('清单本地 size=%d md5=%s' % (man_size, man_md5), flush=True)
    if not upload_resume(pwd, LOCAL_MANIFEST, R_MAN_NEW, man_size, man_md5, '清单'):
        print('!! 清单上传/校验失败，停止', flush=True)
        return 1
    rc, out, err = ssh(pwd, 'cd %s && mv -f YlanDM_update.json.new YlanDM_update.json && '
                       'chown www:www YlanDM_update.json && chmod 644 YlanDM_update.json && '
                       'ls -l YlanDM_update.json' % REMOTE_DIR, timeout=60)
    print('清单替换:', out.strip()[:300], 'rc', rc, flush=True)
    if rc:
        return 1

    # 5. HTTP 复核
    base = 'http://agent.eake.cn/wp-content/downloads/'
    rc, out, err = ssh(pwd,
        "echo '=== HEAD setup ==='; curl -sI %sYlanDM_Setup.exe | head -12; "
        "echo '=== Range 206 ==='; curl -s -o /dev/null -w '%%{http_code}\\n' -r 0-1023 %sYlanDM_Setup.exe; "
        "echo '=== 清单 version ==='; curl -s %sYlanDM_update.json | head -c 260; echo; "
        "echo '=== 清单 md5/size 字段 ==='; curl -s %sYlanDM_update.json | grep -o '\"md5\"[^,]*' | head -2"
        % (base, base, base, base), timeout=120)
    print('HTTP 复核:\n' + out.strip()[:1500], flush=True)
    if rc:
        return 1

    print('DEPLOY DONE', flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
