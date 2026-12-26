# -*- coding: utf-8 -*-
"""自动归类（源码补丁 · 小功能，不升号、不打包）。

设计目标
--------
把用户手动「拖进某个分类」这一步，改成可按文件类型一键自动归类。
严格遵守用户铁律：
  1. 绝不覆盖用户手动摆放 —— 被置顶(pinned)或手动拖过当前页顺序(drag_order)
     的条目一律跳过；
  2. 只产出「计划」，由调用方弹确认、逐条执行（复用既有 add/remove_user_item，
     可逆、可还原）；
  3. 内置虚拟项(nn:) 与网址项(url:) 固定不参与；
  4. 不删文件、不搬实体文件、不碰桌面，只改软件内的分类归属；
  5. 目标标签必须来自用户机器上真实的分类表(cats_user.json / nn_data.CATS)，
     绝不硬编码标签名、绝不凭空新建标签。

2026-12-19 修正（用户报「文件和收纳名称不匹配」）
--------------------------------------------------
旧版把「标签名」当成「分类名」，还照抄原程序默认标签名写死目标：
  照片.jpg -> ('图片','常用')、主题曲.mp3 -> ('音频','常用')、
  .lnk -> ('软件','应该用软件')、.url -> ('网址','常用网站')
但本机真实分类表是：
  软件[桌面软件, 开发, 工作表] / 文件[桌面文件, 压缩文件, 文件夹]
  视频[视频, 音频] / 图片[桌面综合文件] / 系统[系统工具, 系统目录]
  网址[推荐网站]
即「音频」是标签不是分类，「常用 / 应该用软件 / 可执行文件 / 常用网站」在本机
根本不存在。照旧表跑会把图标搬进一堆凭空出现的收纳名，正是名称不匹配的放大版。

现在：扩展名只决定「顶层分类」，目标标签由 resolve_target() 在真实分类表里
核对挑选；找不到就跳过。并且只做「跨顶层分类」的纠正 —— 同一个分类里用户
自建的标签(桌面软件/开发/工作表…)一律不动。

零 Qt 依赖、零 I/O：纯函数，可独立 AST 提取 / 直接 import 单测。
"""
import os

# 扩展名 -> (文件类型 kind, 顶层分类, 该分类下的候选标签名)
# 候选名只是「优先顺序」，最终落点必须在真实分类表里存在；不存在就跳过。
TYPE_TO_CAT = (
    ('.doc',  'doc',  '文件', ('桌面文件',)),
    ('.docx', 'doc',  '文件', ('桌面文件',)),
    ('.xls',  'xls',  '文件', ('桌面文件',)),
    ('.xlsx', 'xls',  '文件', ('桌面文件',)),
    ('.ppt',  'ppt',  '文件', ('桌面文件',)),
    ('.pptx', 'ppt',  '文件', ('桌面文件',)),
    ('.pdf',  'pdf',  '文件', ('桌面文件',)),
    ('.txt',  'txt',  '文件', ('桌面文件',)),
    ('.md',   'txt',  '文件', ('桌面文件',)),
    ('.csv',  'xls',  '文件', ('桌面文件',)),
    ('.rtf',  'doc',  '文件', ('桌面文件',)),
    ('.wps',  'doc',  '文件', ('桌面文件',)),
    ('.pps',  'ppt',  '文件', ('桌面文件',)),
    ('.zip',  'zip',  '文件', ('压缩文件',)),
    ('.rar',  'zip',  '文件', ('压缩文件',)),
    ('.7z',   'zip',  '文件', ('压缩文件',)),
    ('.tar',  'zip',  '文件', ('压缩文件',)),
    ('.gz',   'zip',  '文件', ('压缩文件',)),
    ('.png',  'pic',  '图片', ('图片', '桌面综合文件')),
    ('.jpg',  'pic',  '图片', ('图片', '桌面综合文件')),
    ('.jpeg', 'pic',  '图片', ('图片', '桌面综合文件')),
    ('.gif',  'pic',  '图片', ('图片', '桌面综合文件')),
    ('.bmp',  'pic',  '图片', ('图片', '桌面综合文件')),
    ('.webp', 'pic',  '图片', ('图片', '桌面综合文件')),
    ('.tif',  'pic',  '图片', ('图片', '桌面综合文件')),
    ('.tiff', 'pic',  '图片', ('图片', '桌面综合文件')),
    ('.mp3',  'audio', '视频', ('音频',)),
    ('.wav',  'audio', '视频', ('音频',)),
    ('.flac', 'audio', '视频', ('音频',)),
    ('.wma',  'audio', '视频', ('音频',)),
    ('.ape',  'audio', '视频', ('音频',)),
    ('.ogg',  'audio', '视频', ('音频',)),
    ('.m4a',  'audio', '视频', ('音频',)),
    ('.mp4',  'video', '视频', ('视频',)),
    ('.avi',  'video', '视频', ('视频',)),
    ('.mkv',  'video', '视频', ('视频',)),
    ('.mov',  'video', '视频', ('视频',)),
    ('.wmv',  'video', '视频', ('视频',)),
    ('.flv',  'video', '视频', ('视频',)),
    ('.rmvb', 'video', '视频', ('视频',)),
    ('.ts',   'video', '视频', ('视频',)),
    ('.lnk',  'lnk',  '软件', ('应该用软件', '桌面软件', '常用')),
    ('.url',  'url',  '网址', ('常用网站', '推荐网站')),
    ('.exe',  'exe',  '软件', ('可执行文件',)),
    ('.bat',  'exe',  '软件', ('可执行文件',)),
    ('.cmd',  'exe',  '软件', ('可执行文件',)),
    ('.msi',  'exe',  '软件', ('可执行文件',)),
)

_EXT_INDEX = {}
for _ext, _kind, _cat, _tabs in TYPE_TO_CAT:
    _EXT_INDEX[_ext.lower()] = (_cat, _tabs)

# 原程序默认分类表（仅在没有真实分类表时兜底，真机一律传 nn_data.CATS）
DEFAULT_CATS = [
    {'name': '软件', 'tabs': ['常用', '应该用软件', '可执行文件']},
    {'name': '文件', 'tabs': ['桌面文件', '压缩文件', '文件夹']},
    {'name': '视频', 'tabs': ['视频', '音频']},
    {'name': '图片', 'tabs': ['图片']},
    {'name': '系统', 'tabs': ['系统工具', '系统目录']},
    {'name': '网址', 'tabs': ['常用网站', '推荐网站']},
]


def _cat_tabs(cats, name):
    """取真实分类表里某分类的标签列表；分类不存在返回 []。"""
    for c in (cats or []):
        if not isinstance(c, dict):
            continue
        if c.get('name') == name:
            out = []
            for t in (c.get('tabs') or []):
                out.append(t if isinstance(t, str) else (t.get('name') if isinstance(t, dict) else None))
            return [x for x in out if x]
    return []


def resolve_target(path, cats=None):
    """按扩展名给出 (顶层分类, 标签)，标签已在真实分类表里核对过。

    扩展名不认识 / 顶层分类不存在 / 该分类下没有任何标签 → 返回 None（跳过），
    绝不新建标签、绝不把图标塞进不存在的收纳名。
    """
    if not isinstance(path, str) or not path:
        return None
    ext = os.path.splitext(os.path.basename(path))[1].lower()
    hit = _EXT_INDEX.get(ext)
    if hit is None:
        return None
    cat, prefer = hit
    tabs = _cat_tabs(cats if cats is not None else DEFAULT_CATS, cat)
    if not tabs:
        return None
    for t in prefer:
        if t in tabs:
            return (cat, t)
    # 候选名都不在（用户改过标签名）→ 用该分类第一个标签，仍是真实存在的
    return (cat, tabs[0])


def target_for_path(path, cats=None):
    """兼容旧调用：按文件名扩展名给出 (顶层分类, 标签)；无法识别返回 None。"""
    return resolve_target(path, cats)


def is_protected(path, pinned, drag_orders, cat=None, tab=None):
    """该条目是否被用户手动摆过（置顶 / 当前页拖过顺序）→ 跳过。

    drag_orders 为 dict 时按 '分类|标签' 精确查当前页的顺序记录 —— 出现在
    **别的**页的顺序记录不算保护（那反而是它原来该回去的地方）。
    传 list-of-lists 时保持旧的「全局保护」语义，兼容既有验收。
    """
    if not isinstance(path, str):
        return True
    if path in set(pinned or []):
        return True
    if isinstance(drag_orders, dict):
        if cat is None:
            orders = list(drag_orders.values())
        else:
            orders = [drag_orders.get('%s|%s' % (cat, tab), [])]
    else:
        orders = drag_orders or []
    for order in orders:
        if path in set(order or []):
            return True
    return False


def build_plan(items, pinned=None, drag_orders=None, current_cat=None,
               current_tab=None, cats=None):
    """生成归类计划。

    items: [{path, name, cat, tab, ...}] —— 各分类/标签下的条目字典。
    pinned: 置顶 path 列表（跳过）。
    drag_orders: dict {'分类|标签': [path...]} 或旧的 list-of-lists。
    cats: 真实分类表 [{'name':..., 'tabs':[...]}]；缺省用原程序默认表。

    返回 (moves, skipped)：
      moves   = [{path, name, from_cat, from_tab, to_cat, to_tab}, ...]
      skipped = [{path, name, reason}, ...]
    """
    moves, skipped = [], []
    for it in (items or []):
        if not isinstance(it, dict):
            continue
        path = it.get('path')
        name = it.get('name') or (os.path.basename(path) if isinstance(path, str) else '')
        from_cat = it.get('cat', current_cat)
        from_tab = it.get('tab', current_tab)
        # 内置虚拟项 / 网址项：固定不参与
        if isinstance(path, str) and (path.startswith('nn:') or path.startswith('url:')):
            skipped.append({'path': path, 'name': name, 'reason': '内置或网址项'})
            continue
        # 用户手动摆过（置顶 / 当前页拖过顺序）：绝不覆盖
        if is_protected(path, pinned, drag_orders, from_cat, from_tab):
            skipped.append({'path': path, 'name': name, 'reason': '用户手动摆放'})
            continue
        tgt = resolve_target(path, cats)
        if tgt is None:
            skipped.append({'path': path, 'name': name, 'reason': '类型无法识别或没有对应收纳'})
            continue
        to_cat, to_tab = tgt
        # 只纠正「跨顶层分类」的错配；同分类里用户自建的标签一律不动
        if from_cat == to_cat:
            skipped.append({'path': path, 'name': name, 'reason': '已在该类'})
            continue
        moves.append({'path': path, 'name': name,
                      'from_cat': from_cat, 'from_tab': from_tab,
                      'to_cat': to_cat, 'to_tab': to_tab})
    return moves, skipped


def plan_summary(moves, skipped):
    """给确认框用的一行摘要，说人话。"""
    n_move = len(moves)
    n_skip = len(skipped)
    by_cat = {}
    for m in moves:
        k = '%s / %s' % (m['to_cat'], m['to_tab'])
        by_cat[k] = by_cat.get(k, 0) + 1
    detail = '，'.join('%s %d 个' % (k, v) for k, v in sorted(by_cat.items()))
    msg = '按文件类型自动归类：%d 项需要移动' % n_move
    if detail:
        msg += '（' + detail + '）'
    if n_skip:
        msg += '；%d 项保持不动' % n_skip
    return msg


def plan_names(moves, limit=6):
    """确认框里给用户核对的文件名，说人话、不刷屏。"""
    names = '、'.join(str(m.get('name') or '') for m in moves[:limit])
    if len(moves) > limit:
        names += ' 等'
    return names
