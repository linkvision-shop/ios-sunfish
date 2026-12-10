#!/usr/bin/env python3
"""Minimal pure-Python LZ4 frame encoder/decoder (no lz4 binary needed). Frame flags mimic the stock Pixel kernel:
FLG 0x64 (independent blocks, content checksum), BD 0x70 (4 MiB blocks). Verified against the stock kernel frame."""
import struct
M = 0xffffffff
P1, P2, P3, P4, P5 = 2654435761, 2246822519, 3266489917, 668265263, 374761393
rotl = lambda x, r: ((x << r) | (x >> (32 - r))) & M

def xxh32(d, seed=0):
    n, i = len(d), 0
    if n >= 16:
        v = [(seed + P1 + P2) & M, (seed + P2) & M, seed & M, (seed - P1) & M]
        while i <= n - 16:
            for k in range(4):
                v[k] = (rotl((v[k] + struct.unpack_from('<I', d, i)[0] * P2) & M, 13) * P1) & M; i += 4
        h = (rotl(v[0], 1) + rotl(v[1], 7) + rotl(v[2], 12) + rotl(v[3], 18)) & M
    else: h = (seed + P5) & M
    h = (h + n) & M
    while i + 4 <= n: h = (rotl((h + struct.unpack_from('<I', d, i)[0] * P3) & M, 17) * P4) & M; i += 4
    while i < n: h = (rotl((h + d[i] * P5) & M, 11) * P1) & M; i += 1
    h ^= h >> 15; h = (h * P2) & M; h ^= h >> 13; h = (h * P3) & M; h ^= h >> 16
    return h

def block_decode(src):
    out = bytearray(); i = 0
    while i < len(src):
        t = src[i]; i += 1; ll = t >> 4
        if ll == 15:
            while True:
                b = src[i]; i += 1; ll += b
                if b != 255: break
        out += src[i:i + ll]; i += ll
        if i >= len(src): break
        off = src[i] | src[i + 1] << 8; i += 2; ml = t & 15
        if ml == 15:
            while True:
                b = src[i]; i += 1; ml += b
                if b != 255: break
        s = len(out) - off
        for _ in range(ml + 4): out.append(out[s]); s += 1
    return bytes(out)

def block_encode(d):
    n = len(d); out = bytearray(); table = {}; anchor = 0; i = 0; limit = n - 12
    def lit_len(x):
        r = bytearray()
        x -= 15
        while x >= 255: r.append(255); x -= 255
        r.append(x); return r
    while i < limit:
        key = d[i:i + 4]; cand = table.get(key); table[key] = i
        if cand is not None and i - cand < 65536:
            m = 4
            while i + m < n - 5 and d[cand + m] == d[i + m]: m += 1
            ll = i - anchor; ml = m - 4
            out.append((min(ll, 15) << 4) | min(ml, 15))
            if ll >= 15: out += lit_len(ll)
            out += d[anchor:i] + struct.pack('<H', i - cand)
            if ml >= 15: out += lit_len(ml)
            i += m; anchor = i
        else: i += 1
    ll = n - anchor; out.append(min(ll, 15) << 4)
    if ll >= 15: out += lit_len(ll)
    out += d[anchor:]; return bytes(out)

def frame_encode(d):
    desc = bytes([0x64, 0x70]); hc = (xxh32(desc) >> 8) & 0xff
    out = bytearray(b'\x04\x22\x4d\x18' + desc + bytes([hc]))
    for o in range(0, len(d), 4 << 20):
        c = block_encode(d[o:o + (4 << 20)])
        out += struct.pack('<I', len(c)) + c
    return bytes(out + struct.pack('<I', 0) + struct.pack('<I', xxh32(d)))

def frame_decode(k, verify=True):
    assert k[:4] == b'\x04\x22\x4d\x18'; flg = k[4]; assert flg & 0x20 and not flg & 0x09
    if verify: assert k[6] == (xxh32(k[4:6]) >> 8) & 0xff, 'header checksum'
    o = 7; out = bytearray()
    while True:
        bs = struct.unpack_from('<I', k, o)[0]; o += 4
        if bs == 0: break
        n = bs & 0x7fffffff; blk = k[o:o + n]; o += n
        out += blk if bs >> 31 else block_decode(blk)
        if flg & 0x10: o += 4
    if flg & 0x04 and verify: assert struct.unpack_from('<I', k, o)[0] == xxh32(bytes(out)), 'content checksum'
    return bytes(out)
