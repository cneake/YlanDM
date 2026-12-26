import sys, marshal, zlib, struct
sys.path.insert(0, r'G:\_从坏盘救回\_重建_1.3.15\构建链')
import pyz_patch as P

exe = r'G:\_从坏盘救回\_重建_1.3.15\构建链\YlanDM_1.3.25_pwdmask.exe'
data = open(exe, 'rb').read()
arch = P._carchive(data)
pyz_e = next(e for e in arch['entries'] if e['typecode'] == 'z')
blob = bytes(P._entry_data(data, arch, pyz_e))
p = P._pyz(blob)
for name in ('skin_panel', 'skin_follow', 'paint', 'app'):
    meta = dict(p['toc']).get(name)
    if not meta:
        print(name, 'MISSING'); continue
    typ, off, ln = meta
    raw = blob[off:off+ln]
    if raw[:2] == b'\x78\x9c' or raw[0] & 0x0f == 8:
        raw = zlib.decompress(raw)
    code = marshal.loads(raw)
    strs = sorted({c for c in code.co_consts if isinstance(c, str) and len(c) < 80})
    print('===', name, 'consts', len(strs))
    if name == 'skin_panel':
        print('\n'.join(strs[:60]))
