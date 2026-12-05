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
    sky.classList.remove('in'); soon.classList.remove('on'); if (Fly) Fly.stop();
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
    Fly.prep();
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
     и сразу без склейки летит дальше: последний кадр каждого куска = первый кадр следующего */
  var Fly = (function () {
    var V = { idle: $('vIdle0'), back: $('vBack0'), go: $('vGo1') }, poster = $('flyPoster'), end = $('flyEnd');
    var tower = $('tower'), hint = $('hint'), cap = $('cap'), dots = $('dots').children, busy = false;
    var all = [poster, V.idle, V.back, V.go, end];
    function only(el) { all.forEach(function (x) { x.classList.toggle('on', x === el); }); }
    function frame(v, fn) {        // ждём, пока кадр реально нарисован, — только тогда переключаем (без мигания)
      if (v.requestVideoFrameCallback) v.requestVideoFrameCallback(function () { fn(); });
      else setTimeout(fn, 60);
    }
    function prep() { [V.idle, V.back, V.go].forEach(function (v) { try { v.load(); } catch (e) {} }); }
    function start() {
      busy = false; only(poster);
      cap.classList.add('on'); tower.classList.add('on'); hint.classList.add('on');
      [].forEach.call(dots, function (d, i) { d.classList.toggle('on', i === 0); });
      V.idle.currentTime = 0; V.idle.playbackRate = 1;
      var p = V.idle.play(); if (p && p.catch) p.catch(function () {});
      frame(V.idle, function () { if (!busy) only(V.idle); });
    }
    function go() {
      if (busy) return; busy = true;
      play('click', 0, 1); play('swoop', 0, 0.7, PEAK.swoop - 1.2);
      tower.classList.remove('on'); hint.classList.remove('on'); cap.classList.remove('on');
      var T = V.back.duration || 5, t = V.idle.currentTime || 0, L = V.idle.duration || 2 * T;
      var pos = t < L / 2 ? t : L - t;                       // где сейчас камера на остановке
      V.back.playbackRate = 2.2;
      V.back.currentTime = Math.max(0, Math.min(T - 0.05, T - pos));
      V.back.onseeked = function () {
        V.back.onseeked = null;
        var p = V.back.play(); if (p && p.catch) p.catch(function () {});
        frame(V.back, function () { only(V.back); V.idle.pause(); });
      };
      V.back.onended = function () {
        V.go.currentTime = 0;
        var p = V.go.play(); if (p && p.catch) p.catch(function () {});
        frame(V.go, function () { only(V.go); dots[0].classList.remove('on'); dots[1].classList.add('on'); });
      };
      V.go.onended = function () {
        only(end);                                            // последний кадр, дальше он медленно плывёт
        $('capK').textContent = 'ДВОР'; $('capT').textContent = 'Без машин'; $('capS').textContent = 'Детская площадка · сад · свет';
        cap.classList.add('on');
        later(function () { soon.classList.add('on'); }, 2600);
      };
    }
    function stop() {
      [V.idle, V.back, V.go].forEach(function (v) { try { v.pause(); v.onended = v.onseeked = null; } catch (e) {} });
      busy = false; only(poster); cap.classList.remove('on'); tower.classList.remove('on'); hint.classList.remove('on');
      $('capK').textContent = 'ЖК'; $('capT').textContent = 'Новый Квартал'; $('capS').textContent = 'Моздок · ул. Шевченко, 20';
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
