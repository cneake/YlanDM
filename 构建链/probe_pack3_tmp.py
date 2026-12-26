import marshal, sys, zlib
sys.path.insert(0,'.')
from pyz_patch import _carchive,_entry_data,_pyz
data=open(sys.argv[1],'rb').read(); arch=_carchive(data)
e=next(x for x in arch['entries'] if x['typecode']=='z')
blob=bytes(_entry_data(data,arch,e)); p=_pyz(blob); toc=dict(p['toc'])
def scan(name):
    typ,off,length=toc[name]; raw=blob[off:off+length]
    try: raw=zlib.decompress(raw)
    except zlib.error: pass
    co=marshal.loads(raw); strs=set(); names=set()
    stack=[co]; seen=set()
    while stack:
        t=stack.pop()
        if id(t) in seen: continue
        seen.add(id(t))
        if hasattr(t,'co_consts'):
            names.update(t.co_names); names.add(t.co_name)
            for k in t.co_consts:
                if isinstance(k,str): strs.add(k)
                elif hasattr(k,'co_consts'): stack.append(k)
    return strs,names
app_s,app_n=scan('app'); menu_s,menu_n=scan('menu'); cl_s,cl_n=scan('changelog')
ac_s,ac_n=scan('auto_classify')
bad=[]
if 'island_window' in toc: bad.append('island_window 模块仍在')
for w in ('_toggle_island','_start_and_verify','_offer_launch_no_process_dialog','没有启动成功','灵动岛'):
    if any(w in s for s in app_s) or w in app_n: bad.append('app 残留 '+w)
for w in ('灵动岛','island'):
    if any(w in s for s in cl_s) or any(w in s for s in menu_s) or w in menu_n: bad.append('menu/changelog 残留 '+w)
for w in ('resolve_target','plan_names','只整理当前'):
    if w not in ac_n and not any(w in s for s in ac_s):
        pass
print('模块数', len(toc))
print('auto_classify 新函数:', sorted(x for x in ac_n if x in ('resolve_target','plan_names','build_plan','is_protected','plan_summary','target_for_path')))
print('app 含 _do_auto_classify:', '_do_auto_classify' in app_n)
print('app 含「只整理当前这个收纳」:', any('只整理当前这个收纳' in s for s in app_s))
print('changelog 含「只整理当前收纳」:', any('只整理当前收纳' in s for s in cl_s))
print('NEGATIVE', 'PASS' if not bad else 'FAIL', bad)
sys.exit(0 if not bad else 1)
