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
def walk(c,depth=0):
    if depth>3: return
    if isinstance(c,dict):
        s=repr(c)
        if 'tabs' in s and len(s)<2000: print('DICT:',s[:1500])
        for v in c.values(): walk(v,depth+1)
    elif isinstance(c,(list,tuple)):
        s=repr(c)
        if 'tabs' in s and len(s)<2000: print('SEQ:',s[:1500])
        for v in c: walk(v,depth+1)
for c in co.co_consts: walk(c)
