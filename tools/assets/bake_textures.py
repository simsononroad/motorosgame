"""Poly Haven (CC0) textúrák színre igazítása -> public/tex. Szín: webp (sRGB), normál+érdesség: jpg (RG=normál, B=érdesség)."""
import os, sys, json
import numpy as np
from PIL import Image, ImageFilter
from concurrent.futures import ProcessPoolExecutor
SRC = sys.argv[1]; OUT = 'public/tex'
# név: (forrás, célszín sRGB, telítettség, kontraszt, normál méret, normál erősség, érdesség eltolás)
L = {
 'g_grass': ('forrest_ground_01', (84, 108, 48), .75, 1.0, 512, 1.0, 0), 'g_meadow': ('leafy_grass', (124, 126, 68), .8, 1.0, 512, 1.0, 0), 'g_forest': ('forest_leaves_03', (80, 68, 46), 1.0, .9, 512, 1.0, 0),
 'g_dirt': ('dirt_aerial_03', (126, 102, 78), .9, 1.0, 512, 1.2, 0), 'g_crop': ('brown_mud_leaves_01', (92, 106, 50), 1.0, .9, 512, 1.0, 0), 'g_stubble': ('withered_grass', (186, 160, 102), 1.0, 1.0, 512, 1.0, 0),
 'g_gravel': ('grass_path_2', (142, 134, 112), .9, .95, 512, 1.0, 0), 'g_rock': ('rock_face_03', (150, 128, 104), .9, 1.0, 512, 1.2, 0), 'g_sand': ('sandy_gravel_02', (182, 134, 94), .9, 1.1, 512, 1.0, 0), 'g_cliff': ('cliff_side', (176, 116, 78), .95, 1.0, 512, 1.4, 0),
 's_asphalt': ('asphalt_04', (92, 92, 94), .35, .8, 1024, 1.3, 0), 's_asphalt2': ('asphalt_02', (86, 87, 87), .3, .95, 1024, 1.0, 0), 's_concrete': ('concrete_floor_worn_001', (152, 149, 142), .4, .9, 512, 1.0, .05), 's_paver': ('herringbone_brick_02', (166, 122, 98), .9, 1.0, 512, 1.2, 0),
 's_slab': ('concrete_pavement', (148, 144, 136), .5, 1.0, 512, 1.0, 0), 's_gravel': ('gravel_floor_02', (150, 142, 126), .8, .85, 512, 1.2, 0), 's_track': ('forest_ground_04', (130, 110, 84), .9, 1.0, 512, 1.2, 0), 's_ballast': ('rocks_ground_06', (126, 116, 106), .6, 1.0, 512, 1.4, 0),
 's_plaster': ('painted_plaster_wall', (232, 229, 224), .35, .9, 512, 1.0, 0), 's_plaster2': ('grey_plaster_03', (222, 215, 203), .5, .7, 512, .8, 0), 's_roofred': ('clay_roof_tiles_03', (170, 92, 66), .95, 1.0, 512, 1.3, 0), 's_roofbrown': ('roof_tiles_14', (134, 98, 80), .9, 1.0, 512, 1.3, 0),
 's_roofgrey': ('grey_roof_tiles_02', (108, 112, 118), .6, .9, 512, 1.0, 0), 's_metal': ('box_profile_metal_sheet', (206, 206, 206), 0, .8, 512, 1.2, -.1), 's_concwall': ('concrete_wall_008', (170, 168, 161), .5, 1.0, 512, 1.0, 0), 's_brick': ('red_brick_03', (152, 88, 72), .95, 1.0, 512, 1.2, 0),
 's_wood': ('wood_planks_dirt', (142, 108, 80), .85, .9, 512, 1.0, 0), 's_stone': ('rustic_stone_wall', (152, 138, 120), .8, 1.0, 512, 1.2, 0), 's_bitumen': ('asphalt_track', (72, 72, 74), .2, 1.0, 512, 1.0, 0), 's_rust': ('rusty_metal_02', (150, 118, 92), .8, .7, 512, .8, 0),
 'x_bark': ('bark_brown_02', (104, 90, 74), .55, 1.0, 512, 1.2, 0), 'x_leather': ('brown_leather', (54, 54, 56), .0, 1.0, 512, 1.0, 0),
}
def lin(c): c = np.asarray(c, float) / 255; return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
def srgb(c): c = np.clip(c, 0, 1); return np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055) * 255
def job(kv):
    k, (src, tgt, sat, con, ns, nst, dr) = kv
    a = lin(np.asarray(Image.open(f'{SRC}/{src}__Diffuse.jpg').convert('RGB').resize((1024, 1024), Image.LANCZOS)))
    # nagy léptékű foltosság kiegyenlítése (kevésbé látszik az ismétlődés)
    blur = np.asarray(Image.fromarray(srgb(a).astype(np.uint8)).resize((16, 16), Image.BOX).resize((1024, 1024), Image.BICUBIC)); m = a.mean((0, 1))
    if k[0] == 'g' or k in ('s_asphalt', 's_concrete', 's_plaster', 's_plaster2', 's_gravel'): a = a * (m / np.maximum(lin(blur), .004)) ** .75
    l = a @ [.2126, .7152, .0722]; a = l[..., None] + (a - l[..., None]) * sat; m = a.mean((0, 1)); a = np.maximum(a, 0) / m
    t = lin(tgt); a = np.maximum(a, 1e-4) ** con; a = a / a.mean((0, 1)) * t
    Image.fromarray(srgb(a).astype(np.uint8)).save(f'{OUT}/{k}.webp', quality=80, method=6)
    n = np.asarray(Image.open(f'{SRC}/{src}__nor_gl.jpg').convert('RGB').resize((ns, ns), Image.LANCZOS)).astype(float) / 127.5 - 1
    n[..., :2] *= nst; n /= np.linalg.norm(n, axis=2, keepdims=True)
    p = f'{SRC}/{src}__arm.jpg'
    r = np.asarray(Image.open(p).convert('RGB').resize((ns, ns), Image.LANCZOS))[..., 1] / 255 if os.path.exists(p) else np.asarray(Image.open(f'{SRC}/{src}__Rough.jpg').convert('L').resize((ns, ns), Image.LANCZOS)) / 255
    o = np.stack([(n[..., 0] + 1) / 2, (n[..., 1] + 1) / 2, np.clip(r + dr, .05, 1)], 2)
    Image.fromarray((o * 255).astype(np.uint8)).save(f'{OUT}/{k}_n.jpg', quality=86, subsampling=0)
    return k, os.path.getsize(f'{OUT}/{k}.webp') + os.path.getsize(f'{OUT}/{k}_n.jpg'), float(r.mean())
if __name__ == '__main__':
    with ProcessPoolExecutor(14) as ex: r = list(ex.map(job, L.items()))
    print('összesen', round(sum(x[1] for x in r) / 1e6, 1), 'MB', {k: round(m, 2) for k, _, m in r})
