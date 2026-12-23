#!/usr/bin/env python3
"""Effekthangok kiszámítása: python3 tools/audio/sfx.py → public/audio/*.mp3 (egyszeri) és *.wav (ismétlődő, varratmentes).
Futtatás: ~/.local/share/uv/tools/earshot/bin/python tools/audio/sfx.py   (numpy, scipy kell; a menühangok az earshot saját hangbankjából készülnek)"""
import os, subprocess, sys, tempfile
import numpy as np
from scipy.signal import butter, sosfilt, fftconvolve
from scipy.io import wavfile
FS = 48000; OUT = os.path.join(os.path.dirname(__file__), '../../public/audio'); r = np.random.default_rng(7)
T = lambda d: np.arange(int(d * FS)) / FS
def bp(x, a, b, o=2): return sosfilt(butter(o, [a, min(b, FS * .47)], 'band', fs=FS, output='sos'), x)
def lp(x, f, o=2): return sosfilt(butter(o, f, 'low', fs=FS, output='sos'), x)
def hp(x, f, o=2): return sosfilt(butter(o, f, 'high', fs=FS, output='sos'), x)
def noise(d): return r.standard_normal(int(d * FS))
def brown(d): x = lp(noise(d), 60, 1) * 9 + lp(noise(d), 400, 1) * 1.2; return x / np.std(x)
def put(o, x, t, g=1.0):
    i = int(t * FS); n = min(len(x), len(o) - i)
    if n > 0: o[i:i + n] += x[:n] * g
def room(x, d=.5, g=.16, f=3800):
    n = noise(d) * np.exp(-T(d) * 6.9 / d); n = lp(hp(n, 180), f); n[:int(.004 * FS)] = 0; n /= np.sqrt(np.sum(n ** 2)); y = fftconvolve(x, n)[:len(x)]; return x + y * g
def modes(d, fs_, dec, amp=None, jit=.0):
    t = T(d); o = np.zeros(len(t))
    for i, f in enumerate(fs_): o += np.sin(2 * np.pi * f * t + r.uniform(0, 6.28)) * np.exp(-t / dec[i % len(dec)]) * (amp[i % len(amp)] if amp is not None else 1 / (1 + i * .3))
    return o
def metal(d=.8, f0=420, n=26, br=1.0, dec=.12):
    f = np.sort(f0 * (1 + r.uniform(0, 1, n) * 14) ** 1.0); return modes(d, f, dec * (.35 + r.uniform(0, 1, n)), (420 / f) ** (.45 / br) * r.uniform(.4, 1, n))
def hit(d=.25, f=90, k=.05, crack=.5): # tompa ütés + reccsenés
    t = T(d); s = np.sin(2 * np.pi * f * (t + .012 * (1 - np.exp(-t * 60)))) * np.exp(-t / k); return s * 1.3 + bp(noise(d), 300, 2600) * np.exp(-t / .012) * crack + lp(noise(d), 260) * np.exp(-t / (k * .8)) * 2.2
def body(d, a, b, n, dec): # sűrű, erősen csillapított test-válasz: lemez, műanyag, csőváz
    f = np.exp(r.uniform(np.log(a), np.log(b), n)); x = modes(d, f, dec * r.uniform(.4, 1.6, n) * (a / f) ** .25, (a / f) ** .35 * r.uniform(.3, 1, n)); return x / np.sqrt(np.sum(x ** 2))
def crumple(d, n, spread, ir, g=1.0, lo=250, hi=5000): # gyűrődés: sok apró ütés ugyanazon a testen
    e = np.zeros(int(d * FS)); w = 1
    for i in range(n): t0 = 0 if i == 0 else min(d - .02, r.exponential(spread)); L = r.uniform(.0012, .007); put(e, noise(L) * np.hanning(int(L * FS)), t0, (1 if i == 0 else r.uniform(.12, .8)) * np.exp(-t0 / (spread * 2.2)))
    return bp(fftconvolve(e, ir)[:len(e)], lo, hi) * g + bp(e, lo, hi) * .5 * g
def shards(d, n, a, b, dec=.03, ton=.35): # apró darabok: inkább zajos koppanás, mint csengés
    o = np.zeros(int(d * FS))
    for _ in range(n): t0 = d * r.beta(1.1, 3.2); f = np.exp(r.uniform(np.log(a), np.log(b))); L = .09; x = bp(noise(L), f * .75, min(f * 1.5, 20000)) * np.exp(-T(L) / r.uniform(.002, .009)); x /= np.max(np.abs(x)); put(o, x + ton * modes(L, [f, f * 1.51, f * 2.37], [dec, dec * .6, dec * .4], [1, .6, .4]), t0, r.uniform(.1, 1) * (1 - t0 / d))
    return o
def crash(k):
    d = [1.1, 1.8, 2.6][k]; o = np.zeros(int(d * FS)); N = [2, 4, 6][k]; pl = body(.25, 380, 5200, 90, .016); mt = body(.5, 190, 4200, 80, .05); fr = body(.3, 90, 900, 30, .045); t = T(d)
    for i in range(N):
        t0 = 0 if i == 0 else r.uniform(.06, .3 * N / 2); g = 1 if i == 0 else r.uniform(.25, .75); L = d - t0
        put(o, lp(noise(.3), 190) * np.exp(-T(.3) / .045) * 5.5, t0, g); put(o, crumple(min(L, .9), 22 + 12 * k, .07, pl, 1.5), t0, g); put(o, crumple(min(L, 1.1), 10 + 5 * k, .09, mt, 1.0, 180, 6500), t0 + .003, g * .9); put(o, crumple(min(L, .6), 5, .04, fr, 1.4, 60, 1400), t0, g)
    put(o, shards(d, 20 + 26 * k, 700, 5200, .010, .15), 0, .34); am = np.abs(lp(noise(d), 34)); am /= np.max(am); sc = (bp(noise(d), 500, 3600) + .6 * bp(noise(d), 2500, 7000)) * am ** .8 * np.exp(-((t - .4) / (.22 + .24 * k)) ** 2); o += sc * [.35, .8, 1.1][k]; return room(np.tanh(o * .55), .5, .22, 2800)
def thud(): d = .5; o = np.zeros(int(d * FS)); put(o, lp(noise(.4), 150) * np.exp(-T(.4) / .055) * 7, 0, 1); put(o, bp(noise(.2), 150, 1100) * np.exp(-T(.2) / .022) * 1.6, 0, 1); put(o, crumple(.3, 7, .05, body(.2, 420, 3600, 40, .014), .6), .015, .8); put(o, bp(noise(.16), 600, 2600) * np.exp(-((T(.16) - .05) / .035) ** 2), .02, .28); return room(np.tanh(o * .5), .3, .15, 1800)
def clang(): d = 1.1; o = np.zeros(int(d * FS)); sh = body(.9, 520, 7000, 46, .10); put(o, crumple(.95, 4, .05, sh, 2.4, 300, 9000), 0, 1); put(o, lp(noise(.2), 260) * np.exp(-T(.2) / .02) * 4, 0, .8); put(o, crumple(.5, 9, .12, body(.3, 700, 5200, 40, .03), .8, 400, 8000), .13, .7); return room(np.tanh(o * .7), .4, .2)
def splash():
    d = 1.7; t = T(d); o = bp(noise(d), 260, 3400) * (np.exp(-t / .16) * 1.5 + .9 * np.exp(-((t - .33) / .17) ** 2)) + lp(noise(d), 240) * np.exp(-t / .09) * 4 + bp(noise(d), 2500, 9000) * (.35 * np.exp(-t / .3))
    dr = np.abs(lp(noise(d), 60)); o *= .6 + .7 * dr / np.max(dr)
    for _ in range(120): t0 = r.uniform(.1, 1.5); f = r.uniform(500, 2600); u = T(.03); put(o, np.sin(2 * np.pi * (f * u + f * 5 * u * u)) * np.exp(-u / .006), t0, .4 * r.uniform(.1, 1) * (1.6 - t0) / 1.6)
    return room(o, .4, .12)
def boom():
    d = 3.2; t = T(d); o = brown(d) * (np.exp(-t / .5) * (1 - np.exp(-t * 300))) * 1.2 + np.sin(2 * np.pi * (38 * t + 9 * (1 - np.exp(-t * 14)))) * np.exp(-t / .32) * 1.7 + bp(noise(d), 200, 3200) * np.exp(-t / .07) * 1.2 + hp(noise(d), 1500) * np.exp(-t / .012) * 1.0; put(o, shards(1.8, 30, 500, 4200, .012, .2), .35, .2); return room(np.tanh(o * 1.1), 1.4, .5, 1600)
def glass(): d = 1.0; o = shards(d, 80, 2600, 12000, .045, .9) * .5; put(o, bp(noise(.12), 1800, 12000) * np.exp(-T(.12) / .02), 0, 1.1); return room(o, .3, .12, 9000)
def cash(): d = .95; o = np.zeros(int(d * FS)); [put(o, modes(.7, [2093 * k, 3140 * k, 5278 * k, 7420 * k], [.2, .14, .08, .05], [1, .6, .5, .25]), t0, .5) for k, t0 in ((1, .0), (1.335, .09))]; put(o, hit(.15, 190, .02, .8), .0, .25); return room(o, .35, .12, 8000)
def spray(): d = 1.5; t = T(d); e = np.clip(t / .03, 0, 1) * np.clip((d - t) / .18, 0, 1); return bp(noise(d), 2600, 12500) * e * (1 + .12 * lp(noise(d), 9) * 8) + bp(noise(d), 500, 1500) * e * .12
def ratchet(): d = .75; o = np.zeros(int(d * FS)); [put(o, modes(.05, [2350 * r.uniform(.96, 1.04), 4120, 6400], [.006, .005, .003], [1, .8, .5]) + bp(noise(.05), 1500, 7000) * np.exp(-T(.05) / .0025), i * .047 + r.uniform(-.002, .002), r.uniform(.6, 1)) for i in range(14)]; return room(o, .25, .15)
def shift(): d = .18; o = np.zeros(int(d * FS)); put(o, crumple(.12, 3, .012, body(.1, 480, 5200, 36, .009), 1.6), 0, 1); put(o, crumple(.09, 2, .01, body(.08, 900, 6000, 26, .006), 1.0), .036, .7); return o
def shift0(): d = .16; o = np.zeros(int(d * FS)); put(o, modes(.1, [310, 870, 1730, 2960], [.014, .012, .008, .005], [1, .9, .6, .4]), 0, .7); put(o, bp(noise(.06), 500, 4000) * np.exp(-T(.06) / .005), 0, .9); put(o, modes(.08, [620, 1500, 3300], [.008, .007, .004]), .028, .45); return o
def boost(): d = 1.0; t = T(d); f = 90 + 700 * (t / d) ** .6; return (np.tanh(np.sin(2 * np.pi * np.cumsum(f) / FS) * 2) * .25 + bp(noise(d), 300, 2600) * 1.0 + bp(noise(d), 2600, 9000) * .5 * t) * np.clip(t / .09, 0, 1) * np.exp(-t / .3)
def horn(fa, fb, d=1.0): t = T(d); w = lambda f: sum(np.sin(2 * np.pi * f * k * t + k * .7) * a for k, a in ((1, .55), (2, .8), (3, 1), (4, .75), (5, .6), (6, .42), (7, .3), (8, .22), (10, .12), (12, .07))); return np.tanh((w(fa) + w(fb)) * .35) + bp(noise(d), 1500, 5000) * .012
def loop(f, d, x=.5): # varratmentes ismétlés áttűnéssel
    y = f(d + x); n = int(x * FS); k = np.linspace(0, 1, n); a = y[:int(d * FS)].copy(); a[:n] = a[:n] * np.sqrt(k) + y[int(d * FS):int(d * FS) + n] * np.sqrt(1 - k); return a
def car(d): t = T(d); w = 2 * np.pi * 26; e = sum(np.sin(w * k * t + k) * a for k, a in ((2, .5), (4, 1), (6, .35), (8, .5), (12, .3), (16, .2))) * (1 + .1 * np.sin(w / 2 * t)); g = 1 + .5 * lp(noise(d), 7) * 9; return bp(noise(d), 380, 1500, 1) * 1.0 * g + bp(noise(d), 1200, 5200, 1) * .28 + lp(noise(d), 180) * 1.3 + e * .16
def truck(d): t = T(d); w = 2 * np.pi * 11.5; j = 1 + .3 * lp(noise(d), 20) * 6; e = sum(np.sin(w * k * t + k * k) * a for k, a in ((3, .8), (6, 1.3), (9, .8), (12, .9), (15, .5), (18, .55), (24, .4), (36, .25))) * (1 + .35 * np.sin(w * t)) * j; return bp(noise(d), 200, 1300, 1) * 1.1 + lp(noise(d), 130) * 2.0 + bp(noise(d), 1000, 3800, 1) * .3 + np.tanh(e * .8) * .75 + bp(noise(d), 300, 1800) * np.clip(np.sin(w * 6 * t), 0, 1) ** 2 * .9
def birds(d):
    o = np.zeros(int(d * FS)); n = int(d * 2.4)
    for _ in range(n):
        t0 = r.uniform(0, d - .1); f0 = r.uniform(2300, 5600); m = r.integers(1, 7); g = r.uniform(.12, 1) ** 1.8; st = r.uniform(.07, .16); kind = r.integers(0, 3)
        for i in range(m): L = r.uniform(.035, .1); u = T(L); s = (f0 * (1 + r.uniform(-.06, .06))) ; sw = [1.0, -1.3, .15][kind] * r.uniform(300, 1500); ph = 2 * np.pi * (s * u + sw * u * u / (2 * L) + 0) + (6 * np.sin(2 * np.pi * r.uniform(28, 55) * u) if kind == 2 else 0); put(o, np.sin(ph) * np.sin(np.pi * u / L) ** 1.3, t0 + i * st, g)
    x = room(o, 1.1, 1.1, 5200) + bp(noise(d), 250, 2400) * .016; return x
def crick(d):
    t = T(d); o = np.zeros(len(t))
    for f, rt, p, g in ((4280, 2.1, 0, 1), (4550, 1.7, .4, .55), (3980, 2.6, .8, .35)): ch = (np.sin(2 * np.pi * rt * t + p) > .35) * 1.0; ch = lp(ch, 40); o += np.sin(2 * np.pi * f * t + .3 * np.sin(2 * np.pi * 7 * t)) * np.clip(np.sin(2 * np.pi * 31 * t + p), 0, 1) ** 2 * ch * g
    return o * .5 + bp(noise(d), 200, 1200) * .03
def fire(d):
    o = lp(noise(d), 520) * (1 + .4 * lp(noise(d), 6) * 14) * 2.2 + bp(noise(d), 500, 2600) * .4 * (1 + .4 * lp(noise(d), 9) * 11)
    for _ in range(int(d * 26)): u = T(.02); put(o, bp(noise(.02), 1200, 9000) * np.exp(-u / r.uniform(.0008, .004)), r.uniform(0, d - .03), r.uniform(.3, 2.6) ** 1.5 * .6)
    return o
def water(d): return bp(noise(d), 500, 6500) * (1 + .15 * lp(noise(d), 11) * 9) + lp(noise(d), 500) * .5
def fan(d): t = T(d); return (bp(noise(d), 120, 1500) + lp(noise(d), 240) * 1.6) * (1 + .5 * np.sin(2 * np.pi * 19 * t)) + sum(np.sin(2 * np.pi * 19 * k * t) * a for k, a in ((3, .5), (6, .5), (9, .25)))
def hyd(d): t = T(d); return sum(np.sin(2 * np.pi * f * t + f) * a for f, a in ((49, .8), (98, 1), (147, .5), (196, .5), (294, .3), (588, .25), (1176, .12), (1764, .06))) + bp(noise(d), 700, 3600) * .16 + lp(noise(d), 200) * .5
ONE = dict(crash1=lambda: crash(0), crash2=lambda: crash(1), crash3=lambda: crash(2), thud=thud, clang=clang, splash=splash, boom=boom, glass=glass, cash=cash, spray=spray, ratchet=ratchet, shift=shift, boost=boost)
def tone(f, d): n = round(f * d) / d; return n
LOOP = dict(horn=lambda: horn(410, 512), horn2=lambda: horn(370, 465), car=lambda: loop(car, 3), truck=lambda: loop(truck, 3), birds=lambda: loop(birds, 11, 1.0), crickets=lambda: loop(crick, 5), fire=lambda: loop(fire, 3), water=lambda: loop(water, 2.5), fan=lambda: loop(fan, 3), hyd=lambda: loop(hyd, 3))
BANK = dict(hover='hover_tick/detent', click='knock/plastic', back='ui_pop/fall', ok='notify/mid_wood', err='ui_pop/boop', check='mallet/up4', beep='notify/mid_tine', go='notify/m1', win='logo_sting/spark', lose='sub_drop/punch', whoosh='whoosh_fast/heavy', swing='whoosh_big/cape', place='knock/wood', slam='pro_impact/short')
LV = dict(birds=.12, crickets=.10, car=.16, truck=.18, fire=.15, water=.13, fan=.17, hyd=.13, horn=.2, horn2=.2)
def wav(p, x, fs=FS): wavfile.write(p, fs, (np.clip(x, -1, 1) * 32767).astype(np.int16))
def mp3(name, x): p = tempfile.mktemp('.wav'); wav(p, x); subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', p, '-ac', '1', '-c:a', 'libmp3lame', '-q:a', '4', f'{OUT}/{name}.mp3'], check=True); os.unlink(p)
if __name__ == '__main__':
    want = sys.argv[1:]; os.makedirs(OUT, exist_ok=True)
    for k, f in ONE.items():
        if want and k not in want: continue
        x = f(); x = hp(x, 28); x = x / np.max(np.abs(x)) * .9; n = int(.004 * FS); x[-int(.03 * FS):] *= np.linspace(1, 0, int(.03 * FS)); mp3(k, x)
    for k, f in LOOP.items():
        if want and k not in want: continue
        x = f(); x = x / np.sqrt(np.mean(x ** 2)) * LV[k]; q = 1 if k in ('birds', 'crickets', 'fire', 'water', 'horn', 'horn2') else 2; y = x if q == 1 else np.real(np.fft.irfft(np.fft.rfft(x)[:len(x) // 4 + 1], len(x) // 2)) / 2; wav(f'{OUT}/{k}.wav', y, FS // q)
    for k, i in BANK.items():
        if want and k not in want: continue
        p = tempfile.mktemp('.wav'); subprocess.run(['earshot', 'sfx', 'render', i, '-o', p], check=True, stdout=subprocess.DEVNULL); subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', p, '-ac', '1', '-c:a', 'libmp3lame', '-q:a', '4', f'{OUT}/{k}.mp3'], check=True); os.unlink(p)
