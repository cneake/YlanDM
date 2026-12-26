# -*- coding: utf-8 -*-
"""首帧占位优先级验收：用户真实整帧必须优先于春节静态空态帧。"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, '源码补丁', 'app.py')
code = open(SRC, encoding='utf-8').read()
i = code.index('def _placeholder_pix(self):')
j = code.index('def _boot_frame(self):', i)
body = code[i:j]

u = body.index('1) 用户上次的整帧')
s = body.index('2) 春节皮肤静态兜底')
d = body.index('3) 首次运行')
assert u < s < d, 'PRIORITY_WRONG: user=%d spring=%d default=%d' % (u, s, d)
# 用户整帧分支之后、春节分支之前不得提前 return
assert 'return pm' not in body[s - 40:s], 'EARLY_RETURN_BEFORE_SPRING'
assert 'spring_skin_asset.boot_frame()' in body[s:d], 'SPRING_FALLBACK_MISSING'
assert 'last_frame.png.bak_*' in body[u:s], 'USER_FRAME_CANDIDATES_MISSING'
assert '_seg[2] != _cur_skin' in body[u:s], 'SKIN_CHECK_MISSING'
print('BOOT_PLACEHOLDER PASS: user frame -> spring static -> default static')
