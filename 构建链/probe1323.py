# -*- coding: utf-8 -*-
import marshal, sys, zlib
sys.path.insert(0, '.')
from pyz_patch import _carchive, _entry_data, _pyz
exe = r'G:/_从坏盘救回/_重建_1.3.15/构建链/YlanDM_1.3.23.exe'
data = open(exe,'rb').read(); arch=_carchive(data)
e=next(x for x in arch['entries'] if x['typecode']=='z')
blob=bytes(_entry_data(data,arch,e)); p=_pyz(blob); toc=dict(p['toc'])
def strings(name):
    typ,off,length=toc[name]; raw=blob[off:off+length]
    try: raw=zlib.decompress(raw)
    except zlib.error: pass
    co=marshal.loads(raw); out=[]; names=set(); stack=[co]; seen=set()
    while stack:
        t=stack.pop()
        if hasattr(t,'co_consts'):
            names.update(t.co_names); names.update(t.co_varnames); work=list(t.co_consts)
        elif isinstance(t,(tuple,list,frozenset)): work=list(t)
        else: continue
        for k in work:
            if isinstance(k,str): out.append(k)
            elif hasattr(k,'co_consts') or isinstance(k,(tuple,list,frozenset)):
                if id(k) not in seen: seen.add(id(k)); stack.append(k)
    return out,names
for mod in ['maintenance','message_window']:
    s,n=strings(mod)
    print('===',mod,'字符串含"更新日志"/"HISTORY" ===')
    for x in s:
        if '更新日志' in x or 'HISTORY' in x or 'log-' in x: print('  ',repr(x[:120]))
    print('  names含HISTORY:',[x for x in n if 'HISTORY' in x or 'history' in x])
