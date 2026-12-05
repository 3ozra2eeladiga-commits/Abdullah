/* Начало тура в стиле «эскиз архитектора»: белый лист → карандаш рисует план, размеры и надписи →
   камера облетает → карандашом прорисовывается весь дом снизу вверх →
   по центру знак Градосферы. Время берётся из часов звука, поэтому звук и движение совпадают. Наружу: window.NKIntro. */
window.NKIntro = (function () {
  'use strict';
  var T = THREE;
  var SIZE = { groundH: 4.8, floorH: 3.15, floors: 8, wingA: [14.8, 53.5], wingB: [41.4, 15] };
  var AW = SIZE.wingA[0], AL = SIZE.wingA[1], BL = SIZE.wingB[0], BD = SIZE.wingB[1], SL = AW + BL;
  var CX = (AW + BL) / 2, CZ = -AL / 2;
  var GH = SIZE.groundH, FH = SIZE.floorH, NF = SIZE.floors - 1, YR = GH + NF * FH;
  var PAPER = 0xf3f0e9, INK = 0x2e2c29;

  // таймлайн (секунды от старта)
  // вся сцена растянута под музыку: знак (TL.logo) приходится ровно на финальный удар музыки (10,30 с от касания)
  var SP = 10.30 / 9.6;
  var TL = { plan0: 0.3, plan1: 3.0, swoop0: 2.8, swoop1: 4.9, draw0: 4.4, draw1: 8.8, logo: 9.6 };

  var renderer, scene, camera, clip, planLines, planCount = 0, dims, dimCount = 0, edgeMat, paperMat, grid, ink = [], pins = [], props = [], shadowMat, cons, dimL;
  var t0 = -1, clock = null, raf = 0, onLogo = null, logoFired = false, ready = false, W = 1, H = 1;
  var FRONT = Math.atan2(-CZ, -CX);   // направление от центра на внешний угол, где стеклянная башня

  function P(x, z, y) { return new T.Vector3(x - CX, y || 0, z - CZ); }
  var POLY = [[0, 0], [SL, 0], [SL, -BD], [AW, -BD], [AW, -AL], [0, -AL]];

  function planGeometry() {                            // контур, стены квартир, коридоры, лестница, башня
    var s = [];
    function seg(a, b, c, d) { s.push(P(a, b), P(c, d)); }
    for (var i = 0; i < POLY.length; i++) { var a = POLY[i], b = POLY[(i + 1) % POLY.length]; seg(a[0], a[1], b[0], b[1]); }
    seg(AW, -BD / 2, SL - 0.4, -BD / 2); seg(AW / 2, -BD, AW / 2, -AL + 0.4);
    for (var x = AW + 6.4; x < SL - 2; x += 6.6) { seg(x, 0, x, -BD / 2 + 1); seg(x + 1.2, -BD, x + 1.2, -BD / 2 - 1); }
    for (var z = -BD - 6.2; z > -AL + 2; z -= 6.6) { seg(0, z, AW / 2 - 1, z); seg(AW, z - 1.2, AW / 2 + 1, z - 1.2); }
    seg(AW / 2 - 1.6, -BD / 2 - 1.6, AW / 2 + 1.6, -BD / 2 - 1.6); seg(AW / 2 + 1.6, -BD / 2 - 1.6, AW / 2 + 1.6, -BD / 2 + 1.6);
    var tx = 3, tz = -3, r = 4.6, n = 40;
    for (var k = 0; k < n; k++) { var a0 = k / n * Math.PI * 2, a1 = (k + 1) / n * Math.PI * 2; seg(tx + Math.cos(a0) * r, tz + Math.sin(a0) * r, tx + Math.cos(a1) * r, tz + Math.sin(a1) * r); }
    return new T.BufferGeometry().setFromPoints(s);
  }
  function dimGeometry() {                             // размерные цепочки и оси, как на чертеже
    var s = [];
    function seg(a, b, c, d) { s.push(P(a, b), P(c, d)); }
    function chain(x0, z0, x1, z1, ox, oz, marks) {   // линия размера с засечками
      seg(x0 + ox, z0 + oz, x1 + ox, z1 + oz);
      marks.forEach(function (m) { var x = x0 + (x1 - x0) * m, z = z0 + (z1 - z0) * m; seg(x, z, x + ox * 1.25, z + oz * 1.25);
        seg(x + ox - 0.8, z + oz - 0.8, x + ox + 0.8, z + oz + 0.8); });
    }
    chain(0, 0, SL, 0, 0, 7, [0, AW / SL, 0.45, 0.7, 1]);
    chain(0, 0, 0, -AL, -7, 0, [0, BD / AL, 0.5, 0.75, 1]);
    chain(SL, 0, SL, -BD, 7, 0, [0, 1]);
    chain(AW, -AL, 0, -AL, 0, -7, [0, 1]);
    for (var i = 0; i < 6; i++) { var x = i * SL / 5; seg(x, 12, x, -BD - 4); }          // оси
    for (var j = 0; j < 6; j++) { var z = -j * AL / 5; seg(-12, z, AW + 4, z); }
    return new T.BufferGeometry().setFromPoints(s);
  }
  function buildLines() {                             // «чертёжные» линии: выносные за углы дома, размерные цепочки с засечками, отметки этажей
    var c = [], d = [];
    function L(arr, x0, z0, y0, x1, z1, y1) { arr.push(P(x0, z0, y0), P(x1, z1, y1)); }
    function tick(arr, x, z, y, ax) { var k = 1.1; if (ax === 'x') L(arr, x - k, z + k, y, x + k, z - k, y); else if (ax === 'z') L(arr, x - k, z - k, y, x + k, z + k, y); else L(arr, x - k, z, y - k, x + k, z, y + k); }
    POLY.forEach(function (p) { L(c, p[0], p[1], -2, p[0], p[1], YR + 7); });                     // вертикали углов с перехлёстом
    [0, YR].forEach(function (y) { L(c, -10, 0, y, SL + 10, 0, y); L(c, 0, 10, y, 0, -AL - 10, y); });  // карниз и цоколь — за края
    var i, x, z;
    L(d, 0, 8, 0, SL, 8, 0); L(d, -8, 0, 0, -8, -AL, 0);                                         // размерные линии
    for (i = 0; i <= 5; i++) { x = i * SL / 5; L(d, x, 1, 0, x, 9.2, 0); tick(d, x, 8, 0, 'x'); }   // засечки по осям
    for (i = 0; i <= 5; i++) { z = -i * AL / 5; L(d, -1, z, 0, -9.2, z, 0); tick(d, -8, z, 0, 'z'); }  // засечки по осям
    L(d, SL + 5, 0, 0, SL + 5, 0, YR);                                                                  // высота: отметки всех этажей
    L(d, SL + 0.5, 0, 0, SL + 7, 0, 0); L(d, SL + 0.5, 0, YR, SL + 7, 0, YR);
    for (i = 0; i <= NF; i++) { tick(d, SL + 5, 0, GH + i * FH, 'y'); }
    tick(d, SL + 5, 0, 0, 'y');
    return [new T.BufferGeometry().setFromPoints(c), new T.BufferGeometry().setFromPoints(d)];
  }
  function envMap() {                                  // отражения: светлое дневное небо
    var es = new T.Scene(), c = document.createElement('canvas'); c.width = 16; c.height = 256;
    var g = c.getContext('2d'), gr = g.createLinearGradient(0, 0, 0, 256);
    gr.addColorStop(0, '#9fb6d2'); gr.addColorStop(0.45, '#e9eef3'); gr.addColorStop(0.52, '#f4efe6'); gr.addColorStop(0.6, '#9a9284'); gr.addColorStop(1, '#5c574f');
    g.fillStyle = gr; g.fillRect(0, 0, 16, 256);
    var tx = new T.CanvasTexture(c); tx.encoding = T.sRGBEncoding;
    es.add(new T.Mesh(new T.SphereGeometry(10, 32, 16), new T.MeshBasicMaterial({ map: tx, side: T.BackSide })));
    var pm = new T.PMREMGenerator(renderer); var t = pm.fromScene(es, 0.02).texture; pm.dispose(); return t;
  }

  function seeded(n) { return function () { n = (n * 16807) % 2147483647; return (n - 1) / 2147483646; }; }
  function shadowGeometry(dx, dz) {                    // тень = след контура дома, сдвинутого «по солнцу»
    var pts = [], i, a, b, tris;
    function V(p, sx, sz) { return P(p[0] + sx, p[1] + sz, 0); }
    var shape = POLY.map(function (p) { return new T.Vector2(p[0], p[1]); });
    tris = T.ShapeUtils.triangulateShape(shape, []);
    [[0, 0], [dx, dz]].forEach(function (o) { tris.forEach(function (t) { t.forEach(function (j) { pts.push(V(POLY[j], o[0], o[1])); }); }); });
    for (i = 0; i < POLY.length; i++) {
      a = POLY[i]; b = POLY[(i + 1) % POLY.length];
      pts.push(V(a, 0, 0), V(b, 0, 0), V(b, dx, dz), V(a, 0, 0), V(b, dx, dz), V(a, dx, dz));
    }
    var g = new T.BufferGeometry().setFromPoints(pts); return g;
  }
  function inkCanvas(w, h) { var c = document.createElement('canvas'); c.width = w; c.height = h; var g = c.getContext('2d');
    g.strokeStyle = '#2e2c29'; g.fillStyle = '#f3f0e9'; g.lineCap = 'round'; g.lineJoin = 'round'; return { c: c, g: g }; }
  function inkTex(c) { var t = new T.CanvasTexture(c); t.encoding = T.sRGBEncoding; t.anisotropy = 4; return t; }
  function treeTex(r) {                                // дерево «от руки»: ствол, ветви, кудрявая крона
    var o = inkCanvas(256, 300), g = o.g, i, k, cx = 128, cy = 112;
    g.lineWidth = 2.6;
    g.beginPath(); g.moveTo(cx - 7, 300); g.quadraticCurveTo(cx - 3, 230, cx - 4, 160); g.moveTo(cx + 7, 300); g.quadraticCurveTo(cx + 3, 230, cx + 4, 160); g.stroke();
    var path = function (sc) { g.beginPath(); var n = 46; for (i = 0; i <= n; i++) { var a = i / n * Math.PI * 2, rr = sc * (0.86 + r() * 0.16) * (1 + 0.08 * Math.sin(a * 7));
      var x = cx + Math.cos(a) * 104 * rr, y = cy + Math.sin(a) * 100 * rr; if (i) g.lineTo(x, y); else g.moveTo(x, y); } g.closePath(); };
    path(1); g.fill(); g.stroke();
    g.lineWidth = 1.6; path(0.97); g.stroke();
    g.lineWidth = 1.5;
    for (k = 0; k < 16; k++) { var a0 = r() * Math.PI * 2, d = Math.sqrt(r()) * 70, x0 = cx + Math.cos(a0) * d, y0 = cy + Math.sin(a0) * d * 0.95;
      g.beginPath(); g.arc(x0, y0, 9 + r() * 10, Math.PI * (0.1 + r() * 0.3), Math.PI * (0.9 + r() * 0.3)); g.stroke(); }
    g.beginPath(); g.moveTo(cx, 200); g.lineTo(cx - 26, 150); g.moveTo(cx + 1, 185); g.lineTo(cx + 30, 140); g.moveTo(cx, 170); g.lineTo(cx + 2, 120); g.stroke();
    return inkTex(o.c);
  }
  function personTex(r, v) {                           // фигурка человека в масштабе, как на чертежах
    var o = inkCanvas(80, 190), g = o.g, cx = 40, st = 6 + r() * 9, dress = v % 3 === 1, bag = v % 3 === 2;
    g.lineWidth = 2.6;
    g.beginPath(); g.moveTo(cx - 5, 100); g.lineTo(cx - 5 - st, 186); g.moveTo(cx + 5, 100); g.lineTo(cx + 5 + st * 0.6, 186); g.stroke();      // ноги
    g.beginPath();
    if (dress) { g.moveTo(cx - 11, 34); g.lineTo(cx + 11, 34); g.lineTo(cx + 18, 122); g.lineTo(cx - 18, 122); }
    else { g.moveTo(cx - 13, 34); g.lineTo(cx + 13, 34); g.lineTo(cx + 9, 104); g.lineTo(cx - 9, 104); }
    g.closePath(); g.fill(); g.stroke();
    g.beginPath(); g.moveTo(cx - 13, 38); g.lineTo(cx - 17 - r() * 5, 98); g.moveTo(cx + 13, 38); g.lineTo(cx + 17 + r() * 5, 98); g.stroke();   // руки
    if (bag) { g.strokeRect(cx + 15, 96, 14, 16); }
    g.beginPath(); g.arc(cx, 17, 11, 0, Math.PI * 2); g.fill(); g.stroke();                                                                       // голова
    return inkTex(o.c);
  }

  function init(canvas) {
    try { renderer = new T.WebGLRenderer({ canvas: canvas, antialias: true, powerPreference: 'high-performance' }); } catch (e) { return false; }
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.outputEncoding = T.sRGBEncoding; renderer.toneMapping = T.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.0;
    renderer.localClippingEnabled = true;
    scene = new T.Scene(); scene.background = new T.Color(PAPER); scene.fog = new T.Fog(PAPER, 220, 480);
    camera = new T.PerspectiveCamera(32, 1, 1, 2000);
    scene.environment = envMap();
    scene.add(new T.HemisphereLight(0xffffff, 0x8a8070, 0.75));
    var key = new T.DirectionalLight(0xfff1de, 1.7); key.position.set(-120, 150, 140); scene.add(key);
    var fill = new T.DirectionalLight(0xdfe8ff, 0.5); fill.position.set(140, 60, -100); scene.add(fill);

    // миллиметровка на листе, тает к краям
    var gm = new T.ShaderMaterial({ transparent: true, depthWrite: false, uniforms: { uA: { value: 0 } },
      vertexShader: 'varying vec2 vP; void main(){ vP = position.xy; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }',
      fragmentShader: 'uniform float uA; varying vec2 vP; float L(float s){ vec2 g = abs(fract(vP/s - 0.5) - 0.5) / fwidth(vP/s); return 1.0 - min(min(g.x, g.y), 1.0); } void main(){ float l = max(L(6.0) * 0.45, L(30.0)); float f = exp(-length(vP) / 90.0); gl_FragColor = vec4(0.35, 0.33, 0.30, l * f * 0.22 * uA); }',
      extensions: { derivatives: true } });
    grid = new T.Mesh(new T.PlaneGeometry(700, 700), gm); grid.rotation.x = -Math.PI / 2; grid.position.y = -0.03; scene.add(grid);

    var lm = function (o) { return new T.LineBasicMaterial({ color: INK, transparent: true, opacity: o, depthWrite: false }); };
    planLines = new T.LineSegments(planGeometry(), lm(0.9)); planLines.position.y = 0.05;
    planCount = planLines.geometry.attributes.position.count; planLines.geometry.setDrawRange(0, 0); scene.add(planLines);
    dims = new T.LineSegments(dimGeometry(), lm(0.45)); dims.position.y = 0.04;
    dimCount = dims.geometry.attributes.position.count; dims.geometry.setDrawRange(0, 0); scene.add(dims);

    // дом: настоящая модель + её «бумажная» копия + карандашные рёбра
    clip = new T.Plane(new T.Vector3(0, -1, 0), -0.01);          // докуда уже нарисовано карандашом
    var house = window.GKHouse.build(SIZE);
    house.group.updateMatrixWorld(true);                         // в цвете дом не показываем — только карандаш
    paperMat = new T.MeshBasicMaterial({ color: PAPER, clippingPlanes: [clip], polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1, toneMapped: false });
    paperMat.color.convertSRGBToLinear();
    edgeMat = new T.LineBasicMaterial({ color: 0x1a1918, transparent: true, opacity: 1, clippingPlanes: [clip], depthWrite: false });
    var skip = /leaf|room|lace/;
    var list = []; house.group.traverse(function (o) { if (o.isMesh) list.push(o); });
    list.forEach(function (o) {
      var pm = new T.Mesh(o.geometry, paperMat); pm.matrixAutoUpdate = false; pm.matrix.copy(o.matrixWorld); scene.add(pm);
      if (skip.test(o.name)) return;
      var e = new T.LineSegments(new T.EdgesGeometry(o.geometry, 28), edgeMat); e.matrixAutoUpdate = false; e.matrix.copy(o.matrixWorld);
      e.renderOrder = 4; scene.add(e);
    });

    var bl = buildLines();
    cons = new T.LineSegments(bl[0], new T.LineBasicMaterial({ color: INK, transparent: true, opacity: 0.35, depthWrite: false })); cons.geometry.setDrawRange(0, 0); scene.add(cons);
    dimL = new T.LineSegments(bl[1], new T.LineBasicMaterial({ color: 0x1a1918, transparent: true, opacity: 0.8, depthWrite: false })); dimL.geometry.setDrawRange(0, 0); scene.add(dimL);
    // мягкая тень дома на бумаге (серая, без цвета) + деревья и люди, нарисованные тушью, как у архитекторов
    shadowMat = new T.MeshBasicMaterial({ color: PAPER, toneMapped: false, side: T.DoubleSide });
    shadowMat.color.convertSRGBToLinear();
    var sh = new T.Mesh(shadowGeometry(18, 15), shadowMat); sh.position.y = 0.01; scene.add(sh);
    var rnd = seeded(7);
    function addSprite(tex, x, z, w, h, at, grow) {
      var m = new T.SpriteMaterial({ map: tex, transparent: true, alphaTest: 0.05, depthWrite: false, toneMapped: false, opacity: 0 });
      var sp = new T.Sprite(m); sp.center.set(0.5, 0); sp.position.copy(P(x, z, 0)); sp.scale.set(w, h, 1); sp.renderOrder = 5;
      scene.add(sp); props.push({ sp: sp, w: w, h: h, at: at, grow: grow });
    }
    var trees = [0, 1, 2, 3].map(function (i) { return treeTex(seeded(11 + i * 5)); });
    var people = [0, 1, 2, 3, 4, 5].map(function (i) { return personTex(seeded(31 + i * 3), i); });
    var TB = [10, 20, 44, 53], TA = [-17, -44, -51], k = 0;           // деревья не загораживают точки выносок
    TB.forEach(function (x) { var h = 6.2 + rnd() * 1.8; addSprite(trees[k++ % 4], x + rnd() * 2 - 1, 8 + rnd() * 1.5, h * 0.85, h, 7.3 + k * 0.12, true); });
    TA.forEach(function (z) { var h = 6.2 + rnd() * 1.8; addSprite(trees[k++ % 4], -8 - rnd() * 1.5, z + rnd() * 2 - 1, h * 0.85, h, 7.3 + k * 0.12, true); });
    var PB = [7, 15, 24, 29, 38, 48], PA = [-6, -17, -27, -37, -46], q = 0;
    PB.forEach(function (x) { var h = 1.68 + rnd() * 0.17; addSprite(people[q++ % 6], x + rnd() * 2, 3 + rnd() * 1.6, h * 0.42, h, 8.0 + rnd() * 0.9, false); });
    PA.forEach(function (z) { var h = 1.68 + rnd() * 0.17; addSprite(people[q++ % 6], -3 - rnd() * 1.6, z + rnd() * 2, h * 0.42, h, 8.0 + rnd() * 0.9, false); });
    [[-3, 3.5], [-4.2, 2.4]].forEach(function (c) { addSprite(people[q++ % 6], c[0], c[1], 0.74, 1.76, 8.3 + rnd() * 0.4, false); });

    ink = [].slice.call(document.querySelectorAll('#ink [data-a]')).map(function (el) {
      var len = 0; if (el.hasAttribute('pathLength')) len = 1; else if (el.tagName !== 'text' && el.getTotalLength) { try { len = el.getTotalLength(); } catch (e) {} }
      if (len) { el.style.strokeDasharray = len; el.style.strokeDashoffset = len; } else { el.setAttribute('data-full', el.textContent); el.textContent = ''; }
      return { el: el, full: el.getAttribute('data-full'), n: -1, a: +el.getAttribute('data-a'), d: +(el.getAttribute('data-d') || 0.8), len: len, last: -1, o: +(el.getAttribute('data-o') || 0), lo: -1 };
    });

    // выноски, привязанные к точкам дома
    pins = [].slice.call(document.querySelectorAll('#ink [data-p]')).map(function (el) {
      var p = el.getAttribute('data-p').split(',').map(Number), l = (el.getAttribute('data-l') || '').split(',').map(Number);
      return { el: el, w: P(p[0], p[1], p[2]), l: l, circle: el.tagName === 'circle', text: el.tagName === 'text' };
    });
    resize(); window.addEventListener('resize', resize);
    renderer.compile(scene, camera);
    ready = true; pose(0); renderer.render(scene, camera);
    return true;
  }
  function resize() {
    if (!renderer) return;
    var c = renderer.domElement; W = c.clientWidth || window.innerWidth; H = c.clientHeight || window.innerHeight;
    renderer.setSize(W, H, false); camera.aspect = W / H;
    camera.fov = W / H < 1.5 ? 38 : 32; camera.updateProjectionMatrix();
  }
  var ease = function (x) { x = Math.min(Math.max(x, 0), 1); return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2; };
  var eo = function (x) { x = Math.min(Math.max(x, 0), 1); return 1 - Math.pow(1 - x, 3); };
  var sm = function (x) { x = Math.min(Math.max(x, 0), 1); return x * x * (3 - 2 * x); };
  var lerp = function (a, b, t) { return a + (b - a) * t; };
  var V = new T.Vector3(), TGT = new T.Vector3(), PV = new T.Vector3();
  var SH0 = new T.Color(PAPER).convertSRGBToLinear(), SH1 = new T.Color(0xdbd5ca).convertSRGBToLinear();

  function pose(t) {
    // камера: сверху над листом → облёт на угол с башней → медленное кружение
    var s = ease((t - TL.swoop0) / (TL.swoop1 - TL.swoop0));
    var a = lerp(1.55 + t * 0.04, FRONT + 0.12, s) - Math.max(0, t - TL.swoop1) * 0.022;   // FRONT — со стороны угла с башней
    var dist = lerp(20, 150, s), h = lerp(160 - t * 4, 30, s) + eo((t - TL.draw1) / 3) * 8;
    V.set(Math.cos(a) * dist, h, Math.sin(a) * dist);
    TGT.set(0, lerp(0, YR * 0.45, s), 0);
    camera.position.copy(V); camera.lookAt(TGT);
    camera.updateMatrixWorld();
    {                                                  // выноски: точку дома переводим в координаты листа 1600×900 (slice)
      var k0 = Math.max(W / 1600, H / 900), ox = (W - 1600 * k0) / 2, oy = (H - 900 * k0) / 2;
      for (var j = 0; j < pins.length; j++) {
        var q = pins[j]; PV.copy(q.w).project(camera);
        var x = (((PV.x + 1) / 2) * W - ox) / k0, y = (((1 - PV.y) / 2) * H - oy) / k0;
        if (q.circle) { q.el.setAttribute('cx', x.toFixed(1)); q.el.setAttribute('cy', y.toFixed(1)); }
        else if (q.text) { q.el.setAttribute('x', x.toFixed(1)); q.el.setAttribute('y', y.toFixed(1)); }
        else q.el.setAttribute('d', 'M' + q.l[0] + ' ' + q.l[2] + ' L' + q.l[1] + ' ' + q.l[2] + ' L' + x.toFixed(1) + ' ' + y.toFixed(1));
      }
    }

    // 1) лист и план карандашом
    grid.material.uniforms.uA.value = eo(t / 1.4);
    var pc = sm((t - TL.plan0) / (TL.plan1 - TL.plan0));
    planLines.geometry.setDrawRange(0, Math.floor(pc * planCount / 2) * 2);
    var dc = sm((t - 1.2) / 2.6);
    dims.geometry.setDrawRange(0, Math.floor(dc * dimCount / 2) * 2);
    planLines.material.opacity = 0.9 - 0.5 * eo((t - TL.draw0) / 3);
    var nc = cons.geometry.attributes.position.count, nd = dimL.geometry.attributes.position.count;
    cons.geometry.setDrawRange(0, Math.floor(sm((t - 4.6) / 2.2) * nc / 2) * 2);
    dimL.geometry.setDrawRange(0, Math.floor(sm((t - 6.0) / 2.0) * nd / 2) * 2);

    // 2) карандаш рисует дом снизу вверх
    clip.constant = t < TL.draw0 ? -0.01 : lerp(0, YR + 9, sm((t - TL.draw0) / (TL.draw1 - TL.draw0)));

    // тень проявляется, когда дом дорисован; деревья «вырастают», люди проявляются
    var sp = eo((t - 7.6) / 1.8); shadowMat.color.copy(SH0).lerp(SH1, sp);
    for (var n = 0; n < props.length; n++) {
      var pr = props[n], e = eo((t - pr.at) / 0.7);
      pr.sp.material.opacity = e;
      if (pr.grow) pr.sp.scale.set(pr.w * (0.4 + 0.6 * e), pr.h * Math.max(e, 0.001), 1);
      pr.sp.visible = e > 0;
    }

    // надписи и выноски «пишутся» от руки
    for (var i = 0; i < ink.length; i++) {
      var k = ink[i], p = k.len ? sm((t - k.a) / k.d) : Math.min(Math.max((t - k.a) / k.d, 0), 1);
      if (k.o) { var op = 1 - sm((t - k.o) / 0.4); if (op !== k.lo) { k.lo = op; k.el.style.opacity = op; } }   // data-o — когда надпись тает
      if (p === k.last) continue; k.last = p;
      if (k.len) k.el.style.strokeDashoffset = k.len * (1 - p); else {                                         // печать по буквам; ненапечатанное — прозрачно, чтобы строка не прыгала
        var m = Math.floor(p * k.full.length + 1e-6); if (m === k.n) continue; k.n = m;
        k.el.textContent = k.full.slice(0, m);
        if (m < k.full.length) { var ts = document.createElementNS('http://www.w3.org/2000/svg', 'tspan'); ts.setAttribute('fill-opacity', '0'); ts.textContent = k.full.slice(m); k.el.appendChild(ts); }
      }
    }

    if (!logoFired && t >= TL.logo) { logoFired = true; if (onLogo) onLogo(); }
  }
  function frame() {
    raf = requestAnimationFrame(frame);
    var t = clock ? (clock() - t0) / SP : 0;
    pose(t); renderer.render(scene, camera);
  }
  // clockFn — функция текущего времени в секундах (часы звука), startAt — момент старта в этих часах
  function start(clockFn, startAt, cb) {
    if (!ready) return; clock = clockFn; t0 = startAt; onLogo = cb; logoFired = false;
    cancelAnimationFrame(raf); frame();
  }
  function stop() { cancelAnimationFrame(raf); raf = 0; }
  return { init: init, start: start, stop: stop, TL: TL, SP: SP };
})();
