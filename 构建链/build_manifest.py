# -*- coding: utf-8 -*-
"""构建产物校验清单 + 历史包抽查（2026-12-16 建立）。

针对的教训：E 盘坏盘曾造成构建产物「静默读坏」，副本大小看着正常、内容已坏。
只有落哈希清单并定期回查，才能在发版前发现这类损坏。

用法（在 构建链/ 下执行，路径取自 build_paths）：
  python build_manifest.py --write               # 全量重算并写清单（约需数分钟）
  python build_manifest.py --check               # 全量回查所有历史包
  python build_manifest.py --check --sample 8    # 随机抽检 8 个（日常/定期用）
  python build_manifest.py --check --since 7     # 只查最近 7 天变动过的
  python build_manifest.py --update <文件>       # 单产物增量更新（构建收尾调用）

清单（写在活跃工作区构建链，同时同步一份到 G 盘存档构建链）：
  BUILD_MANIFEST.json    path/size/sha256/md5/mtime 结构化清单
  BUILD_MANIFEST.sha256  标准两列，可在存档根执行 sha256sum -c BUILD_MANIFEST.sha256
"""
import argparse
import glob
import hashlib
import json
import os
import random
import sys
import time

import build_paths as P

MANIFEST_JSON = os.path.join(P.CHAIN_DIR, 'BUILD_MANIFEST.json')
MANIFEST_SHA = os.path.join(P.CHAIN_DIR, 'BUILD_MANIFEST.sha256')


def _rel(path):
    return os.path.relpath(os.path.abspath(path), P.ARCHIVE_ROOT).replace('\\', '/')


def targets():
    """存档根里需要纳入校验的发布产物。"""
    out = []
    for pat in ('YlanDM_Setup_*.exe', 'YlanDM_*_win64.zip', '*.zip'):
        out += [p for p in glob.glob(os.path.join(P.ARCHIVE_ROOT, pat))
                if os.path.isfile(p) and not p.endswith('.new')]
    out += [p for p in glob.glob(os.path.join(P.ARCHIVE_CHAIN, 'YlanDM_update_*.json'))
            if os.path.isfile(p)]
    return sorted(set(out), key=lambda x: _rel(x))


def load_doc():
    try:
        with open(MANIFEST_JSON, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return {'generated': '', 'archive_root': P.ARCHIVE_ROOT, 'count': 0, 'files': []}


def _dump(doc):
    doc['generated'] = time.strftime('%Y-%m-%d %H:%M:%S')
    doc['archive_root'] = P.ARCHIVE_ROOT
    doc['count'] = len(doc['files'])
    doc['files'] = sorted(doc['files'], key=lambda r: r['path'])
    with open(MANIFEST_JSON, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
        f.write('\n')
    with open(MANIFEST_SHA, 'w', encoding='utf-8', newline='\n') as f:
        for r in doc['files']:
            f.write('%s  %s\n' % (r['sha256'], r['path']))
    # 同步一份到 G 盘存档构建链，便于换工作区后仍能回查
    try:
        import shutil
        if os.path.isdir(P.ARCHIVE_CHAIN):
            shutil.copy2(MANIFEST_JSON, os.path.join(P.ARCHIVE_CHAIN, 'BUILD_MANIFEST.json'))
            shutil.copy2(MANIFEST_SHA, os.path.join(P.ARCHIVE_CHAIN, 'BUILD_MANIFEST.sha256'))
    except Exception as e:
        print('同步清单到存档失败(不阻断): %s' % e)


def _hashes(path):
    """一次读同时算 sha256 与 md5，避免 16GB 存档被读两遍。"""
    a, b = hashlib.sha256(), hashlib.md5()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            a.update(chunk)
            b.update(chunk)
    return a.hexdigest(), b.hexdigest()


def _rec(path):
    sha, md = _hashes(path)
    return {'path': _rel(path), 'size': os.path.getsize(path),
            'sha256': sha, 'md5': md, 'mtime': int(os.path.getmtime(path))}


def write(quiet=False):
    old = {r['path']: r for r in load_doc()['files']}
    recs = []
    for p in targets():
        r = _rec(p)
        recs.append(r)
        if not quiet:
            print('  %-60s %12d  %s' % (r['path'], r['size'], r['sha256'][:16]))
    _dump({'files': recs})
    new = {r['path']: r for r in recs}
    added = sorted(set(new) - set(old))
    changed = sorted(k for k in set(new) & set(old)
                     if new[k]['sha256'] != old[k]['sha256'])
    removed = sorted(set(old) - set(new))
    print('清单写入: %s' % MANIFEST_JSON)
    print('产物 %d 项 | 新增 %d | 内容变化 %d | 移出 %d'
          % (len(recs), len(added), len(changed), len(removed)))
    for k in added:
        print('  + %s' % k)
    for k in changed:
        print('  ~ %s (sha256 变化，请确认是否为正常重出)' % k)
    for k in removed:
        print('  - %s' % k)
    return 0


def update(path):
    """构建收尾：只重算一个产物，增量并入清单（秒级，不扫全库）。"""
    if not os.path.isfile(path):
        print('文件不存在: %s' % path)
        return 2
    doc = load_doc()
    rec = _rec(path)
    files = [r for r in doc['files'] if r['path'] != rec['path']]
    files.append(rec)
    doc['files'] = files
    _dump(doc)
    print('清单增量更新: %s (sha256 %s)' % (rec['path'], rec['sha256']))
    return 0


def check(sample=0, since=0):
    doc = load_doc()
    recs = doc['files']
    if not recs:
        print('清单为空，请先 --write')
        return 2
    if since:
        recs = [r for r in recs if time.time() - r['mtime'] < since * 86400]
    if sample:
        recs = random.sample(recs, min(sample, len(recs)))
    bad = []
    for i, r in enumerate(recs, 1):
        p = os.path.join(P.ARCHIVE_ROOT, r['path'])
        if not os.path.isfile(p):
            bad.append(('缺失', r['path'])); continue
        s = os.path.getsize(p)
        if s != r['size']:
            bad.append(('大小变化 %d->%d' % (r['size'], s), r['path'])); continue
        h = P.sha256(p)
        if h != r['sha256']:
            bad.append(('内容不符(疑似静默损坏)', r['path']))
        if len(recs) > 20 and i % 10 == 0:
            print('  已核 %d/%d' % (i, len(recs)))
    print('复核 %d 项（清单共 %d 项，生成于 %s）' % (len(recs), doc['count'], doc['generated']))
    print('异常 %d 项' % len(bad))
    for k, v in bad:
        print('  ! %s | %s' % (k, v))
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--sample', type=int, default=0)
    ap.add_argument('--since', type=int, default=0, help='只查最近 N 天变动的')
    ap.add_argument('--update', metavar='FILE')
    a = ap.parse_args()
    if a.update:
        return update(a.update)
    if a.write:
        return write()
    return check(sample=a.sample, since=a.since)


if __name__ == '__main__':
    sys.exit(main())
