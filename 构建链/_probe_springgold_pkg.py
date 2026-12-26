import sys, marshal, zlib
sys.path.insert(0, r'G:\_从坏盘救回\_重建_1.3.15\构建链')
import pyz_patch as P

exe = r'G:\_从坏盘救回\_重建_1.3.15\构建链\YlanDM_1.3.25_springgold.exe'
data = open(exe, 'rb').read()
arch = P._carchive(data)
pyz_e = next(e for e in arch['entries'] if e['typecode'] == 'z')
blob = bytes(P._entry_data(data, arch, pyz_e))
p = P._pyz(blob)
toc = dict(p['toc'])

def walk(code):
    yield code
    for c in code.co_consts:
        if hasattr(c, 'co_code'):
            for sub in walk(c):
                yield sub

def load(name):
    typ, off, ln = toc[name]
    raw = blob[off:off+ln]
    if raw[0] & 0x0f == 8:
        raw = zlib.decompress(raw)
    code = marshal.loads(raw)
    consts = [c for f in walk(code) for c in f.co_consts]
    names = {n for f in walk(code) for n in f.co_names}
    return consts, names

checks = []
def ck(name, ok):
    checks.append((name, ok))
    print('PROBE', name, 'OK' if ok else 'FAIL')

ck('spring_skin_asset 已进 PYZ', 'spring_skin_asset' in toc)
sa_c, sa_n = load('spring_skin_asset')
ck('资源模块含内嵌 base64', sum(1 for c in sa_c if isinstance(c, str) and len(c) > 1000) >= 3)
sp_c, sp_n = load('skin_panel')
ck('面板含 14_spring.png', '14_spring.png' in sp_c)
ck('面板含内嵌资源引用', 'spring_skin_asset' in sp_n)
pt_c, pt_n = load('paint')
ck('paint 含内嵌资源引用', 'spring_skin_asset' in pt_n)
ap_c, ap_n = load('app')
ck('app _load_skin 默认 14', '_load_skin' in ap_n and 14 in ap_c)

ti_c, ti_n = load('toolbar_icons')
ck('toolbar_icons 含暖金主色 (255,224,152)', (255, 224, 152) in ti_c)
ck('toolbar_icons 含 _tint_gold', '_tint_gold' in ti_n)
ck('toolbar_icons 含 _skin_is_spring', '_skin_is_spring' in ti_n)
ck('paint 含 _spring_goldify', '_spring_goldify' in pt_n)
ap_c2, ap_n2 = load('app')
ck('app 含登录框金底 178/120/38', 178 in ap_c2 and 120 in ap_c2 and 38 in ap_c2)
ck('app 登录弹窗含金色 #c07c22', any('#c07c22' in c for c in ap_c2 if isinstance(c, str)))
print('PROBE_RESULT', 'PASS' if all(ok for _, ok in checks) else 'FAIL')
sys.exit(0 if all(ok for _, ok in checks) else 1)
