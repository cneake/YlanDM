# -*- coding: utf-8 -*-
"""上线 GenHub 0.2.3（修复「下载更新 builder error」+ 登录态历史对话隔离）：
本地自检 → 安装包/签名/latest.json 上传 .new → 远程 md5/size 校验 → 原子替换
→ chown www:www → HTTP 复核。

铁律：服务器上旧 GenHub_0.2.1_x64-setup.exe（e6013ef8）与其 .sig 完全不动，
YlanDM 的 _genhub_bootstrap.cmd 仍按该哈希下载校验旧包，再用随包 app.exe 覆盖。
0.2.2 包保留供已下载用户回退，不删除。

用法：python deploy_genhub_023.py [--check]
"""
import base64
import datetime
import glob
import hashlib
import io
import json
import os
import subprocess
import sys

import deploy_1326 as D

ROOT = r'G:/_从坏盘救回/_重建_1.3.15'
CHAIN = os.path.join(ROOT, '构建链')
NSIS_DIR = r'D:/codexhubcn/cc-switch-clone/src-tauri/target/release/bundle/nsis'
LOCAL_SETUP = os.path.join(NSIS_DIR, 'GenHub_0.2.3_x64-setup.exe')
LOCAL_SIG = LOCAL_SETUP + '.sig'
# download_and_install 会 GET <url>.sha256 并取第一个 token 做 SHA256 校验；
# 若 404，nginx 的 HTML 错误页首 token 会被当成期望哈希导致「SHA256 校验失败」，必须随包提供。
LOCAL_SHA256 = os.path.join(CHAIN, 'GenHub_0.2.3_x64-setup.exe.sha256')
LOCAL_LATEST = os.path.join(CHAIN, 'latest_genhub_023.json')
LOCAL_BOOTSTRAP = os.path.join(ROOT, 'YlanDM', '_internal', 'genhub', '_genhub_bootstrap.cmd')
SEVENZIP = os.path.join(ROOT, 'YlanDM', '_internal', 'genhub', '_tools', '7z.exe')

R_SETUP = D.REMOTE_DIR + '/GenHub_0.2.3_x64-setup.exe'
R_SIG = R_SETUP + '.sig'
R_LATEST = D.REMOTE_DIR + '/latest.json'
R_LATEST_BAK = R_LATEST + '.bak_20261225_genhub023'
R_OLD_SETUP = D.REMOTE_DIR + '/GenHub_0.2.1_x64-setup.exe'
OLD_SETUP_MD5 = 'e6013ef858a9c643d4a666be98858389'
URL = 'https://agent.eake.cn/wp-content/downloads/GenHub_0.2.3_x64-setup.exe'
VERSION = '0.2.3'
NOTES = (
    'GenHub 0.2.3：修复「检测更新 → 下载更新」报 builder error（下载地址被整串 URL 编码，'
    '导致 reqwest 无法解析）；改为只对空格做 %20 转义。未登录不再展示历史对话，'
    '登出立即清空会话，登录后只加载当前账号的对话；未登录仍可新建并继续当前对话。'
)


def md5(p):
    return D.md5_local(p)[0]


def sig_oneline(p):
    return io.open(p, encoding='utf-8').read().strip().replace('\r', '').replace('\n', '')


def build_latest(signature):
    d = {
        'version': VERSION,
        'notes': NOTES,
        'pub_date': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'platforms': {
            'windows-x86_64': {
                'signature': signature,
                'url': URL,
            }
        },
    }
    with io.open(LOCAL_LATEST, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
        f.write('\n')
    return LOCAL_LATEST


def local_checks(pwd):
    checks = []

    def add(name, ok, out=''):
        checks.append((name, bool(ok), out))
        print('%-46s %s  %s' % (name, 'PASS' if ok else 'FAIL', out), flush=True)

    size = os.path.getsize(LOCAL_SETUP)
    h = md5(LOCAL_SETUP)
    add('新安装包存在 / size', 10 * 1024 * 1024 < size < 40 * 1024 * 1024, str(size))
    add('新安装包 MD5 可算', len(h) == 32, h)

    sg = sig_oneline(LOCAL_SIG)
    add('签名文件为 416 字符 base64', len(sg) == 416, str(len(sg)))
    try:
        dec = base64.b64decode(sg)
        add('签名解码含 tauri 私钥签名 + 文件名',
            b'tauri secret key' in dec and b'GenHub_0.2.3_x64-setup.exe' in dec,
            str(len(dec)))
    except Exception as e:
        add('签名解码含 tauri 私钥签名 + 文件名', False, str(e))

    tmp = os.path.join(CHAIN, '_gh023_probe')
    os.makedirs(tmp, exist_ok=True)
    r = subprocess.run([SEVENZIP, 'x', '-y', '-o' + tmp, LOCAL_SETUP, 'app.exe'],
                       capture_output=True, text=True, errors='replace')
    inner = os.path.join(tmp, 'app.exe')
    ih = md5(inner) if os.path.exists(inner) else ''
    data = open(inner, 'rb').read() if os.path.exists(inner) else b''
    add('安装包可 7z 解出 app.exe', len(data) > 40 * 1024 * 1024, str(len(data)))

    fe = max(glob.glob(r'D:/codexhubcn/cc-switch-clone/src-tauri/dist/assets/index-*.js'),
             key=os.path.getmtime)
    fname = os.path.basename(fe).encode('ascii')
    fes = io.open(fe, encoding='utf-8', errors='ignore').read()
    add('app.exe 嵌入本次前端 %s' % fname.decode(), data.count(fname) > 0, str(data.count(fname)))
    add('本次前端版本号为 0.2.3', fes.count('v0.2.3') > 0, 'v0.2.3 x%d' % fes.count('v0.2.3'))
    add('本次前端含未登录不展示历史对话文案',
        fes.count('未登录不展示历史对话') > 0, str(fes.count('未登录不展示历史对话')))

    # 四处 app.exe 与 release/app.exe 一致（NSIS 打包时会额外 patch bundle 标记，
    # 所以安装包内解出的 app.exe 与 release/app.exe 哈希本就不同，属正常）
    release_exe = r'D:/codexhubcn/cc-switch-clone/src-tauri/target/release/app.exe'
    rh = md5(release_exe)
    rsize = os.path.getsize(release_exe)
    targets = [
        os.path.join(ROOT, '构建链', '_gh_official', 'app.exe'),
        r'C:/Users/Administrator/AppData/Local/YlanDM/GenHub/app/app.exe',
        os.path.join(ROOT, 'YlanDM', '_internal', 'genhub', 'app.exe'),
        r'C:/Users/Administrator/YlanDM_app/_internal/genhub/app.exe',
    ]
    add('四处 app.exe 与 release/app.exe 一致',
        all(os.path.exists(t) and md5(t) == rh for t in targets), rh[:8])

    # 预装链路不被破坏：旧 0.2.1 包不动，bootstrap 覆盖后的校验值指向随包 release/app.exe
    boot = io.open(LOCAL_BOOTSTRAP, encoding='ascii', errors='ignore').read()
    add('bootstrap 仍指向旧 0.2.1 包',
        'GenHub_0.2.1_x64-setup.exe' in boot and 'SETUP_MD5=' + OLD_SETUP_MD5 in boot, '')
    add('bootstrap APP_MD5 已同步新 app.exe',
        'APP_MD5=' + rh in boot and ('APP_SIZE=' + str(rsize)) in boot, rh[:8])
    rc, out, err = D.ssh(pwd, 'md5sum %s' % R_OLD_SETUP, timeout=60)
    add('服务器旧 0.2.1 包 md5 未变', OLD_SETUP_MD5 in out, out.strip()[:60])

    return checks, size, h, sg


def main():
    check_only = '--check' in sys.argv
    pwd = D.load_pwd()
    checks, size, expect_md5, signature = local_checks(pwd)
    bad = [n for n, ok, _ in checks if not ok]
    if bad:
        print('LOCAL CHECK FAIL:', bad, flush=True)
        return 1
    latest_local = build_latest(signature)
    # 生成 .sha256（sha256sum 格式：hash + 两空格 + 文件名）
    sha = hashlib.sha256(open(LOCAL_SETUP, 'rb').read()).hexdigest()
    with io.open(LOCAL_SHA256, 'w', encoding='ascii', newline='\n') as f:
        f.write('%s  %s\n' % (sha, os.path.basename(LOCAL_SETUP)))
    lsize, lmd5 = os.path.getsize(latest_local), md5(latest_local)
    sig_size, sig_md5 = os.path.getsize(LOCAL_SIG), md5(LOCAL_SIG)
    sh_size, sh_md5 = os.path.getsize(LOCAL_SHA256), md5(LOCAL_SHA256)
    print('\n=== 本地自检全 PASS ===', flush=True)
    print('setup %d / %s\nlatest %d / %s\nsig %d / %s\nsha256 %d / %s'
          % (size, expect_md5, lsize, lmd5, sig_size, sig_md5, sh_size, sh_md5), flush=True)
    if check_only:
        return 0

    D.ssh(pwd, 'cd %s && cp -f latest.json %s' % (D.REMOTE_DIR, os.path.basename(R_LATEST_BAK)),
          timeout=60)
    print('\n=== 已备份服务器 latest.json ===', flush=True)

    jobs = [
        (LOCAL_SETUP, R_SETUP + '.new', R_SETUP, size, expect_md5, 'GenHub 0.2.3 安装包'),
        (LOCAL_SIG, R_SIG + '.new', R_SIG, sig_size, sig_md5, 'GenHub 0.2.3 签名'),
        (LOCAL_SHA256, R_SETUP + '.sha256.new', R_SETUP + '.sha256',
         sh_size, sh_md5, 'GenHub 0.2.3 SHA256 校验文件'),
        (latest_local, R_LATEST + '.new', R_LATEST, lsize, lmd5, 'latest.json'),
    ]
    for local, new, final, esize, emd5, tag in jobs:
        if not D.upload_resume(pwd, local, new, esize, emd5, tag):
            print('UPLOAD FAIL:', tag, flush=True)
            return 1
        rc, out, err = D.ssh(pwd, 'mv -f %s %s && chown www:www %s' % (new, final, final),
                             timeout=60)
        print('%s: 已原子替换 %s (rc=%s)' % (tag, final, rc), flush=True)

    rc, out, err = D.ssh(pwd,
        'cd %s && echo "=== 最终文件 ===" && ls -l GenHub_0.2.3_x64-setup.exe* latest.json* '
        '| tail -8 && echo "=== md5 ===" && md5sum GenHub_0.2.3_x64-setup.exe '
        'GenHub_0.2.1_x64-setup.exe && echo "=== latest.json ===" && '
        'python3 -c "import json;d=json.load(open(\'latest.json\'));'
        'print(d[\'version\'],d[\'platforms\'][\'windows-x86_64\'][\'url\']);'
        'print(len(d[\'platforms\'][\'windows-x86_64\'][\'signature\']))"' % D.REMOTE_DIR,
        timeout=120)
    print('\n=== 服务器复核 ===\n' + out.strip(), flush=True)

    rc, out, err = D.ssh(pwd,
        'echo "=== HTTP setup ===" && curl -sI -m 30 %s | head -8 && '
        'echo "=== HTTP latest ===" && curl -s -m 30 '
        'https://agent.eake.cn/wp-content/downloads/latest.json | head -c 300'
        % URL, timeout=120)
    print('\n=== HTTP 复核 ===\n' + out.strip(), flush=True)
    ok = ('HTTP/2 200' in out or 'HTTP/1.1 200' in out) and '"version": "0.2.3"' in out
    print('\nRESULT', 'PASS' if ok else 'CHECK', flush=True)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
