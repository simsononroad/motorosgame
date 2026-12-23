"""HDR égboltok -> public/sky: <n>.jpg (felső félgömb, sqrt-kódolt), <n>.env.bin (128x64 RGB float16, PMREM-hez) + sky.json (nap iránya, színe)."""
import sys, json, struct, os
import numpy as np
from PIL import Image
from concurrent.futures import ProcessPoolExecutor
SRC = sys.argv[1]; OUT = 'public/sky'
S = {'day': 'kloofendal_48d_partly_cloudy_puresky', 'noon': 'qwantani_noon_puresky', 'morning': 'qwantani_morning_puresky', 'afternoon': 'qwantani_late_afternoon_puresky', 'sunset': 'qwantani_sunset_puresky', 'dawn': 'qwantani_dawn_puresky', 'overcast': 'overcast_soil_puresky', 'night': 'qwantani_night_puresky'}
def rgbe(p):
    f = open(p, 'rb'); l = f.readline()
    while l.strip(): l = f.readline()
    d = f.readline().split(); h, w = int(d[1]), int(d[3]); raw = np.frombuffer(f.read(), np.uint8); o = np.zeros((h, w, 4), np.uint8); i = 0; raw_ = raw.tobytes()
    for y in range(h):
        i += 4
        for c in range(4):
            x = 0; row = bytearray()
            while x < w:
                n = raw_[i]; i += 1
                if n > 128: n -= 128; row += bytes([raw_[i]]) * n; i += 1
                else: row += raw_[i:i + n]; i += n
                x += n
            o[y, :, c] = np.frombuffer(bytes(row), np.uint8)
    e = np.ldexp(1.0, o[..., 3].astype(int) - 136); return o[..., :3] * e[..., None]
def job(kv):
    k, src = kv; a = rgbe(f'{SRC}/{src}.hdr'); h, w, _ = a.shape; L = a @ [.2126, .7152, .0722]
    th = (np.arange(h) + .5) / h * np.pi; up = L[:h // 2]; sa = np.sin(th)[:, None]
    iy, ix = np.unravel_index(np.argmax(np.where(np.arange(h)[:, None] < h // 2, L, 0)), L.shape); el = np.pi / 2 - th[iy]; az = (ix + .5) / w * 2 * np.pi
    # egységes expozíció: az ég (nap nélkül) medián fényessége -> cél
    med = np.median(up[up < np.percentile(up, 98)]); ex = {'night': .035, 'overcast': .62, 'sunset': .34, 'dawn': .34, 'morning': .42, 'afternoon': .42}.get(k, .42) / med; b = a * ex; Lb = L * ex
    # nap energiája: a 12-nél fényesebb rész
    m = Lb > 14; E = (b * (m * sa)[..., None]).sum((0, 1)) * (np.pi / h) * (2 * np.pi / w); b2 = np.minimum(b, 14 * b / np.maximum(Lb, 1e-6)[..., None])
    sky = np.clip(b2[:h // 2 + 32], 0, 9); enc = np.sqrt(np.clip(sky / 4.0, 0, 1)) * 255; Image.fromarray(enc.astype(np.uint8)).resize((4096, (h // 2 + 32) * 4096 // w), Image.LANCZOS).save(f'{OUT}/{k}.jpg', quality=86, subsampling=1)
    # talaj a horizont alatt: fűszín, hogy a tükröződés alja ne ég legyen
    hy = h // 2; irr = b2[:hy].mean((0, 1)); g = np.array([.115, .125, .075]) * irr * 1.6; b3 = b2.copy(); f = np.clip((np.arange(h) - hy) / 40, 0, 1)[:, None, None]; b3 = b3 * (1 - f) + g * f
    s = 128; r = h // (s // 2); e = b3[:r * (s // 2), :r * s].reshape(s // 2, r, s, r, 3).mean((1, 3)); e.astype(np.float16).tofile(f'{OUT}/{k}.env.bin')
    hz = b2[hy - 60:hy - 8].mean((0, 1)); ze = b2[:h // 6].mean((0, 1))
    return k, dict(az=float(az), el=float(el), sun=[float(x) for x in E], hor=[float(x) for x in hz], zen=[float(x) for x in ze], irr=[float(x) for x in irr], rows=(h // 2 + 32) / h)
if __name__ == '__main__':
    with ProcessPoolExecutor(8) as ex: r = dict(ex.map(job, S.items()))
    json.dump(r, open(f'{OUT}/sky.json', 'w'), indent=0)
    for k, v in r.items(): print(k, 'nap mag.', round(np.degrees(v['el'])), 'az', round(np.degrees(v['az'])), 'E', [round(x, 2) for x in v['sun']], 'hor', [round(x, 2) for x in v['hor']], os.path.getsize(f'{OUT}/{k}.jpg') // 1024, 'KB')
