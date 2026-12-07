(function () {
  'use strict';
  if (window.NKWeb) {                       // открыто во вкладке браузера — тур не запускаем (только экран установки, см. js/app.js)
    if ('serviceWorker' in navigator && location.protocol === 'https:') navigator.serviceWorker.register('sw.js').catch(function () {});
    return;
  }
  var $ = function (id) { return document.getElementById(id); };
  var gate = $('gate'), intro = $('intro'), sky = $('sky');
  var enter = $('enter'), brand = $('brand'), flash = $('flash'), soon = $('soon');
  var timers = [], running = false;

  /* ---------- звук: Web Audio, всё по одним часам со сценой ---------- */
  var FILES = { music: 's/music.mp3', enter: 's/enter.mp3', click: 's/click.mp3',
    swoop: 's/swoop.mp3', rise: 's/rise.mp3', impact: 's/impact.mp3', clouds: 's/clouds.mp3', zoom: 's/zoom.mp3', key: 's/key.mp3', blip: 's/blip.mp3', appear: 's/appear.mp3',
    // звонок в дверь (вход в квартиру), лифт, свой звук у каждой комнаты (свой синтез, scratchpad/sfx/mk.py)
    bell: 's/bell.mp3?v=1', lding: 's/lding.mp3?v=1', ldoor: 's/ldoor.mp3?v=1', rkitchen: 's/rkitchen.mp3?v=1', rbath: 's/rbath.mp3?v=1',
    rloggia: 's/rloggia.mp3?v=1', rbed: 's/rbed.mp3?v=1', rliving: 's/rliving.mp3?v=1', rhall: 's/rhall.mp3?v=1',
    xstar: 's/xstar.mp3?v=1', xbells: 's/xbells.mp3?v=1' };   // новогодний огонёк и бубенцы саней (первый кадр)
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
  // звук перелёта: мягкий ветер/воздух дрона (синтез, без файла) — длится ровно столько, сколько кусок полёта,
  // плавно нарастает, на середине чуть светлее (быстрее), к концу стихает вместе с торможением камеры
  var noiseBuf = null;
  function wind(dur, vol) {
    if (!ac) return;
    try {
      dur = Math.max(1.2, dur); vol = vol || 0.16;
      if (!noiseBuf || noiseBuf.sampleRate !== ac.sampleRate) {
        var n = ac.sampleRate * 3, b = ac.createBuffer(2, n, ac.sampleRate);
        for (var ch = 0; ch < 2; ch++) { var d = b.getChannelData(ch), l = 0; for (var i = 0; i < n; i++) { l = (l + 0.02 * (Math.random() * 2 - 1)) / 1.02; d[i] = l * 3.5; } }
        noiseBuf = b;
      }
      var t = ac.currentTime, s = ac.createBufferSource(), f = ac.createBiquadFilter(), lp = ac.createBiquadFilter(), g = ac.createGain();
      s.buffer = noiseBuf; s.loop = true; s.playbackRate.value = 0.9 + Math.random() * 0.2;
      f.type = 'bandpass'; f.Q.value = 0.5; lp.type = 'lowpass'; lp.frequency.value = 900;
      f.frequency.setValueAtTime(200, t); f.frequency.linearRampToValueAtTime(380, t + dur * 0.45); f.frequency.linearRampToValueAtTime(220, t + dur);
      var up = Math.min(0.9, dur * 0.3);
      g.gain.setValueAtTime(0.0001, t); g.gain.linearRampToValueAtTime(vol, t + up);
      g.gain.setValueAtTime(vol, t + Math.max(up, dur * 0.6)); g.gain.linearRampToValueAtTime(0.0001, t + dur + 0.35);
      s.connect(f); f.connect(lp); lp.connect(g); g.connect(master);
      s.start(t); s.stop(t + dur + 0.4); live.push(s);
    } catch (e) {}
  }
  function stopAll() { live.forEach(function (s) { try { s.stop(); } catch (e) {} }); live = []; music = null; }
  function fadeMusic(to, at, tc) { if (music && ac) { try { music.gain.setTargetAtTime(to, Math.max(at || 0, ac.currentTime), tc); } catch (e) {} } }
  var music = null;
  // v107 озвучка (голос «Олена»; английский — s/vo/en/, голос «Emily»): каждая фраза звучит один раз за заход; вышли из программы и вошли снова — звучит заново.
  // Новая фраза или переход обрывают текущую (мягко). Файлы s/vo/<ключ>.mp3: n0..n4 — точки тура, park/yard/roof — 360°, k1a..k3a — квартиры.
  var voSaid = {}, voCur = null, voTok = 0, voOff = false;
  function voStop() {
    voTok++;
    if (voCur) { try { var n = voCur.c.currentTime; voCur.g.gain.setTargetAtTime(0, n, 0.07); voCur.s.stop(n + 0.4); } catch (e) {} voCur = null; bgDuck(false); }
  }
  function vo(k, delay) {
    if (voOff || voSaid[k] || !ac || !master) return;
    voSaid[k] = 1; voStop(); var tok = voTok, c = ac, m = master;
    fetch('s/vo/' + (window.NKLang === 'en' ? 'en/' : '') + k + '.mp3?v=3').then(function (r) { if (!r.ok) throw 0; return r.arrayBuffer(); }).then(function (b) {
      c.decodeAudioData(b, function (d) {
        if (tok !== voTok || ac !== c) { delete voSaid[k]; return; }      // ушли раньше, чем фраза началась — скажет в следующий раз
        try {
          var src = c.createBufferSource(), g = c.createGain(); src.buffer = d; g.gain.value = 1; src.connect(g); g.connect(m);
          src.start(c.currentTime + (delay || 0)); voCur = { s: src, g: g, c: c }; bgDuck(true);
          src.onended = function () { if (voCur && voCur.s === src) { voCur = null; bgDuck(false); } };
        } catch (e) {}
      }, function () { delete voSaid[k]; });
    }).catch(function () { delete voSaid[k]; });
  }
  function voMute(on) { voOff = !!on; if (voOff) voStop(); }
  window.NKSfx = function (k, vol, delay) { if (ac) play(k, ac.currentTime + (delay || 0), vol); };
  window.NKVo = { say: vo, stop: voStop, mute: voMute, off: function () { return voOff; } };
  // фоновая музыка тура (после «Войти», играет всё время): Kevin MacLeod — «Reawakening», incompetech.com, CC BY 4.0 (v108, выбор Абдуллы)
  var bgEl = null, bgG = null, BGV = 0.5, BGD = 0.2;   // обычная громкость и громкость под голосом диктора
  function bgDuck(on) { if (bgG && ac) { try { bgG.gain.setTargetAtTime(on ? BGD : BGV, ac.currentTime, on ? 0.25 : 0.8); } catch (e) {} } }
  function bgStart() {
    bgStop(); if (!ac) return;
    var a = new Audio('s/tour-music.mp3?m=3'); a.loop = true; a.preload = 'auto'; a.setAttribute('playsinline', '');
    try {
      var g = ac.createGain(); g.gain.value = 0; ac.createMediaElementSource(a).connect(g); g.connect(master);
      bgG = g; g.gain.setTargetAtTime(voCur ? BGD : BGV, ac.currentTime + 0.4, 1.5);          // мягко нарастает
    } catch (e) { a.volume = 0.35; }
    var p = a.play(); if (p && p.catch) p.catch(function () {}); bgEl = a;
  }
  function bgStop() { bgG = null; if (bgEl) { try { bgEl.pause(); bgEl.removeAttribute('src'); bgEl.load(); } catch (e) {} bgEl = null; } }

  function show(el) { [gate, intro, sky].forEach(function (s) { s.classList.toggle('on', s === el); }); }
  function later(fn, ms) { timers.push(setTimeout(fn, ms)); }
  function doFlash() { flash.classList.remove('go'); void flash.offsetWidth; flash.classList.add('go'); }

  var ios = /iP(hone|ad|od)/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  var standalone = navigator.standalone || (window.matchMedia && matchMedia('(display-mode: standalone), (display-mode: fullscreen)').matches);

  // сцену собираем сразу, пока человек смотрит на первый экран
  var has3d = false;
  setTimeout(function () { has3d = !!(window.NKIntro && window.NKIntro.init($('gl3d'))); }, 30);

  function reset() {
    voSaid = {}; voStop(); if (window.NKGlowReset) window.NKGlowReset();   // новый заход: озвучка и подсветка окон — заново
    timers.forEach(clearTimeout); timers = []; stopAll(); running = false;
    // свернули/повернули телефон: VR, панорама и окна тоже закрываются — иначе при возврате поверх начала висел чёрный кадр
    try { if (window.NKVR && NKVR.active()) NKVR.off(); if (window.NKPano && NKPano.isOn()) NKPano.close(); } catch (e) {}
    ['plan', 'aptCard'].forEach(function (id) { var x = document.getElementById(id); if (x) x.classList.remove('on'); });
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
    if (running || !gate.classList.contains('ready')) return; running = true;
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
     точка = видео, которое всё время плывёт (кадр никогда не стоит). Переход = настоящий полёт дрона:
     последний кадр каждого куска = первый кадр следующего, поэтому склеек не видно.
     «Дальше» (кнопка на доме), «Назад» (слева) и точки на кадре (боковые места: двор близко, паркинг…)
     — всё это рёбра между точками: { to: точка, via: [куски полёта] }.
     Новая точка = строка в NODES + её видео в f/ (idle… — плавание, остальные — перелёты) + размер в SIZE. */
  var NODES = {
    0: { hud: 0, k: 'ЖК', t: 'Новый Квартал', s: 'Моздок · ул. Шевченко, 20', idle: 'idle0', ping: true,
      next: { to: 1, via: ['go1'], l: 'Во двор' } },
    1: { hud: 1, k: 'ДВОР', t: 'Без машин', s: 'Детская площадка · сад · свет', idle: 'idle1',
      next: { to: 2, via: ['go2'], l: 'На крышу', x: 59, y: 35, side: 'l' }, back: { to: 0, via: ['b1'] }, apts: 'y',
      pins: [{ x: 50, y: 82, t: 'Двор без машин 360°', pano: 'yard1', l: 'двор без машин' },
             { x: 79, y: 80, t: 'Подземный паркинг 360°', pano: 'park', l: 'подземный паркинг' }] },
    2: { hud: 2, k: 'КРОВЛЯ', t: 'Терраса', s: 'Лаунж · перголы · закат над городом', idle: 'idle2',
      next: { to: 3, via: ['go3'], l: 'Кино на крыше' }, back: { to: 1, via: ['b2'] } },
    3: { hud: 3, k: 'КРОВЛЯ', t: 'Вечера на крыше', s: 'Кино под открытым небом', idle: 'idle3',
      next: { to: 4, via: ['go4'], l: 'Весь фасад' }, back: { to: 2, via: ['b3'] } },
    4: { hud: 4, k: 'ФАСАД', t: 'Стеклянная башня', s: '8 этажей · сдача I кв. 2028', idle: 'idle4',
      back: { to: 3, via: ['b4'] }, apts: true,
      pins: [{ x: 80, y: 91, t: 'Подземный паркинг 360°', pano: 'park', l: 'подземный паркинг' }] },
    y: { hud: 1, k: 'ДВОР', t: 'Двор без машин', s: 'Скамейки · качели · горка', idle: 'idley',
      back: { to: 1, via: ['yout'] },
      panel: { t: 'Двор без машин', rows: [['Машины', 'только под землёй'], ['Для детей', 'качели, горка'], ['Для взрослых', 'скамейки в тени'], ['Безопасность', 'закрытый двор']] } },
    p: { hud: 1, k: 'ПАРКИНГ', t: 'Подземный', s: 'Лифт с паркинга прямо на этаж', idle: 'idlep',
      back: { to: 4, via: ['pout'] }, pins: [],
      panel: { t: 'Паркинг', rows: [['Тип', 'подземный, тёплый'], ['Въезд', 'из-под двора'], ['Лифт', 'с паркинга на этаж'], ['Двор', 'остаётся без машин']] } }
  };
  // на gradosfera.com страница тура лежит на хостинге сайта, а тяжёлые видео и панорамы (≈67 МБ) берутся с нашего сервера —
  // хостинг сайта они не нагружают; один раз скачались — дальше лежат в памяти телефона
  var CDN = /(^|\.)gradosfera\.com$/.test(location.hostname) ? 'https://186-246-61-173.sslip.io/preview/tour2/' : '';
  window.NK_CDN = CDN;
  // VPN: браузер сам про VPN не знает. Сервер говорит, из какой страны адрес и какое там время;
  // время на телефоне не из этой страны (или телефон в России, а адрес не российский) — почти наверняка VPN: коротко предупреждаем.
  (function () {
    if (!(CDN || window.NK_VPN_TEST)) return;
    var tz = ''; try { tz = Intl.DateTimeFormat().resolvedOptions().timeZone || ''; } catch (e) {}
    var ruTz = /^(Europe\/(Moscow|Simferopol|Kaliningrad|Samara|Volgograd|Saratov|Ulyanovsk|Astrakhan|Kirov)|Asia\/(Yekaterinburg|Omsk|Novosibirsk|Barnaul|Tomsk|Novokuznetsk|Krasnoyarsk|Irkutsk|Chita|Yakutsk|Khandyga|Vladivostok|Ust-Nera|Magadan|Sakhalin|Srednekolymsk|Kamchatka|Anadyr))$/.test(tz);
    var off = -new Date().getTimezoneOffset();
    var url = window.NK_VPN_TEST || CDN.replace(/preview\/tour2\/$/, 'api/ru-ip');
    fetch(url, { cache: 'no-store' }).then(function (r) { return r.json(); }).then(function (j) {
      var vpn = (ruTz && j.ru === false) || (j.cc && j.offs && j.offs.length && j.offs.indexOf(off) < 0);
      if (!vpn) return;
      var m = document.createElement('div'); m.className = 'vpn';
      m.innerHTML = '<b>Похоже, включён VPN</b><span>С ним тур грузится медленно. Лучше выключите VPN.</span>';
      document.body.appendChild(m);
      var off2 = function () { m.classList.remove('on'); setTimeout(function () { m.remove(); }, 600); };
      m.addEventListener('click', off2); setTimeout(function () { m.classList.add('on'); }, 50); setTimeout(off2, 9000);
    }).catch(function () {});
  })();
  var FV = '?v=154';
  var Fly = (function () {
    // Два видео-слоя (А/Б): следующий кусок грузится в скрытый слой и показывается, только когда его кадр реально нарисован.
    // Все куски заранее скачиваются в память по очереди (iPhone сам заранее не грузит) — поэтому нажатие срабатывает сразу.
    var box = $('fly'), poster = $('flyPoster'), tower = $('tower'), hint = $('hint'), cap = $('cap'), dotsEl = $('dots');
    var backBtn = $('navBack'), pinsEl = $('pins'), tip = $('pinTip');
    var A = mk(), B = mk(), front = null, cur = 0, busy = false, nudgeT = null, gen = 0, epoch = 0, ivs = [];
    var blobs = {}, loading = {}, qi = 0, qOn = false;
    // сначала — основной маршрут (по нему считаются проценты на первом экране), потом тихо в фоне — остальное
    // всё грузится ДО старта (иначе боковые переходы и «Назад» подгружались бы на ходу и подвисали)
    var MAIN = ['idle0', 'go1', 'idle1', 'b1', 'go2', 'idle2', 'b2', 'go3', 'idle3', 'b3', 'go4', 'idle4', 'b4'];
    dotsEl.innerHTML = [0, 1, 2, 3, 4].map(function () { return '<i></i>'; }).join('');
    function mk() {
      var v = document.createElement('video');
      v.className = 'fv'; v.muted = true; v.defaultMuted = true; v.playsInline = true;
      v.setAttribute('playsinline', ''); v.setAttribute('muted', ''); v.preload = 'auto';
      box.appendChild(v); return v;
    }
    // видео лежат в памяти телефона (Cache Storage): скачиваются один раз, дальше тур открывается сразу.
    // Если видео поменяются — поднять VV (старый кэш удалится сам).
    var VV = '1', VC = 'nk-video-' + VV;
    var SIZE = { idle0: 3816408, go1: 3378439, idle1: 2767907, go2: 6621919, idle2: 2336497, go3: 4739056, idle3: 2719797, go4: 4911682, idle4: 740373, b1: 2530656, b2: 4056548, b3: 3816466, b4: 5776114 };
    var EXTRA = Object.keys(SIZE).filter(function (k) { return MAIN.indexOf(k) < 0; });
    var ORDER = MAIN.concat(EXTRA);
    var TOTAL = 0, got = {}, allDone = false, onAll = [];
    MAIN.forEach(function (k) { TOTAL += SIZE[k]; got[k] = 0; });
    var VER = { b4: 5, go3: 5, idle2: 3, go4: 5, idle4: 5 };   // v89: подлёт кино→фасад одним видео, фасад целиком
    ['idle0','idle1','idle2','idle3','idle4','go1','go2','go3','go4','b1','b2','b3','b4'].forEach(function (k) { VER['n_' + k] = 5; });   // ночь v81: вернули прежнюю ночь (свет, гирлянды на крыше); новые только подлёт к фасаду и фасад
    VER.n_idle4 = 6; VER.n_go4 = 6; VER.n_b4 = 6;   // v89: ночь — подлёт одним видео к широкому фасаду   // ночь v77: фасад со светодиодными линиями застройщика (ИИ-видео из фото), подлёт/отлёт — плавный переход   // ночь v66: ровная яркость    // поменяли один кусок — поднять его номер здесь (скачается только он)
    // перелёты идут быстрее (×1,3), неподвижные кадры в начале/конце куска пропускаем — дрон не «зависает»
    var RATE = 1.3;
    var CUT = { go1: [0.29, 4.19], go2: [0, 3.85], go3: [0, 0], go4: [0, 0], b1: [0.12, 3.15], b2: [0.12, 3.44], b3: [0, 3.1], b4: [0, 0], yin: [0, 3.65], yout: [0, 3.27] };
    function url(n) { return CDN + 'f/' + n + '.mp4?vv=' + VV + (VER[n] ? '.' + VER[n] : ''); }
    // ночь: те же 13 кусков полёта, перекрашенные в ночь (f/n_*.mp4) — тот же путь дрона, кадр в кадр. Лифт и паркинг — только день.
    var NS = {}; Object.keys(SIZE).forEach(function (k) { NS[k] = 1; });
    var night = false;   // тур всегда начинается днём; ночь — только кнопкой
    window.NK_NIGHT = night;
    function nm(n) { return night && NS[n] ? 'n_' + n : n; }
    function progress() {
      var sum = 0; for (var k in got) sum += Math.min(got[k], SIZE[k]);
      var p = Math.min(100, Math.floor(sum / TOTAL * 100));
      if (allDone) p = 100;
      $('loadPct').textContent = p + '%'; $('gPct').textContent = p + '%'; $('gBar').style.width = p + '%';
      $('rotLoad').textContent = p < 100 ? 'Пока загружаем тур: ' + p + '%' : 'Тур загружен ✓';
      $('loadArc').style.strokeDashoffset = (1 - p / 100).toFixed(4);
    }
    function count(n, add) { n = n.replace(/^n_/, ''); if (n in got) { got[n] = add == null ? SIZE[n] : got[n] + add; progress(); } }
    function download(n, cache) {              // с подсчётом байтов — для процентов
      return fetch(url(n)).then(function (r) {
        if (!r.ok) throw 0;
        if (!r.body || !r.body.getReader) return r.blob().then(function (b) { count(n); return b; });
        var rd = r.body.getReader(), parts = [];
        return (function pumpRead() {
          return rd.read().then(function (x) {
            if (x.done) return new Blob(parts, { type: 'video/mp4' });
            parts.push(x.value); count(n, x.value.byteLength); return pumpRead();
          });
        })();
      }).then(function (b) {
        if (cache) cache.put(url(n), new Response(b, { headers: { 'Content-Type': 'video/mp4', 'Content-Length': String(b.size) } })).catch(function () {});
        return b;
      });
    }
    function get(n) {                          // кусок: из памяти телефона или из сети → ссылка blob:
      if (blobs[n]) return Promise.resolve(blobs[n]);
      if (loading[n]) return loading[n];
      var open = window.caches ? caches.open(VC).catch(function () { return null; }) : Promise.resolve(null);
      return (loading[n] = open.then(function (c) {
        return (c ? c.match(url(n)).catch(function () { return null; }) : Promise.resolve(null)).then(function (hit) {
          if (hit) return hit.blob().then(function (b) { count(n); return b; });
          return download(n, c);
        });
      }).then(function (b) { return (blobs[n] = URL.createObjectURL(b)); })
        .catch(function () { delete loading[n]; count(n); return url(n); }));
    }
    // панорамы паркинга — тоже до старта (в кэш браузера), чтобы паркинг открывался сразу
    var PANO = { 'pano/p1.jpg?v=2': 1046136, 'pano/p4.jpg?v=2': 1206528, 'pano/p5.jpg?v=2': 1166157, 'pano/p2.jpg?v=2': 1593677, 'pano/p3.jpg?v=1': 1358328, 'pano/y1.jpg?v=2': 2734257, 'pano/y2.jpg?v=2': 2495198, 'pano/r1.jpg?v=1': 1472227 }, panoDone = false;
    Object.keys(PANO).forEach(function (k) { TOTAL += PANO[k]; got[k] = 0; SIZE[k] = PANO[k]; });
    function loadPano(cb) {
      var ks = Object.keys(PANO), i = 0;
      (function next() {
        if (i >= ks.length) { panoDone = true; cb(); return; }
        var k = ks[i++];
        fetch(CDN + k).then(function (r) { return r.blob(); }).then(function () { count(k); next(); }).catch(function () { count(k); next(); });
      })();
    }
    function pump() {                          // скачиваем по одному, по порядку полёта
      if (qOn) return;
      if (qi >= MAIN.length && !panoDone) { qOn = true; loadPano(function () { qOn = false; pump(); }); return; }
      if (qi >= MAIN.length && !allDone) { allDone = true; progress(); gate.classList.add('ready'); var f = onAll; onAll = []; f.forEach(function (fn) { fn(); }); }
      if (qi >= ORDER.length) return;
      qOn = true;
      get(nm(ORDER[qi])).then(function () { qi++; qOn = false; pump(); });
    }
    function whenAll(fn) { if (allDone) fn(); else onAll.push(fn); }
    (function () {                             // подпись на экране загрузки: сколько видео и мегабайт
      var mb = Math.round(TOTAL / 1048576);
      [].forEach.call(document.querySelectorAll('.vsum'), function (e) { e.textContent = MAIN.length + ' видео и 7 панорам 360° · ' + mb + ' МБ'; });
    })();
    function load() {                          // старт загрузки — сразу при открытии страницы
      try { if (navigator.storage && navigator.storage.persist) navigator.storage.persist(); } catch (e) {}
      if (window.caches) {
        caches.keys().then(function (ks) { ks.forEach(function (k) { if (/^nk-video-/.test(k) && k !== VC) caches.delete(k); }); }).catch(function () {});
        var want = {}; Object.keys(SIZE).forEach(function (k) { want[new URL(url(k), location.href).href] = 1; if (NS[k]) want[new URL(url('n_' + k), location.href).href] = 1; });   // старые версии кусков — удалить
        caches.open(VC).then(function (c) { return c.keys().then(function (rs) { rs.forEach(function (r) { if (!want[r.url]) c.delete(r); }); }); }).catch(function () {});
      }
      pump();
    }
    function run(v) { var p = v.play(); if (p && p.catch) p.catch(function () {}); }
    function frame(v, fn) {                    // ждём, пока кадр реально нарисован (без мигания)
      var done = false, ok = function () { if (!done) { done = true; fn(); } };
      if (v.requestVideoFrameCallback) v.requestVideoFrameCallback(ok);
      v.addEventListener('playing', function h() { v.removeEventListener('playing', h); setTimeout(ok, 60); });
      setTimeout(function () { if (v.readyState >= 2) ok(); }, 1200);
    }
    function swap(v, fade) {                   // fade: новый кусок плавно проявляется поверх (переход начинается сразу)
      var old = front; front = v;
      v.style.zIndex = 2; if (old && old !== v) old.style.zIndex = 1;
      v.classList.toggle('fade', !!fade); v.classList.add('on');
      var rest = function () { [A, B, poster].forEach(function (x) { if (x !== front) { x.classList.remove('on'); if (x.pause) x.pause(); } }); };
      if (fade) setTimeout(function () { if (front === v) rest(); }, 450); else rest();
      sky.classList.remove('wait');
    }
    function show(name, o, cb) {               // кусок в скрытый слой → играет → как нарисован, показываем
      var v = front === A ? B : A, my = ++gen; name = nm(name);
      if (!blobs[name]) sky.classList.add('wait');
      get(name).then(function (src) {
        if (my !== gen) return;
        v.onended = null; v.loop = !!o.loop;
        var go = function () {
          if (my !== gen) return;
          var at = typeof o.at === 'function' ? o.at(v) : (o.at || 0);
          try { if (Math.abs(v.currentTime - at) > 0.04) v.currentTime = at; } catch (e) {}
          v.playbackRate = o.rate || 1; run(v);
          frame(v, function () { if (my === gen) { swap(v, o.fade); if (cb) cb(v); } });
        };
        if (v.getAttribute('src') !== src) { v.src = src; v.addEventListener('loadedmetadata', function h() { v.removeEventListener('loadedmetadata', h); go(); }); }
        else go();
      });
    }
    function onEnd(v, fn, end) {               // конец куска (или точка end); сторож — если видео встало, не зависаем
      var ep = epoch, done = false, last = -1, still = 0;
      var f = function () { if (done) return; done = true; v.onended = null; clearInterval(w); if (ep === epoch) fn(); };
      v.onended = f;
      if (end) (function chk() { if (done) return; if (v.currentTime >= end - 0.03) f(); else requestAnimationFrame(chk); })();
      var w = setInterval(function () {
        if (v.currentTime === last) still++; else still = 0; last = v.currentTime;
        if (still > 16 || (v.duration && v.currentTime >= v.duration - 0.06)) f();
      }, 250);
      ivs.push(w);
    }
    function caption(id) {
      var nd = NODES[id];
      $('capK').textContent = nd.k; $('capT').textContent = nd.t; $('capS').textContent = nd.s;
      cap.classList.add('on');
      [].forEach.call(dotsEl.children, function (d, j) { d.classList.toggle('on', j === nd.hud); });
    }
    function nudge() {                         // никто не нажимает — каждые 15 с кнопка дважды вспыхивает со звуком
      clearTimeout(nudgeT);
      nudgeT = setTimeout(function () {
        if (busy || !tower.classList.contains('on')) return;
        tower.classList.remove('nudge'); void tower.offsetWidth; tower.classList.add('nudge');
        var n = ac ? ac.currentTime : 0; play('blip', n + 0.05, 0.4); play('blip', n + 0.55, 0.4);
        nudge();
      }, 15000);
    }
    // точки на кадре: координаты в % от кадра 16:9; видео растянуто «cover», поэтому пересчитываем под экран
    function placePins() {
      var W = sky.clientWidth, H = sky.clientHeight, s = Math.max(W / 16, H / 9) * fitK(), w = 16 * s, h = 9 * s;
      var nx = NODES[cur] && NODES[cur].next;                 // кнопка «дальше» — там, куда летим (например, на крыше)
      if (nx && nx.x != null) { tower.style.left = ((W - w) / 2 + w * nx.x / 100) + 'px'; tower.style.top = ((H - h) / 2 + h * nx.y / 100) + 'px'; }
      else { tower.style.left = ''; tower.style.top = ''; }
      tower.classList.toggle('lft', !!(nx && nx.side === 'l'));   // подпись слева от точки — чтобы не залезала под панель справа
      [].forEach.call(pinsEl.children, function (p) {
        var x = (W - w) / 2 + w * p._x / 100, y = (H - h) / 2 + h * p._y / 100;
        x = Math.max(70, Math.min(W - 70, x)); y = Math.max(70, Math.min(H - 60, y));
        p.style.left = x + 'px'; p.style.top = y + 'px';
      });
    }
    function pins(id) {
      var list = (NODES[id].pins || []).filter(function (pn) { return !pn.go || has(pn.go); });
      pinsEl.innerHTML = ''; tip.classList.remove('on');
      list.forEach(function (pn, j) {
        var b = document.createElement('button');
        b.className = 'pin' + (pn.go || pn.pano ? ' go' : ''); b._x = pn.x; b._y = pn.y;
        b.innerHTML = '<i></i><span>' + pn.t + (pn.go || pn.pano ? ' <b>›</b>' : '') + '</span>';
        b.style.setProperty("--d", (0.9 + j * 0.35) + "s");
        b.addEventListener('click', function (e) {
          e.stopPropagation();
          if (pn.go) { travel(pn.go); return; }
          if (pn.pano) { openPano(pn.pano, pn.l); return; }
          play('blip', 0, 0.35);
          tip.innerHTML = '<b>' + pn.t + '</b>' + pn.d; tip.classList.add('on');
          var r = b.getBoundingClientRect(), W = sky.clientWidth;
          tip.style.left = Math.max(12, Math.min(W - 252, r.left + r.width / 2 - 120)) + 'px';
          tip.style.top = Math.max(12, r.top - 12) + 'px';
          clearTimeout(tip._t); tip._t = setTimeout(function () { tip.classList.remove('on'); }, 5000);
        });
        pinsEl.appendChild(b);
      });
      placePins();
    }
    // паркинг 360°: панорама поверх тура (плавно), «Назад» — обратно на ту же точку, видео продолжает плыть
    function openPano(id, label) {
      if (!window.NKPano || !window.THREE) return;
      play('click', 0, 1); if (/^k\d/.test(id)) play('bell', ac ? ac.currentTime + 0.15 : 0, 0.55);   // вошли в квартиру — «тин-тин»
      clearTimeout(nudgeT); ui(false); if (window.NKXmas) NKXmas.stop();
      if (window.NKHud) NKHud.fly(NODES[cur].hud, NODES[cur].hud, label || '360°');
      NKPano.open(id, { root: sky, two: id === 'park' && cur !== 4, backLabel: id === 'park' && cur !== 4 ? 'Обратно' : 'Назад', onBack: function () { ui(true); if (window.NKHud) NKHud.arrive(NODES[cur].hud, NODES[cur].panel); },
        // «Взлететь над домом» с крыши 360°: видео взлёта кончается кадром терраса-с-дрона → под панорамой уже плывёт точка «Терраса», панорама гаснет
        onFly: function () {
          trip++; clearTimeout(preT); busy = true; var to = 2;
          [].forEach.call(dotsEl.children, function (d, j) { d.classList.toggle('on', j === NODES[to].hud); });
          show(NODES[to].idle, { loop: true }, function () { NKPano.close(); ready(to); });
        },
        // «К дому ›» во дворе после лифта: из темноты — второй кадр тура (дом издалека)
        onHome: function () {
          var to = 1;
          if (cur === to) { NKPano.close(); ui(true); if (window.NKHud) NKHud.arrive(NODES[to].hud, NODES[to].panel); return; }
          trip++; clearTimeout(preT); busy = true;
          [].forEach.call(dotsEl.children, function (d, j) { d.classList.toggle('on', j === NODES[to].hud); });
          show(NODES[to].idle, { loop: true }, function () { NKPano.close(); ready(to); });
        },
        // «Вход в дом · к фасаду» во дворе / «Выйти» из квартиры: из темноты — большой фасад
        onExit: function () {
          var to = 4;
          if (cur === to) { NKPano.close(); ui(true); if (window.NKHud) NKHud.arrive(NODES[to].hud, NODES[to].panel); return; }
          trip++; clearTimeout(preT); busy = true;
          [].forEach.call(dotsEl.children, function (d, j) { d.classList.toggle('on', j === NODES[to].hud); });
          show(NODES[to].idle, { loop: true }, function () { NKPano.close(); ready(to); });
        } });
    }
    function has(e) { return !!e && e.via.every(function (k) { return k in SIZE; }); }   // переход есть, только если его видео уже на месте
    function ui(on) {                          // кнопки точки: показать / спрятать
      var nd = NODES[cur];
      if (!on) {
        tower.classList.remove('on', 'nudge'); hint.classList.remove('on'); cap.classList.remove('on');
        backBtn.classList.remove('on'); pinsEl.classList.remove('on'); tip.classList.remove('on'); aptsOff(); return;
      }
      $('load').classList.remove('on');
      var t = ac ? ac.currentTime : 0;          // кнопки появляются по очереди — каждая со своим мягким звуком
      if (has(nd.next)) { $('towerT').innerHTML = (nd.next.l || 'Дальше') + ' <em>›</em>'; tower.classList.add('on'); if (cur === 0) hint.classList.add('on'); nudge(); play('appear', t + 0.4, 0.3); }
      if (has(nd.back)) backBtn.classList.add('on');
      pins(cur); if (pinsEl.children.length) { pinsEl.classList.add('on'); for (var j = 0; j < pinsEl.children.length; j++) play('appear', t + 0.95 + j * 0.35, 0.2); }
      if (nd.apts) { fitSet(1); placePins(); aptsOn(); }
    }
    // фасад: контуры квартир по этажам (кадр 1920×1080, svg «slice» = как видео «cover»). v82: перерисованы по кадру — линии этажей между рядами окон (замер по выпрямленной перспективе каждого крыла и кольцам башни), границы — по простенкам; день и ночь совпадают (сдвиг < 3 px). Линии этажей — по перспективе здания (точки схода слева/справа), боковые края — по наклону стен здания (сняты с кадра idle4).
    // [этаж, номер по фасаду слева направо, точки]. Данные квартир (площадь, цена) — подставить из шахматки.
    var APTS = [[2,0,"402,676 446,672 444,720 400,724"],[2,1,"446,672 494,675 492,730 444,720"],[2,2,"494,675 574,677 573,730 492,730"],[2,3,"574,677 633,682 632,740 573,730"],[2,4,"633,682 719,690 719,757 632,740"],[2,5,"719,690 872,704 872,786 719,757"],[2,6,"872,704 893,702 914,701 936,700 957,700 978,701 1000,702 1021,704 1042,707 1042,788 1021,786 1000,784 978,783 957,782 936,782 914,783 893,784 872,786"],[2,7,"1042,707 1118,697 1187,694 1187,766 1118,774 1042,788"],[2,8,"1187,694 1279,685 1279,744 1187,766"],[2,9,"1279,685 1372,680 1373,739 1279,744"],[2,10,"1372,680 1460,675 1460,724 1373,739"],[2,11,"1460,675 1534,674 1535,718 1460,724"],[3,0,"404,628 447,624 446,672 402,676"],[3,1,"447,624 495,621 494,675 446,672"],[3,2,"495,621 576,619 574,677 494,675"],[3,3,"576,619 634,619 633,682 574,677"],[3,4,"634,619 718,622 719,690 633,682"],[3,5,"718,622 872,622 872,704 719,690"],[3,6,"872,622 893,620 914,619 936,618 957,618 978,619 1000,620 1021,622 1042,624 1042,707 1021,704 1000,702 978,701 957,700 936,700 914,701 893,702 872,704"],[3,7,"1042,624 1118,621 1187,624 1187,694 1118,697 1042,707"],[3,8,"1187,624 1278,621 1279,685 1187,694"],[3,9,"1278,621 1371,621 1372,680 1279,685"],[3,10,"1371,621 1459,625 1460,675 1372,680"],[3,11,"1459,625 1533,634 1534,674 1460,675"],[4,0,"405,580 449,576 447,624 404,628"],[4,1,"449,576 497,569 495,621 447,624"],[4,2,"497,569 577,559 576,619 495,621"],[4,3,"577,559 636,553 634,619 576,619"],[4,4,"636,553 718,552 718,622 634,619"],[4,5,"718,552 872,540 872,622 718,622"],[4,6,"872,540 893,538 914,537 936,536 957,536 978,537 1000,538 1021,540 1042,543 1042,624 1021,622 1000,620 978,619 957,618 936,618 914,619 893,620 872,622"],[4,7,"1042,543 1118,544 1187,556 1187,624 1118,621 1042,624"],[4,8,"1187,556 1278,559 1278,621 1187,624"],[4,9,"1278,559 1370,559 1371,621 1278,621"],[4,10,"1370,559 1459,577 1459,625 1371,621"],[4,11,"1459,577 1532,595 1533,634 1459,625"],[5,0,"407,534 451,530 449,576 405,580"],[5,1,"451,530 498,518 497,569 449,576"],[5,2,"498,518 578,504 577,559 497,569"],[5,3,"578,504 637,492 636,553 577,559"],[5,4,"637,492 718,482 718,552 636,553"],[5,5,"718,482 872,458 872,540 718,552"],[5,6,"872,458 893,456 914,456 936,455 957,455 978,456 1000,456 1021,458 1042,460 1042,543 1021,540 1000,538 978,537 957,536 936,536 914,537 893,538 872,540"],[5,7,"1042,460 1118,473 1187,486 1187,556 1118,544 1042,543"],[5,8,"1187,486 1278,498 1278,559 1187,556"],[5,9,"1278,498 1369,506 1370,559 1278,559"],[5,10,"1369,506 1458,532 1459,577 1370,559"],[5,11,"1458,532 1530,551 1532,595 1459,577"],[6,0,"409,491 452,487 451,530 407,534"],[6,1,"452,487 499,469 498,518 451,530"],[6,2,"499,469 580,445 578,504 498,518"],[6,3,"580,445 638,432 637,492 578,504"],[6,4,"638,432 718,418 718,482 637,492"],[6,5,"718,418 872,380 872,458 718,482"],[6,6,"872,380 893,378 914,377 936,376 957,376 978,377 1000,378 1021,380 1042,382 1042,460 1021,458 1000,456 978,456 957,455 936,455 914,456 893,456 872,458"],[6,7,"1042,382 1118,403 1187,424 1187,486 1118,473 1042,460"],[6,8,"1187,424 1278,442 1278,498 1187,486"],[6,9,"1278,442 1368,454 1369,506 1278,498"],[6,10,"1368,454 1458,488 1458,532 1369,506"],[6,11,"1458,488 1529,512 1530,551 1458,532"],[7,0,"410,448 454,444 452,487 409,491"],[7,1,"454,444 501,423 499,469 452,487"],[7,2,"501,423 581,393 580,445 499,469"],[7,3,"581,393 639,376 638,432 580,445"],[7,4,"639,376 717,355 718,418 638,432"],[7,5,"717,355 872,302 872,380 718,418"],[7,6,"872,302 893,299 914,298 936,296 957,296 978,296 1000,298 1021,299 1042,302 1042,382 1021,380 1000,378 978,377 957,376 936,376 914,377 893,378 872,380"],[7,7,"1042,302 1118,330 1187,359 1187,424 1118,403 1042,382"],[7,8,"1187,359 1277,382 1278,442 1187,424"],[7,9,"1277,382 1367,400 1368,454 1278,442"],[7,10,"1367,400 1457,444 1458,488 1368,454"],[7,11,"1457,444 1528,472 1529,512 1458,488"],[8,0,"412,406 455,402 454,444 410,448"],[8,1,"455,402 502,378 501,423 454,444"],[8,2,"502,378 582,347 581,393 501,423"],[8,3,"582,347 640,317 639,376 581,393"],[8,4,"640,317 717,290 717,355 639,376"],[8,5,"717,290 872,222 872,302 717,355"],[8,6,"872,222 893,219 914,218 936,216 957,216 978,216 1000,218 1021,219 1042,222 1042,302 1021,299 1000,298 978,296 957,296 936,296 914,298 893,299 872,302"],[8,7,"1042,222 1118,262 1187,290 1187,359 1118,330 1042,302"],[8,8,"1187,290 1277,316 1277,382 1187,359"],[8,9,"1277,316 1366,346 1367,400 1277,382"],[8,10,"1366,346 1457,399 1457,444 1367,400"],[8,11,"1457,399 1527,434 1528,472 1457,444"]];
    // какая квартира где — как в 3D-модели (js/data.js 3D-тура: планировки проекта); точная раскладка по этажам — после шахматки
    var FLATS = [['2d', 2, 75.64], ['1b', 1, 46.5], ['2c', 2, 69.49], ['3a', 3, 104.44], ['2g', 2, 81.37], ['2b', 2, 68.5], ['2h', 2, 86.56], ['2e', 2, 52.06], ['2f', 2, 76.25], ['1a', 1, 45.64], ['1c', 1, 46.89], ['2a', 2, 64.45]];   // v101: на фасаде только планировки с чертежом и прогулкой 360° (пустых клеток нет); сетка перерисована по этажам кадра   // как в 3D-модели (tour-3d/js/data.js layout): слева от башни — западная сторона, справа — южная; границы по перспективе фасада; квартира в башне (2h) = вся башня + первое окно справа (спальня)
    // v109 двор (кадр «дом сверху», точка 1): 10 квартир на этаже по шахматке 3D-модели; сетка — по выпрямленным граням кадра (yd/ygrid2.py): линии этажей между рядами окон, вертикали по пилястрам; в этом кадре у дома 6 жилых рядов → этажи 3–8 (tour-3d/js/data.js layout, стороны Y и E); у квартир без своей прогулки показана ближайшая планировка
    var APTS_Y = [[3,0,'464,735 668,682 671,723 469,778'],[3,1,'668,682 830,640 832,678 671,723'],[3,2,'830,640 892,624 892,661 832,678'],[3,3,'892,624 974,603 974,638 892,661'],[3,4,'979,603 1012,616 1012,657 980,644'],[3,5,'1012,616 1098,650 1097,692 1012,657'],[3,6,'1098,650 1165,677 1164,720 1097,692'],[3,7,'1165,677 1239,707 1237,750 1164,720'],[3,8,'1239,707 1324,741 1322,785 1237,750'],[3,9,'1324,741 1420,779 1416,824 1322,785'],[4,0,'460,691 666,641 668,682 464,735'],[4,1,'666,641 829,600 830,640 668,682'],[4,2,'829,600 891,585 892,624 830,640'],[4,3,'891,585 974,565 974,603 892,624'],[4,4,'979,568 1012,580 1012,616 979,603'],[4,5,'1012,580 1099,613 1098,650 1012,616'],[4,6,'1099,613 1167,639 1165,677 1098,650'],[4,7,'1167,639 1241,666 1239,707 1165,677'],[4,8,'1241,666 1327,699 1324,741 1239,707'],[4,9,'1327,699 1423,736 1420,779 1324,741'],[5,0,'455,643 663,596 666,641 460,691'],[5,1,'663,596 828,558 829,600 666,641'],[5,2,'828,558 890,544 891,585 829,600'],[5,3,'890,544 974,525 974,565 891,585'],[5,4,'979,525 1012,537 1012,580 979,568'],[5,5,'1012,537 1099,570 1099,613 1012,580'],[5,6,'1099,570 1168,596 1167,639 1099,613'],[5,7,'1168,596 1242,624 1241,666 1167,639'],[5,8,'1242,624 1329,657 1327,699 1241,666'],[5,9,'1329,657 1427,694 1423,736 1327,699'],[6,0,'450,594 660,552 663,596 455,643'],[6,1,'660,552 827,518 828,558 663,596'],[6,2,'827,518 889,505 890,544 828,558'],[6,3,'889,505 974,488 974,525 890,544'],[6,4,'979,488 1012,499 1012,537 979,525'],[6,5,'1012,499 1100,527 1099,570 1012,537'],[6,6,'1100,527 1169,549 1168,596 1099,570'],[6,7,'1169,549 1245,573 1242,624 1168,596'],[6,8,'1245,573 1333,601 1329,657 1242,624'],[6,9,'1333,601 1432,632 1427,694 1329,657'],[7,0,'445,546 657,505 660,552 450,594'],[7,1,'657,505 825,473 827,518 660,552'],[7,2,'825,473 888,461 889,505 827,518'],[7,3,'888,461 973,444 974,488 889,505'],[7,4,'979,446 1013,456 1012,499 979,488'],[7,5,'1013,456 1101,480 1100,527 1012,499'],[7,6,'1101,480 1171,500 1169,549 1100,527'],[7,7,'1171,500 1247,521 1245,573 1169,549'],[7,8,'1247,521 1336,546 1333,601 1245,573'],[7,9,'1336,546 1436,574 1432,632 1333,601'],[8,0,'440,493 654,458 657,505 445,546'],[8,1,'654,458 824,431 825,473 657,505'],[8,2,'824,431 888,420 888,461 825,473'],[8,3,'888,420 973,407 973,444 888,461'],[8,4,'979,408 1013,415 1013,456 979,446'],[8,5,'1013,415 1102,436 1101,480 1013,456'],[8,6,'1102,436 1172,452 1171,500 1101,480'],[8,7,'1172,452 1249,469 1247,521 1171,500'],[8,8,'1249,469 1339,489 1336,546 1247,521'],[8,9,'1339,489 1441,512 1436,574 1336,546']];
    var YD = 'окна во двор', Y2 = 'окна во двор и на улицу';
    // v153: со двора дом виден «зеркально» к фасаду — длинное крыло (с 3-комн.) справа, короткое слева (замечание Камила)
    var FLATS_Y = [['1c', 1, 46.89, YD], ['1d', 1, 48.26, YD], ['1b', 1, 46.5, YD], ['2f', 2, 76.25, Y2], ['1c', 1, 46.89, YD], ['1c', 1, 46.89, YD], ['2g', 2, 81.37, Y2], ['3a', 3, 104.44, Y2], ['3a', 3, 104.44, Y2], ['2a', 2, 64.45, YD]];
    var curA = APTS, curF = FLATS, curSet = '';
    var RN = { 1: '1-комнатная', 2: '2-комнатная', 3: '3-комнатная' };
    var NM = { '2e': 'Евро-двушка' }, HASPL = { '1a': 1, '1b': 1, '1c': 1, '1d': 1, '2a': 1, '2b': 1, '2c': 1, '2d': 1, '2e': 1, '2f': 1, '2g': 1, '2h': 1, '3a': 1 };   // у остальных планировка ещё не утверждена
    function nmOf(fl) { return NM[fl[0]] || RN[fl[1]]; }
    var aptsEl = $('apts'), card = $('aptCard'), leg = $('aptLeg'), aptSel = null, aptR = 0;
    var BORDO = { '1c': 1, '2b': 1 };          // квартиры с ремонтом в стиле «Бордо» (просьба хозяина: вести клиента туда)
    function aptBuild(set) {                   // какая сетка на кадре: фасад (точка 4) или двор (точка 1)
      set = set === 'y' ? 'y' : 'f'; if (set === curSet) return; curSet = set;
      curA = set === 'y' ? APTS_Y : APTS; curF = set === 'y' ? FLATS_Y : FLATS;
      aptsEl.innerHTML = curA.map(function (a, j) {
        var fl = curF[a[1]];
        return '<polygon class="r' + fl[1] + (BORDO[fl[0]] ? ' bd' : '') + '" data-j="' + j + '" style="--ad:' + ((a[0] - 2) * 0.09 + a[1] * 0.021).toFixed(3) + 's" points="' + a[2] + '"/>';
      }).join('');
    }
    aptBuild('f');
    function aptClose() { card.classList.remove('on'); if (aptSel) aptSel.classList.remove('sel'); aptSel = null; }
    // фасад целиком: на широком экране «cover» режет верх и низ — на фасаде кадр плавно уменьшается, чтобы влез по высоте
    function fitK() { var H = sky.clientHeight; return sky.classList.contains('fit') ? Math.min(1, (H - Math.min(76, H * 0.06)) * 16 / (sky.clientWidth * 9)) : 1; }
    function fitSet(on) { sky.classList.remove('fit'); sky.style.setProperty('--fk', 1); }   // v89: фасад снят дальше и виден целиком — без уменьшения и размытых краёв
    function aptsOff() { gwStop(); fitSet(0); planEl.classList.remove('on'); document.body.classList.remove('apt-mode'); aptsEl.classList.remove('on'); leg.classList.remove('on'); aptFilter(0); }
    function aptsOn() {                        // контуры проявляются этаж за этажом снизу вверх, на каждый этаж — тихий щелчок
      aptBuild(NODES[cur] && NODES[cur].apts); aptsEl.classList.remove('on'); void aptsEl.offsetWidth; aptsEl.classList.add('on'); leg.classList.add('on'); document.body.classList.add('apt-mode');
      if (ac) for (var f = 0; f < 7; f++) key(ac.currentTime + 0.05 + f * 0.09, 0.16);
      gwStart(curSet);
    }
    // пока звучит голос — на доме мягко загораются отдельные квартиры, одна за другой: «их можно выбрать» (без текста; один раз на двор и на фасад)
    var gwT = [], gwSeen = {}, gwOn = false;
    window.NKGlowReset = function () { gwStop(); gwSeen = {}; };
    function gwStop() {
      gwT.forEach(clearTimeout); gwT = []; gwOn = false;
      [].forEach.call(aptsEl.querySelectorAll('polygon.glow'), function (q) { q.classList.remove('glow'); });
    }
    function gwStart(set) {
      // v154: подсветка окон — один раз за заход; повернули телефон или вышли из программы — заход новый, покажем снова
      if (gwOn || gwSeen[set]) return; gwT.forEach(clearTimeout); gwT = [];
      gwT.push(setTimeout(function () {
        if (!aptsEl.classList.contains('on') || aptSel || aptR || planEl.classList.contains('on')) return;
        var W = sky.clientWidth, H = sky.clientHeight, ps = [];
        [].forEach.call(aptsEl.querySelectorAll('polygon'), function (q) {
          var r = q.getBoundingClientRect(); if (r.width > 8 && r.left > W * 0.12 && r.right < W * 0.86 && r.top > H * 0.1 && r.bottom < H * 0.9) ps.push(q);
        });
        if (!ps.length) return;
        gwSeen[set] = 1; gwOn = true; var t0 = Date.now(), last = null;
        var tick = function () {
          if (!gwOn) return; var el = (Date.now() - t0) / 1000;
          if (el > 20 || (el > 7 && !voCur)) { gwOn = false; return; }
          var q; do { q = ps[Math.floor(Math.random() * ps.length)]; } while (ps.length > 1 && q === last); last = q;
          q.classList.remove('glow'); void q.getBoundingClientRect(); q.classList.add('glow');
          gwT.push(setTimeout(function () { q.classList.remove('glow'); }, 2400));
          gwT.push(setTimeout(tick, 520));
        };
        tick();
      }, 1200));
    }
    function aptFilter(r) {
      aptR = r; aptsEl.setAttribute('data-r', r); aptClose();
      [].forEach.call(leg.querySelectorAll('button'), function (b) { b.classList.toggle('on', +b.dataset.r === r); });
    }
    function aptClear() {                      // тап мимо квартир: выбранная клетка и подсветка типа квартир исчезают (с тихим звуком)
      if (!aptSel && !aptR) return;
      if (ac) key(ac.currentTime + 0.02, 0.22); aptFilter(0);
    }
    leg.addEventListener('click', function (e) {
      var b = e.target.closest('button'); if (!b) return; e.stopPropagation(); gwStop();
      var r = +b.dataset.r === aptR ? 0 : +b.dataset.r; aptFilter(r);
      if (r) { play('appear', 0, 0.45); if (ac) for (var f = 0; f < 7; f++) key(ac.currentTime + 0.08 + f * 0.07, 0.14); }   // клетки этого типа проявились — звук
      else play('blip', 0, 0.5);
    });   // второе нажатие — снять   // второе нажатие — снять
    aptsEl.addEventListener('click', function (e) {
      gwStop();
      var p = e.target.closest('polygon'); if (!p) { aptClear(); return; } if (busy) return;
      e.stopPropagation();
      if (aptSel === p) { aptClear(); return; }                // второй тап по той же — закрыть
      play('blip', 0, 0.7); play('appear', 0.08, 0.4);         // выбрали квартиру — щелчок и звук появления карточки
      if (aptSel) aptSel.classList.remove('sel'); aptSel = p; p.classList.add('sel');
      var a = curA[+p.getAttribute('data-j')], fl = curF[a[1]];
      $('acK').textContent = a[0] + ' этаж'; $('acT').textContent = nmOf(fl);
      $('acS').textContent = fl[2].toFixed(2).replace('.', ',') + ' м² · ' + (fl[3] || (HASPL[fl[0]] ? 'планировка из проекта' : 'планировка уточняется')) + (BORDO[fl[0]] ? ' · ремонт «Бордо» ✦' : ''); card.classList.add('on');
      var r = p.getBoundingClientRect(), W = sky.clientWidth, H = sky.clientHeight;
      var x = Math.max(12, Math.min(W - card.offsetWidth - 12, r.left + r.width / 2 - card.offsetWidth / 2));
      var y = r.top - card.offsetHeight - 14; if (y < 12) y = Math.min(H - card.offsetHeight - 12, r.bottom + 14);
      card.style.left = x + 'px'; card.style.top = y + 'px';
      $('acW').href = want(fl, a[0]);
    });
    // планировки проекта (те же, что в 3D-модели на сайте); прогулка 360° пока есть у 1-комн. 45,64 м²
    var PLAN = { '1a': 'k1a_hall', '2h': 'k2h_living', '3a': 'k3a_living', '1b': 'k1b_living', '1d': 'k1d_living', '1c': 'k1c_living', '2e': 'k2e_studio', '2a': 'k2a_living', '2b': 'k2b_living', '2c': 'k2c_living', '2d': 'k2d_living', '2f': 'k2f_living', '2g': 'k2g_living' }, planEl = $('plan'), plFl = null, plFloor = 0;
    function planOpen(fl, floor) {
      plFl = fl; plFloor = floor; $('plW').href = want(fl, floor);
      $('plK').textContent = floor + ' этаж'; $('plT').textContent = nmOf(fl) + ' · ' + fl[2].toFixed(2).replace('.', ',') + ' м²';
      var hp = !!HASPL[fl[0]]; $('plS').textContent = hp ? 'Планировка из проекта' : 'Планировка этой квартиры скоро появится';
      planEl.classList.toggle('nopl', !hp); if (hp) $('plI').src = 'm/plan-' + fl[0] + '.webp'; else $('plI').removeAttribute('src');
      var t = PLAN[fl[0]], bd = !!BORDO[fl[0]]; $('plGo').disabled = !t; $('plGo').textContent = bd ? 'Смотреть дизайн «Бордо» 360°' : t ? 'Прогулка по квартире 360°' : 'Прогулка по квартире — скоро';
      planEl.classList.toggle('bd', bd);   // 1c и 2b: внизу планировки — блок про дизайн «Бордо»
      aptClose(); planEl.classList.add('on'); play('blip', 0, 0.4);
    }
    function planClose() { planEl.classList.remove('on'); }
    // «Хочу эту квартиру»: на главную сайта застройщика (сайт всегда открывается с начала — правило Абдуллы); в ссылке — какая квартира и этаж (видно в статистике сайта)
    function want(fl, floor) { return 'https://gradosfera.com/?utm_source=tour&utm_medium=want&utm_content=' + encodeURIComponent(fl[0] + '-' + floor + 'fl'); }
    ['acW', 'plW'].forEach(function (id) { $(id).addEventListener('click', function (e) { e.stopPropagation(); play('blip', 0, 0.5); }); });
    $('acGo').addEventListener('click', function (e) { e.stopPropagation(); if (!aptSel) return; var a = curA[+aptSel.getAttribute('data-j')]; planOpen(curF[a[1]], a[0]); });
    $('planX').addEventListener('click', function (e) { e.stopPropagation(); planClose(); });
    planEl.addEventListener('click', function (e) { e.stopPropagation(); if (e.target === planEl) planClose(); });
    $('plGo').addEventListener('click', function (e) {
      e.stopPropagation(); var t = plFl && PLAN[plFl[0]]; if (!t) return;
      planClose(); openPano(t, 'Квартира ' + String(plFl[2]).replace('.', ',') + ' м²');
    });
    var trip = 0, preT = 0; var xmasDone = false;
    function ready(id) {                       // на точке: подпись, данные, кнопки (за 1,5 с до остановки дрона)
      cur = id; busy = false;
      var nd = NODES[id];
      vo({ 0: 'n0', 1: 'n1', 2: 'n2', 3: 'n3', 4: 'n4', y: 'yard', p: 'park' }[id], 0.5);
      caption(id); if (window.NKHud) NKHud.arrive(nd.hud, nd.panel);
      dnShow(id);
      if (id === 0 && !xmasDone && window.NKXmas) { xmasDone = true; later(function () { if (cur === 0 && !busy) NKXmas.play(sky); }, 1200); }   // новогоднее волшебство — один раз за заход
      var on = function () { if (cur !== id || busy) return; ui(true); };
      if (allDone) on(); else { $('load').classList.add('on'); whenAll(function () { later(on, 500); }); }
    }
    function arrive(id, early) { show(NODES[id].idle, { loop: true }); if (!early) ready(id); }
    function prep() {                          // вызывается прямо в касании «Войти»: оба слоя «разрешаем» на iPhone
      epoch++; gen++; front = null;
      A.loop = true; A.src = blobs[nm('idle0')] || url(nm('idle0')); run(A);
      B.loop = false; B.src = blobs[nm('go1')] || url(nm('go1'));
      var p = B.play(); if (p && p.then) p.then(function () { if (front !== B) B.pause(); }).catch(function () {});
      pump();
    }
    function start() {
      poster.classList.add('on'); if (window.NKHud) NKHud.start();
      if (A.paused) run(A);
      var my = gen; frame(A, function () { if (my === gen && !front) swap(A); });
      ready(0);
    }
    function chain(list, k, to, fade, tok) {   // перелёт: куски подряд, каждый начинается с последнего кадра предыдущего
      var n = list[k], c = CUT[n] || [0, 0];
      show(n, { at: c[0], rate: RATE, fade: fade }, function (v) {
        if (tok !== trip) return;
        if (k === 0) [].forEach.call(dotsEl.children, function (d, j) { d.classList.toggle('on', j === NODES[to].hud); });
        var end = c[1] || v.duration || 4, left = Math.max(0.3, (end - v.currentTime) / RATE), last = k + 1 === list.length;
        wind(left);
        if (last) { clearTimeout(preT); preT = setTimeout(function () { if (tok === trip) ready(to); }, Math.max(0, left - Math.min(1.5, left * 0.4)) * 1000); }
        onEnd(v, function () { if (tok !== trip) return; if (!last) chain(list, k + 1, to, false, tok); else arrive(to, cur === to && !busy); }, c[1] || 0);
      });
    }
    function travel(e) {                       // любой переход: дальше, назад, в боковое место и обратно
      if (busy || !e) return; busy = true; clearTimeout(nudgeT); clearTimeout(preT); voStop();
      var tok = ++trip; dnStop(); if (window.NKXmas) NKXmas.stop();
      play('click', 0, 1); soon.classList.remove('on');
      var from = NODES[cur], idle = front || A;
      ui(false);
      if (window.NKHud) NKHud.fly(from.hud, NODES[e.to].hud, NODES[e.to].t);
      e.via.forEach(function (k) { get(nm(k)); });
      // не ждём конца петли: если до её конца меньше полсекунды — доигрываем быстро, иначе полёт плавно проявляется поверх сразу
      var left = (idle.duration || 0) - (idle.currentTime || 0);
      if (!from.ping && idle.loop && !idle.paused && left > 0 && left < 2) {
        idle.loop = false; idle.playbackRate = 4;
        onEnd(idle, function () { if (tok === trip) chain(e.via, 0, e.to, false, tok); });
      } else chain(e.via, 0, e.to, true, tok);
    }
    function stop() {
      if (window.NKPano) NKPano.close();
      clearTimeout(nudgeT); if (window.NKHud) NKHud.stop();
      epoch++; gen++; trip++; clearTimeout(preT); ivs.forEach(clearInterval); ivs = [];
      [A, B].forEach(function (v) { try { v.pause(); v.onended = null; v.classList.remove('on'); } catch (e) {} });
      front = null; busy = false; cur = 0; poster.classList.add('on'); sky.classList.remove('wait');
      ui(false); $('load').classList.remove('on');
    }
    // кнопка «День / Ночь»: на точке кадр плавно меняется на ночной (или дневной); в полёте — со следующего куска
    var vb = $('hVo'); if (vb) vb.addEventListener('click', function () { voMute(!voOff); vb.classList.toggle('off', voOff); vb.setAttribute('aria-pressed', voOff ? 'true' : 'false'); play('click', 0, 0.8); });
    var dn = $('hDN');
    function dnMark() { document.body.classList.toggle('night', night); dn.classList.toggle('night', night); [].forEach.call(dn.querySelectorAll('button'), function (i) { i.classList.toggle('on', (i.dataset.m === 'night') === night); }); }
    function dnWarm() { var ks = MAIN.slice(); (function nx() { if (!ks.length) return; get(nm(ks.shift())).then(nx); })(); }
    dnMark();
    // «Квартиры в стиле «Бордо»»: на точках с выбором квартир (двор сверху, фасад) — плашка с фото; тап — бордовые клетки
    // загораются на доме и открываются две кнопки прямо в прогулку 360° (1-комн. 1c и 2-комн. 2b)
    // один раз на крыше (если человек сам ещё не трогал кнопку): ночь на пару секунд, снова день, потом кнопка мигает
    var dnTouched = false, dnDemo = false, dnT = [], dnTip = $('dnTip');
    function dnSet(want, auto) {
      if (want === night) return;
      play('blip', 0, auto ? 0.25 : 0.4);
      night = want; window.NK_NIGHT = night; if (!auto) try { localStorage.setItem('nk-night', night ? '1' : '0'); } catch (x) {}
      dnMark();
      if (front && !busy && NODES[cur]) show(NODES[cur].idle, { loop: true, fade: true, at: function () { return front ? front.currentTime || 0 : 0; } });
      dnWarm();
    }
    function dnSay(txt) { if (!dnTip) return; if (txt) dnTip.textContent = txt; dnTip.classList.toggle('on', !!txt); }
    function dnOff() { dnT.forEach(clearTimeout); dnT = []; dn.classList.remove('dnblink'); dnSay(''); }
    function dnShow(id) {
      if (id !== 2 || dnTouched || dnDemo) return;
      dnDemo = true; if (NS.idle2) get('n_idle2');
      dnT.push(setTimeout(function () {
        if (cur !== 2 || busy || dnTouched) return;
        dnSet(true, true); dnSay('Так терраса выглядит ночью');
        dnT.push(setTimeout(function () {
          if (dnTouched) return;
          dnSet(false, true);
          if (cur !== 2 || busy) return dnOff();
          dn.classList.add('dnblink'); dnSay('Попробуйте сами — нажмите «Ночь» или «День»');
          dnT.push(setTimeout(dnOff, 9000));
        }, 3200));
      }, 4500));
    }
    function dnStop() { if (!dnT.length) return; var auto = night && !dnTouched; dnOff(); if (auto) dnSet(false, true); }
    dn.addEventListener('click', function (e) {
      e.stopPropagation(); var b = e.target.closest('button'); if (!b) return;
      dnTouched = true; dnOff();
      dnSet(b.dataset.m === 'night', false);
    });
    window.NKDayNight = function (want) { dnTouched = true; dnOff(); dnSet(!!want, false); };   // кнопка «День / Ночь» внутри панорамы двора
    tower.addEventListener('click', function () { if (has(NODES[cur].next)) travel(NODES[cur].next); });
    backBtn.addEventListener('click', function () { if (has(NODES[cur].back)) travel(NODES[cur].back); });
    sky.addEventListener('click', function (e) {
      if (!e.target.closest('.pin')) tip.classList.remove('on');
      if (!e.target.closest('#apts polygon, #aptCard, #aptLeg, #plan')) aptClear();
    });
    // iPhone: тап по небу/кадру надёжно ловим и через касание (на iOS «click» по пустому месту иногда не приходит)
    var tX = 0, tY = 0, tM = false;
    sky.addEventListener('touchstart', function (e) { var t = e.touches[0]; tX = t.clientX; tY = t.clientY; tM = false; }, { passive: true });
    sky.addEventListener('touchmove', function (e) { var t = e.touches[0]; if (Math.abs(t.clientX - tX) + Math.abs(t.clientY - tY) > 12) tM = true; }, { passive: true });
    sky.addEventListener('touchend', function (e) { if (!tM && !e.target.closest('#apts polygon, #aptCard, #aptLeg, #plan, button, .pin')) aptClear(); }, { passive: true });
    window.addEventListener('resize', function () { if (sky.classList.contains('fit') || (NODES[cur] && NODES[cur].apts && $('apts').classList.contains('on'))) fitSet(1); placePins(); });
    load();
    return { prep: prep, start: start, stop: stop };
  })();
  $('again').addEventListener('click', reset);

  // iPhone/iPad в браузере: маленькая подсказка, как открыть на весь экран (начало всё равно показывается всегда)
  // подсказка «как установить на экран» — в js/install.js (под каждое устройство, установившим не показывается)

  // вышли из программы (свернули, заблокировали) — звук сразу тихо выключаем, при возвращении всё сначала
  // вышли из программы: звук плавно гасим за доли секунды (резкий обрыв и даёт неприятный щелчок),
  // потом звук полностью закрываем — при возврате всё начинается заново с экрана «Коснитесь»
  var leaving = false;
  function away(e) {
    if (e && e.type === 'visibilitychange' && document.visibilityState !== 'hidden') return;
    if (leaving) return; leaving = true;
    var c = ac, m = master, l = live;
    ac = null; master = null; buf = {}; live = []; music = null; voSaid = {}; voCur = null; voTok++;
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

  // повернули телефон вертикально — тур закрывается сразу (звук, видео); вернуться — заново с первой кнопки
  var mq = window.matchMedia('(orientation: portrait) and (max-width: 900px)');
  var onChange = function () { if (mq.matches) reset(); };
  if (mq.addEventListener) mq.addEventListener('change', onChange); else mq.addListener(onChange);

  // офлайн и обновления: новая версия подхватывается сама
  // тур на телефоне (особенно «на экране Домой») может неделями висеть в фоне со старой версией:
  // вернулись после перерыва больше 5 минут — проверяем, нет ли новой версии, и если есть — перезагружаем
  var hidAt = 0;
  document.addEventListener('visibilitychange', function () {
    if (document.hidden) { hidAt = Date.now(); return; }
    if (!hidAt || Date.now() - hidAt < 300000) return; hidAt = 0;
    fetch('./?vc=' + Date.now(), { cache: 'no-store' }).then(function (r) { return r.ok ? r.text() : ''; }).then(function (s) {
      var m = /tour2\.js\?v=(\d+)/.exec(s || ''); if (m && FV !== '?v=' + m[1]) location.reload();
    }).catch(function () {});
  });
  if ('serviceWorker' in navigator && (location.protocol === 'https:' || location.hostname === 'localhost')) {
    navigator.serviceWorker.register('sw.js').then(function (r) { r.update(); }).catch(function () {});
    var had = !!navigator.serviceWorker.controller;
    navigator.serviceWorker.addEventListener('controllerchange', function () {
      if (had && !sessionStorage.getItem('nk-upd')) { try { sessionStorage.setItem('nk-upd', '1'); } catch (e) {} location.reload(); }
    });
  }
})();
