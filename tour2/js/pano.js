/* Панорамы 360° (круговые, кадр 4:1 на внутренней стороне цилиндра): паркинг, моё место, лифт.
   Смотреть: пальцем / мышью, или «Поворачивать телефоном». На панораме — подписи-точки (как в 3D-модели):
   инфо-точка показывает пояснение, точка-переход ведёт в другую панораму.
   Наружу: window.NKPano = { open(id, { root, onBack }), close() }. Нужен THREE (js/three.min.js). */
window.NKPano = (function () {
  'use strict';
  var BASE = (document.currentScript && document.currentScript.src || '').replace(/js\/pano\.js.*$/, '');
  // f — место по ширине кадра (0…1, слева направо), v — по высоте (0 верх … 1 низ)
  var SCENES = {
    park: { img: 'pano/p1.jpg?v=1', t: 'Подземный паркинг', start: 0.69, spots: [
      { f: 0.69, v: 0.50, t: 'Лифт на этаж', go: 'lift' },
      { f: 0.255, v: 0.36, t: 'Ваше место 27', go: 'spot' },
      { f: 0.126, v: 0.50, t: 'Зарядка', d: 'Зарядные станции для электромобилей у мест' },
      { f: 0.58, v: 0.66, t: 'Проезд', d: 'Широкий проезд, разметка, светлый пол' },
      { f: 0.03, v: 0.30, t: 'Свет', d: 'Яркие линейные светильники по всему паркингу' }
    ] },
    spot: { img: 'pano/p2.jpg?v=1', t: 'Ваше место', start: 0.45, spots: [
      { f: 0.377, v: 0.30, t: 'Место 27', d: 'Своё машино-место у колонны — широкое, с разметкой' },
      { f: 0.517, v: 0.50, t: 'Своя зарядка', d: 'Зарядная станция для электромобиля прямо у места' },
      { f: 0.79, v: 0.47, t: 'Лифт на этаж', go: 'lift' }
    ] },
    lift: { img: 'pano/p3.jpg?v=1', t: 'Лифтовый холл', start: 0.47, spots: [
      { f: 0.44, v: 0.48, t: 'Лифт', d: 'С паркинга прямо на свой этаж — без улицы' },
      { f: 0.72, v: 0.55, t: 'В паркинг', go: 'park' }
    ] }
  };

  var CSS = '.pano{--ap-f:-apple-system,BlinkMacSystemFont,"SF Pro Text","Helvetica Neue",sans-serif;--ap-bg:rgba(250,250,252,.86);--ap-tx:#1d1d1f;--ap-mu:#6e6e73;--ap-bl:#0071e3;' +
    'position:fixed;inset:0;z-index:60;background:#0d0d0f;opacity:0;visibility:hidden;transition:opacity .7s ease,visibility 0s .7s;touch-action:none;-webkit-user-select:none;user-select:none}' +
    '.pano.on{opacity:1;visibility:visible;transition:opacity .7s ease}' +
    '.pano canvas{position:absolute;inset:0;width:100%;height:100%;display:block;cursor:grab}.pano canvas:active{cursor:grabbing}' +
    '.pano.fade canvas{animation:panoIn .8s ease}@keyframes panoIn{from{opacity:0}to{opacity:1}}' +
    '.pano-spots{position:absolute;inset:0;pointer-events:none}' +
    '.pano .pin{opacity:1;transition:none;position:absolute;left:0;top:0;display:flex;align-items:center;gap:9px;background:none;border:0;padding:0;font:500 14px/1 var(--ap-f);letter-spacing:-.01em;cursor:pointer;pointer-events:auto;-webkit-tap-highlight-color:transparent}' +
    '.pano .pin i{position:relative;width:12px;height:12px;border-radius:50%;background:#fff;box-shadow:0 0 0 4px rgba(255,255,255,.3);flex:none}' +
    '.pano .pin i::after{content:"";position:absolute;inset:-8px;border-radius:50%;border:1px solid rgba(255,255,255,.75);animation:panoPing 2.6s ease-out infinite}' +
    '@keyframes panoPing{0%{transform:scale(.6);opacity:1}100%{transform:scale(1.8);opacity:0}}' +
    '.pano .pin span{background:var(--ap-bg);color:var(--ap-tx);padding:10px 16px;border-radius:999px;white-space:nowrap;box-shadow:0 4px 18px rgba(0,0,0,.16)}' +
    '.pano .pin.go b{font-weight:500;color:var(--ap-bl);margin-left:3px}' +
    '.pano .pin-tip{position:absolute;z-index:3;width:240px;transform:translateY(-100%);background:var(--ap-bg);color:var(--ap-mu);border-radius:18px;padding:14px 16px;font:400 13px/1.4 var(--ap-f);box-shadow:0 8px 30px rgba(0,0,0,.18);opacity:0;pointer-events:none;transition:opacity .3s}' +
    '.pano .pin-tip b{display:block;color:var(--ap-tx);font-size:15px;font-weight:600;margin-bottom:3px}.pano .pin-tip.on{opacity:1}' +
    '.pano-top{position:absolute;left:max(16px,env(safe-area-inset-left));top:max(14px,env(safe-area-inset-top));display:flex;gap:8px;align-items:center}' +
    '.pano-chip{background:var(--ap-bg);color:var(--ap-tx);border:0;border-radius:999px;padding:10px 16px;font:500 14px/1 var(--ap-f);letter-spacing:-.01em;box-shadow:0 4px 18px rgba(0,0,0,.18);cursor:pointer;display:inline-flex;align-items:center;gap:6px}' +
    '.pano-chip b{color:var(--ap-bl);font-weight:500}.pano-back i{font-style:normal;font-size:20px;line-height:12px;margin-top:-2px;color:var(--ap-bl)}.pano-title{cursor:default}' +
    '.pano-gyro{position:absolute;right:max(16px,env(safe-area-inset-right));top:max(14px,env(safe-area-inset-top))}' +
    '.pano-hint{position:absolute;left:50%;bottom:max(22px,env(safe-area-inset-bottom));transform:translateX(-50%);background:var(--ap-bg);color:var(--ap-mu);border-radius:999px;padding:10px 18px;font:400 13px/1 var(--ap-f);box-shadow:0 4px 18px rgba(0,0,0,.18);transition:opacity .8s;white-space:nowrap}' +
    '.pano.touched .pano-hint{opacity:0}' +
    '.pano-load{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;color:#ddd;font:400 14px var(--ap-f);background:#0d0d0f;opacity:0;pointer-events:none;transition:opacity .4s}' +
    '.pano.loading .pano-load{opacity:1}';
  (function () { var st = document.createElement('style'); st.textContent = CSS; document.head.appendChild(st); })();
  var R, scene, cam, cyl, mat, root, cv, ui, tip, raf = 0, cur = null, onBack = null, texCache = {};
  var r = 10, H = 2 * Math.PI * r / 4, yaw = 0, pitch = 0, vYaw = 0, maxP = 0, down = false, lx = 0, ly = 0, touched = false;
  var gyroOn = false, g0 = null, gYaw = 0, gPitch = 0, hist = [];
  function el(tag, cls, html) { var e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; }
  function build(container) {
    root = el('div', 'pano'); container.appendChild(root);
    cv = el('canvas'); root.appendChild(cv);
    ui = el('div', 'pano-spots'); root.appendChild(ui);
    tip = el('div', 'pin-tip'); root.appendChild(tip);
    var top = el('div', 'pano-top');
    top.appendChild(el('button', 'pano-chip pano-back', '<i>‹</i><span>Назад</span>'));
    top.appendChild(el('span', 'pano-chip pano-title', 'Паркинг · 360°'));
    root.appendChild(top);
    var gy = el('button', 'pano-chip pano-gyro', 'Поворачивать телефоном <b>›</b>'); root.appendChild(gy);
    root.appendChild(el('div', 'pano-hint', 'Ведите пальцем, чтобы осмотреться'));
    root.appendChild(el('div', 'pano-load', '<span>Загружаем панораму…</span>'));
    top.firstChild.addEventListener('click', back);
    gy.addEventListener('click', function () {
      var go = function () { addEventListener('deviceorientation', onOri); gy.innerHTML = 'Телефон ✓'; };
      if (window.DeviceOrientationEvent && DeviceOrientationEvent.requestPermission) DeviceOrientationEvent.requestPermission().then(function (s) { if (s === 'granted') go(); }).catch(function () {});
      else go();
    });
    R = new THREE.WebGLRenderer({ canvas: cv, antialias: true });
    R.setPixelRatio(Math.min(2, window.devicePixelRatio || 1));
    if (R.outputEncoding !== undefined) R.outputEncoding = THREE.sRGBEncoding;
    scene = new THREE.Scene(); cam = new THREE.PerspectiveCamera(62, 1, 0.1, 100);
    mat = new THREE.MeshBasicMaterial({ side: THREE.BackSide, transparent: true, opacity: 1 });
    cyl = new THREE.Mesh(new THREE.CylinderGeometry(r, r, H, 128, 1, true), mat); scene.add(cyl);
    function k() { return cam.fov * Math.PI / 180 / innerHeight; }
    cv.addEventListener('pointerdown', function (e) { down = true; lx = e.clientX; ly = e.clientY; vYaw = 0; try { cv.setPointerCapture(e.pointerId); } catch (x) {}
      if (!touched) { touched = true; root.classList.add('touched'); } tip.classList.remove('on'); });
    cv.addEventListener('pointermove', function (e) { if (!down) return;
      var dx = e.clientX - lx, dy = e.clientY - ly; lx = e.clientX; ly = e.clientY;
      yaw += dx * k(); pitch += dy * k(); vYaw = dx * k() * 0.25; if (gyroOn && g0) g0.y += dx * k(); });
    ['pointerup', 'pointercancel'].forEach(function (t) { cv.addEventListener(t, function () { down = false; }); });
    addEventListener('resize', size);
  }
  function size() {
    if (!R) return;
    var w = root.clientWidth || innerWidth, h = root.clientHeight || innerHeight; R.setSize(w, h, false); cam.aspect = w / h;
    cam.fov = w < h ? 75 : 62; cam.updateProjectionMatrix();
    maxP = Math.max(0, Math.atan(H / 2 / r) - cam.fov / 2 * Math.PI / 180);
  }
  function onOri(e) {
    if (e.alpha == null) return;
    var ang = (screen.orientation && screen.orientation.angle) || window.orientation || 0, land = Math.abs(ang) === 90;
    var a = e.alpha * Math.PI / 180, p = (land ? (e.gamma < 0 ? -1 : 1) * (90 - Math.abs(e.gamma)) : e.beta - 90) * Math.PI / 180;
    if (!g0) g0 = { a: a, y: yaw };
    gYaw = g0.y + (a - g0.a); gPitch = -p; gyroOn = true;
  }
  function tex(src, cb) {
    if (texCache[src]) { if (texCache[src].ok) cb(texCache[src].t); else texCache[src].wait.push(cb); return; }
    var o = texCache[src] = { ok: false, wait: [cb] };
    o.t = new THREE.TextureLoader().load((window.NK_CDN || BASE) + src, function () { o.ok = true; o.wait.forEach(function (f) { f(o.t); }); o.wait = []; });
    o.t.wrapS = THREE.RepeatWrapping; o.t.repeat.x = -1;
    if ('colorSpace' in o.t) o.t.colorSpace = 'srgb'; else o.t.encoding = THREE.sRGBEncoding;
    o.t.anisotropy = R.capabilities.getMaxAnisotropy();
  }
  function yawOf(f) { return 2 * Math.PI * (1 - f) + Math.PI; }   // поворот камеры, чтобы смотреть в точку f кадра
  function spots(id) {
    ui.innerHTML = ''; tip.classList.remove('on');
    SCENES[id].spots.forEach(function (s) {
      if (s.go && SCENES[s.go].ready === false) return;
      var b = el('button', 'pin' + (s.go ? ' go' : ''), '<i></i><span>' + s.t + (s.go ? ' <b>›</b>' : '') + '</span>');
      var th = 2 * Math.PI * (1 - s.f);
      b._p = new THREE.Vector3(r * Math.sin(th), H * (0.5 - s.v), r * Math.cos(th));
      b.addEventListener('click', function (e) {
        e.stopPropagation();
        if (s.go) { hist.push(cur); show(s.go); return; }
        tip.innerHTML = '<b>' + s.t + '</b>' + s.d; tip.classList.add('on');
        var rc = b.getBoundingClientRect();
        tip.style.left = Math.max(12, Math.min(root.clientWidth - 252, rc.left + rc.width / 2 - 120)) + 'px';
        if (rc.top - 12 - tip.offsetHeight < 64) { tip.style.transform = 'none'; tip.style.top = (rc.bottom + 12) + 'px'; }
        else { tip.style.transform = ''; tip.style.top = (rc.top - 12) + 'px'; }
      });
      ui.appendChild(b);
    });
  }
  function show(id) {
    cur = id; var sc = SCENES[id];
    root.querySelector('.pano-title').textContent = sc.t + ' · 360°';
    root.classList.add('loading'); ui.innerHTML = '';
    tex(sc.img, function (t) {
      if (cur !== id) return;
      mat.map = t; mat.needsUpdate = true; root.classList.remove('loading');
      yaw = yawOf(sc.start); pitch = 0; vYaw = touched ? 0 : 0.0006; g0 = null;
      root.classList.remove('fade'); void root.offsetWidth; root.classList.add('fade');
      spots(id);
    });
  }
  function loop() {
    raf = requestAnimationFrame(loop);
    if (gyroOn && !down) { yaw += ((gYaw - yaw + Math.PI * 3) % (Math.PI * 2) - Math.PI) * 0.15; pitch += (gPitch - pitch) * 0.15; }
    else if (!down) { yaw += vYaw; vYaw = vYaw * 0.95 + (touched ? 0 : 0.0006) * 0.05; }
    pitch = Math.max(-maxP, Math.min(maxP, pitch));
    cam.rotation.set(0, 0, 0); cam.rotateY(yaw); cam.rotateX(pitch); cam.updateMatrixWorld();
    R.render(scene, cam);
    var w = root.clientWidth, h = root.clientHeight, v = new THREE.Vector3();
    [].forEach.call(ui.children, function (b) {
      v.copy(b._p).project(cam);
      var vis = v.z < 1 && Math.abs(v.x) < 1.15 && Math.abs(v.y) < 1.15;
      b.style.display = vis ? '' : 'none';
      if (vis) b.style.transform = 'translate(' + ((v.x + 1) / 2 * w).toFixed(1) + 'px,' + ((1 - v.y) / 2 * h).toFixed(1) + 'px) translate(-8px,-50%)';
    });
  }
  function back() {
    if (hist.length) { show(hist.pop()); return; }
    var f = onBack; close(); if (f) f();
  }
  function open(id, o) {
    o = o || {};
    if (!root) build(o.root || document.body);
    onBack = o.onBack || null; hist = [];
    root.classList.add('on'); size();
    cancelAnimationFrame(raf); raf = requestAnimationFrame(loop);
    show(id || 'park');
    Object.keys(SCENES).forEach(function (k) { tex(SCENES[k].img, function () {}); });   // соседние панорамы — заранее
  }
  function close() {
    if (!root) return;
    cancelAnimationFrame(raf); root.classList.remove('on'); tip.classList.remove('on');
    removeEventListener('deviceorientation', onOri); gyroOn = false; g0 = null;
    root.querySelector('.pano-gyro').innerHTML = 'Поворачивать телефоном <b>›</b>';
  }
  function preload() { if (window.THREE && R) Object.keys(SCENES).forEach(function (k) { tex(SCENES[k].img, function () {}); }); }
  return { open: open, close: close, preload: preload, SCENES: SCENES };
})();
