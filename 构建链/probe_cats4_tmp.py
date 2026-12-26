import marshal, sys, zlib
sys.path.insert(0,'.')
from pyz_patch import _carchive,_entry_data,_pyz
data=open(sys.argv[1],'rb').read(); arch=_carchive(data)
e=next(x for x in arch['entries'] if x['typecode']=='z')
blob=bytes(_entry_data(data,arch,e)); p=_pyz(blob); toc=dict(p['toc'])
typ,off,length=toc['nn_data']; raw=blob[off:off+length]
try: raw=zlib.decompress(raw)
except zlib.error: pass
co=marshal.loads(raw)
ss=[c for c in co.co_consts if isinstance(c,str)]
print('STRINGS:', repr(ss)[:4000])
