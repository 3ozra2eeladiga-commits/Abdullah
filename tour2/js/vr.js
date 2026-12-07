/* VR-режим тура: телефон в очках-коробке (экран на два глаза) или Quest/Pico (WebXR).
   Тур не переделывается: страница рисуется как обычно, а её вид каждый кадр копируется на «экран» в 3D.
   Видео дрона — большой изогнутый экран перед глазами (как в кинотеатре); панорамы 360° — голова ведёт камеру.
   Управление взглядом: точка в центре взгляда, 1,5 с на кнопке — нажатие (в Quest — ещё и курок пульта).
   Наружу: window.NKVR = { on(), off(), active() }. Нужен THREE (js/three.min.js). */
(function () {
  if (window.NKWeb || !window.THREE) return;
  var T = THREE, D2R = Math.PI / 180;
  var DWELL = 1500, PF = 80;                       // сколько смотреть на кнопку (мс); угол обзора по вертикали в коробке
  var on = false, xr = null, R = null, cv = null, scene, cam, eyeL, eyeR, flat, head, hp, M, mx, tex, raf = 0;
  var MW = 1440, MH = 810, sc = 1, mode = '', W0 = 0, H0 = 0;
  var qHead = new T.Quaternion(), qOff = new T.Quaternion(), eul = new T.Euler(), zee = new T.Vector3(0, 0, 1);
  var q0 = new T.Quaternion(), q1 = new T.Quaternion(-Math.sqrt(0.5), 0, 0, Math.sqrt(0.5)), ori = null, gotOri = false;
  var ray = new T.Raycaster(), fwd = new T.Vector3(), lastYaw = null;
  var tgt = null, tgtT = 0, cool = 0, gx = -1, gy = -1, wake = null, rng = document.createRange();
  var btn, ex, qb = null, tip, tipT = 0;
  var TXT = { ru: ['VR-очки', 'Выйти из VR', 'Смотрите на кнопку — через секунду она нажмётся'],
              en: ['VR headset', 'Exit VR', 'Look at a button — it clicks in a second'] };
  function tx(i) { return TXT[window.NKLang === 'en' ? 'en' : 'ru'][i]; }

  // ---------- кнопка «VR» рядом с RU/EN и кнопка выхода (её тоже нажимают взглядом) ----------
  var st = document.createElement('style');
  st.textContent =
    '.vrb{position:absolute;z-index:9;left:calc(max(14px,env(safe-area-inset-left)) + 316px);top:calc(clamp(24px,4.4vh,34px) + 16px);height:44px;padding:0 14px;border:0;border-radius:22px;cursor:pointer;color:#fff;font:600 14px/44px Onest,-apple-system,sans-serif;letter-spacing:.04em;background:rgba(20,22,28,.5);-webkit-backdrop-filter:blur(10px);backdrop-filter:blur(10px);box-shadow:inset 0 0 0 1px rgba(255,255,255,.18);opacity:0;pointer-events:none;transition:opacity .5s;display:flex;align-items:center;gap:7px}' +
    '.vrb svg{width:22px;height:22px}.hud.on ~ .vrb{opacity:1;pointer-events:auto}' +
    '@media (max-height:440px){.vrb{top:calc(clamp(24px,4.4vh,34px) + 10px);height:40px;line-height:40px;font-size:13px;left:calc(max(14px,env(safe-area-inset-left)) + 288px)}}' +
    '#vrC{position:fixed;inset:0;width:100%;height:100%;z-index:2147483000;background:#000;touch-action:none;display:none}html.vr #vrC{display:block}' +
    '#vrX,#vrT{position:fixed;left:50%;transform:translateX(-50%);z-index:60;display:none;color:#fff;font:600 15px/1 Onest,-apple-system,sans-serif;border-radius:999px;white-space:nowrap}' +
    '#vrX{top:14px;padding:13px 22px;border:0;background:rgba(20,22,28,.72);box-shadow:inset 0 0 0 1px rgba(255,255,255,.3)}' +
    '#vrT{bottom:18%;padding:12px 20px;background:rgba(20,22,28,.72);font-weight:500;transition:opacity .6s}' +
    '#vrQ{position:fixed;z-index:2147483001;left:max(10px,env(safe-area-inset-left));top:max(10px,env(safe-area-inset-top));width:44px;height:44px;border-radius:50%;border:0;background:rgba(255,255,255,.16);color:#fff;font:400 20px/44px -apple-system,sans-serif;display:none;cursor:pointer;-webkit-tap-highlight-color:transparent}html.vr:not(.vrx) #vrQ{display:block}' +
    'html.vr.vrp .pano-top{left:50%!important;right:auto!important;top:auto!important;bottom:9%!important;transform:translateX(-50%);flex-direction:column!important;align-items:center!important;justify-content:center;gap:8px!important;flex-wrap:nowrap!important}html.vr.vrp .pano-top>*{margin:0!important}html.vr.vrp .pano-title{display:none!important}html.vr.vrp .pano-nav,html.vr.vrp .pano-navi{flex-direction:column!important;align-items:stretch!important;border-radius:18px!important;max-width:none!important}html.vr.vrp .pano-nav em{display:none!important}html.vr.vrp .pano-nav button{border-left:0!important;border-top:1px solid rgba(255,255,255,.16);padding:10px 18px!important;justify-content:center}html.vr.vrp .pano-nav button:first-child{border-top:0}' +
    'html.vr.vrp .pano-dn{left:50%!important;right:auto!important;top:auto!important;bottom:auto!important;top:118px!important;transform:translateX(-50%)!important}' +
    'html.vr.vrp .pano-tr{left:50%!important;right:auto!important;top:64px!important;transform:translateX(-50%)}html.vr.vrp .pano-lb{bottom:auto;top:58%}' +
    'html.vr #vrX,html.vr #vrT{display:block}#vrT.off{opacity:0}html.vr .pano-gyro,html.vr .pano-hint{display:none!important}';
  document.head.appendChild(st);
  function mkBtn() {
    btn = document.createElement('button'); btn.className = 'vrb'; btn.type = 'button';
    btn.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><path d="M3 8.5C3 7.1 4.1 6 5.5 6h13C19.9 6 21 7.1 21 8.5v6c0 1.4-1.1 2.5-2.5 2.5h-3.2l-1.8-2.4a1.9 1.9 0 0 0-3 0L8.7 17H5.5C4.1 17 3 15.9 3 14.5z"/><circle cx="8" cy="11" r="1.6"/><circle cx="16" cy="11" r="1.6"/></svg><span>VR</span>';
    btn.setAttribute('aria-label', tx(0));
    btn.addEventListener('click', function (e) { e.stopPropagation(); start(); });
    var after = document.querySelector('.lgb') || document.getElementById('hVo');
    if (after && after.parentNode) after.parentNode.insertBefore(btn, after.nextSibling); else document.body.appendChild(btn);
    ex = document.createElement('button'); ex.id = 'vrX'; ex.type = 'button'; ex.textContent = '✕ ' + tx(1);
    ex.addEventListener('click', function (e) { e.stopPropagation(); stop(); });
    qb = document.createElement('button'); qb.id = 'vrQ'; qb.type = 'button'; qb.textContent = '✕'; qb.setAttribute('aria-label', tx(1));
    qb.addEventListener('click', function (e) { e.stopPropagation(); stop(); }); document.body.appendChild(qb);
    tip = document.createElement('div'); tip.id = 'vrT';
    document.body.appendChild(ex); document.body.appendChild(tip);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { setTimeout(mkBtn, 0); }); else setTimeout(mkBtn, 0);

  // ---------- 3D: камера, два глаза, изогнутый экран (видео) и экран у глаз (панорамы) ----------
  function build() {
    cv = document.createElement('canvas'); cv.id = 'vrC'; document.body.appendChild(cv);
    R = new T.WebGLRenderer({ canvas: cv, antialias: true });
    R.setPixelRatio(Math.min(2, window.devicePixelRatio || 1));
    if (R.outputEncoding !== undefined) R.outputEncoding = T.sRGBEncoding;
    scene = new T.Scene(); scene.background = new T.Color(0x0b0b0d);
    cam = new T.PerspectiveCamera(PF, 1, 0.05, 100); scene.add(cam);
    eyeL = new T.PerspectiveCamera(PF, 1, 0.05, 100); eyeR = eyeL.clone();
    M = document.createElement('canvas'); mx = M.getContext('2d');
    tex = new T.CanvasTexture(M); tex.minFilter = T.LinearFilter; tex.generateMipmaps = false;
    if (tex.encoding !== undefined) tex.encoding = T.sRGBEncoding;
    var mat = new T.MeshBasicMaterial({ map: tex, toneMapped: false });
    flat = new T.Mesh(new T.BufferGeometry(), mat); scene.add(flat);
    hp = new T.Mesh(new T.PlaneGeometry(1, 1), mat); head = new T.Group(); head.add(hp); scene.add(head);
    cv.addEventListener('click', tap);
    if (navigator.xr) {
      [0, 1].forEach(function (i) { var c = R.xr.getController(i); c.addEventListener('select', function () { if (tgt) fire(tgt); }); scene.add(c); });
    }
  }
  function screens() {                              // размеры под пропорции экрана телефона
    W0 = innerWidth; H0 = innerHeight; var a = W0 / H0;
    MW = Math.round(Math.min(1600, Math.max(1100, W0 * 1.6))); MH = Math.round(MW / a); sc = MW / W0;
    M.width = MW; M.height = MH; tex.dispose();
    var Rr = 3, ang = 100 * D2R, w = Rr * ang, h = w / a, g = new T.PlaneGeometry(w, h, 64, 1), p = g.attributes.position;
    for (var i = 0; i < p.count; i++) { var t = p.getX(i) / Rr; p.setXYZ(i, Rr * Math.sin(t), p.getY(i), -Rr * Math.cos(t)); }
    g.computeBoundingSphere(); flat.geometry.dispose(); flat.geometry = g;
    var vf = (xr ? 90 : PF) * D2R, d = 2, ph = 2 * d * Math.tan(vf / 2); hp.scale.set(ph * a, ph, 1); hp.position.set(0, 0, -d);
  }
  function size() {
    if (!R) return; R.setSize(innerWidth, innerHeight, false);
    eyeL.aspect = eyeR.aspect = innerWidth / 2 / innerHeight; eyeL.updateProjectionMatrix(); eyeR.updateProjectionMatrix();
    if (innerWidth !== W0 || innerHeight !== H0) screens();
  }

  // ---------- голова: гироскоп телефона (или шлем в WebXR) ----------
  function onOri(e) { if (e.alpha == null) return; ori = e; gotOri = true; }
  function oriQ(q) {
    var ang = (screen.orientation && typeof screen.orientation.angle === 'number') ? screen.orientation.angle : (window.orientation || 0);
    eul.set(ori.beta * D2R, ori.alpha * D2R, -ori.gamma * D2R, 'YXZ'); q.setFromEuler(eul); q.multiply(q1); q.multiply(q0.setFromAxisAngle(zee, -ang * D2R));
  }
  var dbg = { y: 0, p: 0 };                          // без гироскопа (компьютер, проверка): поворот задаётся вручную
  function headQ() {
    if (xr) return cam.quaternion;
    if (gotOri) oriQ(qHead); else qHead.setFromEuler(eul.set(dbg.p, dbg.y, 0, 'YXZ'));
    return qHead;
  }
  var p0 = 0;
  function recenter() {                              // экран — прямо перед взглядом: и по сторонам, и по наклону (телефон в руке смотрит чуть вниз)
    eul.setFromQuaternion(cam.quaternion, 'YXZ'); p0 = Math.max(-0.8, Math.min(0.8, eul.x));
    flat.rotation.order = 'YXZ'; flat.rotation.set(p0, eul.y, 0); flat.updateMatrixWorld();
  }

  // ---------- копия страницы в картинку экрана ----------
  function rr(x, y, w, h, r) { r = Math.max(0, Math.min(r, w / 2, h / 2)); mx.beginPath(); mx.moveTo(x + r, y); mx.arcTo(x + w, y, x + w, y + h, r); mx.arcTo(x + w, y + h, x, y + h, r); mx.arcTo(x, y + h, x, y, r); mx.arcTo(x, y, x + w, y, r); mx.closePath(); }
  function vis(c) { return c && c !== 'transparent' && !/rgba\([^)]*,\s*0\)$/.test(c); }
  function rad(cs, r) { var v = cs.borderTopLeftRadius; return v.indexOf('%') > 0 ? parseFloat(v) / 100 * Math.min(r.width, r.height) : parseFloat(v) || 0; }
  function fit(img, r, f, iw, ih) {
    if (!iw || !ih || r.width < 1 || r.height < 1) return;
    if (f === 'cover' || f === 'contain') {
      var k = f === 'cover' ? Math.max(r.width / iw, r.height / ih) : Math.min(r.width / iw, r.height / ih), w = iw * k, h = ih * k;
      if (f === 'cover') { var sw = r.width / k, sh = r.height / k; mx.drawImage(img, (iw - sw) / 2, (ih - sh) / 2, sw, sh, r.left, r.top, r.width, r.height); }
      else mx.drawImage(img, r.left + (r.width - w) / 2, r.top + (r.height - h) / 2, w, h);
    } else mx.drawImage(img, r.left, r.top, r.width, r.height);
  }
  function text(n, cs, a) {
    var t = n.data.replace(/\s+/g, ' ').trim(); if (!t) return;
    rng.selectNodeContents(n); var rs = rng.getClientRects(); if (!rs.length) return;
    if (cs.textTransform === 'uppercase') t = t.toUpperCase();
    mx.globalAlpha = a; mx.fillStyle = cs.color; mx.font = cs.fontStyle + ' ' + cs.fontWeight + ' ' + cs.fontSize + ' ' + cs.fontFamily;
    if ('letterSpacing' in mx) mx.letterSpacing = cs.letterSpacing === 'normal' ? '0px' : cs.letterSpacing;
    mx.textBaseline = 'middle';
    if (rs.length === 1) { mx.fillText(t, rs[0].left, rs[0].top + rs[0].height / 2); return; }
    var w = t.split(' '), i = 0;
    for (var k = 0; k < rs.length && i < w.length; k++) {
      var line = w[i++]; while (i < w.length && mx.measureText(line + ' ' + w[i]).width <= rs[k].width + 2) line += ' ' + w[i++];
      if (k === rs.length - 1) while (i < w.length) line += ' ' + w[i++];
      mx.fillText(line, rs[k].left, rs[k].top + rs[k].height / 2);
    }
  }
  function svg(s, a) {
    [].forEach.call(s.querySelectorAll('polygon,polyline,path,circle,ellipse,rect,line'), function (e) {
      var c = getComputedStyle(e); if (c.display === 'none' || c.visibility === 'hidden') return;
      var o = a * (parseFloat(c.opacity) || 0); if (o < 0.02) return;
      var m = e.getScreenCTM(); if (!m) return;
      var p = new Path2D(), tg = e.tagName.toLowerCase(), A = function (k) { return parseFloat(e.getAttribute(k)) || 0; };
      if (tg === 'path') p = new Path2D(e.getAttribute('d') || '');
      else if (tg === 'polygon' || tg === 'polyline') { var pt = (e.getAttribute('points') || '').trim().split(/[\s,]+/).map(Number); for (var i = 0; i + 1 < pt.length; i += 2) p[i ? 'lineTo' : 'moveTo'](pt[i], pt[i + 1]); if (tg === 'polygon') p.closePath(); }
      else if (tg === 'circle') p.arc(A('cx'), A('cy'), A('r'), 0, 7);
      else if (tg === 'ellipse') p.ellipse(A('cx'), A('cy'), A('rx'), A('ry'), 0, 0, 7);
      else if (tg === 'rect') p.rect(A('x'), A('y'), A('width'), A('height'));
      else { p.moveTo(A('x1'), A('y1')); p.lineTo(A('x2'), A('y2')); }
      mx.setTransform(sc * m.a, sc * m.b, sc * m.c, sc * m.d, sc * m.e, sc * m.f);
      if (vis(c.fill) && c.fill !== 'none' && c.fill.indexOf('url') < 0) { mx.globalAlpha = o * (parseFloat(c.fillOpacity) || 0); mx.fillStyle = c.fill; mx.fill(p, c.fillRule === 'evenodd' ? 'evenodd' : 'nonzero'); }
      if (vis(c.stroke) && c.stroke !== 'none' && c.stroke.indexOf('url') < 0) {
        var lw = parseFloat(c.strokeWidth) || 1; if (c.vectorEffect === 'non-scaling-stroke') lw /= Math.sqrt(Math.abs(m.a * m.d - m.b * m.c)) || 1;
        mx.globalAlpha = o * (parseFloat(c.strokeOpacity) || 0); mx.strokeStyle = c.stroke; mx.lineWidth = lw; mx.lineJoin = 'round'; mx.stroke(p);
      }
    });
    mx.setTransform(sc, 0, 0, sc, 0, 0);
  }
  // слои как в браузере: элемент с position и z-index — свой «слой», рисуется целиком по порядку z (выше — позже)
  function own(e, cs, a) {                            // фон, рамка и картинка самого элемента
    if (cs.visibility === 'hidden') return;
    var tg = e.tagName, r = e.getBoundingClientRect();
    if (!(r.width > 0 && r.height > 0 && r.right > 0 && r.bottom > 0 && r.left < W0 && r.top < H0)) return;
    if (vis(cs.backgroundColor)) { mx.globalAlpha = a; mx.fillStyle = cs.backgroundColor; rr(r.left, r.top, r.width, r.height, rad(cs, r)); mx.fill(); }
    var bi = cs.backgroundImage;                      // линейный градиент фона (бордовые кнопки и т.п.) — без него белый текст пропадает на светлом
    if (bi && bi.indexOf('linear-gradient(') === 0 && (cs.webkitBackgroundClip || cs.backgroundClip) !== 'text') { var g = grad(bi, r); if (g) { mx.globalAlpha = a; mx.fillStyle = g; rr(r.left, r.top, r.width, r.height, rad(cs, r)); mx.fill(); } }
    var bw = parseFloat(cs.borderTopWidth); if (bw > 0 && vis(cs.borderTopColor) && cs.borderTopStyle !== 'none') { mx.globalAlpha = a; mx.strokeStyle = cs.borderTopColor; mx.lineWidth = bw; rr(r.left + bw / 2, r.top + bw / 2, r.width - bw, r.height - bw, rad(cs, r)); mx.stroke(); }
    mx.globalAlpha = a;
    try {
      if (tg === 'VIDEO') { if (e.readyState >= 2) fit(e, r, cs.objectFit, e.videoWidth, e.videoHeight); }
      else if (tg === 'CANVAS') fit(e, r, 'fill', e.width, e.height);
      else if (tg === 'IMG') { if (e.complete && e.naturalWidth) fit(e, r, cs.objectFit, e.naturalWidth, e.naturalHeight); }
      else if (tg === 'svg') svg(e, a);
    } catch (x) {}
  }
  function grad(bi, r) {
    try {
      var m = bi.match(/^linear-gradient\((.*)\)$/); if (!m) return null;
      var ang = 180, body = m[1], d = body.match(/^\s*(-?[\d.]+)deg\s*,/), k = body.match(/^\s*to ([a-z ]+),/);
      if (d) ang = +d[1]; else if (k) ang = { top: 0, right: 90, bottom: 180, left: 270 }[k[1].trim().split(' ')[0]] || 180;
      var st = [], re = /(rgba?\([^)]*\)|transparent)\s*([\d.]+%)?/g, x;
      while ((x = re.exec(body))) st.push([x[1] === 'transparent' ? 'rgba(0,0,0,0)' : x[1], x[2] ? parseFloat(x[2]) / 100 : null]);
      if (st.length < 2) return null;
      var t = ang * D2R, dx = Math.sin(t), dy = -Math.cos(t), L = Math.abs(r.width / 2 * dx) + Math.abs(r.height / 2 * dy), cx = r.left + r.width / 2, cy = r.top + r.height / 2;
      var g = mx.createLinearGradient(cx - dx * L, cy - dy * L, cx + dx * L, cy + dy * L);
      st.forEach(function (s, i) { g.addColorStop(Math.max(0, Math.min(1, s[1] != null ? s[1] : i / (st.length - 1))), s[0]); });
      return g;
    } catch (e) { return null; }
  }
  var LEAF = { VIDEO: 1, CANVAS: 1, IMG: 1, svg: 1, SCRIPT: 1, STYLE: 1 };
  function kids(e, cs, a, list) {
    if (LEAF[e.tagName]) return;
    for (var n = e.firstChild; n; n = n.nextSibling) {
      if (n.nodeType === 3) { if (cs.visibility !== 'hidden' && n.data.trim()) list.push([0, text, n, cs, a]); continue; }
      if (n.nodeType !== 1 || n === cv || n === btn || n === qb) continue;
      var c = getComputedStyle(n); if (c.display === 'none') continue;
      var b = a * parseFloat(c.opacity); if (b < 0.02) continue;
      if (c.position !== 'static' && c.zIndex !== 'auto') list.push([+c.zIndex || 0, layer, n, c, b]);
      else { list.push([0, own, n, c, b]); kids(n, c, b, list); }
    }
  }
  function layer(e, cs, a) {
    var list = []; own(e, cs, a); kids(e, cs, a, list);
    list.forEach(function (x, i) { x.push(i); });
    list.sort(function (x, y) { return x[0] - y[0] || x[5] - y[5]; });
    for (var i = 0; i < list.length; i++) list[i][1](list[i][2], list[i][3], list[i][4]);
  }
  function paint() {
    mx.setTransform(1, 0, 0, 1, 0, 0); mx.globalAlpha = 1; mx.fillStyle = '#000'; mx.fillRect(0, 0, MW, MH);
    mx.setTransform(sc, 0, 0, sc, 0, 0);
    layer(document.body, getComputedStyle(document.body), 1);
    if (tgt) {                                        // кнопка под взглядом — светлая рамка
      var r = tgt.getBoundingClientRect(); mx.globalAlpha = 0.95; mx.strokeStyle = '#fff'; mx.lineWidth = 2.5;
      rr(r.left - 4, r.top - 4, r.width + 8, r.height + 8, Math.min(22, r.height / 2 + 4)); mx.stroke();
    }
    if (gx >= 0) {                                    // точка взгляда и кольцо, которое заполняется
      mx.globalAlpha = 1; mx.fillStyle = '#fff'; mx.strokeStyle = 'rgba(0,0,0,.45)'; mx.lineWidth = 2;
      mx.beginPath(); mx.arc(gx, gy, 5, 0, 7); mx.fill(); mx.stroke();
      if (tgt) {
        var k = Math.max(0, Math.min(1, (performance.now() - tgtT) / hold(tgt)));
        mx.lineWidth = 4; mx.strokeStyle = 'rgba(255,255,255,.3)'; mx.beginPath(); mx.arc(gx, gy, 16, 0, 7); mx.stroke();
        mx.strokeStyle = '#fff'; mx.beginPath(); mx.arc(gx, gy, 16, -Math.PI / 2, -Math.PI / 2 + k * 2 * Math.PI); mx.stroke();
      }
    }
    tex.needsUpdate = true;
  }

  // касание экрана пальцем: нажимаем то, что под пальцем (луч из того «глаза», куда коснулись); не попал — то, на что смотрит точка
  // (кнопка на очках-коробке тоже касается экрана)
  var tv = new T.Vector2();
  function tap(ev) {
    ev.preventDefault(); if (!on || xr) return;
    var w = innerWidth, h = innerHeight, left = ev.clientX < w / 2, eye = left ? eyeL : eyeR;
    tv.set(((ev.clientX - (left ? 0 : w / 2)) / (w / 2)) * 2 - 1, -(ev.clientY / h) * 2 + 1);
    ray.setFromCamera(tv, eye);
    var hit = ray.intersectObject(flat.visible ? flat : hp)[0], e = null, x = -1, y = -1;
    if (hit && hit.uv) { x = hit.uv.x * W0; y = (1 - hit.uv.y) * H0; e = near(x, y, null, 26); }
    if (e) { gx = x; gy = y; fire(e); } else if (tgt) fire(tgt);
  }

  // ---------- взгляд → кнопка ----------
  var CLK = 'button,a[href],[role=button],polygon,label,summary';
  function pick(x, y) {
    if (x < 0 || y < 0 || x > W0 || y > H0) return null;
    var l = document.elementsFromPoint(x, y);
    for (var i = 0; i < l.length; i++) {
      var e = l[i]; if (e === cv || e === qb || e === document.documentElement || e === document.body) continue;
      var c = e.closest(CLK); if (c && c !== btn) return c;
      if (getComputedStyle(e).pointerEvents !== 'none') return null;     // первым под взглядом стоит не кнопка
    }
    return null;
  }
  function near(x, y, want, R) {                      // кнопку ловим, даже если точка чуть рядом (два кольца вокруг точки)
    R = R || 22; var e = pick(x, y); if (e && (!want || e === want)) return e;
    for (var j = 1; j <= 2; j++) for (var k = 0; k < 8; k++) { var a = k * Math.PI / 4 + j * 0.39; e = pick(x + R * j / 2 * Math.cos(a), y + R * j / 2 * Math.sin(a)); if (e && (!want || e === want)) return e; }
    return null;
  }
  var done = null;
  function hold(e) { return e === ex ? DWELL + 1200 : e.tagName === 'polygon' ? DWELL + 700 : DWELL; }   // выход из VR и квартиры на фасаде — смотреть дольше, чтобы не сработало случайно
  function fire(e) {
    done = e; tgt = null; cool = performance.now() + 900;
    var r = e.getBoundingClientRect(), o = { bubbles: true, cancelable: true, view: window, clientX: gx >= 0 ? gx : r.left + r.width / 2, clientY: gx >= 0 ? gy : r.top + r.height / 2 };
    e.dispatchEvent(new MouseEvent('click', o));
  }
  function gaze() {
    var pano = window.NKPano && NKPano.isOn && NKPano.isOn(), m = pano ? 'p' : 'f';
    if (m !== mode) { mode = m; recenter(); document.documentElement.classList.toggle('vrp', pano); if (window.NKPano && NKPano.vr) NKPano.vr(pano ? look : null, xr ? 90 : PF); }
    flat.visible = !pano; hp.visible = pano;
    fwd.set(0, 0, -1).applyQuaternion(cam.quaternion); ray.set(cam.position, fwd);
    {
      var h = ray.intersectObject(pano ? hp : flat)[0];
      if (h && h.uv) { gx = h.uv.x * W0; gy = (1 - h.uv.y) * H0; } else gx = gy = -1;
    }
    var now = performance.now(), e = null;
    if (gx >= 0 && now > cool) {
      if (tgt && tgt.isConnected && near(gx, gy, tgt, 34)) e = tgt;     // «прилипла» — держится, пока взгляд рядом
      if (!e) e = near(gx, gy, null, 22);
    }
    if (e && e === done) e = null; else if (gx >= 0 && now > cool) done = null;   // уже нажатую кнопку второй раз не жмём, пока взгляд не уйдёт
    if (e !== tgt) { tgt = e; tgtT = now; } else if (e && now - tgtT >= hold(e)) fire(e);   // квартиры на фасаде — чуть дольше, чтобы не открывались случайно
  }
  var look = { dy: 0, p: 0 };
  function headPano() {                               // поворот головы → камера панорамы (по горизонтали — приращение)
    eul.setFromQuaternion(cam.quaternion, 'YXZ');
    if (lastYaw !== null) { var d = eul.y - lastYaw; if (d > Math.PI) d -= 2 * Math.PI; if (d < -Math.PI) d += 2 * Math.PI; look.dy += d; }
    lastYaw = eul.y; look.p = eul.x - p0;
  }

  // экран панорамы: по сторонам идёт за головой всегда, по наклону — только в пределах снимка;
  // посмотрели ниже/выше — экран стоит, а точка едет к кнопкам внизу/вверху (Назад, Фасад, День/Ночь, Выйти)
  function placeHead() {
    eul.setFromQuaternion(cam.quaternion, 'YXZ');
    var L = window.NKPano && NKPano.lim ? NKPano.lim() : [0, 0], pp = p0 + Math.max(L[0], Math.min(L[1], eul.x - p0));
    head.position.copy(cam.position); head.rotation.order = 'YXZ'; head.rotation.set(pp, eul.y, 0); head.updateMatrixWorld();
  }

  // ---------- кадр ----------
  var fresh = true, rafQ = [], rafN = 1, nativeRAF = window.requestAnimationFrame, nativeCAF = window.cancelAnimationFrame;
  function frame() {
    if (!on) return;
    if (!xr) { var hq = headQ(); if (fresh) { cam.quaternion.copy(hq); fresh = false; } else cam.quaternion.slerp(hq, 0.35); cam.updateMatrixWorld(); }   // сглаживание дрожи руки
    headPano(); placeHead(); gaze();
    if (window.NKPano && NKPano.frame && mode === 'p') NKPano.frame();
    paint();
    placeHead();
    if (xr) { R.render(scene, cam); return; }
    var w = innerWidth, h = innerHeight; R.setScissorTest(true);
    [[eyeL, -0.032, 0], [eyeR, 0.032, w / 2]].forEach(function (e) {
      e[0].quaternion.copy(cam.quaternion); e[0].position.set(e[1], 0, 0).applyQuaternion(cam.quaternion); e[0].updateMatrixWorld();
      R.setViewport(e[2], 0, w / 2, h); R.setScissor(e[2], 0, w / 2, h); R.render(scene, e[0]);
    });
    R.setScissorTest(false);
  }
  function loop() { raf = nativeRAF.call(window, loop); frame(); }
  function xrLoop(t) {                                // в шлеме обычные кадры страницы стоят — крутим их сами
    var q = rafQ; rafQ = []; q.forEach(function (c) { try { c[1](t); } catch (e) {} });
    frame();
  }
  function patchRAF(p) {
    if (p) { window.requestAnimationFrame = function (f) { var id = rafN++; rafQ.push([id, f]); return id; }; window.cancelAnimationFrame = function (id) { rafQ = rafQ.filter(function (c) { return c[0] !== id; }); }; }
    else { window.requestAnimationFrame = nativeRAF; window.cancelAnimationFrame = nativeCAF; var q = rafQ; rafQ = []; q.forEach(function (c) { nativeRAF.call(window, c[1]); }); }
  }

  // ---------- вкл / выкл ----------
  function begin() {
    if (!R) build();
    on = true; fresh = true; mode = ''; lastYaw = null; tgt = null; cool = performance.now() + 3000;
    document.documentElement.classList.add('vr'); ex.textContent = '✕ ' + tx(1);
    tip.textContent = tx(2); tip.classList.remove('off'); clearTimeout(tipT); tipT = setTimeout(function () { tip.classList.add('off'); }, 6000);
    W0 = H0 = 0; size(); recenter();
    try { navigator.wakeLock.request('screen').then(function (l) { wake = l; }).catch(function () {}); } catch (e) {}
  }
  function start() {
    if (on) return;
    // настоящие VR-очки (Quest, Pico) — режим WebXR; телефон — свой режим на два глаза (предсказуемо на iPhone и Android)
    if (navigator.xr && navigator.xr.isSessionSupported && /OculusBrowser|Quest|Pico|Wolvic|VR/i.test(navigator.userAgent)) {
      navigator.xr.isSessionSupported('immersive-vr').then(function (ok) { if (ok) startXR(); else startPhone(); }).catch(startPhone);
      return;
    }
    startPhone();
  }
  function startPhone() {
    var go = function () { addEventListener('deviceorientation', onOri); begin(); nativeCAF.call(window, raf); raf = nativeRAF.call(window, loop); };
    var de = document.documentElement;
    try { if (de.requestFullscreen && !document.fullscreenElement) de.requestFullscreen().then(function () { try { screen.orientation.lock('landscape').catch(function () {}); } catch (e) {} }).catch(function () {}); } catch (e) {}
    if (window.DeviceOrientationEvent && DeviceOrientationEvent.requestPermission) DeviceOrientationEvent.requestPermission().then(go).catch(go);
    else go();
  }
  function startXR() {
    navigator.xr.requestSession('immersive-vr', { optionalFeatures: ['local-floor'] }).then(function (s) {
      if (!R) build();
      xr = s; document.documentElement.classList.add('vrx'); R.xr.enabled = true; R.xr.setReferenceSpaceType('local');
      begin(); patchRAF(true);
      s.addEventListener('end', function () { xr = null; stop(); });
      R.xr.setSession(s).then(function () { R.setAnimationLoop(xrLoop); });
    }).catch(startPhone);
  }
  function stop() {
    if (!on) return;
    on = false; nativeCAF.call(window, raf); removeEventListener('deviceorientation', onOri);
    if (xr) { var s = xr; xr = null; try { s.end(); } catch (e) {} }
    if (R) { R.setAnimationLoop(null); R.xr.enabled = false; }
    patchRAF(false);
    if (window.NKPano && NKPano.vr) NKPano.vr(null);
    document.documentElement.classList.remove('vr', 'vrx', 'vrp'); tgt = null; mode = '';
    try { if (document.fullscreenElement && document.exitFullscreen) document.exitFullscreen(); } catch (e) {}
    if (wake) { try { wake.release(); } catch (e) {} wake = null; }
  }
  addEventListener('resize', function () { if (!on) return; if (!xr && innerHeight > innerWidth * 1.05) { stop(); return; } size(); });   // телефон поставили вертикально — выходим из VR
  document.addEventListener('visibilitychange', function () { if (on && document.visibilityState === 'hidden') stop(); });   // свернули программу — тур начнётся заново, VR выключаем
  document.addEventListener('fullscreenchange', function () { if (on && !xr && !document.fullscreenElement && fsWas) stop(); fsWas = !!document.fullscreenElement; });
  var fsWas = false;
  window.NKVR = { on: start, off: stop, active: function () { return on; }, _look: function (y, p) { dbg.y = y; dbg.p = p; fresh = true; }, _near: function (x, y) { var e = near(x, y, null, 22); return e && (e.textContent || e.tagName).trim().slice(0, 40); }, _m: function () { return M.toDataURL('image/jpeg', 0.7); }, _state: function () { return { mode: mode, gx: gx, gy: gy, tgt: tgt && (tgt.textContent || tgt.tagName).trim().slice(0, 40) }; } };
})();
