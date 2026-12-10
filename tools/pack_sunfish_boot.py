#!/usr/bin/env python3
"""Pack the shim into a Pixel 4a (sunfish) boot image that the bootloader's `fastboot boot` accepts.
Recipe (reproduces the image that showed the shim's red screen on the phone):
  - header copied from the EvolutionX boot.img (os_version, name, cmdline, addresses, page size, v2)
  - kernel: shim Image with ARM64 text_offset 0x80000, as an LZ4 frame like the stock one (4 MiB blocks); --raw keeps it uncompressed
  - dtb: the stock sunfish dtb (dtb/boot_unpacked/dtb), ramdisk: given file
  - unsigned AVB hash footer at the very end of a 64 MiB image (bigger if the content needs it)
usage: pack_sunfish_boot.py Image ramdisk.gz out.img [--raw] [--dtb PATH]"""
import base64, hashlib, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import avbfooter, bootv2, lz4frame
STOCK_HEADER = base64.b64decode(
    'QU5EUk9JRCFMURsBAIAAANFpEgEAAAABAAAAAAAAAAAAAQAAABAAAAIAAACiAQAgAAAAAAAAAAAA'
    'AAAAAAAAAGNvbnNvbGU9dHR5TVNNMCwxMTUyMDBuOCBhbmRyb2lkYm9vdC5jb25zb2xlPXR0eU1T'
    'TTAgcHJpbnRrLmRldmttc2c9b24gbXNtX3J0Yi5maWx0ZXI9MHgyMzcgZWhjaS1oY2QucGFyaz0z'
    'IHNlcnZpY2VfbG9jYXRvci5lbmFibGU9MSBhbmRyb2lkYm9vdC5tZW1jZz0xIGNncm91cC5tZW1v'
    'cnk9bm9rbWVtIGxwbV9sZXZlbHMuc2xlZXBfZGlzYWJsZWQ9MSB1c2Jjb3JlLmF1dG9zdXNwZW5k'
    'PTcgbG9vcC5tYXhfcGFydD03IGxvb3AuaHdfcXVldWVfZGVwdGg9MzEgYW5kcm9pZGJvb3QudXNi'
    'Y29udHJvbGxlcj1hNjAwMDAwLmR3YzMgc3dpb3RsYj0xIGFuZHJvaWRib290LmJvb3RfZGV2aWNl'
    'cz1zb2MvMWQ4NDAwMC51ZnNoYyBjZ3JvdXBfZGlzYWJsZT1wcmVzc3VyZQAAAAAAAAAAAAAAAAAA'
    'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
    'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
    'AAAAAAAARP7PbMLwOzk2LDywJfujlHtXsncAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
    'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
    'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
    'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
    'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
    'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
    'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
    'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
    'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
    'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
    'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
    'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
    'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
    'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
    'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
    'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
    'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
    'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
    'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAfAYAAGQwBgAA'
    'APABAAAAAA==')
DTB_SHA256 = '2fca15709ff6d9f48fea938952439e8d00c2b998c73e7a216172ae3965b07566'

def main(a):
    raw = '--raw' in a; a = [x for x in a if x != '--raw']
    dtb = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'dtb', 'boot_unpacked', 'dtb')
    if '--dtb' in a: i = a.index('--dtb'); dtb = a[i + 1]; del a[i:i + 2]
    if len(a) != 3: sys.exit(__doc__)
    kern, rd = bytearray(open(a[0], 'rb').read()), open(a[1], 'rb').read()
    assert kern[0x38:0x3c] == b'ARM\x64', 'not an ARM64 Image'
    if struct.unpack_from('<Q', kern, 8)[0] != 0x80000:
        struct.pack_into('<Q', kern, 8, 0x80000); print('patched ARM64 text_offset to 0x80000')
    d = open(dtb, 'rb').read()
    if hashlib.sha256(d).hexdigest() != DTB_SHA256: print('WARNING: dtb differs from the sunfish stock dtb')
    h = bootv2.HDR.unpack(STOCK_HEADER)
    hd = dict(zip('magic ksz kaddr rsz raddr ssz saddr taddr page ver os name cmd id xcmd dtbosz dtboff hsz dtbsz dtbaddr'.split(), h))
    hd.update(kernel=bytes(kern) if raw else lz4frame.frame_encode(bytes(kern)), ramdisk=rd, second=b'', dtbo=b'', dtb=d)
    img = bootv2.pack(hd)
    part = max(0x4000000, (len(img) + 4096 + 64 + 0xfffff) // 0x100000 * 0x100000)
    if part > 0x4000000: print('WARNING: image needs a %d MiB container; only 64 MiB was tested on the phone' % (part >> 20))
    open(a[2], 'wb').write(avbfooter.build(img, part)); print('wrote', a[2], part >> 20, 'MiB,', 'raw' if raw else 'lz4', 'kernel')

if __name__ == '__main__': main(sys.argv[1:])
