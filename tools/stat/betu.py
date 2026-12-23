"""Ubuntu Sans szűkítése a magyar szöveghez szükséges jelekre (változó betű, WOFF): python betu.py <be.ttf> <ki.woff>
A jelek sorszáma marad, csak a nem használt körvonalak és változataik ürülnek ki."""
import struct, sys, zlib
def sub(src, out, chars):
    d = open(src, 'rb').read(); n = struct.unpack('>H', d[4:6])[0]; T = {}
    for i in range(n): tag, cs, off, ln = struct.unpack('>4sIII', d[12 + i * 16:28 + i * 16]); T[tag.decode()] = d[off:off + ln]
    ng = struct.unpack('>H', T['maxp'][4:6])[0]; long = struct.unpack('>h', T['head'][50:52])[0]; loca = list(struct.unpack(f'>{ng+1}I', T['loca'][:4 * ng + 4])) if long else [2 * v for v in struct.unpack(f'>{ng+1}H', T['loca'][:2 * ng + 2])]
    # cmap 4 / 12
    cm = T['cmap']; best = {}
    for i in range(struct.unpack('>H', cm[2:4])[0]):
        p, e, o = struct.unpack('>HHI', cm[4 + i * 8:12 + i * 8]); f = struct.unpack('>H', cm[o:o + 2])[0]
        if f == 12:
            for k in range(struct.unpack('>I', cm[o + 12:o + 16])[0]):
                a, b, g = struct.unpack('>III', cm[o + 16 + k * 12:o + 28 + k * 12])
                for c in chars:
                    if a <= c <= b: best[c] = g + c - a
        elif f == 4:
            sc = struct.unpack('>H', cm[o + 6:o + 8])[0] // 2; E = struct.unpack(f'>{sc}H', cm[o + 14:o + 14 + 2 * sc]); S = struct.unpack(f'>{sc}H', cm[o + 16 + 2 * sc:o + 16 + 4 * sc]); D = struct.unpack(f'>{sc}h', cm[o + 16 + 4 * sc:o + 16 + 6 * sc]); ro = o + 16 + 6 * sc; Rr = struct.unpack(f'>{sc}H', cm[ro:ro + 2 * sc])
            for c in chars:
                for k in range(sc):
                    if S[k] <= c <= E[k]:
                        if Rr[k] == 0: g = (c + D[k]) & 0xffff
                        else: q = ro + 2 * k + Rr[k] + 2 * (c - S[k]); g = struct.unpack('>H', cm[q:q + 2])[0]; g = (g + D[k]) & 0xffff if g else 0
                        if g: best.setdefault(c, g)
                        break
    keep = {0} | set(best.values()); st = list(keep); G = T['glyf']
    while st:                                                  # összetett jelek (ékezetek) alkotóelemei
        g = st.pop(); b = G[loca[g]:loca[g + 1]]
        if len(b) > 10 and struct.unpack('>h', b[:2])[0] < 0:
            p = 10
            while True:
                fl, c = struct.unpack('>HH', b[p:p + 4]); p += 4 + (4 if fl & 1 else 2) + (2 if fl & 8 else 4 if fl & 64 else 8 if fl & 128 else 0)
                if c not in keep: keep.add(c); st.append(c)
                if not fl & 32: break
    ng_, nl = bytearray(), [0]
    for g in range(ng):
        if g in keep: ng_ += G[loca[g]:loca[g + 1]]; ng_ += b'\0' * (-len(ng_) % 4)
        nl.append(len(ng_))
    T['glyf'] = bytes(ng_); T['loca'] = struct.pack(f'>{ng+1}I', *nl); T['head'] = T['head'][:8] + b'\0\0\0\0' + T['head'][12:50] + struct.pack('>h', 1) + T['head'][52:]
    if 'gvar' in T:
        v = T['gvar']; ax, sh, so, gc, fl, ao = struct.unpack('>HHIHHI', v[4:20]); of = list(struct.unpack(f'>{gc+1}I', v[20:24 + 4 * gc])) if fl & 1 else [2 * q for q in struct.unpack(f'>{gc+1}H', v[20:22 + 2 * gc])]
        body, no = bytearray(), [0]
        for g in range(gc):
            if g in keep: body += v[ao + of[g]:ao + of[g + 1]]; body += b'\0' * (-len(body) % 4)
            no.append(len(body))
        shd = v[so:so + sh * ax * 2]; h = 20 + 4 * (gc + 1); T['gvar'] = v[:8] + struct.pack('>IHHI', h, gc, 1, h + len(shd)) + struct.pack(f'>{gc+1}I', *no) + shd + bytes(body)
    for t in ('GSUB', 'DSIG', 'GDEF', 'GPOS'): T.pop(t, None)
    T['post'] = struct.pack('>I', 0x30000) + T['post'][4:32]
    cs = lambda b: sum(struct.unpack(f'>{(len(b)+3)//4}I', b + b'\0' * (-len(b) % 4))) & 0xffffffff
    tags = sorted(T); nt = len(tags); off = 44 + 20 * nt; dirs, data = b'', b''; tot = 12 + 16 * nt
    for t in tags:
        b = T[t]; z = zlib.compress(b, 9); z = z if len(z) < len(b) else b; dirs += t.encode() + struct.pack('>IIII', off + len(data), len(z), len(b), cs(b)); data += z + b'\0' * (-len(z) % 4); tot += (len(b) + 3) & ~3
    w = struct.pack('>4sIIHHIHHIIIII', b'wOFF', struct.unpack('>I', d[:4])[0], 44 + len(dirs) + len(data), nt, 0, tot, 1, 0, 0, 0, 0, 0, 0) + dirs + data; open(out, 'wb').write(w); print('betű', len(keep), 'jel', len(d) // 1024, '→', len(w) // 1024, 'kB; hiányzik:', ''.join(chr(c) for c in chars if c not in best))
if __name__ == '__main__': sub(sys.argv[1], sys.argv[2], [ord(c) for c in ''.join(chr(i) for i in range(32, 127)) + 'áéíóöőúüűÁÉÍÓÖŐÚÜŰ„”’–—…×²³°·•→−≈©§½\u00a0\u202f'])
