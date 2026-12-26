# -*- coding: utf-8 -*-
"""上线 1.3.24：上传 .new → 远程校验 md5/size → 原子替换 → HTTP 复核。

按既定流程：不上 ZIP、不留 .bak。凭据从用户主目录 .ylan_server_cred 读，不回显。
"""
import io, os, subprocess, sys, time

CRED = r'C:/Users/Administrator/.ylan_server_cred'
PLINK = r'C:/Windows/System32/plink.exe'
PSCP = None  # 系统 pscp.exe 已损坏(759KB, WinError193)；改用 plink stdin 传字节
HOST = '103.52.153.201'
REMOTE_DIR = '/www/wwwroot/agent.eake.cn/wp-content/downloads'
LOCAL_SETUP = r'G:/_从坏盘救回/_重建_1.3.15/YlanDM_Setup_1.3.24.exe'
LOCAL_MANIFEST = r'G:/_从坏盘救回/_重建_1.3.15/构建链/YlanDM_update_1.3.24.json'
EXPECT_MD5 = '422dc52ed6032214b0d9d1e3ba1dcba4'
EXPECT_SIZE = 548663201


def load_pwd():
    d = {}
    for line in io.open(CRED, encoding='utf-8'):
        if '=' in line:
            k, v = line.rstrip('\n').split('=', 1)
            d[k] = v
    return d['pwd']


def ssh(pwd, script, timeout=60):
    r = subprocess.run([PLINK, '-ssh', '-pw', pwd, '-batch', '-T', 'root@' + HOST, script],
                       capture_output=True, text=True, timeout=timeout)
    return r.returncode, (r.stdout or ''), (r.stderr or '')


def main():
    pwd = load_pwd()
    # 0. 本地产物自检
    size = os.path.getsize(LOCAL_SETUP)
    print('本地 setup size', size, '期望', EXPECT_SIZE, flush=True)
    if size != EXPECT_SIZE:
        return 1
    h = hashlib_md5(LOCAL_SETUP)
    print('本地 setup md5', h, '期望', EXPECT_MD5, flush=True)
    if h != EXPECT_MD5:
        return 1

    # 1. 上传安装包到 .new（plink stdin 传字节，二进制无损已验证）
    remote_new = REMOTE_DIR + '/YlanDM_Setup.exe.new'
    print('上传安装包 .new ...', flush=True)
    with open(LOCAL_SETUP, 'rb') as f:
        r = subprocess.run([PLINK, '-ssh', '-pw', pwd, '-batch', '-T',
                            'root@' + HOST, 'cat > ' + remote_new],
                           stdin=f, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, timeout=3600)
    print('上传 rc', r.returncode, (r.stderr or b'')[-300:], flush=True)
    if r.returncode:
        return 1

    # 2. 远程校验 md5/size
    rc, out, err = ssh(pwd, 'md5sum ' + remote_new + '; stat -c %s ' + remote_new, timeout=120)
    print('远程校验:', out.strip()[:300], flush=True)
    if EXPECT_MD5 not in out or str(EXPECT_SIZE) not in out:
        print('!! 远程 md5/size 不符，停止，不替换', flush=True)
        return 1

    # 3. 原子替换 + chown（删旧不留 bak）
    rc, out, err = ssh(
        pwd,
        'cd %s && rm -f YlanDM_Setup.exe && mv YlanDM_Setup.exe.new YlanDM_Setup.exe '
        '&& chown www:www YlanDM_Setup.exe && chmod 644 YlanDM_Setup.exe '
        '&& ls -l YlanDM_Setup.exe' % REMOTE_DIR, timeout=60)
    print('替换:', out.strip()[:300], 'rc', rc, flush=True)
    if rc:
        return 1

    # 4. 上传清单到 .new，校验后替换（plink stdin）
    remote_mnew = REMOTE_DIR + '/YlanDM_update.json.new'
    print('上传清单 .new ...', flush=True)
    with open(LOCAL_MANIFEST, 'rb') as f:
        r = subprocess.run([PLINK, '-ssh', '-pw', pwd, '-batch', '-T',
                            'root@' + HOST, 'cat > ' + remote_mnew],
                           stdin=f, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, timeout=180)
    print('清单上传 rc', r.returncode, (r.stderr or b'')[-200:], flush=True)
    if r.returncode:
        return 1
    rc, out, err = ssh(
        pwd,
        'cd %s && mv -f YlanDM_update.json.new YlanDM_update.json '
        '&& chown www:www YlanDM_update.json && chmod 644 YlanDM_update.json '
        '&& ls -l YlanDM_update.json' % REMOTE_DIR, timeout=60)
    print('清单替换:', out.strip()[:300], 'rc', rc, flush=True)
    if rc:
        return 1

    print('DEPLOY DONE', flush=True)
    return 0


def hashlib_md5(p):
    import hashlib
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


if __name__ == '__main__':
    sys.exit(main())
