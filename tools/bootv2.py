#!/usr/bin/env python3
"""Repack an Android boot image (header v2) using a TEMPLATE image's header: every field is kept
(os_version, patch level, name, addresses, page size, cmdline) except the sections you replace.
usage: bootv2.py info IMG
       bootv2.py repack TEMPLATE.img OUT.img [--kernel F] [--ramdisk F] [--dtb F] [--cmdline STR]"""
import hashlib, struct, sys
HDR = struct.Struct('<8s10I16s512s32s1024sIQIIQ')   # 1660 bytes, header v2
al = lambda n, p: (n + p - 1) // p * p

def parse(b):
    f = HDR.unpack_from(b, 0)
    h = dict(zip('magic ksz kaddr rsz raddr ssz saddr taddr page ver os name cmd id xcmd dtbosz dtboff hsz dtbsz dtbaddr'.split(), f))
    assert h['magic'] == b'ANDROID!' and h['ver'] == 2 and h['hsz'] == HDR.size, 'not a v2 boot image'
    p = h['page']; o = p
    h['kernel'] = b[o:o + h['ksz']]; o += al(h['ksz'], p)
    h['ramdisk'] = b[o:o + h['rsz']]; o += al(h['rsz'], p)
    h['second'] = b[o:o + h['ssz']]; o += al(h['ssz'], p)
    h['dtbo'] = b[o:o + h['dtbosz']]; o += al(h['dtbosz'], p)
    h['dtb'] = b[o:o + h['dtbsz']]
    return h

def pack(h):
    p = h['page']
    sha = hashlib.sha1()
    for blob in (h['kernel'], h['ramdisk'], h['second'], h['dtbo'], h['dtb']):
        sha.update(blob); sha.update(struct.pack('<I', len(blob)))
    ident = sha.digest().ljust(32, b'\0')
    hdr = HDR.pack(h['magic'], len(h['kernel']), h['kaddr'], len(h['ramdisk']), h['raddr'], len(h['second']), h['saddr'],
                   h['taddr'], p, 2, h['os'], h['name'], h['cmd'], ident, h['xcmd'], len(h['dtbo']), h['dtboff'], HDR.size,
                   len(h['dtb']), h['dtbaddr'])
    out = hdr.ljust(p, b'\0')
    for blob in (h['kernel'], h['ramdisk'], h['second'], h['dtbo'], h['dtb']):
        out += blob.ljust(al(len(blob), p), b'\0')
    return out

def main(a):
    if len(a) >= 2 and a[0] == 'info':
        h = parse(open(a[1], 'rb').read())
        for k in ('ksz', 'kaddr', 'rsz', 'raddr', 'taddr', 'page', 'dtbsz', 'dtbaddr'): print(k, hex(h[k]))
        print('os_version', hex(h['os']), 'cmdline', h['cmd'].rstrip(b'\0').decode(errors='replace')[:120]); return
    if len(a) >= 3 and a[0] == 'repack':
        h = parse(open(a[1], 'rb').read()); i = 3
        while i < len(a):
            k, v = a[i], a[i + 1]; i += 2
            if k == '--cmdline': h['cmd'] = v.encode().ljust(512, b'\0')[:512]
            else: h[{'--kernel': 'kernel', '--ramdisk': 'ramdisk', '--dtb': 'dtb'}[k]] = open(v, 'rb').read()
        open(a[2], 'wb').write(pack(h)); print('wrote', a[2]); return
    sys.exit(__doc__)
if __name__ == '__main__': main(sys.argv[1:])
