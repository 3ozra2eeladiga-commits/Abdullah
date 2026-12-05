(function () {
  'use strict';
  var $ = function (id) { return document.getElementById(id); };
  var gate = $('gate'), intro = $('intro'), sky = $('sky');
  var vid = $('vid'), enter = $('enter'), skip = $('skip');
  var flash = $('flash'), soon = $('soon');
  var BTN_AT = 14.2;            // секунда видео, когда появляется кнопка
  var timers = [], skipped = false;

  function snd(src, vol) { var a = new Audio(src); a.preload = 'auto'; a.volume = vol; return a; }
  var S = { click: snd('m/click.mp3', 1), clouds: snd('m/clouds.mp3', .8), zoom: snd('m/zoom.mp3', .8) };
  function play(a) { try { a.currentTime = 0; var p = a.play(); if (p && p.catch) p.catch(function () {}); } catch (e) {} }
  function unlock() {          // iOS: звуки можно играть только после касания — «будим» их сразу
    Object.keys(S).forEach(function (k) {
      var a = S[k], v = a.volume; a.volume = 0;
      var p = a.play(); if (p && p.then) p.then(function () { a.pause(); a.currentTime = 0; a.volume = v; }).catch(function () { a.volume = v; });
    });
  }
  function show(el) { [gate, intro, sky, $('install')].forEach(function (s) { s.classList.toggle('on', s === el); }); }
  function later(fn, ms) { timers.push(setTimeout(fn, ms)); }
  function doFlash() { flash.classList.remove('go'); void flash.offsetWidth; flash.classList.add('go'); }

  function reset() {
    timers.forEach(clearTimeout); timers = [];
    try { vid.pause(); vid.currentTime = 0; } catch (e) {}
    enter.classList.remove('on', 'press'); skip.classList.remove('hide');
    sky.classList.remove('in', 'zoom'); soon.classList.remove('on');
    show(ios && !standalone && !skipped ? $('install') : gate);
  }

  $('gateBtn').addEventListener('click', start);
  gate.addEventListener('click', function (e) { if (e.target === gate) start(); });
  function full() {            // на весь экран — без адресной строки браузера
    var d = document.documentElement, f = d.requestFullscreen || d.webkitRequestFullscreen;
    if (f && !document.fullscreenElement && !document.webkitFullscreenElement) {
      try { var r = f.call(d, { navigationUI: 'hide' }); if (r && r.then) r.then(lock).catch(function () {}); else lock(); } catch (e) {}
    }
  }
  function lock() { try { screen.orientation.lock('landscape').catch(function () {}); } catch (e) {} }
  function start() {
    full();
    unlock();
    show(intro);
    vid.muted = false; vid.currentTime = 0;
    var p = vid.play();
    if (p && p.catch) p.catch(function () { vid.muted = true; vid.play(); });
  }

  vid.addEventListener('timeupdate', function () {
    if (vid.currentTime >= BTN_AT && !enter.classList.contains('on')) { enter.classList.add('on'); skip.classList.add('hide'); }
  });
  vid.addEventListener('ended', function () { enter.classList.add('on'); skip.classList.add('hide'); });
  skip.addEventListener('click', function () {
    try { vid.currentTime = Math.max(vid.duration - 2.7, 0); } catch (e) {}
  });

  enter.addEventListener('click', function () {
    if (enter.classList.contains('press')) return;
    play(S.click);
    if (navigator.vibrate) navigator.vibrate(12);
    enter.classList.add('press');
    later(function () { play(S.clouds); doFlash(); }, 260);
    later(function () {
      vid.pause();
      show(sky);
      requestAnimationFrame(function () { requestAnimationFrame(function () { sky.classList.add('in'); }); });
    }, 520);
  });

  $('tower').addEventListener('click', function () {
    if (sky.classList.contains('zoom')) return;
    play(S.click); play(S.zoom);
    sky.classList.add('zoom');
    later(function () { soon.classList.add('on'); }, 1900);
  });
  $('again').addEventListener('click', reset);

  // повернул телефон в горизонталь — всё начинается сначала
  var mq = window.matchMedia('(orientation: portrait) and (max-width: 900px)');
  var onChange = function () { if (!mq.matches) reset(); else { try { vid.pause(); } catch (e) {} } };
  if (mq.addEventListener) mq.addEventListener('change', onChange); else mq.addListener(onChange);
  // iPhone/iPad в браузере: строку браузера сайт убрать не может — подсказываем поставить как приложение
  var ios = /iP(hone|ad|od)/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  var standalone = navigator.standalone || (window.matchMedia && matchMedia('(display-mode: standalone), (display-mode: fullscreen)').matches);
  var install = $('install');
  if (ios && !standalone) { show(install); }
  $('insSkip').addEventListener('click', function () { skipped = true; show(gate); });
  // офлайн-режим (программа без интернета)
  if ('serviceWorker' in navigator && (location.protocol === 'https:' || location.hostname === 'localhost')) {
    navigator.serviceWorker.register('sw.js').then(function (r) { r.update(); }).catch(function () {});
    var had = !!navigator.serviceWorker.controller;   // вышла новая версия — один раз перезагружаемся на неё
    navigator.serviceWorker.addEventListener('controllerchange', function () {
      if (had && !sessionStorage.getItem('nk-upd')) { try { sessionStorage.setItem('nk-upd', '1'); } catch (e) {} location.reload(); }
    });
  }
})();
