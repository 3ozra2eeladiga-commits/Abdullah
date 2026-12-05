/* Начало тура: живая 3D-сцена из настоящей модели дома.
   Чёрный экран → светящийся план этажа рисуется на земле → камера облетает → дом растёт этаж за этажом
   (на каждом этаже удар) → загораются окна → поверх появляется знак. Время сцены берётся из часов звука,
   поэтому звук и движение всегда совпадают. Наружу: window.NKIntro. */
window.NKIntro = (function () {
  'use strict';
  var T = THREE;
  var SIZE = { groundH: 4.8, floorH: 3.15, floors: 8, wingA: [14.8, 53.5], wingB: [41.4, 15] };
  var AW = SIZE.wingA[0], AL = SIZE.wingA[1], BL = SIZE.wingB[0], BD = SIZE.wingB[1], SL = AW + BL;
  var CX = (AW + BL) / 2, CZ = -AL / 2;
  var GH = SIZE.groundH, FH = SIZE.floorH, NF = SIZE.floors - 1, YR = GH + NF * FH;
  var OR = new T.Color(0xff7a2e);

  // таймлайн (секунды от старта)
  var TL = { plan0: 0.25, plan1: 3.2, swoop0: 3.0, swoop1: 4.7, rise0: 4.7, step: 0.62, lights: 0, logo: 0 };
  TL.floorsAt = [];                                    // моменты, когда этаж «встал» — на них удар
  for (var i = 0; i <= NF; i++) TL.floorsAt.push(TL.rise0 + TL.step * (i + 1));
  TL.top = TL.floorsAt[NF] + 0.55;                     // кровля, выходы на крышу, террасы
  TL.lights = TL.top + 0.15;
  TL.logo = TL.lights + 2.1;

  var renderer, scene, camera, house, clip, planLines, planCount = 0, ghost, scan, grid, dot, envTex;
  var t0 = -1, clock = null, raf = 0, onLogo = null, logoFired = false, ready = false, W = 1, H = 1;

  function P(x, z) { return new T.Vector3(x - CX, 0, z - CZ); }
  var POLY = [[0, 0], [SL, 0], [SL, -BD], [AW, -BD], [AW, -AL], [0, -AL]];

  function planGeometry() {                            // контур + стены квартир + коридоры + башня
    var s = [];
    function seg(a, b, c, d) { s.push(P(a, b), P(c, d)); }
    for (var i = 0; i < POLY.length; i++) { var a = POLY[i], b = POLY[(i + 1) % POLY.length]; seg(a[0], a[1], b[0], b[1]); }
    seg(AW, -BD / 2, SL - 0.4, -BD / 2); seg(AW / 2, -BD, AW / 2, -AL + 0.4);              // коридоры
    for (var x = AW + 6.4; x < SL - 2; x += 6.6) { seg(x, 0, x, -BD / 2 + 1); seg(x + 1.2, -BD, x + 1.2, -BD / 2 - 1); }
    for (var z = -BD - 6.2; z > -AL + 2; z -= 6.6) { seg(0, z, AW / 2 - 1, z); seg(AW, z - 1.2, AW / 2 + 1, z - 1.2); }
    seg(AW / 2 - 1.6, -BD / 2 - 1.6, AW / 2 + 1.6, -BD / 2 - 1.6); seg(AW / 2 + 1.6, -BD / 2 - 1.6, AW / 2 + 1.6, -BD / 2 + 1.6);   // лестница/лифты
    var tx = 3, tz = -3, r = 4.6, n = 40;                                                    // круглая башня
    for (var k = 0; k < n; k++) { var a0 = k / n * Math.PI * 2, a1 = (k + 1) / n * Math.PI * 2; seg(tx + Math.cos(a0) * r, tz + Math.sin(a0) * r, tx + Math.cos(a1) * r, tz + Math.sin(a1) * r); }
    var g = new T.BufferGeometry().setFromPoints(s);
    return g;
  }
  function outline(y) {                                // контур дома на высоте y
    var pts = POLY.map(function (p) { var v = P(p[0], p[1]); v.y = y; return v; });
    return new T.LineLoop(new T.BufferGeometry().setFromPoints(pts), new T.LineBasicMaterial({ color: OR, transparent: true, opacity: 0, blending: T.AdditiveBlending, depthWrite: false }));
  }
  function ghostFrame() {                              // каркас будущего дома тонкими линиями
    var s = [], ys = [0]; for (var f = 0; f <= NF; f++) ys.push(GH + f * FH);
    ys.forEach(function (y) { for (var i = 0; i < POLY.length; i++) { var a = P(POLY[i][0], POLY[i][1]), b = P(POLY[(i + 1) % POLY.length][0], POLY[(i + 1) % POLY.length][1]); a.y = b.y = y; s.push(a, b); } });
    POLY.forEach(function (p) { var a = P(p[0], p[1]), b = a.clone(); b.y = YR; s.push(a, b); });
    var g = new T.BufferGeometry().setFromPoints(s);
    return new T.LineSegments(g, new T.LineBasicMaterial({ color: OR, transparent: true, opacity: 0, blending: T.AdditiveBlending, depthWrite: false }));
  }
  function envMap() {                                  // отражения: тёплый вечерний горизонт
    var es = new T.Scene(), c = document.createElement('canvas'); c.width = 16; c.height = 256;
    var g = c.getContext('2d'), gr = g.createLinearGradient(0, 0, 0, 256);
    gr.addColorStop(0, '#1b1d2b'); gr.addColorStop(0.42, '#5a4a63'); gr.addColorStop(0.5, '#e09a62'); gr.addColorStop(0.56, '#3a2a26'); gr.addColorStop(1, '#0c0b0d');
    g.fillStyle = gr; g.fillRect(0, 0, 16, 256);
    var tx = new T.CanvasTexture(c); tx.encoding = T.sRGBEncoding;
    es.add(new T.Mesh(new T.SphereGeometry(10, 32, 16), new T.MeshBasicMaterial({ map: tx, side: T.BackSide })));
    var pm = new T.PMREMGenerator(renderer); var t = pm.fromScene(es, 0.02).texture; pm.dispose(); return t;
  }

  function init(canvas) {
    try { renderer = new T.WebGLRenderer({ canvas: canvas, antialias: true, powerPreference: 'high-performance' }); } catch (e) { return false; }
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.outputEncoding = T.sRGBEncoding; renderer.toneMapping = T.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.05;
    renderer.localClippingEnabled = true;
    scene = new T.Scene(); scene.background = new T.Color(0x0a0a0c); scene.fog = new T.Fog(0x0a0a0c, 140, 380);
    camera = new T.PerspectiveCamera(32, 1, 1, 2000);
    envTex = envMap(); scene.environment = envTex;
    scene.add(new T.HemisphereLight(0xbfc6ff, 0x2a2018, 0.55));
    var key = new T.DirectionalLight(0xffc89a, 1.6); key.position.set(-120, 90, 140); scene.add(key);
    var rim = new T.DirectionalLight(0x8fa6ff, 0.6); rim.position.set(120, 60, -120); scene.add(rim);

    // земля: тёмная, с тонкой оранжевой сеткой, растворяется в темноте
    var gm = new T.ShaderMaterial({ transparent: true, depthWrite: false, uniforms: { uA: { value: 0 }, uC: { value: OR } },
      vertexShader: 'varying vec2 vP; void main(){ vP = position.xy; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }',
      fragmentShader: 'uniform float uA; uniform vec3 uC; varying vec2 vP; void main(){ vec2 g = abs(fract(vP/6.0 - 0.5) - 0.5) / fwidth(vP/6.0); float l = 1.0 - min(min(g.x, g.y), 1.0); float f = exp(-length(vP) / 70.0); gl_FragColor = vec4(uC, l * f * 0.35 * uA); }',
      extensions: { derivatives: true } });
    grid = new T.Mesh(new T.PlaneGeometry(600, 600), gm); grid.rotation.x = -Math.PI / 2; grid.position.y = -0.02; scene.add(grid);

    planLines = new T.LineSegments(planGeometry(), new T.LineBasicMaterial({ color: OR, transparent: true, opacity: 1, blending: T.AdditiveBlending, depthWrite: false }));
    planLines.position.y = 0.06; planCount = planLines.geometry.attributes.position.count; planLines.geometry.setDrawRange(0, 0); scene.add(planLines);
    ghost = ghostFrame(); scene.add(ghost);
    scan = outline(0); scene.add(scan);
    dot = new T.Mesh(new T.CircleGeometry(1.2, 32), new T.MeshBasicMaterial({ color: OR, transparent: true, opacity: 0, blending: T.AdditiveBlending, depthWrite: false }));
    dot.rotation.x = -Math.PI / 2; dot.position.copy(P(3, -3)); dot.position.y = 0.08; scene.add(dot);

    // настоящая модель дома; растёт снизу вверх срезом
    clip = new T.Plane(new T.Vector3(0, -1, 0), -0.01);
    house = window.GKHouse.build(SIZE);
    Object.keys(house.mats).forEach(function (k) { var m = house.mats[k]; if (m && m.isMaterial) { m.clippingPlanes = [clip]; m.envMapIntensity = /glass/.test(k) ? 0.9 : /marble|metal/.test(k) ? 0.6 : 0.25; } });
    scene.add(house.group);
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
  var lerp = function (a, b, t) { return a + (b - a) * t; };
  var V = new T.Vector3(), TGT = new T.Vector3();

  function pose(t) {
    // камера: сверху над планом (медленный поворот) → облёт на угол с башней → медленное кружение
    var s = ease((t - TL.swoop0) / (TL.swoop1 - TL.swoop0));
    var a = lerp(-0.35 + t * 0.05, -2.36 + 0.55, s) + Math.max(0, t - TL.swoop1) * 0.045;   // угол вокруг дома
    var dist = lerp(18, 112, s), h = lerp(150 - t * 4, 34, s);
    var lift = eo((t - TL.top) / 3) * 10;
    V.set(Math.cos(a) * dist, h + lift, Math.sin(a) * dist);
    TGT.set(0, lerp(0, YR * 0.42, s), 0);
    camera.position.copy(V); camera.lookAt(TGT);
    var sh = eo((t - TL.logo + 0.5) / 2.2);             // к знаку дом уходит вправо, слева место под знак
    if (sh > 0) camera.setViewOffset(W, H, -W * 0.2 * sh, 0, W, H); else camera.clearViewOffset();

    // 1) точка вспыхивает и расходится в план
    dot.material.opacity = Math.max(0, Math.min(1, (t - 0.05) / 0.2)) * (1 - eo((t - 0.4) / 0.8));
    dot.scale.setScalar(1 + eo((t - 0.2) / 1.2) * 4);
    var pc = eo((t - TL.plan0) / (TL.plan1 - TL.plan0));
    planLines.geometry.setDrawRange(0, Math.floor(pc * planCount / 2) * 2);
    planLines.material.opacity = 1 - 0.65 * eo((t - TL.rise0) / 3);
    grid.material.uniforms.uA.value = eo((t - 1.2) / 2);
    ghost.material.opacity = 0.35 * eo((t - TL.swoop0 - 0.6) / 1.2) * (1 - eo((t - TL.top) / 1.2));

    // 2) дом растёт этаж за этажом
    var y = 0;
    if (t >= TL.rise0) {
      var k = (t - TL.rise0) / TL.step, f = Math.floor(k), fr = eo((k - f) / 0.9);
      var yAt = function (n) { return n <= 0 ? 0 : n === 1 ? GH : n <= NF + 1 ? GH + (n - 1) * FH : YR; };
      y = f > NF ? lerp(YR, YR + 6, eo((t - TL.floorsAt[NF]) / 0.55)) : lerp(yAt(f), yAt(f + 1), fr);
    }
    clip.constant = y > 0 ? y : -0.01;
    scan.position.y = y; scan.material.opacity = t >= TL.rise0 && t < TL.top + 0.3 ? 0.95 : Math.max(0, 0.95 - (t - TL.top - 0.3) * 2);

    // 3) свет в окнах и витринах
    var L = eo((t - TL.lights) / 1.6);
    for (var g = 1; g <= 3; g++) if (house.mats['glass' + g]) house.mats['glass' + g].emissiveIntensity = L * (g === 3 ? 0.65 : 1.05);
    if (house.mats.shop) house.mats.shop.emissiveIntensity = 0.15 + L * 0.95;
    renderer.toneMappingExposure = 1.05 - 0.25 * eo((t - TL.logo) / 1.2);

    if (!logoFired && t >= TL.logo) { logoFired = true; if (onLogo) onLogo(); }
  }
  function frame() {
    raf = requestAnimationFrame(frame);
    var t = clock ? clock() - t0 : 0;
    pose(t); renderer.render(scene, camera);
  }
  // clockFn — функция текущего времени в секундах (часы звука), startAt — момент старта в этих часах
  function start(clockFn, startAt, cb) {
    if (!ready) return; clock = clockFn; t0 = startAt; onLogo = cb; logoFired = false;
    cancelAnimationFrame(raf); frame();
  }
  function stop() { cancelAnimationFrame(raf); raf = 0; }
  return { init: init, start: start, stop: stop, TL: TL };
})();
