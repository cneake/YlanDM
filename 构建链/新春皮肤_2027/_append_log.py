# -*- coding: utf-8 -*-
import io

LOG = r'C:\Users\Administrator\WorkBuddy\2026-12-15-20-49-52\.workbuddy\memory\2026-12-22.md'
entry = """

## 11:20 用户怒斥「四处仍未生效」→ 找到真根因并做真实渲染像素验收
- **教训（重要）**：前几轮所有「验收」都是源码字符串/常量断言 + 静态预览图，从没跑过 `paint.draw_window` 真实渲染帧，所以一直没发现出口补丁丢弃了返回值。以后凡「改了看不到」，必须直接跑真实渲染出图并做像素断言。
- 真根因 4 条：
  1. `paint.draw_window` 出口写成 `_spring_goldify(canvas)` 而函数返回**新 Image**，返回值被丢弃 → 左侧磁贴/底栏图标/搜索按钮全部仍青蓝。改为 `canvas = _spring_goldify(canvas)`。
  2. `_spring_goldify` 原判据 `SKIN_INDEX != 14` 不可靠（`_apply_skin` 可能走自定义壁纸分支置 -1）；改为以 `skin.json` 为准，与 `toolbar_icons._skin_is_spring` / `_draw_member_badge` 同口径；cyan 判据放宽 `(b>r+16)&(b>70)&(g>r+6)`。
  3. 顶部竖线是**壁纸最顶部 y=0..178 的灯笼挂绳 + 两侧烟花射线**，此前一直抹错位置（y136..190，那对应窗口 y120..168）。新壁纸 `新春_2027_最终.jpg` 逐行取左右干净红底插值 + 水平/纵向羽化抹平整片，灯笼顶盖完整保留。
  4. 启动第一帧：`_boot_frame()` 换 exe 必然 key 不匹配 → `_placeholder_pix()` 又因皮肤段不符跳过 `last_frame*.png` → 落到 `boot_frame_default.png` 浅蓝空态帧。现 `_placeholder_pix` 新春态直接返回内嵌 `14_boot.png`（完整帧）；`FRAME_RENDER_REV` 11→12 按契约隔离旧首帧；并删掉皮肤 0 的 `last_frame_256x797.*`、把主 `last_frame.png` 换成新春帧供闪窗使用。
- `spring_skin_asset.py` 扩为 4 份内嵌资源（wall/thumb/frame/boot），`ensure_files()` 改为**逐份比对内嵌字节、不一致即覆盖**（早期只在文件不存在时写，导致旧帧一直被复用，也是「改了看不到」的帮凶）；新增 `boot_frame()`。
- 新验收 `test_spring_final_20261222.py` 13/13 PASS，其中 7 项是真实 `draw_window` 帧像素断言（顶部/左侧/底栏蓝像素 0/11/110、内容区 0、顶部竖线 spikes=0、首屏帧非青蓝且底栏金）；同步更新 `test_spring_full_gold_20261222.py` 过时断言；全套既有回归全过。
- 新包 `YlanDM_1.3.25_springfinal.exe`（7802069）：全量验包 PASS + 专项 PYZ 探针 12 项 PASS；已换本机 exe（备份 `.prev_20261222_1117`），`_yal/skins_builtin/` 四份资源刷新，`skin.json` 设回 index 14，本机 exe 与新包 md5 一致。**未重启、未升版本号、未做安装包/上线**。
- 交付预览：`v8_定稿_前后对比.png`（用户实机截图 vs 定稿帧）、`侧栏裁切_最终.png`、`新春_2027_最终.jpg`、`新春首屏帧.png`。
"""
with io.open(LOG, 'a', encoding='utf-8') as f:
    f.write(entry)
print('LOGGED', len(entry))
