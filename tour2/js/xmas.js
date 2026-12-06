/* Новогоднее волшебство на первом кадре после «Войти» (облака, дом над облаками):
   золотая линия-огонёк облетает дом над облаками и взмывает вверх → там, как во сне, проявляется надпись →
   по небу спокойно пролетают сани Деда Мороза с оленями, за ними — искры. Всё нарисовано кодом (без картинок).
   Наружу: window.NKXmas = { play(root), stop(fast) }. Показ — один раз за заход; любое нажатие «дальше» — всё плавно гаснет. */
window.NKXmas = (function () {
  'use strict';
  var cv, ctx, txt, root, raf = 0, t0 = 0, on = false, W = 0, H = 0, dpr = 1, parts = [], ribbon = [], burst = false, endT = 0;
  // дом в кадре облаков (доли кадра 1920×1080)
  var BX = 0.497, BY = 0.47, BW = 0.1;
  function V(fx, fy) {                           // доли видео → пиксели экрана (видео растянуто как object-fit: cover)
    var s = Math.max(W / 1920, H / 1080), ox = (W - 1920 * s) / 2, oy = (H - 1080 * s) / 2;
    return [ox + fx * 1920 * s, oy + fy * 1080 * s];
  }
  function size() {
    dpr = Math.min(2, window.devicePixelRatio || 1); W = root.clientWidth; H = root.clientHeight;
    cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); cv.style.width = W + 'px'; cv.style.height = H + 'px';
  }
  function build(r) {
    root = r; cv = document.createElement('canvas'); cv.className = 'xm-cv'; ctx = cv.getContext('2d');
    txt = document.createElement('div'); txt.className = 'xm-t';

    var fl = r.querySelector('#fly'); r.insertBefore(cv, fl ? fl.nextSibling : r.firstChild); r.insertBefore(txt, cv.nextSibling);   // над видео, под кнопками
    window.addEventListener('resize', function () { if (on) size(); });
  }
  // ---------- путь огонька: полтора витка вокруг дома над облаками, потом — вверх, к надписи ----------
  var SP = 0.74;                                   // доля времени на витки
  function spiral(u) {                             // u 0…1 внутри витков
    var th = -Math.PI * 0.35 + u * Math.PI * 2 * 1.5, rx = 0.13 + 0.05 * u, ry = 0.05 + 0.012 * u;
    return { x: BX + rx * Math.cos(th), y: BY + 0.07 - 0.09 * u + ry * Math.sin(th), back: Math.sin(th) < -0.15 };
  }
  function bez(a, b, c, d, t) { var m = 1 - t; return m * m * m * a + 3 * m * m * t * b + 3 * m * t * t * c + t * t * t * d; }
  function path(u) {
    if (u <= SP) return spiral(u / SP);
    var e = spiral(1), e2 = spiral(0.985), tx = (e.x - e2.x) * 9, ty = (e.y - e2.y) * 9, t = (u - SP) / (1 - SP);
    t = t * t * (3 - 2 * t);
    return { x: bez(e.x, e.x + tx, 0.66, 0.5, t), y: bez(e.y, e.y + ty, 0.16, 0.235, t), back: false };
  }
  function emit(x, y, n, sp, life, big) {
    for (var i = 0; i < n; i++) {
      var a = Math.random() * Math.PI * 2, v = Math.random() * sp;
      parts.push({ x: x, y: y, vx: Math.cos(a) * v, vy: Math.sin(a) * v - sp * 0.15, l: 0, m: life * (0.5 + Math.random() * 0.8),
        r: (big ? 0.7 : 0.8) + Math.random() * (big ? 1.5 : 1.3), k: Math.random() * 6.28, w: Math.random() < (big ? 0.45 : 0.25) });
    }
  }
  function glow(x, y, r, a, sx) {               // sx — вытянуть по горизонтали (киношный блик объектива)
    ctx.save(); ctx.translate(x, y); if (sx) ctx.scale(sx, 1);
    var g = ctx.createRadialGradient(0, 0, 0, 0, 0, r);
    g.addColorStop(0, 'rgba(255,255,245,' + a + ')'); g.addColorStop(0.16, 'rgba(255,224,150,' + a * 0.9 + ')');
    g.addColorStop(0.45, 'rgba(255,150,40,' + a * 0.38 + ')'); g.addColorStop(1, 'rgba(255,130,30,0)');
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(0, 0, r, 0, 6.2832); ctx.fill(); ctx.restore();
  }
  // ---------- сани и олени (силуэты; смотрят вправо). Единица — условная, потом масштаб ----------
  var DEER = new Path2D('M22 27C28 20 52 19 65 21C69 17 72 12 75 9C76 6 80 5 83 6L90 9.5C91.5 11 90 12.8 87 12.8C83 13 80.5 14.5 78.5 18C76.5 23 74.5 27 71 30.5' +
    'L80 33.5L87 34L87.5 36.5L79 36.6L69 34L71.5 39L69.5 44L67 44L68.2 39L64 34.5C58 35.5 44 35.5 36 33.5' +
    'L28 38L16 41L14.6 38.6L25.5 35L29.5 31C27 32 22 32.5 18.5 30.6C20 29.5 21 28.2 22 27Z');
  var ANT = new Path2D('M79 6.5C77.5 1 75 -1.5 70.5 -3.5M76.6 1.4L73 0.6M75.2 -0.6L74.6 -4M80.8 6C81.6 0.5 84.5 -2 88.5 -4M83 -0.4L86.4 0M84.8 -1.8L85 -5.4');
  var SLEIGH = new Path2D('M2 26C4 18 6 13 12 12L20 16L44 16C47 11 52 10 56 13L55 18C53 22 50 25 46 27Z');
  var RUN = new Path2D('M-4 32C8 35.5 40 35.5 52 32C57 30.5 60 27 57.5 24.5M10 27L9 33M42 27L43 33');
  var SANTA = new Path2D('M24 16C23 9 27 5 32 5.5C37 6 39.5 10 38.5 16Z M28.5 6.5C28 1 33 -2.5 38 -1C40 0 41.5 2.5 42.5 4.5L40 5C38.5 3.6 37 2.8 35.4 3C35 5 33.6 6.2 32 6.4Z');
  var SACK = new Path2D('M12 13C9 8 11 3.5 15.5 3C20 2.6 22.5 7 21 13Z');
  function team(x, y, k, ang, tt, night) {        // x,y — полозья саней (экран), k — масштаб
    ctx.save(); ctx.translate(x, y); ctx.rotate(ang); ctx.scale(k, k);
    var col = night ? 'rgba(255,214,150,.95)' : 'rgba(52,34,24,.92)';
    ctx.shadowColor = night ? 'rgba(255,190,90,.9)' : 'rgba(255,200,120,.75)'; ctx.shadowBlur = (night ? 10 : 6) * k;
    ctx.fillStyle = col; ctx.strokeStyle = col; ctx.lineCap = 'round'; ctx.lineJoin = 'round';
    var pos = [[78, 0], [150, -2]], dy = [];
    // упряжь: от саней к каждой паре
    ctx.lineWidth = 0.9; ctx.beginPath();
    pos.forEach(function (p, i) { var b = Math.sin(tt * 5.2 + i * 1.3) * 2.2; dy.push(b); ctx.moveTo(i ? pos[i - 1][0] + 70 : 54, (i ? pos[i - 1][1] + dy[i - 1] + 14 : 16)); ctx.lineTo(p[0] + 64, p[1] + b + 16); });
    ctx.moveTo(36, 10); ctx.lineTo(pos[0][0] + 74, pos[0][1] + dy[0] + 12); ctx.stroke();
    pos.forEach(function (p, i) {
      [[-7, -5, 0.86, 0.78], [0, 0, 1, 1]].forEach(function (q) {   // дальний олень пары — чуть выше и прозрачнее
        ctx.save(); ctx.globalAlpha = q[3]; ctx.translate(p[0] + q[0], p[1] + q[1] + dy[i]); ctx.scale(q[2], q[2]);
        ctx.rotate(Math.sin(tt * 5.2 + i * 1.3 + 1.2) * 0.035);
        ctx.fill(DEER); ctx.lineWidth = 1.5; ctx.stroke(ANT); ctx.restore();
      });
    });
    ctx.fill(SACK); ctx.fill(SANTA); ctx.fill(SLEIGH); ctx.lineWidth = 2; ctx.stroke(RUN);
    // помпон шапки и фонарик на санях — тёплые огоньки
    ctx.shadowBlur = 0; ctx.restore();
    var lx = x + Math.cos(ang) * 57 * k - Math.sin(ang) * 22 * k, ly = y + Math.sin(ang) * 57 * k + Math.cos(ang) * 22 * k;
    glow(lx, ly, 14 * k / 0.6, 0.55 + 0.1 * Math.sin(tt * 9));
  }
  // ---------- кадр ----------
  var TR = [0.9, 6.6], SA = [0.8, 8.2], TX = [7.4, 13.8], END = 16.5;   // v133: сани сразу, вместе с огоньком (человек успевает увидеть), надпись — когда сани улетели
  function frame() {
    raf = requestAnimationFrame(frame);
    var t = (performance.now() - t0) / 1000, dt = 1 / 60;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, W, H);
    var fade = endT ? Math.max(0, 1 - (performance.now() - endT) / 500) : 1;
    if (fade <= 0 || t > END) { stop(true); return; }
    ctx.globalAlpha = fade;
    var night = !!window.NK_NIGHT, sc = Math.min(W, H * 1.6);
    // огонёк
    if (t > TR[0] && t < TR[1] + 0.05) {
      var u = Math.min(1, (t - TR[0]) / (TR[1] - TR[0])); u = u < 0.5 ? 2 * u * u : 1 - Math.pow(-2 * u + 2, 2) / 2; u = 0.12 * ((t - TR[0]) / (TR[1] - TR[0])) + 0.88 * u;
      var p = path(Math.min(1, u)), q = V(p.x, p.y), behind = p.back && Math.abs(p.x - BX) < BW * 0.75;
      ribbon.push({ x: q[0], y: q[1], a: behind ? 0.12 : 1, t: t });
      if (!behind) emit(q[0], q[1], 5, 26, 2.6, false);
      if (u >= 1 && !burst) { burst = true; emit(q[0], q[1], 260, 170, 3.4, true); if (window.NKSfx) NKSfx('xstar', 0.5); }
    }
    var ADD = night ? 'lighter' : 'source-over';   // днём облака светлые: свет «складывать» нельзя — растворится в белом
    ctx.globalCompositeOperation = ADD; ctx.lineCap = 'round';
    // лента-шлейф: последние ~1,1 с пути — янтарный ореол и горячая сердцевина
    ribbon = ribbon.filter(function (r) { return t - r.t < 1.1; });
    for (var pass = 0; pass < 2; pass++) for (var i = 1; i < ribbon.length; i++) {
      var a = ribbon[i - 1], b = ribbon[i], k = 1 - (t - b.t) / 1.1, al = k * Math.min(a.a, b.a);
      ctx.strokeStyle = pass ? 'rgba(255,248,225,' + (al * 0.9) + ')' : 'rgba(255,150,40,' + (al * al * 0.32) + ')';
      ctx.lineWidth = Math.max(0.6, sc * (pass ? 0.0028 : 0.012) * (0.25 + 0.75 * k));
      ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
    }
    if (ribbon.length && t < TR[1] + 0.05) { var hd = ribbon[ribbon.length - 1]; glow(hd.x, hd.y, sc * 0.06, 0.45 * hd.a, 3.2); glow(hd.x, hd.y, sc * 0.028, hd.a); }
    // сани
    if (t > SA[0] && t < SA[1]) {
      var s = (t - SA[0]) / (SA[1] - SA[0]), k2 = sc * 0.0014;
      var xx = -0.1 * W - 260 * k2 + s * (1.2 * W + 260 * k2), yy = V(0, 0.27)[1] - H * 0.09 * Math.sin(Math.PI * s), ang = -0.07 * Math.cos(Math.PI * s);
      ctx.globalCompositeOperation = ADD;
      if (Math.random() < 0.9) emit(xx + 4 * k2, yy + 30 * k2, 3, 14, 2.4, false);
      ctx.globalCompositeOperation = 'source-over'; team(xx, yy, k2, ang, t, night); ctx.globalCompositeOperation = ADD;
      if (!team.snd && s > 0.04) { team.snd = 1; if (window.NKSfx) NKSfx('xbells', 0.32); }
    }
    // искры
    for (i = parts.length - 1; i >= 0; i--) {
      var o = parts[i]; o.l += dt; if (o.l > o.m) { parts.splice(i, 1); continue; }
      o.vx *= 0.985; o.vy = o.vy * 0.985 + 9 * dt; o.x += o.vx * dt; o.y += o.vy * dt;
      var al = (1 - o.l / o.m) * (0.55 + 0.45 * Math.sin(t * 9 + o.k));
      ctx.fillStyle = o.w ? 'rgba(255,252,236,' + al + ')' : night ? 'rgba(255,' + (196 + (o.k * 9 | 0) % 50) + ',120,' + al + ')' : 'rgba(255,' + (150 + (o.k * 9 | 0) % 60) + ',40,' + al * 0.9 + ')';
      ctx.beginPath(); ctx.arc(o.x, o.y, o.r * (sc / 900), 0, 6.2832); ctx.fill();
    }
    ctx.globalCompositeOperation = 'source-over';
    if (t > TX[0] && !txt.classList.contains('on') && !endT) txt.classList.add('on');
    if (t > TX[1] && !txt.classList.contains('out')) txt.classList.add('out');
  }
  function words() {                               // надпись на языке тура (кнопка RU/EN) — собирается при каждом показе
    var en = window.NKLang === 'en', w = function (s) { return s.split(' ').map(function (x, i) { return '<span style="--i:' + i + '">' + x + '</span>'; }).join(' '); };
    var dec = new Date().getMonth() === 11;          // до 1 января — «с наступающим»
    txt.innerHTML = '<small>' + w(en ? (dec ? 'Happy holidays' : 'Happy New Year') : (dec ? 'С наступающим Новым годом' : 'С Новым годом')) + '</small><b>' + w(en ? 'Your new dream' : 'Ваша новая мечта') + '</b><em>' + w(en ? 'celebrate in your new home' : 'встречайте праздник в новом доме') + '</em>';
  }
  function comp(hide) { var h = document.getElementById('hud'); if (h) h.classList.toggle('xmc', hide); }   // компас не мешает надписи: на время поздравления плавно прячется
  function play(r) {
    if (on) return; if (!cv) build(r);
    on = true; parts = []; ribbon = []; burst = false; endT = 0; team.snd = 0; comp(true);
    words(); size(); cv.classList.add('on'); txt.classList.remove('on', 'out', 'fast');
    // и ниже кнопок «День/Ночь», звук, RU/EN, VR — раньше они закрывали «С наступающим Новым годом»
    var hb = 0; document.querySelectorAll('#hDN, #hVo, .lgb, .vrb').forEach(function (e) { var b = e.getBoundingClientRect(); if (b.width && b.bottom < H * 0.5) hb = Math.max(hb, b.bottom); });
    txt.style.top = Math.max(H * 0.13, hb + 10, V(0.5, 0.235)[1] - txt.offsetHeight * 0.55) + 'px';   // надпись там, куда прилетает огонёк, но ниже верхней панели
    t0 = performance.now(); cancelAnimationFrame(raf); raf = requestAnimationFrame(frame);
  }
  function stop(done) {                            // done — само закончилось; иначе — человек пошёл дальше: всё быстро гаснет
    if (!on) return;
    if (!done) { if (!endT) { endT = performance.now(); comp(false); txt.classList.add('fast', 'out'); cv.classList.remove('on'); } return; }
    on = false; comp(false); cancelAnimationFrame(raf); raf = 0; cv.classList.remove('on'); txt.classList.add('out');
    setTimeout(function () { if (!on) { ctx && ctx.clearRect(0, 0, cv.width, cv.height); txt.classList.remove('on', 'out', 'fast'); } }, 2600);
  }
  return { play: play, stop: function () { stop(false); } };
})();
