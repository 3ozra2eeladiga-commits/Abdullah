# Рилс v3: быстро и насыщенно — факты о доме, подробный паркинг, программа в телефоне. ~34 с.
import sys
P = '/tmp/claude-0/-home-user-Abdullah/966a1dd2-f5d1-5355-bd00-a5bfdbd6c51e/scratchpad/promo/'
SRC2 = open(P + 'render2.py', encoding='utf8').read()
exec(SRC2.split('S.clear()')[0])            # всё общее из v1 и v2 (шрифты, клипы, панорамы, телефон, субтитры)
S.clear()
def scene(d):
    def deco(fn): S.append((d, fn)); return fn
    return deco

def facts(img, rows, t, y=1180, step=0.22, size=50):
    """Факты вылетают слева один за другим: оранжевая метка + текст на тёмной плашке."""
    f = font('600', size)
    for k, txt in enumerate(rows):
        p = eout((t - k * step) / 0.3)
        if p <= 0: continue
        lay = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        w = tw(txt, f) + 100; yy = y + k * (size + 46); x = 90 - (1 - p) * 140; a = int(255 * p)
        d.rounded_rectangle((x, yy, x + w, yy + size + 30), radius=18, fill=(14, 14, 18, int(a * .7)))
        d.rectangle((x, yy, x + 10, yy + size + 30), fill=ORANGE + (a,))
        dtext(d, (x + 42, yy + 10), txt, f, (255, 255, 255, a))
        img.alpha_composite(lay)

def counter(img, n, label, t, y=1250):
    v = int(round(n * eout(t / 0.9)))
    f = font('600', 170); s_ = str(v); d = ImageDraw.Draw(img)
    x = (W - tw(s_, f)) / 2; dtext(d, (x + 3, y + 5), s_, f, (0, 0, 0, 120)); dtext(d, (x, y), s_, f, ORANGE + (255,))
    f2 = font('500', 50); dtext(d, ((W - tw(label, f2)) / 2, y + 200), label, f2, (255, 255, 255, 255))

# 1. Крючок
@scene(2.0)
def s1(t, i):
    fr = get('idle0', lambda: clip('idle0.mp4', 0.5, 2.0))
    o, _ = vcrop(fr[i], 0.5, 1.05 + 0.10 * t / 2.0, 0.5); img = darken(toimg(o), .3, .5)
    caption(img, ['Не покупайте', 'квартиру,'], t + 0.6, 1180, 96, '600')
    caption(img, ['пока не погуляете', 'по ней'], t - 0.5, 1410, 72, '500', accent='погуляете')
    return img

# 2. Программа: «Войти» → облака → точка → спуск. Голос n0 (1-я фраза)
A1 = (17.6, 19.2); A2 = (25.0, 30.6); SPA2 = (A2[1] - A2[0]) / 3.5
@scene(5.1)
def s2(t, i):
    tr = A1[0] + t if t < 1.6 else A2[0] + (t - 1.6) * SPA2
    scr = recf(tr)
    if t < 1.6:
        dd = ImageDraw.Draw(scr); f_ = font('500', 9); ws = ['Тур', 'создан', 'в', 'студии', 'VIZKOD']
        tot = sum(tw(w_, f_) for w_ in ws) + 4 * 5; x_ = (844 - tot) / 2
        for w_ in ws: dtext(dd, (x_, 362), w_, f_, (60, 56, 50) if w_ != 'VIZKOD' else (150, 110, 70)); x_ += tw(w_, f_) + 5
    img = phonebg(scr); taps = []
    for n_ in ('tap_enter', 'tap_pin'):
        e = EV[n_]; dt = tr - (e['t'] - RT0)
        if 0 <= dt < 0.6: taps.append((e['x'], e['y'], dt / 0.6))
    phone(img, scr, 640, taps); img = zoomf(img, 1 + 0.05 * t / 5.1)
    if 1.6 <= t < 1.8: img.alpha_composite(Image.new('RGBA', (W, H), (255, 255, 255, int(120 * (1 - (t - 1.6) / .2)))))
    brand(img)
    caption(img, ['3D-тур по дому'], t - 0.1, 320, 76, '600', accent='3D-тур')
    caption(img, ['прямо в вашем телефоне'], t - 0.35, 420, 46, '400', stagger=0)
    subs(img, t, [(0.1, 5.0, 'Добро пожаловать в жилой комплекс «Новый Квартал» от компании «Градосфера».')])
    return img

# 3. Коротко о доме: факты
@scene(2.6)
def s3(t, i):
    fr = get('idle4', lambda: clip('idle4.mp4', 0, 2.6))
    o, _ = vcrop(fr[i], 0.47, 1.0 + 0.07 * t / 2.6); img = darken(toimg(o), .3, .62); brand(img)
    facts(img, ['8 этажей · бизнес-класс', 'Квартиры 45–105 м²', 'Сдача — I квартал 2028', 'Моздок, ул. Шевченко, 20'], t - 0.05, 1120, 0.2, 48)
    return img

# 4. Паркинг подробно. Голос park (2 фразы)
PKS = []
for x in [585, 722, 858, 995, 1131, 1268]: PKS.append((x - 45, 45, 90, 92))
for y in [252, 368, 625, 740]:
    for x in [682, 751, 820, 888, 957, 1025, 1093, 1162]: PKS.append((x - 31, y, 62, 100))
for a, b in [[140, 205], [207, 270], [432, 495], [497, 560], [578, 642], [645, 710], [715, 785], [788, 855], [860, 925]]: PKS.append((378, a + 3, 118, b - a - 6))
for a, b in [[518, 585], [588, 655], [658, 725], [730, 797], [950, 1012], [1100, 1160], [1164, 1235], [1238, 1305]]: PKS.append((a + 2, 1000, b - a - 4, 122))
PARTS = [(1.6, 'p4', 180, 'Въезд в подземный паркинг'), (2.5, 'plan', 0, ''), (1.6, 'p2', 180, 'Зарядки для электромобилей'),
         (1.4, 'p3', 180, 'Лифт — сразу на ваш этаж'), (1.4, 'p5', 0, 'Тёплый, светлый, под домом')]
@scene(8.5)
def s4(t, i):
    acc = 0
    for dur, nm, yaw, lab in PARTS:
        if t < acc + dur: break
        acc += dur
    else:
        acc -= dur
    tl = t - acc
    if nm == 'plan':
        pim = get('pkhd', lambda: np.array(Image.open(T + 'm/fl-parking-hd.webp').convert('RGB').resize((2700, 2082), Image.LANCZOS)))
        sc = 2700 / 1800
        z = 1.0 + 0.25 * ease(tl / 2.5)
        s = (W / 2700) * 1.55 * z; cx, cy = 0.5, 0.5
        M = np.array([[s, 0, W / 2 - cx * 2700 * s], [0, s, 820 - cy * 2082 * s]], np.float32)
        o = cv2.warpAffine(pim, M, (W, H), flags=cv2.INTER_AREA, borderValue=(244, 242, 236))
        img = toimg(o); lay = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        lit = int(55 * eout(tl / 0.9))
        for k, (x, y, w, h) in enumerate(PKS[:lit]):
            X0, Y0 = W / 2 + (x * sc - 1350) * s, 820 + (y * sc - 1041) * s
            d.rectangle((X0, Y0, X0 + w * sc * s, Y0 + h * sc * s), fill=(40, 150, 255, 120), outline=(20, 110, 230, 230), width=2)
        img.alpha_composite(lay)
        d = ImageDraw.Draw(img); d.rectangle((0, 1250, W, H), fill=(16, 16, 20, 255))
        counter(img, 55, 'машино-мест под домом', tl, 1280)
        chip(img, 'План паркинга · этаж −1', tl * 3, 260)
    else:
        img = darken(toimg(pano(nm, yaw + 22 * tl / dur, 0, 94)), .3, .55)
        if tl < 0.07: img.alpha_composite(Image.new('RGBA', (W, H), (255, 255, 255, int(150 * (1 - tl / .07)))))
        chip(img, lab, tl * 3, 260, 42)
        caption(img, ['Подземный паркинг'], t - 0.1, 1200, 80, '600', accent='паркинг')
    brand(img)
    subs(img, t, [(0.1, 3.5, 'Тёплый подземный паркинг с зарядками для электромобилей.'),
                  (3.7, 8.45, 'Отсюда лифт поднимет вас на этаж, во двор или сразу на крышу.')])
    return img

# 5. Двор и крыша — быстро, видео дрона
YR = [(1.4, 'idley.mp4', 0.5, ['Закрытый двор без машин']), (1.4, 'idle1.mp4', 0.5, ['Детская площадка и сад']),
      (1.6, 'idle3.mp4', 0.55, ['Лаунж и кино на крыше'])]
@scene(4.4)
def s5(t, i):
    acc = 0
    for k, (dur, f_, cx, rows) in enumerate(YR):
        if t < acc + dur: break
        acc += dur
    else:
        acc -= dur
    tl = t - acc; j = int(tl * FPS)
    fr = get('yr' + f_, lambda: clip(f_, 0.3, dur))
    o, _ = vcrop(fr[min(j, len(fr) - 1)], cx, 1.0 + 0.08 * tl / dur); img = darken(toimg(o), .3, .55)
    if tl < 0.07: img.alpha_composite(Image.new('RGBA', (W, H), (255, 255, 255, int(150 * (1 - tl / .07)))))
    brand(img); facts(img, rows, tl, 1250, 0.2, 56)
    return img

# 6. Программа: окно → карточка → планировка → 360. Голос n4 (2-я фраза)
B = [(35.7, 39.0, 1.4), (40.7, 41.25, 1.0), (42.35, 46.5, 1.7)]
BD = [(b - a) / sp for a, b, sp in B]
@scene(round(sum(BD), 2))
def s6(t, i):
    tt = t
    for (a, b, sp), dd in zip(B, BD):
        if tt < dd or dd is BD[-1]: tr = a + min(tt, dd - 1e-3) * sp; break
        tt -= dd
    scr = recf(tr); img = phonebg(scr); taps = []
    for n_ in ('tap_apt', 'tap_acgo', 'tap_plgo'):
        e = EV[n_]; dt = tr - (e['t'] - RT0)
        if 0 <= dt < 0.6: taps.append((e['x'], e['y'], dt / 0.6))
    e = EV['drag']; dt = tr - (e['t'] - RT0)
    if 0 <= dt < 2.6: taps.append((600 - min(dt, 2.4) / 2.4 * 300, 220, 0.25))
    phone(img, scr, 640, taps); img = zoomf(img, 1 + 0.06 * t / 5.4); brand(img)
    caption(img, ['Нажмите на окно —'], t - 0.1, 300, 66, '600', accent='окно')
    caption(img, ['планировка и прогулка 360°'], t - 0.35, 390, 52, '400', stagger=0)
    subs(img, t, [(0.1, 1.8, 'Нажмите на любое окно —'), (1.8, 5.0, 'откроется планировка и прогулка по комнатам.')])
    return img

# 7. Квартиры быстро
APTL3 = [('k1c_living', '1-комн. «Бордо» · 46,89 м²', 120), ('k2b_living', '2-комнатная · 68,5 м²', 170),
         ('k2h_living', '2-комн. в башне · 86,56 м²', 180), ('k3a_living', '3-комнатная · 104,44 м²', 160)]
@scene(3.2)
def s7(t, i):
    k = min(int(t / 0.8), 3); tl = t - k * 0.8
    name, lab, yaw = APTL3[k]
    img = darken(toimg(pano(name, yaw + 26 * tl, 2, 98 - 6 * tl)), .3, .5); brand(img)
    chip(img, lab, tl * 3, 260, 40)
    if tl < 0.07: img.alpha_composite(Image.new('RGBA', (W, H), (255, 255, 255, int(160 * (1 - tl / .07)))))
    caption(img, ['13 планировок —', 'в каждую можно зайти'], t - 0.1, 1240, 70, '600', accent='зайти')
    return img

# 8. Призыв (из v1, короче; адрес — Моздок)
cta = SRC2  # заглушка для читаемости
exec('@scene(3.4)\n' + open(P + 'render.py', encoding='utf8').read().split('@scene(4.4)\n')[2].split('# ---------- вывод')[0]
     .replace('4.4', '3.4').replace('ЖК «Новый Квартал» · Пятигорск', 'Моздок, ул. Шевченко, 20'))

TAIL = open(P + 'render.py', encoding='utf8').read().split('# ---------- вывод ----------')[1]
exec(TAIL.replace("D + 'video.mp4'", "D + 'video3.mp4'").replace("D + 'sheet.jpg'", "D + 'sheet3.jpg'"))
