# Рилс v2: короче (~37 с), голос диктора тура, настоящий экран программы в телефоне.
import sys, glob, json, bisect
SRC = open('/tmp/claude-0/-home-user-Abdullah/966a1dd2-f5d1-5355-bd00-a5bfdbd6c51e/scratchpad/promo/render.py', encoding='utf8').read()
exec(SRC.split('# 1. Крючок')[0])          # общие функции: шрифты, клипы, панорамы, надписи
TAIL = SRC.split('# ---------- вывод ----------')[1]

REC = D + 'rec2/'
RF = sorted(glob.glob(REC + 'f*.jpg')); RT = [float(f.split('_')[1][:-4]) for f in RF]
RL = json.load(open(REC + 'log.json')); RT0 = RL['T0']
EV = {e['n']: e for e in RL['log']}
def recf(tr):
    """Кадр записи на время tr (секунды от начала записи)."""
    k = max(0, bisect.bisect(RT, RT0 + tr) - 1)
    return Image.open(RF[k]).convert('RGB')

def subtitle(img, text, t, y=1560, dur=None):
    """Субтитры голоса: белый текст на тёмной полупрозрачной плашке."""
    if t < 0: return
    a = ease(t / 0.2)
    if dur is not None: a *= 1 - ease((t - dur + 0.2) / 0.2)
    if a <= 0: return
    f = font('500', 42); words = text.split(); lines = []; cur = ''
    for w_ in words:
        if tw(cur + ' ' + w_, f) > W - 200 and cur: lines.append(cur); cur = w_
        else: cur = (cur + ' ' + w_).strip()
    lines.append(cur)
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    lh = 56; h = lh * len(lines) + 28; wmax = max(tw(l, f) for l in lines) + 56
    d.rounded_rectangle(((W - wmax) / 2, y, (W + wmax) / 2, y + h), radius=22, fill=(10, 10, 14, int(150 * a)))
    for k, l in enumerate(lines): dtext(d, ((W - tw(l, f)) / 2, y + 12 + k * lh), l, f, (255, 255, 255, int(255 * a)))
    img.alpha_composite(lay)

def subs(img, t, parts):
    """parts: [(начало, конец, текст)] в секундах сцены."""
    for a, b, s in parts:
        if a <= t < b: subtitle(img, s, t - a, dur=b - a)

PW, PH = 1036, 479     # экран телефона (альбомный)
def phone(img, scr, y0=560, taps=()):
    """Телефон боком, на экране — кадр программы; taps: [(x,y в css-пикселях 844x390, k 0..1)]."""
    x0 = (W - PW) // 2
    s = scr.resize((PW, PH), Image.LANCZOS).convert('RGBA')
    d = ImageDraw.Draw(s)
    for (tx, ty, k) in taps:
        cx, cy = tx * PW / 844, ty * PH / 390; r = 22 + 40 * k
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(255, 255, 255, int(255 * (1 - k))), width=4)
        d.ellipse((cx - 20, cy - 20, cx + 20, cy + 20), fill=(255, 255, 255, int(170 * (1 - k))))
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0)); dl = ImageDraw.Draw(lay)
    sh = Image.new('RGBA', (W, H), (0, 0, 0, 0)); ImageDraw.Draw(sh).rounded_rectangle((x0 - 10, y0 + 30, x0 + PW + 10, y0 + PH + 60), radius=70, fill=(0, 0, 0, 150))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(30)))
    dl.rounded_rectangle((x0 - 22, y0 - 22, x0 + PW + 22, y0 + PH + 22), radius=66, fill=(14, 14, 16, 255), outline=(110, 110, 118, 255), width=3)
    m = Image.new('L', (PW, PH), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, PW - 1, PH - 1), radius=48, fill=255)
    lay.paste(s, (x0, y0), m)
    dl.rounded_rectangle((x0 + 12, y0 + PH / 2 - 62, x0 + 44, y0 + PH / 2 + 62), radius=16, fill=(0, 0, 0, 255))   # «чёлка» сбоку
    img.alpha_composite(lay)

def phonebg(scr):
    sw = int(844 * H / 390 / 8); sm = scr.resize((sw, H // 8)); x = (sw - W // 8) // 2
    sm = sm.crop((x, 0, x + W // 8, H // 8)).filter(ImageFilter.GaussianBlur(3)).resize((W, H), Image.BICUBIC)
    return toimg((np.array(sm) * 0.45).astype(np.uint8))

def zoomf(img, z):
    zw, zh = int(W * z), int(H * z)
    return img.resize((zw, zh), Image.BICUBIC).crop(((zw - W) // 2, (zh - H) // 2, (zw - W) // 2 + W, (zh - H) // 2 + H))

S.clear()
def scene(d):
    def deco(fn): S.append((d, fn)); return fn
    return deco

# 1. Крючок (как было, короче)
@scene(2.4)
def s1(t, i):
    fr = get('idle0', lambda: clip('idle0.mp4', 0.5, 2.4))
    o, _ = vcrop(fr[i], 0.5, 1.05 + 0.10 * t / 2.4, 0.5); img = darken(toimg(o), .3, .5)
    caption(img, ['Не покупайте', 'квартиру,'], t + 0.6, 1180, 96, '600')
    caption(img, ['пока не погуляете', 'по ней'], t - 0.65, 1410, 72, '500', accent='погуляете')
    return img

# 2. Программа в телефоне: «Войти» → облака → точка → спуск во двор. Голос n0.
A1 = (17.6, 19.4); A2 = (22.0, 30.6); SPA = (A2[1] - A2[0]) / 7.0
@scene(8.8)
def s2(t, i):
    if t < 1.8: tr = A1[0] + t
    else: tr = A2[0] + (t - 1.8) * SPA
    scr = recf(tr)
    img = phonebg(scr)
    taps = []
    for n_ in ('tap_enter', 'tap_pin'):
        e = EV[n_]; dt = tr - (e['t'] - RT0)
        if 0 <= dt < 0.6: taps.append((e['x'], e['y'], dt / 0.6))
    if 1.75 < t < 1.95:   # мягкая склейка
        pass
    if t < 1.8:   # подпись студии внизу заставки, как в настоящем туре
        dd = ImageDraw.Draw(scr); f_ = font('500', 9); ws = ['Тур', 'создан', 'в', 'студии', 'VIZKOD']
        tot = sum(tw(w_, f_) for w_ in ws) + 4 * 5; x_ = (844 - tot) / 2
        for w_ in ws: dtext(dd, (x_, 362), w_, f_, (60, 56, 50) if w_ != 'VIZKOD' else (150, 110, 70)); x_ += tw(w_, f_) + 5
    phone(img, scr, 640, taps); img = zoomf(img, 1 + 0.05 * t / 8.8)
    if 1.8 <= t < 2.0: img.alpha_composite(Image.new('RGBA', (W, H), (255, 255, 255, int(120 * (1 - (t - 1.8) / .2)))))
    brand(img)
    caption(img, ['Это 3D-тур по дому'], t - 0.1, 330, 72, '600', accent='3D-тур')
    caption(img, ['работает прямо в телефоне'], t - 0.4, 430, 44, '400', stagger=0)
    subs(img, t, [(0.2, 4.95, 'Добро пожаловать в жилой комплекс «Новый Квартал» от компании «Градосфера».'),
                  (4.95, 8.7, 'Нажмите на точку — и мы спустимся к дому.')])
    return img

# 3. Двор 360 + голос
@scene(5.2)
def s3(t, i):
    img = darken(toimg(pano('y1', 200 + 50 * t / 5.2, 4, 92)), .25, .55)
    brand(img); chip(img, 'Двор · 360°', t - .1, 260)
    caption(img, ['Двор без машин'], t - 0.15, 1240, 84, '600', accent='без машин')
    subs(img, t, [(0.1, 1.5, 'Двор без машин.'), (1.5, 5.1, 'Детская площадка под окнами, пергола и сад.')])
    return img

# 4. Терраса: день → ночь + голос
@scene(5.3)
def s4(t, i):
    d = get('idle2', lambda: clip('idle2.mp4', 0, 5.16)); n = get('n_idle2', lambda: clip('n_idle2.mp4', 0, 5.16))
    j = min(int(i * 5.16 / 5.3), len(d) - 1)
    k = ease((t - 2.6) / 0.9)
    o1, _ = vcrop(d[j], 0.42, 1.0 + .06 * t / 5.3); o2, _ = vcrop(n[j], 0.42, 1.0 + .06 * t / 5.3)
    msk = (np.arange(W)[None, :, None] >= W * (1 - k)).astype(np.float32)
    o = (o1 * (1 - msk) + o2 * msk).astype(np.uint8); img = darken(toimg(o), .25, .55); brand(img)
    if 0 < k < 1:
        d2 = ImageDraw.Draw(img); x = int(W * (1 - k)); d2.rectangle((x - 2, 0, x + 2, H), fill=(255, 220, 160, 220))
    chip(img, 'День · Ночь — одной кнопкой', t - 2.4, 260)
    caption(img, ['Терраса на крыше'], t - 0.1, 1240, 80, '600')
    subs(img, t, [(0.1, 1.7, 'Это терраса на крыше:'), (1.7, 5.2, 'лаунж, перголы и закат над городом.')])
    return img

# 5. Ночной фасад: квартиры загораются. Голос n4 (начало)
@scene(2.7)
def s5(t, i):
    fr = get('n_idle4', lambda: clip('n_idle4.mp4', 0, 2.7))
    cx = 0.42 + 0.08 * ease(t / 2.7)
    o, (x0, y0, s) = vcrop(fr[i], cx, 1.0); img = toimg(o)
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    rnd = random.Random(7); order = list(range(len(APTS))); rnd.shuffle(order)
    lit = int(len(APTS) * ease((t - 0.1) / 1.6))
    for j in order[:lit]:
        fl, col, pts = APTS[j]
        P = [((float(p.split(',')[0]) - x0) * s, (float(p.split(',')[1]) - y0) * s) for p in pts.split()]
        c = {1: (90, 200, 255), 2: (255, 190, 80), 3: (180, 120, 255)}[FLATS[col][1]]
        d.polygon(P, fill=c + (80,), outline=c + (220,))
    img.alpha_composite(lay); img = darken(img, .25, .55); brand(img)
    caption(img, ['Выберите квартиру'], t - 0.1, 1240, 80, '600', accent='квартиру')
    subs(img, t, [(0.1, 2.7, 'Здесь вы можете выбрать квартиру.')])
    return img

# 6. Программа: нажали окно → карточка → планировка → прогулка 360. Голос n4 (продолжение)
B = [(35.7, 39.0, 1.3), (40.7, 41.25, 1.0), (42.35, 46.5, 1.6)]
BD = [(b - a) / sp for a, b, sp in B]
@scene(sum(BD))
def s6(t, i):
    tt = t
    for (a, b, sp), dd in zip(B, BD):
        if tt < dd or dd is BD[-1]: tr = a + min(tt, dd - 1e-3) * sp; break
        tt -= dd
    scr = recf(tr); img = phonebg(scr)
    taps = []
    for n_ in ('tap_apt', 'tap_acgo', 'tap_plgo'):
        e = EV[n_]; dt = tr - (e['t'] - RT0)
        if 0 <= dt < 0.6: taps.append((e['x'], e['y'], dt / 0.6))
    e = EV['drag']; dt = tr - (e['t'] - RT0)
    if 0 <= dt < 2.6: taps.append((600 - min(dt, 2.4) / 2.4 * 300, 220, 0.25))
    phone(img, scr, 640, taps); img = zoomf(img, 1 + 0.06 * t / 5.7); brand(img)
    caption(img, ['Нажмите на окно —'], t - 0.1, 300, 66, '600', accent='окно')
    caption(img, ['планировка и прогулка 360°'], t - 0.35, 390, 52, '400', stagger=0)
    subs(img, t + 2.6, [(2.6, 4.3, 'Нажмите на любое окно —'), (4.3, 7.5, 'откроется планировка и прогулка по комнатам.')])
    return img

# 7. Квартиры быстро: 4 штуки
APTL2 = [('k1c_living', '1-комн. «Бордо» · 46,89 м²', 120), ('k2b_living', '2-комнатная · 68,5 м²', 170),
         ('k2h_living', '2-комн. в башне · 86,56 м²', 180), ('k3a_living', '3-комнатная · 104,44 м²', 160)]
@scene(3.6)
def s7(t, i):
    k = min(int(t / 0.9), 3); tl = t - k * 0.9
    name, lab, yaw = APTL2[k]
    img = darken(toimg(pano(name, yaw + 26 * tl, 2, 98 - 6 * tl)), .3, .5); brand(img)
    chip(img, lab, tl * 2.5, 260, 40)
    if tl < 0.08: img.alpha_composite(Image.new('RGBA', (W, H), (255, 255, 255, int(160 * (1 - tl / .08)))))
    caption(img, ['Каждая квартира —', 'прогулка 360°'], t - 0.1, 1240, 76, '600', accent='360°')
    return img

# 8. Призыв
exec('@scene(3.8)\n' + SRC.split('@scene(4.4)\n')[2].split('# ---------- вывод')[0].replace('4.4', '3.8'))

exec(TAIL.replace("D + 'video.mp4'", "D + 'video2.mp4'").replace("D + 'sheet.jpg'", "D + 'sheet2.jpg'"))
