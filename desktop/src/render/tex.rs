//! Textúrák betöltése és BC tömörítése (src/world/texWorker.ts, textures.ts): szín + alfa → BC3, normál → BC5, tömbtextúrában.
use crate::world::{bundle::data_dir, types::{GROUND, LEAF, SURF}}; use glow::HasContext; use rayon::prelude::*;
/// RGBA8 kép
#[derive(Clone, Debug, Default)] pub struct Px { pub w: usize, pub h: usize, pub d: Vec<u8> }
fn p565(r: f32, g: f32, b: f32) -> u32 { (((r as u32) >> 3) << 11) | (((g as u32) >> 2) << 5) | ((b as u32) >> 3) }
/// 4×4-es képpontblokk a szélen ismételve
fn block(p: &Px, bx: usize, by: usize) -> [[u8; 4]; 16] { std::array::from_fn(|k| { let (x, y) = ((bx + (k & 3)).min(p.w - 1), (by + (k >> 2)).min(p.h - 1)); let i = (y * p.w + x) * 4; [p.d[i], p.d[i + 1], p.d[i + 2], p.d[i + 3]] }) }
fn color_block(b: &[[u8; 4]; 16], o: &mut [u8]) {
    let (mut lo, mut hi, mut m) = ([255f32; 3], [0f32; 3], [0f32; 3]); for q in b { for c in 0..3 { let v = q[c] as f32; lo[c] = lo[c].min(v); hi[c] = hi[c].max(v); m[c] += v / 16.; } } let (mut crg, mut cbg) = (0f32, 0f32); for q in b { let g = q[1] as f32 - m[1]; crg += (q[0] as f32 - m[0]) * g; cbg += (q[2] as f32 - m[2]) * g; } if crg < 0. { std::mem::swap(&mut lo[0], &mut hi[0]); } if cbg < 0. { std::mem::swap(&mut lo[2], &mut hi[2]); }
    for c in 0..3 { let i = (hi[c] - lo[c]) / 16.; lo[c] += i; hi[c] -= i; } let f = |v: &[f32; 3]| p565((v[0] + 4.).clamp(0., 255.), (v[1] + 2.).clamp(0., 255.), (v[2] + 4.).clamp(0., 255.)); let (mut c0, mut c1) = (f(&hi), f(&lo)); if c0 < c1 { std::mem::swap(&mut c0, &mut c1); std::mem::swap(&mut lo, &mut hi); }
    let mut bits = 0u32; if c0 != c1 { let d: [f32; 3] = std::array::from_fn(|c| hi[c] - lo[c]); let k = 3. / (d[0] * d[0] + d[1] * d[1] + d[2] * d[2] + 1e-6); for (n, q) in b.iter().enumerate() { let v = ((0..3).map(|c| (q[c] as f32 - lo[c]) * d[c]).sum::<f32>() * k + 0.5).clamp(0., 3.) as u32; bits |= [1, 3, 2, 0][v as usize] << (n * 2); } } o[..2].copy_from_slice(&(c0 as u16).to_le_bytes()); o[2..4].copy_from_slice(&(c1 as u16).to_le_bytes()); o[4..8].copy_from_slice(&bits.to_le_bytes());
}
fn one_block(b: &[[u8; 4]; 16], ch: usize, o: &mut [u8]) { let (lo, hi) = b.iter().fold((255, 0), |a, q| (a.0.min(q[ch]), a.1.max(q[ch]))); let mut v = hi as u64 | (lo as u64) << 8; if hi > lo { let k = 7. / (hi - lo) as f32; for (i, q) in b.iter().enumerate() { let t = ((q[ch] - lo) as f32 * k + 0.5) as u64; v |= match t { 7 => 0, 0 => 1, t => 8 - t } << (16 + i * 3); } } o[..8].copy_from_slice(&v.to_le_bytes()); }
/// BC3 (szín + alfa) vagy BC5 (két csatorna)
pub fn compress(p: &Px, normal: bool) -> Vec<u8> { let (bw, bh) = (p.w.div_ceil(4), p.h.div_ceil(4)); let mut o = vec![0u8; bw * bh * 16]; for y in 0..bh { for x in 0..bw { let b = block(p, x * 4, y * 4); let q = &mut o[(y * bw + x) * 16..][..16]; if normal { one_block(&b, 0, q); one_block(&b, 1, &mut q[8..]); } else { one_block(&b, 3, q); color_block(&b, &mut q[8..]); } } } o }
pub fn half(p: &Px) -> Px { let (w, h) = ((p.w / 2).max(1), (p.h / 2).max(1)); let (dx, dy) = ((p.w > 1) as usize, (p.h > 1) as usize); let mut d = Vec::with_capacity(w * h * 4); for y in 0..h { for x in 0..w { for c in 0..4 { let a = |i: usize, j: usize| p.d[((y * (1 + dy) + j) * p.w + x * (1 + dx) + i) * 4 + c] as u32; d.push(((a(0, 0) + a(dx, 0) + a(0, dy) + a(dx, dy) + 2) >> 2) as u8); } } } Px { w, h, d } }
/// alfa-lefedettség megőrzése a kicsinyített szinteken, hogy távolról se kopaszodjon a lomb
fn keep(p: &mut Px, cov: f64) { let mut h = [0u32; 256]; for q in p.d.chunks_exact(4) { h[q[3] as usize] += 1; } let n = cov * (p.w * p.h) as f64; let (mut a, mut t) = (0f64, 255usize); while t > 1 && a < n { a += h[t] as f64; t -= 1; } let k = 127.5 / (t as f64 + 1.).max(8.); for q in p.d.chunks_exact_mut(4) { q[3] = (q[3] as f64 * k).round().min(255.) as u8; } }
/// kép betöltése adott méretre (None: nincs ilyen fájl)
pub fn pixels(rel: &str, size: usize) -> Result<Option<Px>, String> { let p = data_dir().join(rel); if !p.exists() { return Ok(None); } let i = image::open(&p).map_err(|e| format!("{}: {e}", p.display()))?; let i = if i.width() as usize != size || i.height() as usize != size { i.resize_exact(size as u32, size as u32, image::imageops::FilterType::Triangle) } else { i }; Ok(Some(Px { w: size, h: size, d: i.to_rgba8().into_raw() })) }
struct Layer { c: Vec<Vec<u8>>, n: Vec<Vec<u8>> }
fn layer(name: &str, size: usize, alpha: bool, cover: bool) -> Result<Layer, String> {
    let ns = size / 2; let sign = name == "a_sign"; let mut c = pixels(&format!("tex/{name}.webp"), size)?.or(if sign { pixels("tex/a_sign.png", size)? } else { None }).ok_or(format!("Hiányzó textúra: {name}"))?; let n = if cover || sign { None } else { pixels(&format!("tex/{name}_n.jpg"), ns)? }.unwrap_or_else(|| Px { w: ns, h: ns, d: [128, 128, 200, 255].repeat(ns * ns) });
    if sign { c.d.chunks_exact_mut(4).for_each(|q| q[3] = 0); } else if alpha { let m = pixels(&format!("tex/{name}_a.webp"), size)?; for (i, q) in c.d.chunks_exact_mut(4).enumerate() { q[3] = m.as_ref().map_or(255, |m| m.d[i * 4]); } } else { for y in 0..size { for x in 0..size { c.d[(y * size + x) * 4 + 3] = n.d[((y / 2) * ns + x / 2) * 4 + 2]; } } }
    let cov = if cover { c.d.chunks_exact(4).filter(|q| q[3] > 127).count() as f64 / (size * size) as f64 } else { 1. }; let (mut cm, mut nm) = (vec![], vec![]); loop { cm.push(compress(&c, false)); if c.w == 1 { break; } c = half(&c); if cover && cov < 0.99 { keep(&mut c, cov); } } if !cover { let mut n = n; loop { nm.push(compress(&n, true)); if n.w == 1 { break; } n = half(&n); } } Ok(Layer { c: cm, n: nm })
}
pub struct ArrPair { pub c: glow::Texture, pub n: Option<glow::Texture> }
pub struct Arrays { pub surf: ArrPair, pub ground: ArrPair, pub leaf: ArrPair }
unsafe fn upload(gl: &glow::Context, l: &[Vec<Vec<u8>>], size: usize, fmt: u32, aniso: f32) -> Result<glow::Texture, String> { unsafe {
    let t = gl.create_texture()?; let ty = glow::TEXTURE_2D_ARRAY; gl.bind_texture(ty, Some(t)); let n = l[0].len(); gl.tex_storage_3d(ty, n as i32, fmt, size as i32, size as i32, l.len() as i32); for m in 0..n { let s = (size >> m).max(1) as i32; for (i, q) in l.iter().enumerate() { gl.compressed_tex_sub_image_3d(ty, m as i32, 0, 0, i as i32, s, s, 1, fmt, glow::CompressedPixelUnpackData::Slice(&q[m])); } }
    for (k, v) in [(glow::TEXTURE_WRAP_S, glow::REPEAT), (glow::TEXTURE_WRAP_T, glow::REPEAT), (glow::TEXTURE_MIN_FILTER, glow::LINEAR_MIPMAP_LINEAR), (glow::TEXTURE_MAG_FILTER, glow::LINEAR)] { gl.tex_parameter_i32(ty, k, v as i32); } gl.tex_parameter_f32(ty, glow::TEXTURE_MAX_ANISOTROPY_EXT, aniso); Ok(t)
} }
/// az összes tömbtextúra; `size`: 512 vagy 1024
pub fn load_arrays(gl: &glow::Context, size: usize, aniso: f32) -> Result<Arrays, String> {
    const SRGB_BC3: u32 = 0x8C4F; const BC5: u32 = 0x8DBD; let alpha = ["a_window", "a_door", "a_shop", "a_sign"]; let set = |names: &[&str], sz: usize, leaf: bool| -> Result<ArrPair, String> { let l = names.par_iter().map(|n| layer(n, sz, leaf || alpha.contains(n), leaf)).collect::<Result<Vec<_>, _>>()?; let (c, n): (Vec<_>, Vec<_>) = l.into_iter().map(|l| (l.c, l.n)).unzip(); unsafe { Ok(ArrPair { c: upload(gl, &c, sz, SRGB_BC3, aniso)?, n: if leaf { None } else { Some(upload(gl, &n, sz / 2, BC5, aniso)?) } }) } };
    Ok(Arrays { surf: set(&SURF, size, false)?, ground: set(&GROUND, size, false)?, leaf: set(&LEAF, size.min(512), true)? })
}
