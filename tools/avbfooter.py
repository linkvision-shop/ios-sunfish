#!/usr/bin/env python3
"""Append an UNSIGNED AVB hash footer (algorithm NONE, like the EvolutionX boot.img) to a boot image.
usage: avbfooter.py IN.img OUT.img [--partition-size BYTES]
The vbmeta is the stock one (salt and properties kept); only image size and sha256 digest are replaced.
The stock EvolutionX boot.img has exactly this kind of footer; our shim images had none."""
import base64, hashlib, struct, sys
STOCK_VBMETA = base64.b64decode(
    'QVZCMAAAAAEAAAAAAAAAAAAAAAAAAAAAAAABwAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
    'AAAAAAAAAAAAAAAAAAGgAAAAAAAAAAAAAAAAAAABoAAAAAAAAAAAAAAAAAAAAAAAAAAAAAABoAAA'
    'AAAAAAAAAAAAAAAAAABhdmJ0b29sIDEuMy4wAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
    'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
    'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAACAAAAAAAAALgAAAAAAjQgAHNoYTI1'
    'NgAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAABAAAACAAAAAgAAAAAAAAAAAAAAAAAAAAAAAA'
    'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAGJvb3TegRcTwATw'
    'vVshtyDqGoZe2OfKON7E8Atbu87r+CM9W2aj3jHsaECcv/VuNwkGtL+YzkYvf4lYFSJONj4u7O2Y'
    'AAAAAAAAAAAAAAAAAAAAOAAAAAAAAAAhAAAAAAAAAAJjb20uYW5kcm9pZC5idWlsZC5ib290Lm9z'
    'X3ZlcnNpb24AMTYAAAAAAAAAAAAAAAAAAAAAAAAAgAAAAAAAAAAiAAAAAAAAAExjb20uYW5kcm9p'
    'ZC5idWlsZC5ib290LmZpbmdlcnByaW50AGdvb2dsZS9saW5lYWdlX3N1bmZpc2gvc3VuZmlzaDox'
    'Ni9CUDNBLjI1MDkwNS4wMTQvOTY0OnVzZXJkZWJ1Zy9yZWxlYXNlLWtleXMAAAAAAAAAAAAAAAAA'
    'AAAAAAAAAAAAAAAAAAAAAAAAAAA=')

def build(image, partition_size=None):
    image = image + b'\0' * (-len(image) % 4096)
    vb = bytearray(STOCK_VBMETA)
    (_m, _a, _b, auth, aux, _alg, _ho, _hs, _so, _ss, _po, _ps, _pmo, _pms, doff, dsz) = struct.unpack_from('>4sIIQQIQQQQQQQQQQ', vb, 0)
    d = 256 + auth + doff; o = 0; done = False
    while o < dsz:
        tag, n = struct.unpack_from('>QQ', vb, d + o)
        if tag == 2:
            body = d + o + 16
            pl, sl, dl, _fl = struct.unpack_from('>IIII', vb, body + 40)
            p = body + 56 + 60
            assert vb[p:p + pl] == b'boot' and dl == 32
            salt = bytes(vb[p + pl:p + pl + sl])
            struct.pack_into('>Q', vb, body, len(image))
            vb[p + pl + sl:p + pl + sl + dl] = hashlib.sha256(salt + image).digest()
            done = True
        o += 16 + (n + 7) // 8 * 8
    assert done, 'no hash descriptor in template'
    total = partition_size or len(image) + 4096
    assert total % 4096 == 0 and total - 64 >= len(image) + len(vb), 'partition size too small'
    footer = struct.pack('>4sIIQQQ', b'AVBf', 1, 0, len(image), len(image), len(vb)).ljust(64, b'\0')
    out = image + bytes(vb)
    return out.ljust(total - 64, b'\0') + footer

if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) not in (2, 4) or (len(a) == 4 and a[2] != '--partition-size'): sys.exit(__doc__)
    open(a[1], 'wb').write(build(open(a[0], 'rb').read(), int(a[3], 0) if len(a) == 4 else None))
    print('wrote', a[1])
