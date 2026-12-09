# Рилс v4: три разных ролика (A — квартиры, B — приложение, C — дом). Голос — готовые фразы диктора тура.
# Запуск: python3 render4.py A|B|C [p]  (p = лист опорных кадров вместо видео)
import sys, glob, json, bisect
P = '/tmp/claude-0/-home-user-Abdullah/966a1dd2-f5d1-5355-bd00-a5bfdbd6c51e/scratchpad/promo/'
VAR = sys.argv[1]; sys.argv = [sys.argv[0]] + sys.argv[2:]
SRC1 = open(P + 'render.py', encoding='utf8').read(); SRC2 = open(P + 'render2.py', encoding='utf8').read()
exec(SRC2.split('S.clear()')[0])
exec(SRC1.split('# ---------- сцены ----------')[1].split('# 1. Крючок')[0])
KW = '3D' if VAR == 'C' else 'ТУР'
exec(SRC1.split('# 11. Телефон: значок программы → заставка')[1].split('# ---------- вывод')[0]
     .replace("'ЖК «Новый Квартал» · Пятигорск'", "'Моздок, ул. Шевченко, 20'").replace("s_ = 'ТУР'", 's_ = KW'))
S.clear()

# запись настоящего тура v3 (окно → планировка → 360 → дверь в лоджию)
REC = D + 'rec3/'
RF = sorted(glob.glob(REC + 'f*.jpg')); RT = [float(f.split('_')[1][:-4]) for f in RF]
RL = json.load(open(REC + 'log.json')); RT0 = RL['T0']; EV = {e['n']: e for e in RL['log']}

CUES = []   # (абсолютное время, вид, имя, a, b, громкость)
TL = [0.0]
def add(dur, fn, cues=()):
    t0 = TL[0]; S.append((dur, fn))
    for c in cues: CUES.append((t0 + c[1],) + tuple(c))
    TL[0] += dur

def flash(img, tl, k=150):
    if tl < 0.08: img.alpha_composite(Image.new('RGBA', (W, H), (255, 255, 255, int(k * (1 - tl / .08)))))

def zoomp(img, px, py, z):
    """Приближение к точке (px,py) кадра: точка плавно уходит к центру."""
    if z <= 1.001: return img
    a = min(1.0, (z - 1) / 0.5); cx = W / 2 + (px - W / 2) * a; cy = H / 2 + (py - H / 2) * a
    cw, ch = W / z, H / z; x0 = min(max(cx - cw / 2, 0), W - cw); y0 = min(max(cy - ch / 2, 0), H - ch)
    return img.transform((W, H), Image.EXTENT, (x0, y0, x0 + cw, y0 + ch), Image.BICUBIC)

PY0 = 640
def scrpt(sx, sy): return (W - PW) / 2 + sx * PW / 844, PY0 + sy * PH / 390

# ---------- строительные блоки ----------
def hook(dur, src, cx=0.5, start=0.5, speed=1.0, night=False):
    def fn(t, i):
        fr = get('hk' + src, lambda: clip(src, start, dur, speed))
        o, _ = vcrop(fr[min(i, len(fr) - 1)], cx, 1.05 + 0.12 * t / dur, 0.5); img = darken(toimg(o), .35, .6)
        caption(img, ['Не покупайте', 'квартиру,'], t + 0.6, 1120, 104, '600')
        caption(img, ['пока не погуляете', 'по ней'], t - 0.6, 1380, 78, '500', accent='погуляете')
        brand(img); return img
    return fn

def app(segs, caps=(), sub=(), zooms=(), hook_text=False, drag=None):
    """segs: [(tr_a, tr_b, длительность)] — куски записи; zooms: [(t0, t1, z, sx, sy)] приближения к точке экрана."""
    dur = sum(s[2] for s in segs)
    def fn(t, i):
        tt = t
        for k, (a, b, dd) in enumerate(segs):
            if tt < dd or k == len(segs) - 1: tr = a + min(tt, dd - 1e-3) * (b - a) / dd; break
            tt -= dd
        scr = recf(tr); img = phonebg(scr); taps = []
        for n_, e in EV.items():
            if not n_.startswith('tap'): continue
            dt = tr - (e['t'] - RT0)
            if 0 <= dt < 0.6: taps.append((e['x'], e['y'], dt / 0.6))
        if drag and drag[0] <= tr < drag[1]:
            k = (tr - drag[0]) / (drag[1] - drag[0]); taps.append((620 - 260 * k, 220, 0.2))
        phone(img, scr, PY0, taps)
        z, fx, fy = 1 + 0.05 * t / dur, W / 2, H / 2
        for (z0, z1, zz, sx, sy) in zooms:
            if z0 <= t < z1:
                q = min(ease((t - z0) / 0.45), 1 - ease((t - (z1 - 0.45)) / 0.45)); z = 1 + (zz - 1) * q + 0.05 * t / dur
                fx, fy = scrpt(sx, sy)
        img = zoomp(img, fx, fy, z)
        if any(abs(t - sum(s[2] for s in segs[:k])) < 0.08 for k in range(1, len(segs))):
            pass
        brand(img)
        for c in caps: caption(img, c[0], t - c[1], c[2], c[3], c[4], accent=c[5] if len(c) > 5 else None, stagger=0.1)
        if hook_text:
            caption(img, ['Не покупайте', 'квартиру,'], t + 0.6, 1180, 100, '600')
            caption(img, ['пока не погуляете', 'по ней'], t - 0.6, 1430, 76, '500', accent='погуляете')
        subs(img, t, sub)
        return img
    return dur, fn

def apt(rooms, title, sub=(), chip_t=None):
    """rooms: [(панорама, yaw0, yaw1, подпись, длительность)] — крупно, плавный поворот, мягкая смена комнат."""
    dur = sum(r[4] for r in rooms)
    def frame(r, tl):
        nm, y0, y1, lab, dd = r
        q = tl / dd; return darken(toimg(pano(nm, y0 + (y1 - y0) * q, 1.5, 92 - 4 * q)), .3, .55), lab
    def fn(t, i):
        acc = 0
        for k, r in enumerate(rooms):
            if t < acc + r[4] or k == len(rooms) - 1: break
            acc += r[4]
        tl = t - acc; img, lab = frame(rooms[k], tl)
        if k > 0 and tl < 0.3:   # мягкая смена комнаты
            prev, _ = frame(rooms[k - 1], rooms[k - 1][4] + tl)
            img = Image.blend(prev, img, ease(tl / 0.3))
        brand(img); chip(img, lab, tl * 3 if k else t * 3, 250, 40)
        caption(img, [title], t - 0.15, 1300, 64, '600', stagger=0)
        subs(img, t, sub)
        return img
    return dur, fn

def montage(items, each=0.8, cap=('13 планировок —', 'в каждую можно зайти')):
    dur = each * len(items)
    def fn(t, i):
        k = min(int(t / each), len(items) - 1); tl = t - k * each; nm, yaw, lab = items[k]
        img = darken(toimg(pano(nm, yaw + 30 * tl, 1.5, 98 - 7 * tl)), .3, .55); brand(img); chip(img, lab, tl * 4, 250, 40); flash(img, tl)
        caption(img, list(cap), t - 0.1, 1260, 72, '600', accent='зайти')
        return img
    return dur, fn

def drone(parts, sub=()):
    """parts: [(файл, старт, длительность, скорость, cx, [подписи])]."""
    dur = sum(p[2] for p in parts)
    def fn(t, i):
        acc = 0
        for k, p in enumerate(parts):
            if t < acc + p[2] or k == len(parts) - 1: break
            acc += p[2]
        f_, st, dd, sp, cx, caps = parts[k]; tl = t - acc
        fr = get('dr%s%s%s' % (f_, st, dd), lambda: clip(f_, st, dd, sp))
        o, _ = vcrop(fr[min(int(tl * FPS), len(fr) - 1)], cx, 1.02 + 0.08 * tl / dd); img = darken(toimg(o), .3, .55)
        if k: flash(img, tl, 110)
        brand(img)
        for c in caps: caption(img, c[0], tl - c[1], c[2], c[3], c[4], accent=c[5] if len(c) > 5 else None)
        subs(img, t, sub)
        return img
    return dur, fn

INST = (3.6, s11); CTA = (4.4, s12)
I_CUES = [('sfx', 0.3, 'appear', 0, 0, 0.6), ('sfx', 1.6, 'click', 0, 0, 0.8), ('sfx', 2.0, 'swoop', 0, 0, 0.5)]
C_CUES = [('sfx', 0.0, 'swoop', 0, 0, 0.4), ('sfx', 1.4, 'appear', 0, 0, 0.8), ('sfx', 2.3, 'bell', 0, 0, 0.5)]
def vo(t, n, a, b, v=1.5): return ('vo', t, n, a, b, v)
def sfx(t, n, v=0.7): return ('sfx', t, n, 0, 0, v)

# ---------- куски записи программы ----------
DESC = dict(segs=[(45.6, 46.9, 1.3), (46.9, 55.28, 2.6), (55.28, 57.6, 2.3)],
            zooms=[(0.5, 1.7, 1.35, 422, 262), (3.6, 5.6, 1.4, 422, 195)])
SEL = dict(segs=[(61.8, 63.67, 1.4), (63.67, 65.88, 2.2), (65.88, 68.52, 2.4), (68.52, 69.0, 0.5)],
           zooms=[(1.2, 3.4, 1.55, 409, 166), (3.3, 4.2, 1.3, 364, 321), (4.0, 6.0, 1.35, 600, 150)])
WALK = dict(segs=[(72.3, 75.6, 2.4), (82.8, 84.46, 1.3), (84.46, 88.6, 2.4)], drag=(72.3, 76.0),
            zooms=[(3.2, 4.6, 1.5, 164, 280)])
SUB_N0 = [(0.1, 5.0, 'Добро пожаловать в жилой комплекс «Новый Квартал» от компании «Градосфера».')]
SUB_N4 = [(0.0, 2.2, 'Здесь вы можете выбрать квартиру.'), (2.2, 6.6, 'Нажмите на любое окно — откроется планировка и прогулка по комнатам.')]

# ---------- ролики ----------
if VAR == 'A':     # «Квартиры»: от приложения — крупно внутрь
    add(2.8, hook(2.8, 'idle0.mp4'), [sfx(0, 'impact', 0.9), sfx(1.3, 'swoop', 0.4)])
    add(*INST, I_CUES)
    d, f = app(caps=[(['3D-тур по дому'], 0.1, 280, 72, '600', '3D-тур'), (['прямо в вашем телефоне'], 0.4, 380, 46, '400')], sub=SUB_N0, **DESC)
    add(d, f, [vo(0.2, 'n0', 0, 4.97), sfx(0.77, 'click'), sfx(3.9, 'click'), sfx(4.0, 'swoop', 0.4)])
    d, f = app(caps=[(['Нажмите на окно —'], 0.1, 290, 66, '600', 'окно'), (['планировка и метраж'], 0.4, 385, 48, '400')], sub=SUB_N4, **SEL)
    add(d, f, [vo(0.0, 'n4', 0, 7.2), sfx(1.4, 'click'), sfx(3.6, 'click'), sfx(6.0, 'click')])
    d, f = app(caps=[(['Прогулка по комнатам'], 0.1, 290, 66, '600', 'комнатам'), (['как будто вы уже внутри'], 0.4, 385, 48, '400')],
               sub=[(0.9, 3.9, 'Нажимайте на двери и пройдитесь по комнатам.')], **WALK)
    add(d, f, [vo(1.0, 'k1a', 10.07, 12.84), sfx(3.7, 'click'), sfx(3.75, 'ldoor', 0.6)])
    d, f = apt([('k2h_living', 140, 200, 'Гостиная · 31,39 м²', 4.6), ('k2h_bed', 118, 168, 'Спальня · 16,22 м²', 3.6),
                ('k2h_kitchen', 128, 182, 'Кухня · 14,49 м²', 3.6)], '2-комн. в башне · 86,56 м²',
               sub=[(0.1, 4.0, 'Квартира в стеклянной башне — 86,5 метров.'), (4.0, 9.3, 'Гостиная 31 метр с панорамными окнами, спальня и кухня.'),
                    (9.3, 11.7, 'Город — как на ладони.')])
    add(d, f, [vo(0.1, 'k2h', 0, 11.56)])
    d, f = apt([('k3a_living', 118, 168, 'Зал · 20,53 м²', 2.6), ('k3a_kitchen', 140, 185, 'Кухня · 16,65 м²', 2.4),
                ('k3a_bed', 108, 158, 'Спальня · 17,36 м²', 2.4), ('k3a_bed2', 108, 158, 'Вторая спальня · 16,64 м²', 2.9)], '3-комнатная · 104,44 м²',
               sub=[(0.1, 3.7, 'Трёхкомнатная квартира — 104 квадратных метра.'), (3.7, 8.4, 'Просторная гостиная, кухня, две спальни и лоджия.'),
                    (8.4, 10.3, 'Места хватит всем.')])
    add(d, f, [vo(0.1, 'k3a', 0, 10.21)])
    d, f = montage([('k1c_living', 100, '1-комн. «Бордо» · 46,89 м²'), ('k2g_living', 110, '2-комнатная · 81 м²'),
                    ('k2e_studio', 130, '2-комнатная · 52 м²'), ('k1b_living', 120, '1-комнатная · 46,5 м²')])
    add(d, f, [sfx(k * 0.8, 'blip', 0.45) for k in range(4)])
    add(*CTA, C_CUES)

elif VAR == 'B':   # «Приложение»: всё в телефоне, нажатия крупно
    d, f = app(segs=[(72.3, 75.3, 3.0)], drag=(72.3, 76.0), hook_text=True)
    add(d, f, [sfx(0, 'impact', 0.9)])
    add(*INST, I_CUES)
    d, f = app(segs=[(45.6, 46.9, 1.3), (46.9, 53.0, 4.4), (53.0, 55.28, 1.6), (55.28, 57.6, 2.3)],
               zooms=[(0.5, 1.7, 1.35, 422, 262), (6.6, 8.6, 1.45, 422, 195)],
               caps=[(['Весь дом —'], 0.1, 280, 72, '600', 'дом'), (['у вас в телефоне'], 0.4, 380, 48, '400')],
               sub=SUB_N0 + [(5.4, 9.4, 'Нажмите на точку — и мы спустимся к дому.')])
    add(d, f, [vo(0.2, 'n0', 0, 4.97), vo(5.4, 'n0', 5.24, 8.4), sfx(0.77, 'click'), sfx(7.1, 'click'), sfx(7.2, 'swoop', 0.4)])
    d, f = app(caps=[(['Нажмите на окно —'], 0.1, 290, 66, '600', 'окно'), (['планировка и метраж'], 0.4, 385, 48, '400')], sub=SUB_N4, **SEL)
    add(d, f, [vo(0.0, 'n4', 0, 7.2), sfx(1.4, 'click'), sfx(3.6, 'click'), sfx(6.0, 'click')])
    d, f = app(caps=[(['Прогулка 360°'], 0.1, 290, 70, '600', '360°'), (['по каждой комнате'], 0.4, 385, 48, '400')],
               sub=[(0.9, 3.9, 'Нажимайте на двери и пройдитесь по комнатам.')], **WALK)
    add(d, f, [vo(1.0, 'k1a', 10.07, 12.84), sfx(3.7, 'click'), sfx(3.75, 'ldoor', 0.6)])
    d, f = montage([('k2h_living', 150, 'В башне · 86,56 м²'), ('k3a_bed', 110, '3-комнатная · 104,44 м²'),
                    ('k1c_living', 100, '«Бордо» · 46,89 м²'), ('k2g_living', 110, '2-комнатная · 81 м²')])
    add(d, f, [sfx(k * 0.8, 'blip', 0.45) for k in range(4)])
    d, f = drone([('n_idle3.mp4', 0, 6.8, 5.04 / 6.8, 0.55, [(['Кино на крыше'], 0.1, 1250, 84, '600', 'на крыше')])],
                 sub=[(0.1, 3.2, 'По вечерам на крыше — кино под открытым небом.'), (3.2, 6.7, 'Плед, чай и закат над городом.')])
    add(d, f, [vo(0.2, 'n3', 0, 6.6), sfx(0, 'swoop', 0.4)])
    add(*CTA, C_CUES)

else:              # «Дом»: кино с дрона, потом квартира и приложение
    add(2.8, hook(2.8, 'n_idle0.mp4', night=True), [sfx(0, 'impact', 0.9)])
    d, f = drone([('go1.mp4', 0, 5.8, 5.166 / 5.8, 0.5, [(['Новый Квартал'], 0.2, 1200, 96, '600'), (['Моздок · бизнес-класс · 8 этажей'], 0.6, 1330, 44, '400')])],
                 sub=SUB_N0)
    add(d, f, [vo(0.2, 'n0', 0, 4.97), sfx(0, 'swoop', 0.5)])
    d, f = drone([('idley.mp4', 0, 3.7, 5.166 / 3.7 * 0.7, 0.5, [(['Двор без машин'], 0.1, 1250, 88, '600', 'без машин')]),
                  ('idle1.mp4', 0, 3.9, 5.166 / 3.9 * 0.75, 0.5, [(['Машины — под землёй'], 0.1, 1250, 76, '600', 'под землёй'), (['паркинг на 55 мест, лифт на этаж'], 0.4, 1360, 44, '400')])],
                 sub=[(0.1, 1.3, 'Двор без машин.'), (1.3, 4.9, 'Детская площадка под окнами — пергола и сад.'), (4.9, 7.3, 'Машины остаются под землёй.')])
    add(d, f, [vo(0.1, 'yard', 0, 7.21)])
    d, f = drone([('idle2.mp4', 0, 5.4, 5.166 / 5.4, 0.5, [(['Терраса на крыше'], 0.1, 1250, 84, '600', 'на крыше')])],
                 sub=[(0.1, 5.2, 'Это терраса на крыше: лаунж, перголы и закат над городом.')])
    add(d, f, [vo(0.1, 'n2', 0, 5.01), sfx(0, 'swoop', 0.4)])
    d, f = drone([('n_idle3.mp4', 0, 6.8, 5.04 / 6.8, 0.55, [(['А вечером — кино'], 0.1, 1250, 84, '600', 'кино')])],
                 sub=[(0.1, 3.2, 'По вечерам на крыше — кино под открытым небом.'), (3.2, 6.7, 'Плед, чай и закат над городом.')])
    add(d, f, [vo(0.2, 'n3', 0, 6.6), sfx(0, 'xstar', 0.4)])
    d, f = apt([('k2h_living', 140, 200, 'Гостиная · 31,39 м²', 4.4), ('k2h_bed', 118, 168, 'Спальня · 16,22 м²', 2.7),
                ('k2h_kitchen', 128, 182, 'Кухня · 14,49 м²', 2.7)], '2-комн. в башне · 86,56 м²',
               sub=[(0.1, 4.0, 'Квартира в стеклянной башне — 86,5 метров.'), (4.0, 9.4, 'Гостиная 31 метр с панорамными окнами, спальня и кухня.')])
    add(d, f, [vo(0.1, 'k2h', 0, 9.29)])
    d, f = app(caps=[(['И всё это —'], 0.1, 280, 72, '600'), (['у вас в телефоне'], 0.4, 380, 52, '400', 'в телефоне')], sub=SUB_N4, **SEL)
    add(d, f, [vo(0.0, 'n4', 0, 7.2), sfx(1.4, 'click'), sfx(3.6, 'click'), sfx(6.0, 'click')])
    add(*INST, I_CUES)
    add(*CTA, C_CUES)

json.dump({'total': TL[0], 'cues': CUES}, open(D + 'cues4%s.json' % VAR, 'w'))
TAIL = SRC1.split('# ---------- вывод ----------')[1]
exec(TAIL.replace("D + 'video.mp4'", "D + 'video4%s.mp4'" % VAR).replace("D + 'sheet.jpg'", "D + 'sheet4%s.jpg'" % VAR))

# ---------- звук ----------
A = '/home/user/novyi-kvartal-tour/s/'; tot = TL[0]
ins = ['-i', D + 'video4%s.mp4' % VAR, '-i', A + 'tour-music.mp3']
fl = ['[1:a]atrim=0:%.2f,afade=t=in:d=0.3,afade=t=out:st=%.2f:d=2.2,volume=0.4[m]' % (tot + 1, tot - 2.3)]; lab = ['[m]']; k = 2
for (t, kind, _t, n, a, b, v) in CUES:
    if kind == 'vo':
        ins += ['-i', A + 'vo/' + n + '.mp3']
        fl.append('[%d:a]atrim=%s:%s,asetpts=PTS-STARTPTS,afade=t=out:st=%.2f:d=0.12,volume=%s,adelay=%d|%d[x%d]' % (k, a, b, b - a - 0.12, v, int(t * 1000), int(t * 1000), k))
    else:
        ins += ['-i', A + n + '.mp3']; fl.append('[%d:a]volume=%s,adelay=%d|%d[x%d]' % (k, v, int(t * 1000), int(t * 1000), k))
    lab.append('[x%d]' % k); k += 1
fl.append(''.join(lab) + 'amix=inputs=%d:normalize=0:duration=first,volume=1.5,alimiter=limit=0.95[a]' % len(lab))
r = subprocess.run(['ffmpeg', '-v', 'error', '-y'] + ins + ['-filter_complex', ';'.join(fl), '-map', '0:v', '-map', '[a]', '-dn', '-map_metadata', '-1',
                    '-map_chapters', '-1', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-movflags', '+faststart', '-shortest',
                    D + 'reel4%s_final.mp4' % VAR], capture_output=True, text=True)
print('звук', r.stderr[-500:], file=sys.stderr)
