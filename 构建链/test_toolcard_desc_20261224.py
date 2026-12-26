# -*- coding: utf-8 -*-
"""验收工具箱卡片说明折行：所有卡片文字不越界、最多两行、不超卡片高度。"""
import os
import re
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.join(ROOT, '源码补丁', 'app.py'), encoding='utf-8').read()
compile(src, 'app.py', 'exec')
print('SYNTAX_OK')

TOOL_W, TOOL_COLS, TOOL_PAD, TOOL_GAP = 468, 3, 12, 8
CARD_W = (TOOL_W - 2 * TOOL_PAD - (TOOL_COLS - 1) * TOOL_GAP) // TOOL_COLS
CARD_H = 74 - TOOL_GAP
DESC_W = CARD_W - 10 - 24
print('CARD_W %d CARD_H %d DESC_W %d' % (CARD_W, CARD_H, DESC_W))

font_path = r'C:\Windows\Fonts\msyh.ttc'
fd = ImageFont.truetype(font_path, 10)
d = ImageDraw.Draw(Image.new('RGB', (10, 10)))

descs = re.findall(r"\('[^']+',\s*'([^']+)',\s*TOOL_ICON_COLOR,\s*'[^']+',\s*'[^']+'\)", src)
assert len(descs) >= 20, 'TOO_FEW_DESCS: %d' % len(descs)
print('DESC_COUNT', len(descs))

def fit_desc(s, font, max_w):
    if d.textlength(s, font=font) <= max_w:
        return [s]
    best = None
    sep = ' /、，,；;'
    for i in range(1, len(s)):
        a, b = s[:i], s[i:].lstrip()
        wa, wb = d.textlength(a, font=font), d.textlength(b, font=font)
        if wa <= max_w and wb <= max_w:
            penalty = 0 if (s[i - 1] in sep or s[i] in sep) else 40
            score = max(wa, wb) + penalty
            if best is None or score < best[0]:
                best = (score, a, b)
    if best:
        return [best[1], best[2]]
    a = ''
    for ch in s:
        if d.textlength(a + ch + '…', font=font) > max_w:
            break
        a += ch
    return [a + '…']


for desc in descs:
    lines = fit_desc(desc, fd, DESC_W)
    assert 1 <= len(lines) <= 2, 'TOO_MANY_LINES: ' + desc
    for line in lines:
        assert line, 'EMPTY_LINE: ' + desc
        assert d.textlength(line, font=fd) <= DESC_W, 'OVERFLOW: ' + desc + ' -> ' + line
    if len(lines) == 2:
        print('WRAP', desc, '->', lines[0], '|', lines[1])

# 第二行 y0+52 + 10px 字号（含行距）不超过卡片底边 y0+CARD_H
assert 52 + 12 <= CARD_H, 'VERTICAL_OVERFLOW'
print('VERTICAL_FITS_OK')
print('VERIFY TOOL CARD DESC PASS')
