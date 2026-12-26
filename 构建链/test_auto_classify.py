# -*- coding: utf-8 -*-
"""自动归类纯逻辑验收：映射正确性 + 铁律（绝不覆盖手动摆放）+ 真机数据回放。

直接 import 源码补丁/auto_classify.py（零 Qt 依赖），断言全部通过退出码 0。
本机三个 JSON 只读，不写、不改、不碰运行中的程序。
"""
import json
import os
import sys

SRC = r'G:/_从坏盘救回/_重建_1.3.15\源码补丁'
sys.path.insert(0, SRC)
import auto_classify as ac

APP = r'C:\Users\Administrator\YlanDM_app'
CATS_FILE = os.path.join(APP, 'cats_user.json')
ITEMS_FILE = os.path.join(APP, 'user_items.json')
PREFS_FILE = os.path.join(APP, '_settings', 'ui_prefs.json')

PASS = []
FAIL = []


def check(name, cond, detail=''):
    (PASS if cond else FAIL).append(name)
    print(('PASS ' if cond else 'FAIL ') + name + (('  <- ' + detail) if detail and not cond else ''))


def real_cats():
    d = json.load(open(CATS_FILE, encoding='utf-8'))
    return [{'name': c.get('name'), 'tabs': c.get('tabs') or []} for c in d]


CATS = real_cats()
VALID = set()
for _c in CATS:
    for _t in _c['tabs']:
        VALID.add((_c['name'], _t))

# 1. 扩展名 -> (顶层分类, 真实标签)：按本机真实分类表
cases = [
    ('报告.docx', ('文件', '桌面文件')),
    ('表格.xlsx', ('文件', '桌面文件')),
    ('发票.pdf', ('文件', '桌面文件')),
    ('压缩包.zip', ('文件', '压缩文件')),
    ('照片.jpg', ('图片', '桌面综合文件')),
    ('主题曲.mp3', ('视频', '音频')),
    ('电影.mp4', ('视频', '视频')),
    ('快捷方式.lnk', ('软件', '桌面软件')),
    ('网址.url', ('网址', '推荐网站')),
    ('无扩展名', None),
    ('未知.xyz', None),
]
for name, expect in cases:
    got = ac.target_for_path(name, CATS)
    check('映射 %s -> %s' % (name, expect), got == expect, 'got=%r' % (got,))

# 1b. 所有目标标签都必须真实存在（核心：不许凭空造收纳名）
bad = []
for ext, kind, cat, prefer in ac.TYPE_TO_CAT:
    got = ac.target_for_path('x' + ext, CATS)
    if got is not None and got not in VALID:
        bad.append((ext, got))
check('全部扩展名的目标标签都在真实分类表里', not bad, 'bad=%r' % bad)

# 1c. 不传分类表时用原程序默认表兜底，也不能出现「标签当分类」
check('默认表 图片', ac.target_for_path('a.jpg') == ('图片', '图片'))
check('默认表 音频标签属于视频分类', ac.target_for_path('a.mp3') == ('视频', '音频'))
check('默认表 快捷方式', ac.target_for_path('a.lnk') == ('软件', '应该用软件'))

# 2. 受保护判定
p = r'C:\desk\照片.jpg'
check('置顶项受保护', ac.is_protected(p, [p], []) is True)
check('旧式全局拖过顺序受保护', ac.is_protected(p, [], [[p, r'C:\desk\x.txt']]) is True)
check('普通项不保护', ac.is_protected(p, [], []) is False)
d = {'软件|桌面软件': [p], '文件|桌面文件': [r'C:\desk\报告.docx']}
check('dict 按当前页保护', ac.is_protected(p, [], d, '软件', '桌面软件') is True)
check('dict 里别页的记录不算保护', ac.is_protected(p, [], d, '文件', '桌面文件') is False)

# 3. build_plan：核心铁律
items = [
    {'path': r'C:\desk\报告.docx', 'name': '报告.docx', 'cat': '文件', 'tab': '桌面文件'},
    {'path': r'C:\desk\照片.jpg', 'name': '照片.jpg', 'cat': '视频', 'tab': '视频'},   # 放错类 → 图片
    {'path': r'C:\desk\开发用的.lnk', 'name': '开发用的.lnk', 'cat': '软件', 'tab': '开发'},  # 自建标签 → 不动
    {'path': r'C:\desk\手工摆的.jpg', 'name': '手工摆的.jpg', 'cat': '视频', 'tab': '视频'},
    {'path': 'nn:截图工具', 'name': '截图工具', 'cat': '系统', 'tab': '系统工具'},
    {'path': 'url:https://x.com', 'name': '网址', 'cat': '网址', 'tab': '推荐网站'},
    {'path': r'C:\desk\未知.xyz', 'name': '未知.xyz', 'cat': '软件', 'tab': '桌面软件'},
]
drag = {'视频|视频': [r'C:\desk\手工摆的.jpg']}
moves, skipped = ac.build_plan(items, [], drag, cats=CATS)
move_paths = [m['path'] for m in moves]
skip_by_path = {s['path']: s['reason'] for s in skipped}

check('放错类的照片.jpg 需移动', r'C:\desk\照片.jpg' in move_paths, 'moves=%r' % move_paths)
check('自建标签里的 .lnk 不动', r'C:\desk\开发用的.lnk' not in move_paths)
check('当前页拖过顺序的项绝不移动', r'C:\desk\手工摆的.jpg' not in move_paths)
check('手动摆项 reason=用户手动摆放',
      skip_by_path.get(r'C:\desk\手工摆的.jpg') == '用户手动摆放')
check('内置项被跳过', skip_by_path.get('nn:截图工具') == '内置或网址项')
check('网址项被跳过', skip_by_path.get('url:https://x.com') == '内置或网址项')
check('已在正确类的报告.docx 不移动', r'C:\desk\报告.docx' not in move_paths)
check('未知类型跳过且不造标签', r'C:\desk\未知.xyz' not in move_paths
      and skip_by_path.get(r'C:\desk\未知.xyz') == '类型无法识别或没有对应收纳')
check('计划目标标签全部真实存在', all((m['to_cat'], m['to_tab']) in VALID for m in moves))
check('所有移动都是跨顶层分类', all(m['from_cat'] != m['to_cat'] for m in moves))

# 4. 置顶项同样受保护
moves2, _ = ac.build_plan(
    [{'path': p, 'name': '照片.jpg', 'cat': '视频', 'tab': '视频'}],
    pinned=[p], drag_orders={}, cats=CATS)
check('置顶项在 build_plan 里也跳过', len(moves2) == 0, 'moves=%r' % moves2)

# 5. 摘要 / 文件名说人话
moves3, skipped3 = ac.build_plan(items, [], drag, cats=CATS)
summary = ac.plan_summary(moves3, skipped3)
check('摘要含移动数量', '需要移动' in summary and '1 项' in summary, 'summary=%s' % summary)
check('摘要含保持不动', '保持不动' in summary, 'summary=%s' % summary)
check('文件名明细可核对', '照片.jpg' in ac.plan_names(moves3))

# 6. 真机数据回放（只读）：只整理当前页「软件/桌面软件」，
#    即截图里「文件和收纳名称不匹配」的那个收纳
raw = json.load(open(ITEMS_FILE, encoding='utf-8'))
prefs = json.load(open(PREFS_FILE, encoding='utf-8'))
PAGE = '软件|桌面软件'
live_items = []
for it in raw.get(PAGE, []):
    if isinstance(it, dict):
        x = dict(it)
        x['cat'], x['tab'] = PAGE.split('|', 1)
        live_items.append(x)
live_drag = {k: v for k, v in prefs.items() if k.startswith('drag_order|')}
live_pinned = prefs.get('pinned', []) or []
lmoves, lskipped = ac.build_plan(live_items, live_pinned, live_drag, cats=CATS)
by_name = {m['name']: m for m in lmoves}

# 2026-12-21：原写死 len==52，用户日常使用会增减图标导致脆断；改为结构性断言（读到非空即可）
check('真机：当前页读到图标（非空）', len(live_items) > 0, 'count=%d' % len(live_items))
for nm in ('处置上报信息表.docx', '房屋租赁合同.docx', '落雪音源地址.txt'):
    m = by_name.get(nm)
    check('真机：%s 归到 文件/桌面文件' % nm,
          bool(m) and (m['to_cat'], m['to_tab']) == ('文件', '桌面文件'),
          'got=%r' % (m,))
check('真机：亚蓝桌面管家.lnk 留在软件类不动', '亚蓝桌面管家' not in by_name)
check('真机：目标标签全部真实存在',
      all((m['to_cat'], m['to_tab']) in VALID for m in lmoves))
check('真机：没有造出不存在的收纳名',
      not any(m['to_tab'] in ('应该用软件', '常用', '可执行文件', '常用网站', '图片', '音频')
              and (m['to_cat'], m['to_tab']) not in VALID for m in lmoves))
check('真机：所有移动都是跨分类', all(m['from_cat'] != m['to_cat'] for m in lmoves))
current_order = set(live_drag.get('drag_order|软件|桌面软件', []))
check('真机：当前页手动排过序的图标一个都不动',
      not any(m['path'] in current_order for m in lmoves))
# 2026-12-21：原写死 len==3，重复项/新增项会脆断；改为结构性断言（移动项全部来自当前页文档类）
check('真机：只动当前页里的文档类项',
      len(lmoves) > 0 and all(m['from_cat'] == '软件' and m['from_tab'] == '桌面软件'
                              and (m['to_cat'], m['to_tab']) == ('文件', '桌面文件')
                              for m in lmoves), 'moves=%d' % len(lmoves))
check('真机：其它收纳(工作表/开发/系统工具等)一条都不动',
      all(m['from_tab'] == '桌面软件' and m['from_cat'] == '软件' for m in lmoves))
# 旧版全量扫描会清空用户自建收纳，回归验证：全量计划里那些项不该出现在当前页计划
all_items = []
for key, arr in raw.items():
    if '|' not in key:
        continue
    cat, tab = key.split('|', 1)
    for it in arr:
        if isinstance(it, dict):
            x = dict(it); x['cat'], x['tab'] = cat, tab; all_items.append(x)
amoves, _ = ac.build_plan(all_items, live_pinned, live_drag, cats=CATS)
check('回归：全量扫描确实会动到自建收纳（证明收紧必要）',
      any(m['from_tab'] in ('工作表', '开发', '系统工具') for m in amoves))
check('回归：当前页计划不含自建收纳的任何项',
      not any(m['from_tab'] in ('工作表', '开发', '系统工具') for m in lmoves))
print('\n真机计划摘要：', ac.plan_summary(lmoves, lskipped))
print('真机将移动：', ac.plan_names(lmoves, 20))

print('\n结果：PASS %d / FAIL %d' % (len(PASS), len(FAIL)))
if FAIL:
    print('失败项：', FAIL)
    sys.exit(1)
print('全部通过')
