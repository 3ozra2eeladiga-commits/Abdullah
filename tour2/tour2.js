(function () {
  'use strict';
  var $ = function (id) { return document.getElementById(id); };
  var gate = $('gate'), intro = $('intro'), sky = $('sky');
  var enter = $('enter'), brand = $('brand'), flash = $('flash'), soon = $('soon');
  var timers = [], running = false;

  /* ---------- звук: Web Audio, всё по одним часам со сценой ---------- */
  var FILES = { music: 's/music.mp3', enter: 's/enter.mp3', click: 's/click.mp3',
    swoop: 's/swoop.mp3', rise: 's/rise.mp3', impact: 's/impact.mp3', clouds: 's/clouds.mp3', zoom: 's/zoom.mp3', key: 's/key.mp3', blip: 's/blip.mp3', appear: 's/appear.mp3' };
  // где в каждом файле пик (секунды) — пик ставим ровно на момент действия
  var PEAK = { swoop: 1.6, rise: 3.25, impact: 3.6, clouds: 1.9, zoom: 2.7 };
  var raw = {}, buf = {}, ac = null, master = null, live = [];
  Object.keys(FILES).forEach(function (k) {
    fetch(FILES[k]).then(function (r) { return r.arrayBuffer(); }).then(function (b) { raw[k] = b; }).catch(function () {});
  });
  function audio() {
    if (ac) { try { master.gain.cancelScheduledValues(0); master.gain.value = 0.95; } catch (e) {} return ac.state === 'running' ? Promise.resolve() : ac.resume().catch(function () {}); }
    var C = window.AudioContext || window.webkitAudioContext; if (!C) return Promise.resolve();
    ac = new C(); master = ac.createGain(); master.gain.value = 0.95; master.connect(ac.destination);
    var o = ac.createBufferSource(); o.buffer = ac.createBuffer(1, 1, 22050); o.connect(master); o.start(0);   // iOS: «будим» звук касанием
    return Promise.all(Object.keys(FILES).map(function (k) {
      var get = raw[k] ? Promise.resolve(raw[k]) : fetch(FILES[k]).then(function (r) { return r.arrayBuffer(); });
      return get.then(function (b) {
        return new Promise(function (ok) { try { ac.decodeAudioData(b.slice(0), function (d) { buf[k] = d; ok(); }, function () { ok(); }); } catch (e) { ok(); } });
      }).catch(function () {});
    }));
  }
  function play(k, at, vol, off) {
    if (!ac || !buf[k]) return;
    var s = ac.createBufferSource(), g = ac.createGain(); s.buffer = buf[k]; g.gain.value = vol == null ? 1 : vol;
    s.connect(g); g.connect(master);
    var now = ac.currentTime, when = at || now; off = off || 0;
    if (when < now) { off += now - when; when = now; }          // опоздали — начинаем с нужного места, пик не съезжает
    s.start(when, Math.min(off, s.buffer.duration - 0.01)); live.push(s);
    return g;
  }
  // надписи печатаются как на клавиатуре: щелчок на каждую букву, чуть разный по высоте и громкости
  function key(at, vol) {
    if (!ac || !buf.key || at < ac.currentTime) return;
    var s = ac.createBufferSource(), g = ac.createGain(); s.buffer = buf.key;
    s.playbackRate.value = 0.9 + Math.random() * 0.22; g.gain.value = vol * (0.75 + Math.random() * 0.35);
    s.connect(g); g.connect(master); s.start(at); live.push(s);
  }
  function stopAll() { live.forEach(function (s) { try { s.stop(); } catch (e) {} }); live = []; music = null; }
  function fadeMusic(to, at, tc) { if (music && ac) { try { music.gain.setTargetAtTime(to, Math.max(at || 0, ac.currentTime), tc); } catch (e) {} } }
  var music = null;
  // фоновая музыка тура (после «Войти», играет всё время): Kevin MacLeod — «Clean Soul», incompetech.com, CC BY 4.0
  var bgEl = null;
  function bgStart() {
    bgStop(); if (!ac) return;
    var a = new Audio('s/tour-music.mp3'); a.loop = true; a.preload = 'auto'; a.setAttribute('playsinline', '');
    try {
      var g = ac.createGain(); g.gain.value = 0; ac.createMediaElementSource(a).connect(g); g.connect(master);
      g.gain.setTargetAtTime(0.6, ac.currentTime + 0.4, 1.5);          // мягко нарастает
    } catch (e) { a.volume = 0.6; }
    var p = a.play(); if (p && p.catch) p.catch(function () {}); bgEl = a;
  }
  function bgStop() { if (bgEl) { try { bgEl.pause(); bgEl.removeAttribute('src'); bgEl.load(); } catch (e) {} bgEl = null; } }

  function show(el) { [gate, intro, sky].forEach(function (s) { s.classList.toggle('on', s === el); }); }
  function later(fn, ms) { timers.push(setTimeout(fn, ms)); }
  function doFlash() { flash.classList.remove('go'); void flash.offsetWidth; flash.classList.add('go'); }

  var ios = /iP(hone|ad|od)/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  var standalone = navigator.standalone || (window.matchMedia && matchMedia('(display-mode: standalone), (display-mode: fullscreen)').matches);

  // сцену собираем сразу, пока человек смотрит на первый экран
  var has3d = false;
  setTimeout(function () { has3d = !!(window.NKIntro && window.NKIntro.init($('gl3d'))); }, 30);

  function reset() {
    timers.forEach(clearTimeout); timers = []; stopAll(); running = false;
    if (window.NKIntro) window.NKIntro.stop();
    brand.classList.remove('on'); intro.classList.remove('branded'); enter.classList.remove('on', 'press', 'nudge');
    sky.classList.remove('in'); soon.classList.remove('on'); if (Fly) Fly.stop(); bgStop();
    show(gate);
  }

  function full() {            // Android/компьютер: на весь экран без строки браузера
    var d = document.documentElement, f = d.requestFullscreen || d.webkitRequestFullscreen;
    if (f && !document.fullscreenElement && !document.webkitFullscreenElement) {
      try { var r = f.call(d, { navigationUI: 'hide' }); if (r && r.then) r.then(lock).catch(function () {}); else lock(); } catch (e) {}
    }
  }
  function lock() { try { screen.orientation.lock('landscape').catch(function () {}); } catch (e) {} }

  function start() {
    if (running) return; running = true;
    full();
    show(intro);
    audio().then(function () {
      var I = window.NKIntro, TL = I.TL;
      var clock = ac ? function () { return ac.currentTime; } : function () { return performance.now() / 1000; };
      var t0 = clock() + 0.15;
      // своя музыка (сделана под это начало: современная, фортепиано, бас, лёгкий ритм) — сразу с касания; сцена идёт под неё, знак — на её финальном ударе
      music = play('music', t0, 0.9);
      var SP = I.SP, at = function (sceneT, k) { return t0 + sceneT * SP - PEAK[k]; };
      play('swoop', at((TL.swoop0 + TL.swoop1) / 2, 'swoop'), 0.7);   // камера пролетает к башне
      play('rise', at(TL.draw1, 'rise'), 0.55);                        // карандаш дорисовывает дом
      play('impact', at(TL.logo, 'impact'), 0.6);                      // появляется знак
      // звук надписей: главный заголовок печатается с клавиатурой (щелчок на букву); остальные надписи — без звука
      [].forEach.call(document.querySelectorAll('#ink text[data-a]'), function (el) {
        var fs = +el.getAttribute('font-size'), a = +el.getAttribute('data-a'), d = +(el.getAttribute('data-d') || 0.8);
        if (fs >= 30) {
          var txt = el.getAttribute('data-full') || el.textContent, n = txt.length;
          for (var i = 0; i < n; i++) if (txt[i] !== ' ') key(t0 + (a + d * (i + 1) / n) * SP - 0.02, 0.28);
        }
      });
      // «блип» — только когда появляется оранжевая точка с информацией; точки в один момент (ближе 0,25 с) — один звук на всех
      var dots = [].map.call(document.querySelectorAll('#ink circle.or[data-a]'), function (el) { return +el.getAttribute('data-a'); }).sort(function (x, y) { return x - y; });
      var lastDot = -9;
      dots.forEach(function (a) { if (a - lastDot >= 0.25) { play('blip', t0 + a * SP, 0.35); lastDot = a; } });
      if (has3d) I.start(clock, t0, showBrand); else later(showBrand, 600);
    });
  }
  function showBrand() {
    brand.classList.add('on'); intro.classList.add('branded');
    later(function () { enter.classList.add('on'); play('appear', 0, 0.45); later(nudge, 15000); }, 1300);   // кнопка «Войти» появилась — свой звук
  }
  // никто не нажал «Войти» — каждые 15 с кнопка дважды вспыхивает, на каждую вспышку — звук
  function nudge() {
    if (!enter.classList.contains('on') || enter.classList.contains('press')) return;
    enter.classList.remove('nudge'); void enter.offsetWidth; enter.classList.add('nudge');
    var n = ac ? ac.currentTime : 0;
    play('blip', n + 0.12, 0.4); play('blip', n + 0.62, 0.4);
    later(function () { enter.classList.remove('nudge'); }, 1100);
    later(nudge, 15000);
  }

  $('gateBtn').addEventListener('click', start);
  gate.addEventListener('click', function (e) { if (e.target === gate) start(); });

  enter.addEventListener('click', function () {
    if (enter.classList.contains('press')) return;
    play('enter', 0, 1); fadeMusic(0, 0, 0.25);
    play('clouds', 0, 0.8, PEAK.clouds - 0.5);                         // пик — когда открывается небо (0,5 с)
    if (navigator.vibrate) navigator.vibrate(12);
    enter.classList.add('press');
    Fly.prep(); bgStart();
    later(doFlash, 220);
    later(function () {
      show(sky);
      if (window.NKIntro) later(window.NKIntro.stop, 700);
      Fly.start();
      requestAnimationFrame(function () { requestAnimationFrame(function () { sky.classList.add('in'); }); });
    }, 480);
  });

  /* ---------- полёт дрона ----------
     остановка = видео, которое плывёт туда-обратно (кадр никогда не стоит);
     нажали — камера плавно возвращается к исходной точке остановки (обратное видео, ускоренно)
     и сразу без склейки летит дальше: последний кадр каждого куска = первый кадр следующего.
     Новая остановка = строка в STOPS + файлы f/idleN.mp4 (туда-обратно), f/backN.mp4 (обратно), f/goN.mp4 (перелёт в неё) */
  var STOPS = [
    { k: 'ЖК', t: 'Новый Квартал', s: 'Моздок · ул. Шевченко, 20', back: true },
    { k: 'ДВОР', t: 'Без машин', s: 'Детская площадка · сад · свет', go: ['go1'] },
    { k: 'КРОВЛЯ', t: 'Терраса', s: 'Лаунж · перголы · закат над городом', go: ['go2a', 'go2b'] },
    { k: 'КРОВЛЯ', t: 'Вечера на крыше', s: 'Кино под открытым небом', go: ['go3'] },
    { k: 'ФАСАД', t: 'Стеклянная башня', s: '8 этажей · сдача I кв. 2028', go: ['go4'] }
  ];
  var FV = '?v=38';
  var Fly = (function () {
    var box = $('fly'), poster = $('flyPoster'), tower = $('tower'), hint = $('hint'), cap = $('cap'), dotsEl = $('dots');
    var vids = {}, cur = 0, busy = false, nudgeT = null;
    dotsEl.innerHTML = STOPS.map(function () { return '<i></i>'; }).join('');
    function vid(name) {                       // видео создаём по мере надобности и держим загруженными
      if (vids[name]) return vids[name];
      var v = document.createElement('video');
      v.className = 'fv'; v.muted = true; v.playsInline = true; v.setAttribute('playsinline', ''); v.preload = 'auto';
      v.src = 'f/' + name + '.mp4' + FV; box.appendChild(v); vids[name] = v; return v;
    }
    function only(el) { [].forEach.call(box.children, function (x) { x.classList.toggle('on', x === el); }); }
    function frame(v, fn) {        // ждём, пока кадр реально нарисован, — только тогда переключаем (без мигания)
      var done = false, ok = function () { if (!done) { done = true; fn(); } };
      if (v.requestVideoFrameCallback) v.requestVideoFrameCallback(ok);
      v.addEventListener('playing', function h() { v.removeEventListener('playing', h); setTimeout(ok, 50); });
      setTimeout(function () { if (v.readyState >= 2) ok(); }, 900);   // запасной путь для iPhone
    }
    function run(v) { var p = v.play(); if (p && p.catch) p.catch(function () {}); }
    function unlock(v) {           // iPhone даёт запускать видео только из касания: «разогреваем» его в момент нажатия
      if (v._ok) return; v._ok = true; v.load();
      var p = v.play(); if (p && p.then) p.then(function () { if (v._hold) v.pause(); }).catch(function () { v._ok = false; });
      v._hold = true;
    }
    function caption(i) {
      $('capK').textContent = STOPS[i].k; $('capT').textContent = STOPS[i].t; $('capS').textContent = STOPS[i].s;
      cap.classList.add('on');
      [].forEach.call(dotsEl.children, function (d, j) { d.classList.toggle('on', j === i); });
    }
    function preload(i) {
      vid('idle' + i); if (STOPS[i].back) vid('back' + i);
      if (STOPS[i + 1]) STOPS[i + 1].go.forEach(vid);
    }
    // никто не нажимает — каждые 15 с кнопка дважды вспыхивает со звуком
    function nudge() {
      clearTimeout(nudgeT);
      nudgeT = setTimeout(function () {
        if (busy || !tower.classList.contains('on')) return;
        tower.classList.remove('nudge'); void tower.offsetWidth; tower.classList.add('nudge');
        var n = ac ? ac.currentTime : 0; play('blip', n + 0.05, 0.4); play('blip', n + 0.55, 0.4);
        nudge();
      }, 15000);
    }
    function arrive(i) {                       // прилетели на остановку i: плавание + кнопка
      cur = i; busy = false; preload(i);
      var v = vid('idle' + i); v._hold = false; v.loop = true; v.currentTime = 0; v.playbackRate = 1; run(v);
      frame(v, function () { if (!busy && cur === i) only(v); });
      caption(i); if (window.NKHud) NKHud.arrive(i);
      if (STOPS[i + 1]) { tower.classList.add('on'); if (i === 0) hint.classList.add('on'); nudge(); }
      else later(function () { soon.classList.add('on'); }, 3500);
    }
    function prep() { preload(0); var v = vid('idle0'); v.loop = true; run(v); vid('back0')._hold = true; unlock(vid('back0')); }
    function start() { only(poster); if (window.NKHud) NKHud.start(); arrive(0); }
    function chain(list, k, n) {               // перелёт: куски подряд, каждый начинается с последнего кадра предыдущего
      var v = vid(list[k]), moved = false; v._hold = false;
      try { v.currentTime = 0; } catch (e) {} v.playbackRate = 1; run(v);
      frame(v, function () {
        only(v);
        [].forEach.call(box.querySelectorAll('video'), function (x) { if (x !== v && !x.paused) x.pause(); });
        if (k === 0) [].forEach.call(dotsEl.children, function (d, j) { d.classList.toggle('on', j === n); });
      });
      function next() { if (moved) return; moved = true; v.onended = null; clearInterval(w); if (k + 1 < list.length) chain(list, k + 1, n); else arrive(n); }
      v.onended = next; v.onerror = next;
      var last = -1, still = 0, w = setInterval(function () {     // сторож: если видео встало — не зависаем, летим дальше
        if (v.currentTime === last) still++; else still = 0; last = v.currentTime;
        if (still > 16 || (v.duration && v.currentTime >= v.duration - 0.05)) next();
      }, 250);
    }
    function go() {
      if (busy || !STOPS[cur + 1]) return; busy = true; clearTimeout(nudgeT);
      play('click', 0, 1); play('swoop', 0, 0.7, PEAK.swoop - 1.2);
      tower.classList.remove('on', 'nudge'); hint.classList.remove('on'); cap.classList.remove('on');
      var n = cur + 1, list = STOPS[n].go, idle = vid('idle' + cur);
      if (window.NKHud) NKHud.fly(cur, n);
      list.concat('idle' + n).forEach(function (name) { var x = vid(name); x._hold = true; unlock(x); });   // в момент касания
      if (STOPS[cur].back) {                   // небо: плавание туда-обратно — возвращаемся обратным видео от текущей точки
        var back = vid('back' + cur), T = back.duration || 5, L = idle.duration || 2 * T, t = idle.currentTime || 0;
        var pos = t < L / 2 ? t : L - t;
        back._hold = false; back.playbackRate = 2.2;
        if (back.readyState >= 1) { try { back.currentTime = Math.max(0, Math.min(T - 0.05, T - pos)); } catch (e) {} }
        var done = false, fin = function () { if (done) return; done = true; back.onended = null; clearInterval(w); chain(list, 0, n); };
        back.onended = fin; back.onerror = fin;
        run(back);
        frame(back, function () { only(back); idle.pause(); });
        var last = -1, still = 0, w = setInterval(function () {
          if (back.currentTime === last) still++; else still = 0; last = back.currentTime;
          if (still > 12 || (back.duration && back.currentTime >= back.duration - 0.05)) fin();
        }, 250);
      } else {                                 // петля: быстро доигрываем до её конца (= исходная точка) и летим дальше
        idle.loop = false; idle.playbackRate = 3;
        var gone = false, nx = function () { if (gone) return; gone = true; idle.onended = null; clearInterval(w2); chain(list, 0, n); };
        if (idle.paused || idle.ended) nx();
        else {
          idle.onended = nx;
          var l2 = -1, s2 = 0, w2 = setInterval(function () {
            if (idle.currentTime === l2) s2++; else s2 = 0; l2 = idle.currentTime;
            if (s2 > 8 || (idle.duration && idle.currentTime >= idle.duration - 0.05)) nx();
          }, 250);
        }
      }
    }
    function stop() {
      clearTimeout(nudgeT); if (window.NKHud) NKHud.stop();
      [].forEach.call(box.querySelectorAll('video'), function (v) { try { v.pause(); v.onended = v.onseeked = null; } catch (e) {} });
      busy = false; cur = 0; only(poster); cap.classList.remove('on'); tower.classList.remove('on', 'nudge'); hint.classList.remove('on');
    }
    tower.addEventListener('click', go);
    return { prep: prep, start: start, stop: stop };
  })();
  $('again').addEventListener('click', reset);

  // iPhone/iPad в браузере: маленькая подсказка, как открыть на весь экран (начало всё равно показывается всегда)
  if (ios && !standalone) $('gateIos').classList.add('on');

  // вышли из программы (свернули, заблокировали) — звук сразу тихо выключаем, при возвращении всё сначала
  // вышли из программы: звук плавно гасим за доли секунды (резкий обрыв и даёт неприятный щелчок),
  // потом звук полностью закрываем — при возврате всё начинается заново с экрана «Коснитесь»
  var leaving = false;
  function away(e) {
    if (e && e.type === 'visibilitychange' && document.visibilityState !== 'hidden') return;
    if (leaving) return; leaving = true;
    var c = ac, m = master, l = live;
    ac = null; master = null; buf = {}; live = []; music = null;
    if (c && m) {
      try { var n = c.currentTime; m.gain.cancelScheduledValues(n); m.gain.setValueAtTime(m.gain.value, n); m.gain.linearRampToValueAtTime(0, n + 0.03);
        l.forEach(function (s) { try { s.stop(n + 0.05); } catch (x) {} }); } catch (x) {}
      setTimeout(function () { try { c.close(); } catch (x) {} }, 90);
    }
    reset();
    setTimeout(function () { leaving = false; }, 120);
  }
  document.addEventListener('visibilitychange', away);
  window.addEventListener('pagehide', away);
  if (ios && standalone) window.addEventListener('blur', away);   // на iPhone-программе — как только начали уходить

  // повернули в горизонталь — всё сначала
  var mq = window.matchMedia('(orientation: portrait) and (max-width: 900px)');
  var onChange = function () { if (!mq.matches) reset(); };
  if (mq.addEventListener) mq.addEventListener('change', onChange); else mq.addListener(onChange);

  // офлайн и обновления: новая версия подхватывается сама
  if ('serviceWorker' in navigator && (location.protocol === 'https:' || location.hostname === 'localhost')) {
    navigator.serviceWorker.register('sw.js').then(function (r) { r.update(); }).catch(function () {});
    var had = !!navigator.serviceWorker.controller;
    navigator.serviceWorker.addEventListener('controllerchange', function () {
      if (had && !sessionStorage.getItem('nk-upd')) { try { sessionStorage.setItem('nk-upd', '1'); } catch (e) {} location.reload(); }
    });
  }
})();
