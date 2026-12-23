"""Munkanapló és statisztikaoldal. Minden adat a docs/naplo.jsonl-ben és a docs/statisztika mappában marad, az oldal bármikor újraépíthető.
  naplo   <döntés|javítás|teszt|művelet> "szöveg" [te|én]
  dontes  "miről kellett dönteni?" "mit választottam" "miért"                (a saját döntéseim; a felhasználóé: naplo döntés "…" te)
  szakasz "ÉÉÉÉ-HH-NN ÓÓ:PP" "cím" "leírás" ["vége"]          (vége nélkül: mostanáig tart; új szakasz lezárja az előzőt)
  hiba    <azonosító> <nyitott|félkész|javítva|tanulság> <te|én> "cím" "mi történt" "javítás vagy teendő" [kép,kép]
  kep     <fájl> <azonosító> "cím" "leírás" [előtte-fájl]
  feladat <azonosító> <kész|félkész|hátra> "cím" "megjegyzés"
  proba   <azonosító> "teszt neve" "eredmény" [tsc|kep|ut|talaj|meres|hang|rust]      (állandó tesztsor, a futások számát magától írja mellé)
  meres   <azonosító> "motor" <0–100 mp> <végsebesség>        adat <azonosító> "mi" "mennyi"
  epit    műveletek begyűjtése a munkanaplókból (csak olvasva) és a statisztika.html újraépítése"""
import base64, collections, datetime as dt, glob, html, json, os, re, sys, time
ROOT = os.environ.get('STAT_ROOT') or os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')); NAPLO = os.path.join(ROOT, 'docs', 'naplo.jsonl'); MAPPA = os.path.join(ROOT, 'docs', 'statisztika'); KEPEK = os.path.join(MAPPA, 'kepek'); MUV = os.path.join(MAPPA, 'muveletek.json')
TZ = dt.datetime.now().astimezone().tzinfo; most = lambda: time.strftime('%Y-%m-%d %H:%M'); sec = lambda s: dt.datetime.strptime(s, '%Y-%m-%d %H:%M').timestamp()
HO = 'január február március április május június július augusztus szeptember október november december'.split(); NAP = 'hétfő kedd szerda csütörtök péntek szombat vasárnap'.split()
def olvas(): return [json.loads(l) for l in open(NAPLO, encoding='utf-8') if l.strip()]
def ir(R): open(NAPLO, 'w', encoding='utf-8').write(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in R))
def tesz(r):
    """azonosítóval rendelkező bejegyzést frissít, különben hozzáfűz"""
    R = olvas()
    for i, q in enumerate(R):
        if r.get('id') and q.get('id') == r['id'] and q['k'] == r['k']: R[i] = {**q, **{k: v for k, v in r.items() if v not in (None, '') and k != 't'}, **({'vt': most()} if r.get('all') and r['all'] != q.get('all') else {})}; break
    else: R.append({k: v for k, v in r.items() if v is not None})
    ir(R)
def kepbe(f, nev, w=1200):
    from PIL import Image
    im = Image.open(f).convert('RGB'); im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS) if im.width > w else im; im.save(os.path.join(KEPEK, nev + '.webp'), quality=80, method=6)

# ------------------------------------------------------------------ műveletek begyűjtése
CIMKE = dict(tsc=r'tsc --noEmit', kep=r'(node|bt) [^\n;|&]*shot\.mjs', ut=r'(node|bt) [^\n;|&]*(tour|ride)\.mjs', talaj=r'node [^\n;|&]*roadcheck\.mjs|PY"? [^\n;|&]*surfcheck\.py', meres=r'node [^\n;|&]*(phys|calib)\w*\.mjs', hang=r'earshot |from earshot', rust=r'cargo (build|run|check)|rustc |wine ')  # csak a tényleges futtatások
def fajta(n): return 'parancs' if n in ('Bash',) else 'fajl' if n in ('Read', 'Write', 'Edit') else 'bongeszo' if 'Browser' in n else 'kereses' if n in ('WebSearch', 'WebFetch') else 'egyeb'
def gyujt():
    d = json.load(open(MUV)) if os.path.exists(MUV) else dict(m={}, akt=[]); m = d['m']; ev = [tuple(x) for x in d['akt']]; mappa = os.path.expanduser('~/.claude/projects/' + re.sub(r'[^A-Za-z0-9]', '-', ROOT)); err = set()
    for f in sorted(glob.glob(mappa + '/*.jsonl')):
        for l in open(f, encoding='utf-8'):
            try: o = json.loads(l)
            except Exception: continue
            if not o.get('timestamp') or o.get('type') not in ('assistant', 'user'): continue
            t = dt.datetime.fromisoformat(o['timestamp'].replace('Z', '+00:00')).timestamp(); c = (o.get('message') or {}).get('content'); ev.append((t, t))
            for b in c if isinstance(c, list) else []:
                if b.get('type') == 'tool_use':
                    q = (b.get('input') or {}).get('command', ''); k = b['id'][-12:]
                    if k not in m: m[k] = [int(t), fajta(b['name']), [n for n, p in CIMKE.items() if b['name'] == 'Bash' and re.search(p, q)], 0]
                elif b.get('type') == 'tool_result' and b.get('is_error'): err.add(b['tool_use_id'][-12:])
    for k in err:
        if k in m: m[k][3] = 1
    ev.sort(); akt = []
    for a, b in ev:
        if akt and a - akt[-1][1] < 300: akt[-1][1] = max(akt[-1][1], b)
        else: akt.append([a, b])
    d['akt'] = [[round(a), round(b)] for a, b in akt if b > a]; json.dump(d, open(MUV, 'w'), separators=(',', ':')); return d

# ------------------------------------------------------------------ oldal
E = lambda s: re.sub(r'(\d)-(?=[a-záéíóöőúüű])', '\\1\u2060-\u2060', html.escape(str(s))); nb = '\u00a0'
def szam(n, t=0): s = f'{n:,.{t}f}'.replace(',', ' ').replace('.', ','); return s.replace(' ', nb) if n >= 10000 else s.replace(' ', '')
def ido(s): s = round(s / 60); o, p = divmod(s, 60); return (f'{o}{nb}óra ' if o else '') + (f'{p}{nb}perc' if p or not o else '')
def ora(t): return time.strftime('%H:%M', time.localtime(t)).lstrip('0') if time.localtime(t).tm_hour else time.strftime('%H:%M', time.localtime(t))
def nap(t): l = time.localtime(t - 4 * 3600); return f'{HO[l.tm_mon - 1]} {l.tm_mday}., {NAP[l.tm_wday]}'
def napi(t): l = time.localtime(t - 4 * 3600); return f'{HO[l.tm_mon - 1]} {l.tm_mday}-i munka közben'
def uri(f, mime='image/webp'): return f'data:{mime};base64,' + base64.b64encode(open(f, 'rb').read()).decode()
def kep_azon(f):
    '''teljes útvonalból kép-azonosító; ha a kép még nincs átvéve, itt átveszi; None: nincs ilyen kép'''
    if os.path.exists(os.path.join(KEPEK, f + '.webp')): return f
    a = os.path.splitext(os.path.basename(f))[0]; cel = os.path.join(KEPEK, a + '.webp')
    if not os.path.exists(cel):
        if not os.path.exists(f): return None
        from PIL import Image
        m = Image.open(f).convert('RGB'); m.thumbnail((1600, 1600)); m.save(cel, quality=82)
    return a
def meret(f):
    from PIL import Image
    return Image.open(os.path.join(KEPEK, f + '.webp')).size
IK = {'nyitott': '<svg class="ik" viewBox="0 0 48 44" aria-hidden="true"><path d="M24 4 45 40H3z" fill="#F4B400" stroke="#B4231A" stroke-width="5" stroke-linejoin="round"/><path d="M24 15v12" stroke="#1D2124" stroke-width="4.5" stroke-linecap="round"/><circle cx="24" cy="33.5" r="2.6" fill="#1D2124"/></svg>',
      'félkész': '<svg class="ik" viewBox="0 0 48 44" aria-hidden="true"><circle cx="24" cy="22" r="18" fill="#fff" stroke="#1D2124" stroke-width="4"/><path d="M24 8a14 14 0 0 1 0 28z" fill="#F4B400"/></svg>',
      'javítva': '<svg class="ik" viewBox="0 0 48 44" aria-hidden="true"><circle cx="24" cy="22" r="19" fill="#2C7A4B"/><path d="m15 23 6.5 6.5L34 16" fill="none" stroke="#fff" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/></svg>',
      'tanulság': '<svg class="ik" viewBox="0 0 48 44" aria-hidden="true"><rect x="5" y="3" width="38" height="38" rx="5" fill="#0B4A8F"/><circle cx="24" cy="13" r="3.2" fill="#fff"/><path d="M24 20v13" stroke="#fff" stroke-width="5.5" stroke-linecap="round"/></svg>'}
IK['kész'] = IK['javítva']; IK['hátra'] = '<svg class="ik" viewBox="0 0 48 44" aria-hidden="true"><circle cx="24" cy="22" r="17" fill="none" stroke="#7B858A" stroke-width="4" stroke-dasharray="7 6"/></svg>'
KEPURI = {}
def kep(f, alt, mag=430):
    w, h = meret(f); KEPURI[f] = 1; return f'<button class="nagyit" type="button" style="max-width:{round(mag * w / h)}px" aria-label="Nagyítás: {E(alt)}"><img data-k="{f}" width="{w}" height="{h}" alt="{E(alt)}"></button>'
def par(k):
    a, b = k['f'][:2]; ta, tb = k.get('cimke', ['előtte', 'utána']); w, h = meret(b); KEPURI[a] = KEPURI[b] = 1
    return f'<div class="hasonlito" style="aspect-ratio:{w}/{h};max-width:{round(430 * w / h)}px"><img data-k="{b}" alt="{E(k["c"])}, utána"><img data-k="{a}" class="elotte" alt="{E(k["c"])}, előtte"><i class="fogo" aria-hidden="true"></i><span class="cimke bal">{E(ta)}</span><span class="cimke jobb">{E(tb)}</span><input type="range" min="0" max="100" value="50" aria-label="{E(k["c"])}: előtte és utána összehasonlítása"></div>'

def szunetek(iv):
    """negyedóránál hosszabb szünetek"""
    return [(a[1], b[0]) for a, b in zip(iv, iv[1:]) if b[0] - a[1] > 900]

def epit():
    D = gyujt(); R = olvas(); M = sorted(D['m'].values()); akt = [x for x in D['akt'] if any(x[0] <= m[0] <= x[1] + 1 for m in M)]; ossz = sum(b - a for a, b in akt); K = lambda k: [r for r in R if r['k'] == k]
    al = []                                                    # alkalmak: 3 óránál hosszabb szünet választja el őket
    for a, b in akt:
        if al and a - al[-1][1] < 3 * 3600: al[-1][1] = b; al[-1][2].append((a, b))
        else: al.append([a, b, [(a, b)]])
    napok_ = list(dict.fromkeys(nap(m[0]) for m in M)); tobb = len(napok_) > 1      # munkanapok; éjfél után hajnali 4-ig az előző naphoz számít
    def naponta(L, sor, fej):
        """lista napok szerinti alcímekkel (egyetlen napnál alcím nélkül)"""
        ki, u = '', None
        for q in L:
            n = nap(sec(q['t']))
            if tobb and n != u: ki += fej.format(n.capitalize()); u = n
            ki += sor(q)
        return ki
    # ----- diagram
    mx = 1; sorok = []; hossz = max(600 * (int(b // 600) + 1) - 600 * int(a // 600) for a, b, _ in al)
    for a, b, iv in al:
        s0 = 600 * int(a // 600); n = int(b // 600) + 1 - s0 // 600; o = [0] * n
        for t, *_ in M:
            if s0 <= t < s0 + 600 * n: o[int((t - s0) // 600)] += 1
        mx = max(mx, max(o)); sorok.append((a, b, iv, s0, n, o))
    lep = next(v for v in (5, 10, 20, 25, 50, 100) if mx / v <= 4); top = lep * -(-mx // lep); dia = ''
    for a, b, iv, s0, n, o in sorok:
        W = 600 * n; sz = szunetek(iv); osz = ''.join(f'<i style="height:{v / top * 100:.1f}%" data-s="{ora(s0 + 600 * i)} és {ora(s0 + 600 * (i + 1))} között: {v} művelet"></i>' for i, v in enumerate(o))
        h0 = -(-s0 // 3600) * 3600; ten = ''.join(f'<span style="left:{(t - s0) / W * 100:.2f}%">{time.strftime("%H", time.localtime(t))}<span class="oraki">:00</span></span>' for t in range(h0, s0 + W, 3600))
        rac = ''.join(f'<b style="bottom:{v / top * 100:.1f}%">{v}</b>' for v in range(0, top + 1, lep)); m = sum(x[1] - x[0] for x in iv)
        dia += f'<figure class="diagram"><figcaption><strong>{nap(a).capitalize()}</strong>, {ora(a)}–{ora(b)}, munkával töltve {ido(m)}, {sum(o)} művelet</figcaption><div class="terulet" style="width:{max(38, W / hossz * 100):.1f}%"><div class="racs">{rac}</div><div class="oszlopok">{osz}</div><div class="idotengely">' + ''.join(f'<div class="szunet" style="left:{(p - s0) / W * 100:.2f}%;width:{(q - p) / W * 100:.2f}%"><span>szünet</span></div>' for p, q in sz) + f'<div class="tengely">{ten}</div></div></div></figure>'
    # ----- munkaszakaszok
    S = sorted(K('szakasz'), key=lambda r: r['a']); st = ''; bn = []
    for i, r in enumerate(S): x = sec(r['a']); y = sec(r['b']) if r.get('b') else sec(S[i + 1]['a']) if i + 1 < len(S) else max(akt[-1][1], M[-1][0]) + 1; u = max([q[0] for q in M if x <= q[0] < y] or [x]); y = u + 60 if y - u > 600 else y; bn.append((x, y, sum(x <= q[0] < y for q in M)))   # a szakasz az utolsó művelettel ér véget, az éjszaka nem számít bele
    sm = max([x[2] for x in bn] + [1]); utnap = None
    for i, (r, (x, y, n)) in enumerate(zip(S, bn)):
        if nap(x) != utnap and len(al) > 1: st += f'<tr class="napsor"><th colspan="3" scope="rowgroup">{nap(x).capitalize()}</th></tr>'
        utnap = nap(x); st += f'<tr><td class="mikor">{ora(x)}–{ora(y)}</td><td><a href="#sz{i}">{E(r["c"])}</a></td><td class="db"><span class="sav" style="--w:{n / sm * 100:.1f}%"></span><span>{n}</span></td></tr>'
    F = collections.Counter(x[1] for x in M); fn = [('parancs', 'Parancsok és kódírás', 'programfájlok írása, számítások, tesztek indítása'), ('fajl', 'Fájlok és képek megnézése', 'főleg saját képernyőképek ellenőrzése'), ('bongeszo', 'Böngészős lépések', 'utcaképek és motorfotók nézése méréshez'), ('kereses', 'Webes keresések', 'gyári adatok, licencek'), ('egyeb', 'Egyéb', 'tervek, neked küldött képek, kérdések')]; fm = max(F.values())
    ft = ''.join(f'<tr><td><strong>{c}</strong><br>{s}</td><td class="db"><span class="sav" style="--w:{F[k] / fm * 100:.1f}%"></span><span>{F[k]}</span></td></tr>' for k, c, s in fn if F[k])
    # ----- idővonal: munkaszakaszok és képek közös időrendben
    kt = ''; unap = None; napok = []; Q = sorted(K('kép'), key=lambda r: r['t'])
    def allomas(r):
        md = r.get('mod', 'egy'); kk = par(r) if md == 'par' else '<div class="ketto">' + ''.join(f'<figure>{kep(f, r["c"] + ", " + c)}<figcaption>{E(c)}</figcaption></figure>' for f, c in zip(r['f'], r['cimke'])) + '</div>' if md == 'ketto' else kep(r['f'][0], r['c'])
        return f'<li class="allomas"><time>{ora(sec(r["t"]))}</time><div><div><h4>{E(r["c"])}</h4><p>{E(r["s"])}</p></div>{kk}</div></li>'
    sajat = sorted([r for r in K('döntés') if r.get('m')], key=lambda r: r['t']); dsz = {id(r): i for i, r in enumerate(sajat)}
    elem = sorted([(sec(q['t']), 0, q) for q in Q] + [(sec(q['t']), 1, q) for q in sajat], key=lambda e: e[:2])
    def dontve(r): return f'<li class="allomas dontve"><time>{ora(sec(r["t"]))}</time><div><svg viewBox="0 0 40 40" aria-hidden="true"><path d="M20 2 38 20 20 38 2 20z" fill="#fff" stroke="#1D2124" stroke-width="1.6" stroke-linejoin="round"/><path d="M20 9 31 20 20 31 9 20z" fill="#F4B400"/></svg><p><a href="#d{dsz[id(r)]}">{E(r["m"])}</a> {E(r["s"])}</p></div></li>'
    for i, (r, (x, y, n)) in enumerate(zip(S, bn)):
        if nap(x) != unap: unap = nap(x); napok.append((f'nap{len(napok)}', unap)); kt += f'<li class="napjel" id="{napok[-1][0]}"><h3>{unap.capitalize()}</h3></li>'
        elif i and x - bn[i - 1][1] > 900: kt += f'<li class="szunetjel"><p>Szünet, {ido(x - bn[i - 1][1])}. {E(r.get("elotte", ""))}</p></li>'
        kt += f'<li class="szakasz" id="sz{i}"><time>{ora(x)}–{ora(y)}</time><div><h3>{E(r["c"])}</h3><p>{E(r["s"])}</p><p class="mini">{n} művelet</p></div></li>' + ''.join((dontve if k else allomas)(q) for t, k, q in elem if x <= t < y)
    ugro = '<p class="ugro">Ugrás: ' + ', '.join(f'<a href="#{i}">{n}</a>' for i, n in napok) + '</p>' if len(napok) > 1 else ''
    # ----- hibák
    H = K('hiba'); hc = collections.Counter(r['all'] for r in H); te = sum(r['ki'] == 'te' for r in H); ht = ''
    for al_, cim in (('nyitott', 'Még nyitott'), ('félkész', 'Félig kész'), ('javítva', 'Kijavítva'), ('tanulság', 'Tanulság')):
        L = [r for r in H if r['all'] == al_]
        if L: ht += f'<h3>{cim} <span class="menny">{len(L)}</span></h3><ul class="hibak">' + ''.join(f'<li>{IK[al_]}<div><h4>{E(r["c"])}</h4><p>{E(r["s"])}</p><p class="jav"><span>{"Javítás" if al_ == "javítva" else "Teendő" if al_ == "nyitott" else "Hol tart" if al_ == "félkész" else "Mit tanultam belőle"}:</span> {E(r["j"])}</p><p class="ki">{"Te vetted észre" if r["ki"] == "te" else "Én vettem észre"}, {"a " + napi(sec(r["t"])) + ", " if tobb else ""}{ora(sec(r["t"]))}-kor.{" Kijavítva a " + napi(sec(r["vt"])) + ", " + ora(sec(r["vt"])) + "-kor." if tobb and al_ == "javítva" and r.get("vt") else ""}</p></div>' + (f'<div class="hkep">{"".join(kep(f, r["c"]) for f in [a for a in map(kep_azon, r["kep"]) if a][:2])}</div>' if any(map(kep_azon, r.get('kep') or [])) else '') + '</li>' for r in L) + '</ul>'
    jt = ''.join(f'<li>{E(r["s"])}{" (" + nap(sec(r["t"])) + ")" if tobb else ""}</li>' for r in K('javítás') if not r.get('rejt')); jt = f'<h3>További javítások</h3><ul class="sorok">{jt}</ul>' if jt else ''
    P = K('mérés'); pm = max([r['b'] for r in P] + [1]); mt = '<h3 class="kis">Mennyire különböznek a motorok</h3><p>A játék fizikájával mérve, sima úton.</p><table><thead><tr><th>Motor</th><th>0–100 km/h</th><th class="db">Végsebesség, km/h</th></tr></thead><tbody>' + ''.join(f'<tr><td><strong>{E(r["c"])}</strong></td><td>{szam(r["a"], 1)} mp</td><td class="db"><span class="sav" style="--w:{r["b"] / pm * 100:.1f}%"></span><span>{r["b"]}</span></td></tr>' for r in P) + '</tbody></table>' if P else ''
    # ----- döntések, tesztek, feladatok, teljes napló
    dk = lambda k: naponta([r for r in sorted(K('döntés'), key=lambda r: r['t']) if r.get('ki', 'én') == k], lambda r: f'<li' + (f' id="d{dsz[id(r)]}"' if r.get('m') else '') + f'><time>{ora(sec(r["t"]))}</time>' + (f'<div><h4>{E(r["m"])}</h4><p>{E(r["s"])}</p><p class="mert"><span>Miért:</span> {E(r["i"])}</p></div>' if r.get('m') else f'<p>{E(r["s"])}</p>') + '</li>', '<li class="napfej">{}</li>')
    cn = collections.Counter(c for x in M for c in x[2]); tt = ''.join(f'<tr><td><strong>{E(r["c"])}</strong></td><td>{E(r["s"])}</td><td class="db">{str(cn[r["tag"]]) + " futás" if r.get("tag") and cn[r["tag"]] else ""}</td></tr>' for r in K('teszt') if r.get('c')) + ''.join(f'<tr><td>{nap(sec(r["t"])).split(",")[0].capitalize() + ", " if tobb else ""}{ora(sec(r["t"]))}</td><td colspan="2">{E(r["s"])}</td></tr>' for r in K('teszt') if not r.get('c'))
    fl = lambda a: ''.join(f'<li>{IK[a]}<div><strong>{E(r["c"])}</strong><p>{E(r["s"])}{" Elkészült: " + nap(sec(r["vt"])) + "." if a == "kész" and r.get("vt") else ""}</p></div></li>' for r in K('feladat') if r['all'] == a); fc = collections.Counter(r['all'] for r in K('feladat'))
    nt = naponta(sorted([r for r in R if r.get('t')], key=lambda r: r['t']), lambda r: f'<li><time>{ora(sec(r["t"]))}</time> <span>{r["k"]}</span> {E((r["m"] + " " if r.get("m") else r["c"] + ": " if r.get("c") else "") + r["s"])}</li>', '<li class="napfej">{}</li>')
    nr = ''                                                    # napi összesítő: csak akkor, ha már több munkanap van
    for n in napok_ if tobb else []:
        jav = sum(q['all'] == 'javítva' and nap(sec(q.get('vt') or q['t'])) == n for q in H); ksz = sum(q['all'] == 'kész' and (nap(sec(q['vt'])) if q.get('vt') else napok_[0]) == n for q in K('feladat'))
        nr += f'<tr><td><strong>{n.capitalize()}</strong></td><td>{ido(sum(b - a for a, b in akt if nap(a) == n))}</td><td>{sum(nap(m[0]) == n for m in M)}</td><td>{jav}</td><td>{ksz}</td></tr>'
    nr = f'<h3 class="kis">Naponta</h3><table class="napi"><thead><tr><th>Nap</th><th>Munkaidő</th><th>Művelet</th><th>Kijavítva</th><th>Elkészült</th></tr></thead><tbody>{nr}</tbody></table>' if nr else ''
    fajl = [f for p in ('src/**/*.ts', 'tools/**/*.py', 'tools/**/*.mjs', 'tools/**/*.ts', 'desktop/src/**/*.rs') for f in glob.glob(os.path.join(ROOT, p), recursive=True)]; kod = sum(os.path.getsize(f) for f in fajl); hib = sum(x[3] for x in M)
    v = dict(NAPONTA=nr, IDO=ido(ossz), MUV=szam(len(M)), HIBASZAM=len(H), JAVITVA=hc['javítva'], NYITVA=hc['nyitott'] + hc['félkész'], TE=te, EN=len(H) - te, TANULSAG=hc['tanulság'], TSZAM=len([r for r in K('teszt') if r.get('c')]) + bool(P), LEALLT=hib, DIAGRAM=dia, SZAKASZOK=st, FAJTAK=ft, UGRO=ugro, KEPEK=kt, HIBAK=ht, JAVITASOK=jt, DTE=dk('te'), DEN=dk('én'), TESZTEK=tt, KESZ=fl('kész'), FELKESZ=fl('félkész'), HATRA=fl('hátra'), NKESZ=fc['kész'], NFEL=fc['félkész'], NHATRA=fc['hátra'], NAPLO=nt, FAJLSZAM=len(fajl), KODKB=szam(kod / 1024), KEPSZAM=len(K('kép')), DSZAM=len(K('döntés')), NOSSZ=sum(fc.values()), MERESEK=mt, VEGIKON=IK['nyitott'], ADATOK=''.join(f'<tr><td>{E(r["c"])}</td><td>{E(r["s"])}</td></tr>' for r in K('adat')), FRISS=f'{HO[time.localtime().tm_mon - 1]}{nb}{time.localtime().tm_mday}., {ora(time.time())}.', VEGE=(open(os.path.join(MAPPA, 'vege.txt'), encoding='utf-8').read().strip() if os.path.exists(os.path.join(MAPPA, 'vege.txt')) else ''))
    s = open(os.path.join(os.path.dirname(__file__), 'oldal.html'), encoding='utf-8').read(); s = re.sub(r'\{\{(\w+)\}\}', lambda m: str(v[m[1]]) if m[1] in v else m[0], s)
    s = s.replace('{{BETU}}', uri(os.path.join(MAPPA, 'ubuntu-sans.woff'), 'font/woff')).replace('{{NYITO}}', uri(os.path.join(KEPEK, 'nyito.webp'))).replace('{{KEPADAT}}', json.dumps({f: uri(os.path.join(KEPEK, f + '.webp')) for f in KEPURI}))
    p = os.path.join(ROOT, 'statisztika.html'); open(p, 'w', encoding='utf-8').write(s); print(f'statisztika.html {os.path.getsize(p) / 1e6:.1f} MB | munkaidő {ido(ossz)} | {len(M)} művelet, {hib} állt le hibával | {len(H)} hiba: {dict(hc)} | {len(K("kép"))} kép-állomás | feladat {dict(fc)}')

if __name__ == '__main__':
    os.makedirs(KEPEK, exist_ok=True); p, a = sys.argv[1], sys.argv[2:]; g = lambda i, d=None: a[i] if len(a) > i else d
    if p == 'naplo': tesz(dict(t=most(), k=g(0), s=g(1), ki=g(2, 'én' if g(0) == 'döntés' else None)))
    elif p == 'dontes': tesz(dict(t=most(), k='döntés', ki='én', m=g(0), s=g(1), i=g(2)))
    elif p == 'szakasz':
        R = olvas()
        for r in R:
            if r['k'] == 'szakasz' and not r.get('b'): r['b'] = g(0)
        ir(R); tesz(dict(k='szakasz', a=g(0), c=g(1), s=g(2), b=g(3)))
    elif p == 'hiba': tesz(dict(t=most(), k='hiba', id=g(0), all=g(1), ki=g(2), c=g(3), s=g(4), j=g(5), kep=g(6).split(',') if g(6) else None))
    elif p == 'feladat': tesz(dict(k='feladat', id=g(0), all=g(1), c=g(2), s=g(3)))
    elif p == 'adat': tesz(dict(k='adat', id=g(0), c=g(1), s=g(2)))
    elif p == 'meres': tesz(dict(k='mérés', id=g(0), c=g(1), a=float(g(2)), b=int(g(3))))
    elif p == 'proba': tesz(dict(t=most(), k='teszt', id=g(0), c=g(1), s=g(2), tag=g(3)))
    elif p == 'kep':
        kepbe(g(0), g(1)); r = dict(t=most(), k='kép', id=g(1), c=g(2), s=g(3), f=[g(1)])
        if g(4): kepbe(g(4), g(1) + '-e'); r.update(f=[g(1) + '-e', g(1)], mod='par', cimke=['előtte', 'utána'])
        tesz(r)
    elif p == 'epit': epit()
    else: print(__doc__)
