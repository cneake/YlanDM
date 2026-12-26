# -*- coding: utf-8 -*-
"""只读扫描 C:\\Program Files\\OX\\OX.exe：版本资源 + 许可协议关键词。
不修改任何文件。"""
import re, sys

PATH = r'C:\Program Files\OX\OX.exe'
d = open(PATH, 'rb').read()
print('文件大小', len(d), 'bytes')

# ---- 1. 提取所有 UTF-16LE 可读字符串（中英文）----
def utf16_strings(data, minlen=4):
    out = []
    # 尝试偶数和奇数两个对齐
    for align in (0, 1):
        i = align
        buf = []
        while i + 1 < len(data):
            ch = data[i] | (data[i+1] << 8)
            i += 2
            # 可打印 ASCII 或常见 CJK 区段
            if (0x20 <= ch <= 0x7e) or (0x4e00 <= ch <= 0x9fff) or ch in (0x0a,0x0d,0x09):
                buf.append(chr(ch))
            else:
                if len(buf) >= minlen:
                    out.append(''.join(buf))
                buf = []
        if len(buf) >= minlen:
            out.append(''.join(buf))
    return out

u16 = utf16_strings(d)
u16_set = list(dict.fromkeys(u16))
print('UTF-16LE 字符串条数(去重):', len(u16_set))

# ---- 2. GBK 字符串 ----
def gbk_strings(data, minlen=6):
    out = []
    cur = bytearray()
    for b in data:
        if 0x20 <= b <= 0x7e or b >= 0x80:
            cur.append(b)
        else:
            if len(cur) >= minlen:
                try:
                    out.append(cur.decode('gbk', errors='ignore'))
                except Exception:
                    pass
            cur = bytearray()
    if len(cur) >= minlen:
        try:
            out.append(cur.decode('gbk', errors='ignore'))
        except Exception:
            pass
    return out

gbk = gbk_strings(d)

# ---- 3. 关键词扫描 ----
KEYS = ['许可协议','许可','协议','授权','最终用户','用户协议','软件许可','使用条款','条款',
        '版权所有','保留所有权利','侵权','免费','商业','非商业','试用','注册','EULA',
        'license','agreement','terms','copyright','all rights reserved','warranty',
        '绵阳恒达','万德资源','牛牛工作室','91ox','eake']
print('\n===== 命中关键词的字符串 =====')
hits = []
for s in u16_set + gbk:
    low = s.lower()
    matched = [k for k in KEYS if k.lower() in low]
    if matched and len(s) < 300:
        hits.append((matched, s))
seen = set()
for matched, s in hits:
    key = s.strip()
    if key in seen or not key:
        continue
    seen.add(key)
    print('[%s] %s' % (','.join(matched), repr(key[:200])))
print('命中去重条数:', len(seen))

# ---- 4. 版本资源块完整导出 ----
print('\n===== 版本资源块 (0xec700-0xec960) =====')
chunk = d[0xec700:0xec960]
# 用 utf-16le 解码，只保留可读
txt = chunk.decode('utf-16le', errors='ignore')
print(''.join(c if (c.isprintable() or c in '\r\n\t') else '·' for c in txt))
