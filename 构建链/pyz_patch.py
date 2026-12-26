# -*- coding: utf-8 -*-
"""Patch selected Python modules inside a PyInstaller onefile/YlanDM exe.

Runs under the embedded Python 3.12 runtime (via python312.dll), so the
marshalled code objects match the frozen interpreter.
"""
import io
import marshal
import os
import struct
import sys
import zlib

CARCHIVE_MAGIC = b'MEI\x0c\x0b\x0a\x0b\x0e'
COOKIE_FMT = '!8sIIII64s'
TOC_ENTRY_FMT = '!iIIIBB'


def _carchive(data):
    idx = data.rfind(CARCHIVE_MAGIC)
    if idx < 0:
        raise RuntimeError('CArchive cookie not found')
    cookie = struct.unpack(COOKIE_FMT, data[idx:idx + 88])
    pkg_len, toc_off, toc_len, pyvers, pylib = cookie[1:]
    pkg_start = len(data) - pkg_len
    toc_start = pkg_start + toc_off
    p = toc_start
    end = p + toc_len
    entries = []
    while p < end:
        entry_len, off, clen, ulen, cflag, typecode = struct.unpack(
            TOC_ENTRY_FMT, data[p:p + 18])
        name = data[p + 18:p + entry_len].rstrip(b'\0').decode('utf-8', 'replace')
        tcode = chr(typecode) if isinstance(typecode, int) else typecode.decode('latin1')
        entries.append(dict(name=name, off=off, clen=clen, ulen=ulen,
                            cflag=cflag, typecode=tcode,
                            entry_len=entry_len, toc_pos=p))
        p += entry_len
    return dict(pkg_start=pkg_start, toc_start=toc_start, toc_len=toc_len,
                pyvers=pyvers, pylib=pylib.rstrip(b'\0').decode('latin1'),
                cookie_pos=idx, entries=entries)


def _entry_data(data, arch, entry):
    start = arch['pkg_start'] + entry['off']
    blob = data[start:start + entry['clen']]
    if entry['cflag']:
        blob = zlib.decompress(blob)
    return blob


def _pyz(blob):
    if blob[:4] != b'PYZ\0':
        raise RuntimeError('bad PYZ magic: %r' % blob[:4])
    py_magic = blob[4:8]
    toc_pos = struct.unpack('!i', blob[8:12])[0]
    toc = marshal.loads(blob[toc_pos:])
    if isinstance(toc, dict):
        toc = list(toc.items())
    return dict(magic=py_magic, toc_pos=toc_pos, toc=toc,
                body_end=toc_pos)


def inspect(exe):
    data = open(exe, 'rb').read()
    arch = _carchive(data)
    print('EXE', exe, len(data))
    print('CArchive', arch['pyvers'], arch['pylib'], 'entries', len(arch['entries']))
    pyz_entries = [e for e in arch['entries'] if e['typecode'] == 'z']
    for e in pyz_entries:
        print('PYZ ENTRY', e['name'], 'off', e['off'], 'clen', e['clen'],
              'ulen', e['ulen'], 'cflag', e['cflag'])
        blob = _entry_data(data, arch, e)
        p = _pyz(blob)
        print('  PYZ magic', p['magic'].hex(), 'toc_pos', p['toc_pos'],
              'modules', len(p['toc']))
        for name, meta in p['toc']:
            if name in ('app', 'desktop_data', 'paint'):
                print('   ', name, meta)


def patch(exe, replacements, out=None):
    """replacements: {module_name: source_py_path}; rebuild PYZ + CArchive.

    1.3.24 起支持「新增模块」：名字不在 PYZ TOC 里的项会以 typ=0（普通
    模块）追加到 TOC 末尾并写入 payload；PyInstaller 的 importer 用 TOC
    字典按名查找，顺序无关。已存在的模块仍走原位替换。
    """
    raw_exe = open(exe, 'rb').read()
    arch = _carchive(raw_exe)
    pyz_entry = next(e for e in arch['entries'] if e['typecode'] == 'z')
    blob = bytes(_entry_data(raw_exe, arch, pyz_entry))
    p = _pyz(blob)

    new_blobs = {}
    extra = {}
    known = {n for n, _ in p['toc']}
    for name, src in replacements.items():
        source = open(src, 'rb').read()
        code = compile(source, src, 'exec', dont_inherit=True, optimize=0)
        packed = zlib.compress(marshal.dumps(code), 9)
        if name in known:
            meta = next(m for n, m in p['toc'] if n == name)
            typ, off, length = meta
            old = blob[off:off + length]
            print('PATCH', name, 'src', len(source), 'old', len(old), 'new', len(packed))
            new_blobs[name] = packed
        else:
            print('ADD', name, 'src', len(source), 'new', len(packed))
            extra[name] = packed

    # Rebuild PYZ: same module order, compact sequential offsets.
    new_toc = []
    payloads = []
    off = 12
    for name, meta in p['toc']:
        typ, old_off, length = meta
        payload = new_blobs.get(name)
        if payload is None:
            payload = blob[old_off:old_off + length]
        payloads.append(payload)
        new_toc.append((name, (typ, off, len(payload))))
        off += len(payload)
    for name, payload in extra.items():
        payloads.append(payload)
        new_toc.append((name, (0, off, len(payload))))
        off += len(payload)
    toc_bytes = marshal.dumps(new_toc)
    new_toc_pos = off
    new_pyz = (b'PYZ\0' + p['magic'] + struct.pack('!i', new_toc_pos)
               + b''.join(payloads) + toc_bytes)

    # Rebuild CArchive: same entries/order, PYZ entry replaced, offsets recomputed.
    raw_data = bytearray()
    new_toc_entries = []
    off = 0
    for e in arch['entries']:
        if e['name'] == 'PYZ.pyz':
            payload = new_pyz
            cflag = 0
            clen = ulen = len(payload)
        else:
            start = arch['pkg_start'] + e['off']
            payload = raw_exe[start:start + e['clen']]
            cflag, clen, ulen = e['cflag'], e['clen'], e['ulen']
        raw_data.extend(payload)
        old_entry = raw_exe[e['toc_pos']:e['toc_pos'] + e['entry_len']]
        name_field = old_entry[18:]
        header = struct.pack(TOC_ENTRY_FMT, e['entry_len'], off, clen, ulen,
                             cflag, ord(e['typecode']))
        new_toc_entries.append(header + name_field)
        off += clen
    toc_blob = b''.join(new_toc_entries)
    pylib = arch['pylib'].encode('latin1')[:64].ljust(64, b'\0')
    pkg_len = len(raw_data) + len(toc_blob) + 88
    cookie = struct.pack(COOKIE_FMT, CARCHIVE_MAGIC, pkg_len,
                         len(raw_data), len(toc_blob), arch['pyvers'], pylib)
    result = (raw_exe[:arch['pkg_start']] + bytes(raw_data)
              + toc_blob + cookie)
    dest = out or exe
    with open(dest, 'wb') as f:
        f.write(result)
    print('PATCHED', dest, len(result), 'pyz', len(new_pyz), 'pkg_len', pkg_len)


if __name__ == '__main__':
    mode = sys.argv[1]
    exe = sys.argv[2]
    if mode == 'inspect':
        inspect(exe)
    elif mode == 'patch':
        # patch exe src1=path,src2=path
        replacements = {}
        out = None
        remaining = list(sys.argv[3:])
        if remaining and '=' not in remaining[-1]:
            out = remaining.pop()
        for arg in remaining:
            name, path = arg.split('=', 1)
            replacements[name] = path
        patch(exe, replacements, out)
    else:
        raise SystemExit('unknown mode')
