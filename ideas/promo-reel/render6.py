# Рилс v6 (плавный: записи в замедленном времени, голос — только Ирина). Основа — v5: всё через приложение в телефоне, каждый текст озвучен.
# Голос: Олена (готовые фразы тура s/vo) + Ирина (piper, локально: крючок, установка, фасад, ночь, призыв).
# Запуск: python3 render5.py [p]
import sys, os
P = '/tmp/claude-0/-home-user-Abdullah/966a1dd2-f5d1-5355-bd00-a5bfdbd6c51e/scratchpad/promo/'
ARGS = sys.argv[1:]; PRE = ARGS[:1] == ['p']
sys.argv = [sys.argv[0], 'C'] + (['p'] if PRE else [])
exec(open(P + 'render4.py', encoding='utf8').read().split('# ---------- куски записи программы ----------')[0])
TTS = '/tmp/claude-0/-home-user-Abdullah/966a1dd2-f5d1-5355-bd00-a5bfdbd6c51e/scratchpad/tts/'

def loadrec(d):
    rf = sorted(glob.glob(D + d + '/f*.jpg')); rt = [float(f.split('_')[1][:-4]) for f in rf]; L = json.load(open(D + d + '/log.json'))
    kp = np.load(D + d + '/keep.npy') if os.path.exists(D + d + '/keep.npy') else np.ones(len(rf), bool)
    rf = [x for x, k in zip(rf, kp) if k]; rt = [x for x, k in zip(rt, kp) if k]   # без повторяющихся кадров
    return dict(rf=rf, rt=rt, t0=L['T0'], ev=L['log'])
RECS = {k: loadrec(k) for k in ('rec5a', 'rec5b', 'recg5')}
def rframe(r, tr):
    R = RECS[r]; k = max(0, bisect.bisect(R['rt'], R['t0'] + tr) - 1)
    return Image.open(R['rf'][k]).convert('RGB')

def app2(segs, caps=(), sub=(), zooms=(), hook_text=False):
    """segs: [(запись, tr_a, tr_b, длительность)]; нажатия и движения пальца берутся из журнала записи."""
    dur = sum(s[3] for s in segs)
    def fn(t, i):
        tt = t
        for k, (r, a, b, dd) in enumerate(segs):
            if tt < dd or k == len(segs) - 1: tr = a + min(tt, dd - 1e-3) * (b - a) / dd; break
            tt -= dd
        R = RECS[r]; ia = bisect.bisect(R['rt'], R['t0'] + a); ib = max(ia + 1, bisect.bisect(R['rt'], R['t0'] + b) - 1)
        q = min(tt, dd - 1e-3) / dd; x = min(len(R['rf']) - 1.0, ia + q * (ib - ia)); k0 = int(x); fr_ = x - k0   # кадры по порядку + мягкий переход между соседними
        scr = Image.open(R['rf'][k0]).convert('RGB')
        if fr_ > 0.02 and k0 + 1 < len(R['rf']): scr = Image.blend(scr, Image.open(R['rf'][k0 + 1]).convert('RGB'), fr_)
        if k > 0 and tt < 0.2:   # мягкая склейка кусков внутри сцены
            pr, pa, pb, _ = segs[k - 1]; P_ = RECS[pr]; jb = max(0, bisect.bisect(P_['rt'], P_['t0'] + pb) - 1)
            scr = Image.blend(Image.open(P_['rf'][jb]).convert('RGB'), scr, ease(tt / 0.2))
        kf = k0 if fr_ < 0.5 else min(k0 + 1, len(R['rf']) - 1); tr = R['rt'][kf] - R['t0']; img = phonebg(scr); taps = []
        evs = R['ev']
        for e in evs:
            dt = tr - (e['t'] - R['t0'])
            if e['n'].startswith('tap') and 0 <= dt < 0.6: taps.append((e['x'], e['y'], dt / 0.6))
            if e['n'].startswith('drag') and not e['n'].endswith('_end'):
                en = next((x for x in evs if x['n'] == e['n'] + '_end' and x['t'] > e['t']), None)
                if en and 0 <= dt <= en['t'] - e['t']:
                    q = dt / (en['t'] - e['t']); taps.append((e['x'] + (en['x'] - e['x']) * q, e['y'], 0.2))
        phone(img, scr, PY0, taps)
        z, cx, cy = 1 + 0.04 * t / dur, W / 2, H / 2
        for (z0, z1, zz, sx, sy) in zooms:
            if z0 <= t < z1:
                q = min(ease((t - z0) / 0.45), 1 - ease((t - (z1 - 0.45)) / 0.45)); z += (zz - 1) * q
                px, py = scrpt(sx, sy); w_ = q * min(1.0, (zz - 1) / 0.5); cx += (px - W / 2) * w_; cy += (py - H / 2) * w_   # центр плавно, без скачка
        cw, ch = W / z, H / z; x0 = min(max(cx - cw / 2, 0), W - cw); y0 = min(max(cy - ch / 2, 0), H - ch)
        img = img.transform((W, H), Image.EXTENT, (x0, y0, x0 + cw, y0 + ch), Image.BICUBIC); brand(img)
        for c in caps:
            if len(c) > 6 and not (c[1] <= t < c[6]): continue
            caption(img, c[0], t - c[1], c[2], c[3], c[4], accent=c[5] if len(c) > 5 else None, stagger=0.1, dur=(c[6] - c[1]) if len(c) > 6 else None)
        if hook_text:
            caption(img, ['Не покупайте', 'квартиру,'], t + 0.6, 1180, 100, '600')
            caption(img, ['пока не пройдёте', 'по ней в 3D'], t - 0.5, 1430, 80, '500', accent='в 3D')
        subs(img, t, sub)
        return img
    return dur, fn

# установка: настоящий экран тура «Установите тур на свой iPhone» в телефоне (портрет)
def install(dur, sub):
    SPW, SPH = 620, 1056; px, py = (W - SPW) // 2, 450
    def fn(t, i):
        R = RECS['recg5']; ia = bisect.bisect(R['rt'], R['t0'] + 0.3); ib = bisect.bisect(R['rt'], R['t0'] + 40.6) - 1; x = ia + (ib - ia) * t / dur; k0 = int(x); scr = Image.blend(Image.open(R['rf'][k0]).convert('RGB'), Image.open(R['rf'][min(k0 + 1, len(R['rf']) - 1)]).convert('RGB'), x - k0)
        bg = scr.resize((W // 10, int(W / 10 * 664 / 390))).filter(ImageFilter.GaussianBlur(3)).resize((W, int(W * 664 / 390)))
        img = toimg((np.array(bg.crop((0, (bg.size[1] - H) // 2, W, (bg.size[1] - H) // 2 + H))) * 0.4).astype(np.uint8))
        lay = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        sh = Image.new('RGBA', (W, H), (0, 0, 0, 0)); ImageDraw.Draw(sh).rounded_rectangle((px - 10, py + 30, px + SPW + 10, py + SPH + 50), radius=90, fill=(0, 0, 0, 160))
        img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(30)))
        d.rounded_rectangle((px - 18, py - 18, px + SPW + 18, py + SPH + 18), radius=86, fill=(14, 14, 16, 255), outline=(110, 110, 118, 255), width=3)
        s = scr.resize((SPW, SPH), Image.LANCZOS); m = Image.new('L', (SPW, SPH), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, SPW - 1, SPH - 1), radius=70, fill=255)
        lay.paste(s, (px, py), m); img.alpha_composite(lay)
        # приближаемся к анимации-подсказке внизу экрана установки
        img = zoomp(img, W / 2, H / 2, 1 + 0.04 * t / dur)
        brand(img)
        caption(img, ['Ставится на телефон'], t - 0.1, 250, 70, '600')
        caption(img, ['как обычное приложение'], t - 0.4, 340, 52, '400', accent='приложение', stagger=0)
        subs(img, t, sub)
        return img
    return dur, fn

def cta(dur):
    k = 4.4 / dur
    def fn(t, i):
        img = s12(t * k, min(int(t * k * FPS), 131)); subs(img, t, [(0.1, 2.5, 'Хотите этот тур себе на телефон?'), (2.9, dur - 0.1, 'Напишите в комментариях «3D» — и мы пришлём ссылку.')])
        return img
    return dur, fn

def vi(t, n, a, b, v=1.5): return ('vo', t, n, a, b, v)            # Олена
def vt(t, n, a, b, v=1.5): return ('vo', t, '@' + n, a, b, v)      # Ирина (tts/)

SUB_N4 = [(0.0, 2.2, 'Здесь вы можете выбрать квартиру.'), (2.2, 7.0, 'Нажмите на любое окно — откроется планировка и прогулка по комнатам.')]

# ---------- ролик v6 (~56 с), весь голос — Ирина ----------
def cap(a, b=None, t0=0.1, acc=None, sub=None):
    out = [([a], t0, 280, 66, '600', acc)]
    if b: out.append(([b], t0 + 0.3, 370, 46, '400'))
    return out

d, f = app2([('rec5a', 40.0, 58.0, 4.0)], hook_text=True)
add(d, f, [vt(0.45, 'hook', 0.23, 3.46), sfx(0, 'impact', 0.45)])

d, f = install(5.0, [(0.1, 4.9, 'Добавьте тур на экран «Домой» — и он станет приложением на телефоне.')])
add(d, f, [vt(0.1, 'inst', 0.25, 4.55), sfx(4.1, 'click', 0.5)])

d, f = app2([('rec5a', 60.0, 67.51, 1.4), ('rec5a', 67.51, 95.0, 2.2)], caps=cap('Нажмите на точку', 'и вы спуститесь к дому', acc='на точку'),
            zooms=[(0.3, 2.4, 1.3, 422, 195)], sub=[(0.1, 3.4, 'Нажмите на точку — и вы спуститесь к дому.')])
add(d, f, [vt(0.1, 'dot', 0.24, 3.13), sfx(1.4, 'click', 0.6), sfx(1.5, 'swoop', 0.35)])

d, f = app2([('rec5a', 90.0, 97.56, 1.4), ('rec5a', 97.56, 117.0, 2.0)], caps=cap('Нажмите «На крышу»', acc='«На крышу»'),
            zooms=[(0.2, 2.2, 1.35, 498, 124)], sub=[(0.1, 3.3, 'Нажмите «На крышу» — и вы уже на террасе.')])
add(d, f, [vt(0.1, 'roof', 0.24, 3.05), sfx(1.4, 'click', 0.6), sfx(1.5, 'swoop', 0.35)])

d, f = app2([('rec5a', 120.5, 133.4, 4.6)], caps=cap('Терраса на крыше', 'а вечером — кино', acc='на крыше'),
            sub=[(0.1, 4.4, 'Терраса с лаунжем, а вечером — кино под открытым небом.')])
add(d, f, [vt(0.1, 'terr', 0.22, 4.05)])

d, f = app2([('rec5a', 162.0, 169.63, 0.8), ('rec5a', 169.63, 205.66, 4.8)], caps=cap('Главный фасад', '8 этажей · сдача в 2028', acc='фасад'),
            sub=[(0.1, 1.6, 'Главный фасад.'), (1.6, 5.5, 'Восемь этажей, дом сдаётся в 2028 году.')])
add(d, f, [vt(0.1, 'fac2', 0.24, 5.33), sfx(0.8, 'click', 0.5), sfx(0.9, 'swoop', 0.35)])

d, f = app2([('rec5a', 205.66, 223.6, 3.7)], caps=cap('Кнопка «Ночь»', 'дом вечером', acc='«Ночь»'),
            zooms=[(0.0, 1.2, 1.35, 155, 56)], sub=[(0.1, 3.6, 'А кнопка «Ночь» покажет, как дом светится вечером.')])
add(d, f, [vt(0.1, 'night', 0.24, 3.37), sfx(0.0, 'click', 0.5)])

d, f = app2([('rec5a', 232.0, 237.71, 0.6), ('rec5a', 237.71, 247.73, 1.6), ('rec5a', 247.73, 260.0, 2.2)],
            caps=cap('Нажмите на окно', 'откроется планировка', acc='окно'),
            zooms=[(0.3, 2.0, 1.4, 420, 141), (2.0, 2.9, 1.25, 376, 301), (2.9, 4.4, 1.15, 422, 160)],
            sub=[(0.1, 4.3, 'Нажмите на любое окно — откроется планировка квартиры.')])
add(d, f, [vt(0.1, 'win', 0.23, 4.07), sfx(0.6, 'click', 0.6), sfx(2.2, 'click', 0.6), sfx(4.0, 'click', 0.6)])

d, f = app2([('rec5a', 265.0, 300.0, 4.6)], caps=cap('Прогулка 360°', 'квартира в башне · 86,5 м²', acc='360°'),
            sub=[(0.1, 4.5, 'А дальше — прогулка по квартире, как будто вы уже внутри.')])
add(d, f, [vt(0.1, 'walk', 0.23, 4.29)])

d, f = app2([('rec5b', 94.5, 97.13, 0.5), ('rec5b', 97.13, 99.3, 0.3), ('rec5b', 104.0, 180.0, 4.4)], caps=cap('Двор без машин', 'площадка · пергола · сад', acc='без машин'),
            zooms=[(0.0, 0.9, 1.3, 422, 330)], sub=[(0.1, 5.1, 'Двор без машин: детская площадка, пергола и сад.')])
add(d, f, [vt(0.1, 'yard', 0.25, 4.88), sfx(0.5, 'click', 0.5)])

d, f = app2([('rec5b', 192.5, 194.74, 0.4), ('rec5b', 194.74, 197.1, 0.3), ('rec5b', 200.0, 216.0, 2.0), ('rec5b', 216.0, 299.0, 2.7)],
            caps=cap('Подземный паркинг', 'с зарядками для электромобилей', acc='паркинг'),
            zooms=[(0.0, 0.7, 1.35, 147, 72)], sub=[(0.1, 5.3, 'Внизу — тёплый подземный паркинг, с зарядками для электромобилей.')])
add(d, f, [vt(0.1, 'park', 0.24, 5.01), sfx(0.4, 'click', 0.5)])

d, f = cta(7.1)
add(d, f, [vt(0.1, 'cta', 0.17, 6.7)] + [(c[0], c[1] * 7.1 / 4.4) + tuple(c[2:]) for c in C_CUES])

json.dump({'total': TL[0], 'cues': CUES}, open(D + 'cues6.json', 'w'))
print('длина', round(TL[0], 2), file=sys.stderr)
NP = 4
def bounds():   # делим сцены на NP частей примерно поровну по длительности
    tot = TL[0]; out = []; acc = 0; cur = []
    for k, (dd, _) in enumerate(S):
        cur.append(k); acc += dd
        if acc >= tot * (len(out) + 1) / NP and len(out) < NP - 1: out.append(cur); cur = []
    out.append(cur); return [o for o in out if o]
if PRE:
    exec(TAIL.replace("D + 'sheet.jpg'", "D + 'sheet6.jpg'"))
elif ARGS[:1] == ['part']:
    pk = int(ARGS[1]); ids = bounds()[pk]
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H), '-r', str(FPS), '-i', '-',
                           '-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-pix_fmt', 'yuv420p', '-profile:v', 'high', D + 'v6part%d.mp4' % pk], stdin=subprocess.PIPE)
    prev = None
    if ids[0] > 0:
        dd, fn = S[ids[0] - 1]; N = int(round(dd * FPS)); prev = np.array(fn((N - 1) / FPS, N - 1).convert('RGB'))
    for k in ids:
        dd, fn = S[k]; N = int(round(dd * FPS))
        for i in range(N):
            fr = np.array(fn(i / FPS, i).convert('RGB'))
            if prev is not None and i < 5: a = (i + 1) / 6; fr = (fr * a + prev * (1 - a)).astype(np.uint8)
            ff.stdin.write(fr.tobytes())
        prev = fr; C.clear()
        print('часть', pk, 'сцена', k + 1, file=sys.stderr)
    ff.stdin.close(); ff.wait(); sys.exit()
else:
    nb = len(bounds())
    ps = [subprocess.Popen([sys.executable, __file__ if '__file__' in dir() else P + 'render6.py', 'part', str(k)]) for k in range(nb)]
    for p_ in ps: p_.wait()
    open(D + 'v6list.txt', 'w').write(''.join("file 'v6part%d.mp4'\n" % k for k in range(nb)))
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', D + 'v6list.txt', '-c', 'copy', D + 'video6.mp4'])
    # ---------- звук ----------
    A = '/home/user/novyi-kvartal-tour/s/'; tot = TL[0]
    ins = ['-i', D + 'video6.mp4', '-i', A + 'tour-music.mp3']
    fl = ['[1:a]atrim=0:%.2f,afade=t=in:d=0.3,afade=t=out:st=%.2f:d=2.2,volume=0.36[m]' % (tot + 1, tot - 2.3)]; lab = ['[m]']; k = 2
    for (t, kind, _t, n, a, b, v) in CUES:
        if kind == 'vo':
            src = TTS + n[1:] + '.mp3' if n.startswith('@') else A + 'vo/' + n + '.mp3'
            ins += ['-i', src]
            fl.append('[%d:a]atrim=%s:%s,asetpts=PTS-STARTPTS,afade=t=in:d=0.03,afade=t=out:st=%.2f:d=0.12,volume=%s,adelay=%d|%d[x%d]' % (k, a, b, b - a - 0.12, v, int(t * 1000), int(t * 1000), k))
        else:
            ins += ['-i', A + n + '.mp3']; fl.append('[%d:a]volume=%s,adelay=%d|%d[x%d]' % (k, v, int(t * 1000), int(t * 1000), k))
        lab.append('[x%d]' % k); k += 1
    fl.append(''.join(lab) + 'amix=inputs=%d:normalize=0:duration=first,volume=1.5,alimiter=limit=0.95[a]' % len(lab))
    r = subprocess.run(['ffmpeg', '-v', 'error', '-y'] + ins + ['-filter_complex', ';'.join(fl), '-map', '0:v', '-map', '[a]', '-dn', '-map_metadata', '-1',
                        '-map_chapters', '-1', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-movflags', '+faststart', '-shortest',
                        D + 'reel6_final.mp4'], capture_output=True, text=True)
    print('звук', r.stderr[-500:], file=sys.stderr)
