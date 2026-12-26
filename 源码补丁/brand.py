# -*- coding: utf-8 -*-
"""品牌与联网项配置（一处修改，全局生效）

2026-10-31 用户指令：
  · 产品名改为「亚蓝桌面管家」（用于与参照产品区分）
  · 音乐弹窗改为「亚蓝云音乐」
  · 百科 → 官网 https://agent.eake.cn/
  · 消息 → 暂时不做
  · 帮助 → 等产品页出来后再做

说明：界面像素素材（主窗整帧、图标位图）为自绘实现，
只有**文字类**品牌露出（标题栏字、子窗标题、关于窗、菜单文案、提示语）
按本模块统一改写；把 BRAND_OVERLAY 置 False 可回到初始文字。
"""
import os

# ---------------- 品牌 ----------------
NAME = '亚蓝桌面管家'          # 主窗标题栏 / 系统标题
NAME_ABOUT = '关于亚蓝'        # 关于窗标题
NAME_MUSIC = '亚蓝云音乐'      # 音乐窗标题（工具栏第 3 图标）
NAME_SETTINGS = '亚蓝设置'     # 设置中心标题
NAME_LOCK = '锁屏设置'         # 锁屏窗标题（原程序原文，无品牌词）
NAME_FEEDBACK = '意见反馈'     # 反馈窗标题（原程序原文）
VENDOR = '安宁亚蓝信息技术有限公司'   # 2026-11-09 用户纠正：我们是公司，不是工作室
COPYRIGHT = '版权所有 © 2026 亚蓝开发团队'
VERSION = '1.3.27'             # 对外显示版本，与 APP_VERSION 一致
APP_VERSION = '1.3.27'         # 本程序自身版本（用户 2026-12-25 明确指令「升级版本号」后升号）
# 「当前版本」对外显示的发布日期：检查更新弹窗「当前版本 x · 日期」、关于窗。
# ★ 必须等于 changelog.HISTORY[0]['date']，write_manifest() 会强制校验。
#   历史教训：本值自 2026-11-09「仅换包不升版本：修音乐窗光标 + 公司署名」
#   写死后一直没同步，导致 12 月发的 1.3.8/1.3.9 弹窗仍显示 11 月 bug 修复期日期。
APP_BUILD = '2026-12-25'
# · 官网 https://www.eake.cn/（2026-11-06 用户要求：原 agent.eake.cn 改为 www）
#   —— 仅面向用户的「官网/首页」链接改；会员与支付 API 基址仍是 agent.eake.cn。
SITE_BAIKE = 'https://www.eake.cn/'                        # 工具栏小房子 → 官网首页

# 产品中心与调度（2026-11-06 底栏三个入口；2026-12-01 图稿 t.eake.cn → 调度 diaodu.eake.cn）
SITE_PRODUCT_CENTER = 'https://agent.eake.cn/product-center/'
SITE_PRODUCT_GENHUB = 'https://agent.eake.cn/genhub-cn/'
SITE_PRODUCT_GHOST = 'https://agent.eake.cn/ghostlocation/'
SITE_ARTWORK = 'https://diaodu.eake.cn/'   # 底栏「调度」入口（原图稿 t.eake.cn）

# 主窗标题栏文字是否覆盖为原程序原字之上的品牌名（True=用「亚蓝桌面管家」）
BRAND_OVERLAY = True

# ---------------- 联网项 ----------------
SITE_HOME = 'https://www.eake.cn/'          # 官网（2026-11-06 改为 www）
SITE_HELP = ''                              # 帮助：等产品页上线后填
# 「检查更新」的线上版本清单（2026-11-08）：由 make_release.py 生成、
# upload_release.py 上传，与安装包同目录。发新版只要改清单里的 version。
SITE_UPDATE_MANIFEST = ('https://agent.eake.cn/wp-content/downloads/'
                        'YlanDM_update.json')
SITE_MUSIC = 'https://www.freesound.cn/?ref=pidoutv.com'
# 聊天服务（2026-11-17 定：默认我们托管，开箱即用；企业可改成自建地址）。
# 官方实例用独立子域：chat_service/chat_service.py（--port 8765）+ Nginx 整站
# 反代 127.0.0.1:8765（页面在 /，接口在 /api/*，同域根不冲突主站 WordPress）。
# 部署前提：DNS 给 chat.eake.cn 加 A 记录（与 agent 同 IP）+ 证书。
# 未部署前桌面端连不上会如实提示「官方服务暂不可用」，不假装可用。
SITE_CHAT = 'https://chat.eake.cn/'
# 2026-11-05 用户要求：底栏左下角改为设置齿轮（资源 assets_real/footer_gear.png），点击打开设置中心；
# 正式亚蓝 logo（孔雀，assets_real/footer_peacock.png）用于窗口标题栏与系统托盘图标。
# 2026-11-04 用户要求：淘宝 / 2345 的 logo 与链接从底栏彻底删除。
# 2026-12-05 用户定稿：第三方推广快捷方式全部不预置，内置表只留自家入口。

# 自家内置入口（本机无实体文件，双击按名称打开对应站点）
BUILTIN_URLS = {
    # 2026-12-05 用户定稿：第三方推广站点一律移除，只留自家入口。
    # 默认显示 7 条：官网/智能体中心/产品中心 + 4 款产品，均可右键删除（隐藏可还原）。
    # 老用户 user_items.json 里已存的第三方条目不动（点开走不到这里就当普通链接）。
    '亚蓝官网': SITE_HOME,
    '智能体中心': 'https://agent.eake.cn/',
    '产品中心': SITE_PRODUCT_CENTER,
    'GenHub': SITE_PRODUCT_GENHUB,
    '精灵位置': SITE_PRODUCT_GHOST,
    '桌面管家': 'https://agent.eake.cn/yalandm.html',
    '调度系统': SITE_ARTWORK,
}
# 老用户已存的 nn: 虚拟条目若不在 BUILTIN_URLS 里，退化为百度搜索该名称
BUILTIN_SEARCH_FALLBACK = 'https://www.baidu.com/s?wd='

# 消息（工具栏第 2 图标）：本地消息面板（账号状态 + 官网入口）
MSG_ENABLED = True

# 数据目录（本地账号/皮肤选择等持久化）
#
# ★ 必须放在「exe 所在目录」，不能放 __file__ 所在目录（2026-11-02）：
#   打包成 onedir 后，模块的 __file__ 指到 <app>\_internal\ 里面，
#   于是 cats_user.json / user_items.json / _settings 全被写进 _internal。
#   而升级时替换的正是 _internal → **每次更新都会把用户的分类和条目清空**。
#   现在统一落到程序目录（与 exe 同级），升级只换 _internal，用户数据不受影响。
def _app_root():
    import sys
    if getattr(sys, 'frozen', False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


APP_ROOT = _app_root()
HERE = os.path.dirname(os.path.abspath(__file__))     # 资源所在（打包后是 _internal）
DATA_DIR = os.path.join(APP_ROOT, '_yal')
os.makedirs(DATA_DIR, exist_ok=True)


def user_path(*parts):
    """用户数据文件路径（相对程序目录）。首次调用时把旧版留在 _internal 里的
    同名文件搬出来——保证升级不清数据，也不丢老数据。"""
    dst = os.path.join(APP_ROOT, *parts)
    d = os.path.dirname(dst) or APP_ROOT
    try:
        os.makedirs(d, exist_ok=True)
    except Exception:
        pass
    if (not os.path.exists(dst)) and HERE != APP_ROOT:
        legacy = os.path.join(HERE, *parts)
        if os.path.exists(legacy):
            try:
                import shutil
                shutil.copy2(legacy, dst)
            except Exception:
                pass
    return dst


def data_path(name):
    return os.path.join(DATA_DIR, name)
