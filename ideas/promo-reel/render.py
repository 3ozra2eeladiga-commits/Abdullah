# Вертикальный промо-ролик Градосфера / Новый Квартал, 1080x1920, 30 к/с, ~40 с. Без кредитов: только материалы тура.
import subprocess, sys, math, random, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

T = '/home/user/novyi-kvartal-tour/'
D = '/tmp/claude-0/-home-user-Abdullah/966a1dd2-f5d1-5355-bd00-a5bfdbd6c51e/scratchpad/promo/'
W, H, FPS = 1080, 1920, 30
ORANGE = (240, 122, 26)
PREVIEW = len(sys.argv) > 1 and sys.argv[1] == 'p'   # p = только опорные кадры

# ---------- шрифты (кириллица + латиница отдельными файлами) ----------
FC = {}
def font(w, size):
    k = (w, size)
    if k not in FC:
        if w == 'forum':
            FC[k] = (ImageFont.truetype(D + 'fonts/forum-400.ttf', size),) * 2
        else:
            FC[k] = (ImageFont.truetype(D + 'fonts/onest-%s-cyrillic.ttf' % w, size),
                     ImageFont.truetype(D + 'fonts/onest-%s-latin.ttf' % w, size))
    return FC[k]
from fontTools.ttLib import TTFont
CYR = set(chr(c) for c in TTFont(D + 'fonts/onest-600-cyrillic.ttf').getBestCmap() if c > 0x3ff)
def runs(text):
    out = []
    for ch in text:
        c = 0 if ch in CYR else 1
        if ch == ' ' and out: c = out[-1][0]
        if out and out[-1][0] == c: out[-1][1] += ch
        else: out.append([c, ch])
    return out
def tw(text, f):
    return sum(f[c].getlength(s) for c, s in runs(text))
def dtext(d, xy, text, f, fill):
    x, y = xy
    for c, s in runs(text):
        d.text((x, y), s, font=f[c], fill=fill); x += f[c].getlength(s)

def ease(t): t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)
def eout(t): t = max(0.0, min(1.0, t)); return 1 - (1 - t) ** 3

def caption(img, lines, t, y, size=78, w='600', dur=None, color=(255, 255, 255), accent=None, stagger=0.12):
    """Строки выезжают снизу по очереди; accent = подстрока строки, подсвеченная оранжевым."""
    f = font(w, size)
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0)); sh = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    dl, ds = ImageDraw.Draw(lay), ImageDraw.Draw(sh)
    lh = int(size * 1.18)
    out_a = 1.0
    if dur is not None: out_a = 1 - ease((t - (dur - 0.25)) / 0.25)
    for i, ln in enumerate(lines):
        p = eout((t - i * stagger) / 0.45)
        if p <= 0: continue
        a = int(255 * p * out_a)
        x = (W - tw(ln, f)) / 2; yy = y + i * lh + (1 - p) * 40
        ds.rectangle((0, 0, 0, 0))
        dtext(ds, (x + 2, yy + 4), ln, f, (0, 0, 0, int(a * .85)))
        if accent and accent in ln:
            pre, post = ln.split(accent, 1)
            dtext(dl, (x, yy), pre, f, color + (a,)); x2 = x + tw(pre, f)
            dtext(dl, (x2, yy), accent, f, ORANGE + (a,)); dtext(dl, (x2 + tw(accent, f), yy), post, f, color + (a,))
        else:
            dtext(dl, (x, yy), ln, f, color + (a,))
    sh = sh.filter(ImageFilter.GaussianBlur(9))
    img.alpha_composite(sh); img.alpha_composite(lay)

def chip(img, text, t, y, size=40):
    f = font('500', size); p = eout(t / 0.35)
    if p <= 0: return
    w = tw(text, f) + 56; h = size + 34; x = (W - w) / 2
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    a = int(255 * p)
    d.rounded_rectangle((x, y + (1 - p) * 20, x + w, y + h + (1 - p) * 20), radius=h // 2, fill=(18, 18, 22, int(a * .62)), outline=(255, 255, 255, int(a * .35)), width=2)
    dtext(d, (x + 28, y + 14 + (1 - p) * 20), text, f, (255, 255, 255, a))
    img.alpha_composite(lay)

def brand(img, a=1.0):
    """Маленькая подпись бренда сверху на каждом кадре."""
    f = font('500', 30); s = 'ГРАДОСФЕРА'
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    x = (W - tw(s, f) - 8 * 9) / 2
    for ch in s:
        dtext(d, (x + 1, 151), ch, f, (0, 0, 0, int(120 * a))); dtext(d, (x, 150), ch, f, (255, 255, 255, int(235 * a))); x += tw(ch, f) + 8
    d.rectangle((W / 2 - 22, 196, W / 2 + 22, 199), fill=ORANGE + (int(255 * a),))
    img.alpha_composite(lay)

# ---------- источники ----------
def clip(path, start, dur, speed=1.0):
    cmd = ['ffmpeg', '-v', 'error', '-ss', str(start), '-i', T + 'f/' + path, '-vf', 'setpts=PTS/%f,fps=%d' % (speed, FPS),
           '-t', str(dur), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']
    raw = subprocess.run(cmd, capture_output=True).stdout
    fr = np.frombuffer(raw, np.uint8).reshape(-1, 1080, 1920, 3)
    n = int(round(dur * FPS))
    if len(fr) < n: fr = np.concatenate([fr, np.repeat(fr[-1:], n - len(fr), 0)])
    return fr[:n]

def vcrop(fr, cx, zoom=1.0, cy=0.5, sharp=True):
    ch = 1080 / zoom; cw = ch * 9 / 16
    x0 = min(max(cx * 1920 - cw / 2, 0), 1920 - cw); y0 = min(max(cy * 1080 - ch / 2, 0), 1080 - ch)
    M = np.array([[W / cw, 0, -x0 * W / cw], [0, H / ch, -y0 * H / ch]], np.float32)
    o = cv2.warpAffine(fr, M, (W, H), flags=cv2.INTER_LANCZOS4)
    if sharp:
        b = cv2.GaussianBlur(o, (0, 0), 2.2); o = cv2.addWeighted(o, 1.45, b, -0.45, 0)
    return o, (x0, y0, W / cw)

PANO = {}
def pano(name, yaw, pitch=0.0, vfov=96):
    if name not in PANO: PANO[name] = cv2.cvtColor(cv2.imread(T + 'pano/' + name + '.jpg'), cv2.COLOR_BGR2RGB)
    src = PANO[name]; sh, sw = src.shape[:2]
    f = (H / 2) / math.tan(math.radians(vfov / 2))
    xs = (np.arange(W) - W / 2 + .5) / f; ys = (np.arange(H) - H / 2 + .5) / f
    X, Y = np.meshgrid(xs, ys); Z = np.ones_like(X)
    cp, sp = math.cos(math.radians(pitch)), math.sin(math.radians(pitch))
    Y2 = Y * cp - Z * sp; Z2 = Y * sp + Z * cp
    lon = np.arctan2(X, Z2) + math.radians(yaw); lat = np.arctan2(-Y2, np.sqrt(X * X + Z2 * Z2))
    mx = ((lon / (2 * math.pi)) % 1.0) * sw; my = (0.5 - lat / math.pi) * sh
    return cv2.remap(src, mx.astype(np.float32), my.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)

def still(path, w=None):
    im = Image.open(path).convert('RGB')
    return np.array(im)

def kb(img, t, z0, z1, cx0, cx1, cy0=0.5, cy1=0.5):
    """Медленный наезд по картинке любого размера в вертикальный кадр."""
    h, w = img.shape[:2]; z = z0 + (z1 - z0) * ease(t); cx = cx0 + (cx1 - cx0) * ease(t); cy = cy0 + (cy1 - cy0) * ease(t)
    s = max(W / w, H / h) * z
    x0 = cx * w * s - W / 2; y0 = cy * h * s - H / 2
    x0 = min(max(x0, 0), w * s - W); y0 = min(max(y0, 0), h * s - H)
    M = np.array([[s, 0, -x0], [0, s, -y0]], np.float32)
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)

def grade(a, lift=0):
    return a

# ---------- данные квартир на фасаде ----------
src = open(T + 'tour2.js', encoding='utf8').read()
import re, json
APTS = json.loads(re.search(r'var APTS = (\[\[.*?\]\]);', src).group(1))
FLATS = json.loads(re.search(r'var FLATS = (\[\[.*?\]\]);', src).group(1).replace("'", '"'))

# ---------- сцены ----------
S = []  # (длительность, функция(t_local, i_local) -> RGBA PIL)
def scene(d):
    def deco(fn): S.append((d, fn)); return fn
    return deco

def toimg(arr): return Image.fromarray(arr).convert('RGBA')
def darken(img, top=0.0, bot=0.55):
    g = np.linspace(0, 1, H)[:, None]
    a = (np.clip((g - 0.45) / 0.55, 0, 1) * bot + np.clip((0.25 - g) / 0.25, 0, 1) * top)
    lay = np.zeros((H, W, 4), np.uint8); lay[..., 3] = (a * 255).astype(np.uint8).repeat(W, 1)
    img.alpha_composite(Image.fromarray(lay)); return img

C = {}
def get(key, fn):
    if key not in C: C[key] = fn()
    return C[key]

# 1. Крючок: облака, «Не покупайте квартиру…»
@scene(2.7)
def s1(t, i):
    fr = get('idle0', lambda: clip('idle0.mp4', 0.5, 2.7))
    o, _ = vcrop(fr[i], 0.5, 1.05 + 0.10 * t / 2.7, 0.5); img = darken(toimg(o), .3, .5)
    caption(img, ['Не покупайте', 'квартиру,'], t + 0.6, 1180, 96, '600')
    caption(img, ['пока не погуляете', 'по ней'], t - 0.75, 1410, 72, '500', accent='погуляете')
    return img

# 2. Спуск к дому
@scene(2.6)
def s2(t, i):
    fr = get('go1', lambda: clip('go1.mp4', 0, 2.6, 5.16 / 2.6))
    o, _ = vcrop(fr[i], 0.5, 1.0 + 0.08 * t / 2.6); img = darken(toimg(o), .25, .5)
    brand(img, ease(t / .4))
    caption(img, ['Этот дом ещё строится.'], t - 0.1, 1260, 66, '600')
    caption(img, ['А по нему уже можно', 'пройтись'], t - 0.75, 1360, 66, '400', accent='пройтись')
    return img

# 3. Двор 360
@scene(2.8)
def s3(t, i):
    img = darken(toimg(pano('y1', 200 + 40 * t / 2.8, 4, 92)), .25, .5)
    brand(img); chip(img, 'Двор · 360°', t - .1, 260)
    caption(img, ['Двор без машин'], t - 0.15, 1300, 84, '600', accent='без машин')
    caption(img, ['детская площадка и сад под окнами'], t - 0.5, 1410, 44, '400', stagger=0)
    return img

# 4. Полёт на крышу
@scene(2.0)
def s4(t, i):
    fr = get('go2', lambda: clip('go2.mp4', 0, 2.0, 2.0))
    o, _ = vcrop(fr[i], 0.55, 1.0); img = darken(toimg(o), .25, .45); brand(img)
    return img

# 5. Терраса: день → ночь
@scene(3.2)
def s5(t, i):
    d = get('idle2', lambda: clip('idle2.mp4', 0, 3.2)); n = get('n_idle2', lambda: clip('n_idle2.mp4', 0, 3.2))
    k = ease((t - 1.2) / 0.9)
    o1, _ = vcrop(d[i], 0.42, 1.0 + .06 * t / 3.2); o2, _ = vcrop(n[i], 0.42, 1.0 + .06 * t / 3.2)
    o = (o1 * (1 - k) + o2 * k).astype(np.uint8); img = darken(toimg(o), .25, .5); brand(img)
    # шторка-линия перехода
    if 0 < k < 1:
        d2 = ImageDraw.Draw(img); x = int(W * (1 - k)); d2.rectangle((x - 2, 0, x + 2, H), fill=(255, 220, 160, 200))
    caption(img, ['Терраса на крыше'], t - 0.1, 1260, 80, '600')
    caption(img, ['день и ночь — одним касанием'], t - 0.5, 1370, 46, '400', accent='одним касанием', stagger=0)
    return img

# 6. Перелёт к фасаду (кино → башня), ночь
@scene(2.6)
def s6(t, i):
    fr = get('n_go4', lambda: clip('n_go4.mp4', 0, 2.6, 5.04 / 2.6))
    o, _ = vcrop(fr[i], 0.5, 1.0); img = darken(toimg(o), .25, .4); brand(img)
    return img

# 7. Фасад: квартиры загораются, касание, карточка
@scene(4.4)
def s7(t, i):
    fr = get('n_idle4', lambda: clip('n_idle4.mp4', 0, 4.4, 5.04 / 4.4))
    cx = 0.40 + 0.12 * ease(t / 4.4)
    o, (x0, y0, s) = vcrop(fr[i], cx, 1.0, sharp=True); img = toimg(o)
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    rnd = random.Random(7); order = list(range(len(APTS))); rnd.shuffle(order)
    lit = int(len(APTS) * ease((t - 0.2) / 1.8))
    sel = [a for a in APTS if a[0] == 6 and a[1] == 6][0]
    for j in order[:lit]:
        fl, col, pts = APTS[j]
        if t > 2.3 and APTS[j] is not sel: continue
        P = [((float(p.split(',')[0]) - x0) * s, (float(p.split(',')[1]) - y0) * s) for p in pts.split()]
        n = FLATS[col][1]; c = {1: (90, 200, 255), 2: (255, 190, 80), 3: (180, 120, 255)}[n]
        a = 95 if APTS[j] is not sel or t < 2.3 else int(150 + 60 * math.sin(t * 8))
        d.polygon(P, fill=c + (a,), outline=c + (230,))
    img.alpha_composite(lay)
    # касание
    P = [((float(p.split(',')[0]) - x0) * s, (float(p.split(',')[1]) - y0) * s) for p in sel[2].split()]
    px = sum(p[0] for p in P) / len(P); py = sum(p[1] for p in P) / len(P)
    if 2.0 < t < 2.9:
        k = (t - 2.0) / 0.9; d = ImageDraw.Draw(img)
        r = 30 + 70 * k; d.ellipse((px - r, py - r, px + r, py + r), outline=(255, 255, 255, int(255 * (1 - k))), width=5)
        d.ellipse((px - 26, py - 26, px + 26, py + 26), fill=(255, 255, 255, int(200 * (1 - k * .6))))
    img = darken(img, .25, .55); brand(img)
    if t > 2.5:  # карточка квартиры
        p = eout((t - 2.5) / 0.4); lay = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        y = 1490 + (1 - p) * 60; a = int(255 * p)
        d.rounded_rectangle((90, y, W - 90, y + 250), radius=36, fill=(20, 20, 24, int(a * .82)), outline=(255, 255, 255, int(a * .25)), width=2)
        dtext(d, (140, y + 36), '2-комнатная · в башне', font('600', 46), (255, 255, 255, a))
        dtext(d, (140, y + 102), '86,56 м²  ·  7 этаж', font('400', 38), (220, 220, 220, a))
        d.rounded_rectangle((140, y + 166, 620, y + 222), radius=28, fill=ORANGE + (a,))
        dtext(d, (170, y + 174), 'Планировка и 360°', font('600', 34), (255, 255, 255, a))
        img.alpha_composite(lay)
    caption(img, ['Нажмите на окно —', 'откроется квартира'], t - 0.1, 1170 if t < 2.5 else 1110, 70, '600', accent='окно')
    return img

# 8. Планировка
@scene(2.6)
def s8(t, i):
    pl = get('plan', lambda: np.array(Image.new('RGB', (1, 1))))
    pim = get('plan2h', lambda: np.array(Image.open(T + 'm/plan-2h.webp').convert('RGB')))
    bg = Image.new('RGBA', (W, H), (246, 244, 239, 255))
    h, w = pim.shape[:2]; z = 1.0 + 0.9 * ease((t - 0.6) / 1.8)
    s = min((W - 80) / w, 1100 / h) * z
    cx, cy = 0.5 + 0.12 * ease((t - .6) / 1.8), 0.5
    M = np.array([[s, 0, W / 2 - cx * w * s], [0, s, 820 - cy * h * s]], np.float32)
    o = cv2.warpAffine(pim, M, (W, H), flags=cv2.INTER_AREA, borderValue=(246, 244, 239))
    img = toimg(o)
    d = ImageDraw.Draw(img); d.rectangle((0, 1380, W, H), fill=(246, 244, 239, 255))
    caption(img, ['Точная планировка'], t - 0.1, 1450, 78, '600', color=(25, 25, 28), accent='планировка')
    caption(img, ['каждой квартиры, с метражом'], t - 0.45, 1560, 46, '400', color=(60, 60, 64), stagger=0)
    f = font('500', 30); s2 = 'ГРАДОСФЕРА'; x = (W - tw(s2, f) - 72) / 2
    for ch in s2: dtext(d, (x, 150), ch, f, (30, 30, 34, 255)); x += tw(ch, f) + 8
    d.rectangle((W / 2 - 22, 196, W / 2 + 22, 199), fill=ORANGE + (255,))
    return img

# 9. Быстрые квартиры 360
APTL = [('k1a_living', '1-комнатная · 45,64 м²', 150), ('k1c_living', '1-комн. «Бордо» · 46,89 м²', 120), ('k2b_living', '2-комнатная · 68,5 м²', 170),
        ('k2e_studio', 'Евро-двушка · 52,06 м²', 140), ('k2h_living', '2-комн. в башне · 86,56 м²', 180), ('k3a_living', '3-комнатная · 104,44 м²', 160)]
@scene(6.0)
def s9(t, i):
    k = min(int(t / 1.0), 5); tl = t - k
    name, lab, yaw = APTL[k]
    img = darken(toimg(pano(name, yaw + 24 * tl, 2, 98 - 6 * tl)), .3, .5); brand(img)
    chip(img, lab, tl * 2.5, 260, 40)
    if tl < 0.08: img.alpha_composite(Image.new('RGBA', (W, H), (255, 255, 255, int(160 * (1 - tl / .08)))))
    caption(img, ['Каждая квартира —', 'прогулка 360°'], t - 0.1, 1240, 76, '600', accent='360°')
    caption(img, ['мебель, свет, вид из окна'], t - 0.9, 1440, 44, '400', stagger=0)
    return img

# 10. Этажи и паркинг
@scene(3.0)
def s10(t, i):
    if t < 1.5:
        fr = get('lroof', lambda: clip('l_roof.mp4', 2.2, 1.5, 1.0))
        o, _ = vcrop(fr[min(i, len(fr) - 1)], 0.5, 1.05 + .1 * t); img = toimg(o); lab = 'Лифт · на крышу'
    else:
        img = toimg(pano('p1', 90 + 30 * (t - 1.5) / 1.5, 0, 96)); lab = 'Подземный паркинг · 360°'
    img = darken(img, .3, .55); brand(img); chip(img, lab, (t % 1.5) * 2.5, 260)
    caption(img, ['Все этажи, паркинг', 'и лифт'], t - 0.1, 1280, 76, '600', accent='паркинг')
    return img

# 11. Телефон: значок программы → заставка
@scene(3.6)
def s11(t, i):
    nv = get('nv11', lambda: clip('n_idle4.mp4', 0, 3.6, 5.04 / 3.6))
    bgf = cv2.GaussianBlur(cv2.resize(vcrop(nv[i], 0.5, sharp=False)[0], (270, 480)), (0, 0), 8)
    img = toimg((cv2.resize(bgf, (W, H)) * 0.55).astype(np.uint8))
    pw, ph = 600, 1240; px, py = (W - pw) // 2, 330
    ph_l = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ph_l)
    d.rounded_rectangle((px - 18, py - 18, px + pw + 18, py + ph + 18), radius=96, fill=(12, 12, 14, 255), outline=(90, 90, 96, 255), width=3)
    scr = Image.fromarray(cv2.GaussianBlur(cv2.resize(vcrop(nv[i], 0.5, sharp=False)[0], (pw, ph), interpolation=cv2.INTER_AREA), (0, 0), 5)).convert('RGBA')
    sc = scr.copy(); ds = ImageDraw.Draw(sc)
    ds.text((pw / 2 - 40, 26), '9:41', font=font('600', 30)[1], fill=(255, 255, 255, 255))
    rnd = random.Random(3); cols = [(70, 130, 240), (60, 190, 120), (240, 90, 90), (250, 190, 60), (150, 100, 230), (60, 180, 220), (230, 120, 60), (120, 120, 130)]
    icon = get('icon', lambda: Image.open(T + 'm/icon-512.png').convert('RGBA').resize((118, 118), Image.LANCZOS))
    m = Image.new('L', (118, 118), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, 117, 117), radius=28, fill=255)
    pos = None
    for r in range(4):
        for c in range(4):
            x = 38 + c * 138; y = 120 + r * 168
            if (r, c) == (2, 1):
                pos = (x, y); continue
            ds.rounded_rectangle((x, y, x + 118, y + 118), radius=28, fill=cols[(r * 4 + c) % 8] + (230,))
    # значок НК появляется (установка)
    p = eout((t - 0.3) / 0.5)
    if p > 0:
        ic = icon.resize((max(1, int(118 * p)), max(1, int(118 * p)))); mm = m.resize(ic.size)
        sc.paste(ic, (pos[0] + (118 - ic.size[0]) // 2, pos[1] + (118 - ic.size[1]) // 2), mm)
        ds.text((pos[0] - 4, pos[1] + 124), 'Новый Кв…', font=font('500', 20)[0], fill=(255, 255, 255, int(255 * p)))
    # касание и открытие
    if 1.6 < t < 2.2:
        k = (t - 1.6) / .6; cx_, cy_ = pos[0] + 59, pos[1] + 59
        ds.ellipse((cx_ - 40 - 30 * k, cy_ - 40 - 30 * k, cx_ + 40 + 30 * k, cy_ + 40 + 30 * k), outline=(255, 255, 255, int(255 * (1 - k))), width=4)
    if t > 2.0:  # заставка программы, как в самом туре
        k = eout((t - 2.0) / 0.45)
        spl = Image.new('RGBA', (pw, ph), (14, 14, 17, 255)); dd = ImageDraw.Draw(spl)
        lg = get('logo', lambda: Image.open(T + 'm/logo.png').convert('RGBA').resize((330, 220), Image.LANCZOS))
        ls = 1 + 0.06 * ease((t - 2.0) / 1.6); lg2 = lg.resize((int(330 * ls), int(220 * ls)), Image.LANCZOS)
        spl.alpha_composite(lg2, ((pw - lg2.size[0]) // 2, 360 - (lg2.size[1] - 220) // 2))
        bw_ = int(260 * ease((t - 2.3) / 1.2)); dd.rounded_rectangle((pw / 2 - 130, 860, pw / 2 + 130, 866), radius=3, fill=(60, 60, 66, 255))
        if bw_ > 6: dd.rounded_rectangle((pw / 2 - 130, 860, pw / 2 - 130 + bw_, 866), radius=3, fill=ORANGE + (255,))
        f1 = font('600', 40); s_ = 'Новый Квартал'; dtext(dd, ((pw - tw(s_, f1)) / 2, 610), s_, f1, (255, 255, 255, 255))
        f2 = font('400', 26); s_ = '3D-тур по дому'; dtext(dd, ((pw - tw(s_, f2)) / 2, 666), s_, f2, (200, 200, 200, 255))
        dd.rounded_rectangle((pw / 2 - 130, 760, pw / 2 + 130, 830), radius=35, fill=ORANGE + (255,))
        f3 = font('600', 30); s_ = 'Войти'; dtext(dd, ((pw - tw(s_, f3)) / 2, 776), s_, f3, (255, 255, 255, 255))
        # подпись студии внизу заставки — как в настоящем туре
        vx, vy = pw / 2 - 64, ph - 92
        dd.rounded_rectangle((vx, vy, vx + 28, vy + 28), radius=7, fill=(255, 255, 255, 150))
        dd.line([(vx + 7, vy + 9), (vx + 12, vy + 20), (vx + 17, vy + 9)], fill=(17, 17, 17, 255), width=2)
        dtext(dd, (vx + 38, vy + 2), 'VIZKOD', font('500', 20), (255, 255, 255, 120))
        sz = (int(118 + (pw - 118) * k), int(118 + (ph - 118) * k))
        ox = int(pos[0] * (1 - k)); oy = int(pos[1] * (1 - k))
        sp2 = spl.resize(sz); mk = Image.new('L', sz, 0); ImageDraw.Draw(mk).rounded_rectangle((0, 0, sz[0] - 1, sz[1] - 1), radius=int(28 + 50 * k), fill=255)
        sc.paste(sp2, (ox, oy), mk)
    mk = Image.new('L', (pw, ph), 0); ImageDraw.Draw(mk).rounded_rectangle((0, 0, pw - 1, ph - 1), radius=80, fill=255)
    ph_l.paste(sc, (px, py), mk)
    d.rounded_rectangle((W / 2 - 80, py + 14, W / 2 + 80, py + 52), radius=19, fill=(0, 0, 0, 255))
    pp = eout(t / 0.5); off = int((1 - pp) * 120)
    img.alpha_composite(ph_l, (0, off))
    z = 1 + 0.07 * t / 3.6; zw, zh = int(W * z), int(H * z)
    img = img.resize((zw, zh), Image.BICUBIC).crop(((zw - W) // 2, (zh - H) // 2 - 20, (zw - W) // 2 + W, (zh - H) // 2 - 20 + H)); brand(img)
    caption(img, ['Ставится на телефон', 'как приложение'], t - 0.1, 1620, 64, '600', accent='как приложение')
    return img

# 12. Призыв
@scene(4.4)
def s12(t, i):
    fr = get('n_idle4c', lambda: clip('n_idle4.mp4', 0, 4.4, 5.04 / 4.4))
    o, _ = vcrop(fr[i], 0.5, 1.08 + 0.08 * t / 4.4); img = toimg(o)
    img.alpha_composite(Image.new('RGBA', (W, H), (8, 8, 12, int(150 * ease(t / .6)))))
    lg = get('logo', lambda: Image.open(T + 'm/logo.png').convert('RGBA').resize((330, 220), Image.LANCZOS)); p = eout((t - .1) / .5)
    l2 = lg.copy(); l2.putalpha(l2.getchannel('A').point(lambda v: int(v * p))); img.alpha_composite(l2, ((W - 330) // 2, 330 + int((1 - p) * 30)))
    caption(img, ['Хотите этот тур', 'себе в телефон?'], t - 0.3, 700, 78, '600')
    caption(img, ['Напишите в комментариях'], t - 1.0, 1000, 50, '400', stagger=0)
    # «ТУР» в оранжевой плашке, пульсирует
    p = eout((t - 1.4) / .4)
    if p > 0:
        sc = 1 + 0.05 * math.sin((t - 1.4) * 6) if t > 1.8 else p
        lay = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        bw, bh = 380 * sc, 150 * sc; x, y = (W - bw) / 2, 1110
        d.rounded_rectangle((x, y, x + bw, y + bh), radius=int(40 * sc), fill=ORANGE + (int(255 * min(p, 1)),))
        f = font('600', int(96 * sc)); s_ = 'ТУР'; dtext(d, ((W - tw(s_, f)) / 2, y + bh / 2 - 60 * sc), s_, f, (255, 255, 255, 255))
        img.alpha_composite(lay)
    caption(img, ['и мы пришлём ссылку'], t - 1.9, 1310, 50, '400', stagger=0)
    # стрелка вниз
    if t > 2.3:
        d = ImageDraw.Draw(img); yy = 1440 + 18 * math.sin((t - 2.3) * 7); a = int(255 * ease((t - 2.3) / .3))
        d.line([(W / 2 - 34, yy), (W / 2, yy + 34), (W / 2 + 34, yy)], fill=(255, 255, 255, a), width=7, joint='curve')
    f = font('400', 30); s_ = 'ЖК «Новый Квартал» · Пятигорск'; dtext(ImageDraw.Draw(img), ((W - tw(s_, f)) / 2, 1560), s_, f, (220, 220, 220, int(255 * ease((t - 2.5) / .4))))
    return img

# ---------- вывод ----------
total = sum(d for d, _ in S)
print('сцены:', len(S), 'длина', round(total, 2), 'с', file=sys.stderr)
if PREVIEW:
    # по 2 кадра со сцены: середина и 80%
    sheet = []
    for d, fn in S:
        for q in (0.35, 0.85):
            t = d * q; sheet.append(fn(t, int(t * FPS)).convert('RGB').resize((270, 480)))
    cols = 8; rows = math.ceil(len(sheet) / cols); im = Image.new('RGB', (cols * 270, rows * 480))
    for k, s_ in enumerate(sheet): im.paste(s_, ((k % cols) * 270, (k // cols) * 480))
    im.save(D + 'sheet.jpg', quality=85); sys.exit()

ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H), '-r', str(FPS), '-i', '-',
                       '-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-pix_fmt', 'yuv420p', '-profile:v', 'high', D + 'video.mp4'], stdin=subprocess.PIPE)
prev = None; n = 0
for k, (d, fn) in enumerate(S):
    N = int(round(d * FPS))
    for i in range(N):
        fr = np.array(fn(i / FPS, i).convert('RGB'))
        if prev is not None and i < 5:   # мягкий стык 5 кадров
            a = (i + 1) / 6; fr = (fr * a + prev * (1 - a)).astype(np.uint8)
        ff.stdin.write(fr.tobytes()); n += 1
    prev = fr
    C.clear() if k % 3 == 2 else None
    print('сцена', k + 1, 'готова', file=sys.stderr)
ff.stdin.close(); ff.wait(); print('кадров', n, file=sys.stderr)
