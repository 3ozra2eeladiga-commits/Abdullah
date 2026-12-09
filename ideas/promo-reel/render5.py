# Рилс v5: всё через приложение в телефоне, каждый текст озвучен.
# Голос: Олена (готовые фразы тура s/vo) + Ирина (piper, локально: крючок, установка, фасад, ночь, призыв).
# Запуск: python3 render5.py [p]
import sys
P = '/tmp/claude-0/-home-user-Abdullah/966a1dd2-f5d1-5355-bd00-a5bfdbd6c51e/scratchpad/promo/'
ARGS = sys.argv[1:]; PRE = ARGS[:1] == ['p']
sys.argv = [sys.argv[0], 'C'] + (['p'] if PRE else [])
exec(open(P + 'render4.py', encoding='utf8').read().split('# ---------- куски записи программы ----------')[0])
TTS = '/tmp/claude-0/-home-user-Abdullah/966a1dd2-f5d1-5355-bd00-a5bfdbd6c51e/scratchpad/tts/'

def loadrec(d):
    rf = sorted(glob.glob(D + d + '/f*.jpg')); rt = [float(f.split('_')[1][:-4]) for f in rf]; L = json.load(open(D + d + '/log.json'))
    return dict(rf=rf, rt=rt, t0=L['T0'], ev=L['log'])
RECS = {k: loadrec(k) for k in ('rec3', 'rec4a', 'rec4b', 'rec4c', 'recg')}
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
        R = RECS[r]; scr = rframe(r, tr); img = phonebg(scr); taps = []
        evs = R['ev']
        for e in evs:
            dt = tr - (e['t'] - R['t0'])
            if e['n'].startswith('tap') and 0 <= dt < 0.6: taps.append((e['x'], e['y'], dt / 0.6))
            if e['n'].startswith('drag') and not e['n'].endswith('_end'):
                en = next((x for x in evs if x['n'] == e['n'] + '_end' and x['t'] > e['t']), None)
                if en and 0 <= dt <= en['t'] - e['t']:
                    q = dt / (en['t'] - e['t']); taps.append((e['x'] + (en['x'] - e['x']) * q, e['y'], 0.2))
        phone(img, scr, PY0, taps)
        z, fx, fy = 1 + 0.04 * t / dur, W / 2, H / 2
        for (z0, z1, zz, sx, sy) in zooms:
            if z0 <= t < z1:
                q = min(ease((t - z0) / 0.45), 1 - ease((t - (z1 - 0.45)) / 0.45)); z = 1 + (zz - 1) * q + 0.04 * t / dur
                fx, fy = scrpt(sx, sy)
        img = zoomp(img, fx, fy, z); brand(img)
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
        tr = 0.2 + t * 10.2 / dur; scr = rframe('recg', tr)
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

# ---------- ролик (~1 минута) ----------
d, f = app2([('rec4c', 88.5, 93.0, 4.0)], hook_text=True)
add(d, f, [vt(0.1, 'hook', 0.2, 3.5), sfx(0, 'impact', 0.9)])

d, f = install(7.8, [(0.1, 4.0, 'Откройте ссылку и добавьте тур на экран «Домой».'), (4.0, 7.7, 'Он появится у вас на телефоне, как обычное приложение.')])
add(d, f, [vt(0.1, 'inst', 0.22, 7.5), sfx(6.0, 'click', 0.6), sfx(6.3, 'appear', 0.5)])

d, f = app2([('rec4a', 36.0, 42.16, 2.2), ('rec4a', 42.16, 44.3, 1.5)],
            caps=[(['Нажмите на точку —'], 0.0, 280, 64, '600', 'на точку'), (['и вы спуститесь к дому'], 0.3, 370, 48, '400')],
            zooms=[(1.2, 3.2, 1.3, 422, 195)],
            sub=[(0.0, 3.6, 'Нажмите на точку — и мы спустимся к дому.')])
add(d, f, [vi(0.0, 'n0', 5.24, 8.32), sfx(2.2, 'click'), sfx(2.3, 'swoop', 0.4)])

d, f = app2([('rec4a', 45.5, 49.71, 2.7), ('rec4a', 49.71, 52.9, 1.6)],
            caps=[(['Нажмите «На крышу»'], 0.0, 280, 64, '600', '«На крышу»')],
            zooms=[(1.4, 3.4, 1.35, 498, 124)],
            sub=[(0.0, 4.2, 'А чтобы увидеть главный фасад, нажмите на крышу.')])
add(d, f, [vi(0.0, 'n1', 7.92, 11.96), sfx(2.7, 'click'), sfx(2.8, 'swoop', 0.4)])

d, f = app2([('rec4a', 53.0, 58.5, 5.2)],
            caps=[(['Терраса на крыше'], 0.1, 280, 66, '600', 'на крыше'), (['лаунж · перголы · закат'], 0.4, 370, 46, '400')],
            sub=[(0.1, 5.1, 'Это терраса на крыше: лаунж, перголы и закат над городом.')])
add(d, f, [vi(0.1, 'n2', 0, 5.01)])

d, f = app2([('rec4a', 69.5, 76.86, 5.7), ('rec4a', 76.86, 81.9, 3.6)],
            caps=[(['Главный фасад'], 0.1, 280, 66, '600', 'фасад', 5.7), (['8 этажей · сдача в 2028'], 0.5, 370, 46, '400', None, 5.7),
                  (['Кнопка «Ночь»'], 5.7, 280, 66, '600', '«Ночь»'), (['дом вечером'], 6.0, 370, 46, '400')],
            zooms=[(4.9, 6.8, 1.45, 155, 56)],
            sub=[(0.1, 1.6, 'Это главный фасад.'), (1.6, 5.7, 'Восемь этажей, дом сдаётся в 2028 году.'),
                 (5.8, 9.2, 'А кнопка «Ночь» покажет, как дом светится вечером.')])
add(d, f, [vt(0.0, 'fac2', 0.22, 5.75), vt(5.8, 'night', 0.23, 3.38), sfx(5.7, 'click'), sfx(5.8, 'xstar', 0.4)])

d, f = app2([('rec4c', 79.8, 80.59, 0.7), ('rec4c', 80.59, 83.10, 2.3), ('rec4c', 83.10, 86.14, 2.9), ('rec4c', 86.14, 86.6, 0.4)],
            caps=[(['Нажмите на окно —'], 0.1, 280, 64, '600', 'окно'), (['планировка и прогулка 360°'], 0.4, 370, 46, '400')],
            zooms=[(0.4, 2.7, 1.45, 420, 141), (2.7, 3.7, 1.25, 376, 301), (3.7, 6.3, 1.2, 422, 150)],
            sub=SUB_N4)
add(d, f, [vi(0.0, 'n4', 0, 7.2), sfx(0.7, 'click'), sfx(3.0, 'click'), sfx(5.9, 'click')])

d, f = app2([('rec4c', 88.3, 100.0, 4.6)],
            caps=[(['Прогулка 360°'], 0.1, 280, 66, '600', '360°'), (['квартира в башне · 86,5 м²'], 0.4, 370, 46, '400')],
            sub=[(0.4, 4.5, 'Квартира в стеклянной башне — 86,5 метров.')])
add(d, f, [vi(0.6, 'k2h', 0, 4.01)])

d, f = app2([('rec4b', 44.9, 45.63, 0.6), ('rec4b', 45.63, 46.0, 0.2), ('rec4b', 49.3, 66.0, 3.0)],
            caps=[(['Двор без машин'], 0.1, 280, 66, '600', 'без машин'), (['площадка · пергола · сад'], 0.4, 370, 46, '400')],
            zooms=[(0.0, 1.0, 1.3, 422, 330)],
            sub=[(0.1, 1.4, 'Двор без машин.'), (1.4, 3.8, 'Детская площадка под окнами — пергола и сад.')])
add(d, f, [vi(0.1, 'yard', 0, 3.53), sfx(0.6, 'click')])

d, f = app2([('rec4b', 71.2, 71.97, 0.5), ('rec4b', 71.97, 72.6, 0.2), ('rec4b', 75.0, 77.0, 1.2), ('rec4b', 84.0, 92.0, 2.6)],
            caps=[(['Подземный паркинг'], 0.1, 280, 64, '600', 'паркинг'), (['с зарядками для электромобилей'], 0.4, 370, 46, '400')],
            zooms=[(0.0, 0.9, 1.35, 147, 72)],
            sub=[(0.1, 4.3, 'Тёплый подземный паркинг с зарядками для электромобилей.')])
add(d, f, [vi(0.1, 'park', 0, 3.96), sfx(0.5, 'click')])

d, f = cta(7.2)
add(d, f, [vt(0.1, 'cta', 0.0, 6.7)] + [(c[0], c[1] * 7.2 / 4.4) + tuple(c[2:]) for c in C_CUES])

json.dump({'total': TL[0], 'cues': CUES}, open(D + 'cues5.json', 'w'))
print('длина', round(TL[0], 2), file=sys.stderr)
NP = 4
def bounds():   # делим сцены на NP частей примерно поровну по длительности
    tot = TL[0]; out = []; acc = 0; cur = []
    for k, (dd, _) in enumerate(S):
        cur.append(k); acc += dd
        if acc >= tot * (len(out) + 1) / NP and len(out) < NP - 1: out.append(cur); cur = []
    out.append(cur); return [o for o in out if o]
if PRE:
    exec(TAIL.replace("D + 'sheet.jpg'", "D + 'sheet5.jpg'"))
elif ARGS[:1] == ['part']:
    pk = int(ARGS[1]); ids = bounds()[pk]
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H), '-r', str(FPS), '-i', '-',
                           '-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-pix_fmt', 'yuv420p', '-profile:v', 'high', D + 'v5part%d.mp4' % pk], stdin=subprocess.PIPE)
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
    ps = [subprocess.Popen([sys.executable, __file__ if '__file__' in dir() else P + 'render5.py', 'part', str(k)]) for k in range(nb)]
    for p_ in ps: p_.wait()
    open(D + 'v5list.txt', 'w').write(''.join("file 'v5part%d.mp4'\n" % k for k in range(nb)))
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', D + 'v5list.txt', '-c', 'copy', D + 'video5.mp4'])
    # ---------- звук ----------
    A = '/home/user/novyi-kvartal-tour/s/'; tot = TL[0]
    ins = ['-i', D + 'video5.mp4', '-i', A + 'tour-music.mp3']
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
                        D + 'reel5_final.mp4'], capture_output=True, text=True)
    print('звук', r.stderr[-500:], file=sys.stderr)
