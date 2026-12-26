import marshal, sys, zlib
sys.path.insert(0, '.')
from pyz_patch import _carchive, _entry_data, _pyz
exe = sys.argv[1]
data = open(exe,'rb').read()
arch = _carchive(data)
e = next(x for x in arch['entries'] if x['typecode']=='z')
blob = bytes(_entry_data(data,arch,e))
p = _pyz(blob)
toc = dict(p['toc'])
print('nn_data in toc:', 'nn_data' in toc)
print('candidates:', [k for k in toc if 'nn' in k.lower()][:20])
name='nn_data'
typ,off,length=toc[name]
raw=blob[off:off+length]
try: raw=zlib.decompress(raw)
except zlib.error: pass
co=marshal.loads(raw)
print('top-level names sample:', [n for n in co.co_names if 'CAT' in n.upper() or 'tab' in n.lower()][:30])
for i,c in enumerate(co.co_consts):
    if isinstance(c,(list,tuple,dict)):
        s=repr(c)
        if 'tabs' in s or '桌面软件' in s or len(s)<300:
            print('const',i,s[:600])
