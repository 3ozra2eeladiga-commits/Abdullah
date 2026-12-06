/* «Установите тур на экран»: подсказка под устройство (iPhone/iPad, Android/Samsung, Mac, компьютер).
   Показывается только тем, кто ещё не установил. Открыли с главного экрана или установили — больше не показываем.
   Android/компьютер с Chrome/Edge — одна кнопка «Установить» (системное окно). Остальным — шаги с картинками. */
(function () {
  'use strict';
  var KEY = 'nk-installed', ua = navigator.userAgent;
  var standalone = navigator.standalone || (window.matchMedia && matchMedia('(display-mode: standalone), (display-mode: fullscreen), (display-mode: minimal-ui)').matches);
  function mark() { try { localStorage.setItem(KEY, '1'); } catch (e) {} }
  function seen() { try { return localStorage.getItem(KEY) === '1'; } catch (e) { return false; } }
  if (standalone) { mark(); return; }                       // открыто как программа — подсказка не нужна
  // v127: тур работает только как программа — в браузере это окно обязательное, закрыть его нельзя (см. js/app.js)

  var ios = /iP(hone|ad|od)/.test(ua) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  var ipad = /iPad/.test(ua) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  var iosOther = ios && /CriOS|FxiOS|EdgiOS|YaBrowser|OPiOS/.test(ua);
  var inApp = /Instagram|FBAN|FBAV|FB_IAB|WhatsApp|Telegram|VKClient|vkontakte|Line\/|MicroMessenger|OKApp/i.test(ua) || !!window.TelegramWebviewProxy || (/Android/.test(ua) && /; wv\)/.test(ua));   // «; wv)» — любой встроенный браузер на Android (Telegram, WhatsApp, VK…)
    // TelegramWebviewProxy — встроенный браузер Telegram   // браузер внутри мессенджера: там нет «На экран „Домой“»
  var android = /Android/.test(ua), samsung = /SamsungBrowser/.test(ua), yandex = /YaBrowser/.test(ua);
  var mac = !ios && /Macintosh/.test(ua), safari = /Safari/.test(ua) && !/Chrome|Chromium|CriOS|Edg|OPR|YaBrowser/.test(ua);
  var firefox = /Firefox|FxiOS/.test(ua);
  var dev = ios ? (ipad ? 'iPad' : 'iPhone') : android ? 'телефон' : mac ? 'Mac' : 'компьютер';

  // картинки-значки: точно как кнопки в браузере
  var I = {
    share: '<svg viewBox="0 0 24 24"><path d="M12 3v12M8 7l4-4 4 4" /><path d="M7 10H5.5A1.5 1.5 0 0 0 4 11.5v8A1.5 1.5 0 0 0 5.5 21h13a1.5 1.5 0 0 0 1.5-1.5v-8A1.5 1.5 0 0 0 18.5 10H17"/></svg>',
    plus: '<svg viewBox="0 0 24 24"><rect x="4" y="4" width="16" height="16" rx="4"/><path d="M12 8v8M8 12h8"/></svg>',
    dots: '<svg viewBox="0 0 24 24" class="f"><circle cx="12" cy="5" r="1.8"/><circle cx="12" cy="12" r="1.8"/><circle cx="12" cy="19" r="1.8"/></svg>',
    hdots: '<svg viewBox="0 0 24 24" class="f"><circle cx="5" cy="12" r="1.8"/><circle cx="12" cy="12" r="1.8"/><circle cx="19" cy="12" r="1.8"/></svg>',
    menu: '<svg viewBox="0 0 24 24"><path d="M4 7h16M4 12h16M4 17h16"/></svg>',
    inst: '<svg viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="13" rx="2"/><path d="M12 8v6M9 11l3 3 3-3M8 21h8"/></svg>',
    home: '<svg viewBox="0 0 24 24"><rect x="6" y="2.5" width="12" height="19" rx="3"/><rect x="9" y="7" width="6" height="6" rx="1.5" class="f"/></svg>',
    ok: '<svg viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>'
  };
  function step(n, icon, html) { return '<li><span class="ni-n">' + n + '</span><span class="ni-i">' + icon + '</span><span class="ni-t">' + html + '</span></li>'; }
  var LAST = function (n) { return step(n, I.home, 'Готово! На главном экране появится значок <b>«Новый Квартал»</b>. Открывайте тур <b>только с него</b> — на весь экран, без загрузки.'); };
  var steps = '', note = '';
  var LINK = location.origin + location.pathname;          // ссылка на тур — её копируем в Safari
  var COPY = '<span class="ni-link"><span class="ni-url">' + LINK.replace(/^https?:\/\//, '') + '</span><button class="ni-copy" type="button">Скопировать ссылку</button></span>';
  // ссылку чаще всего присылают в Telegram / WhatsApp — оттуда сразу открываем в настоящем браузере одной кнопкой
  var SAFARI = '<a class="ni-open" href="x-safari-' + LINK + '">Открыть в Safari</a>';   // iOS 17+: из Telegram/Instagram сразу в Safari
  var CHROME = '<a class="ni-open" href="intent://' + LINK.replace(/^https?:\/\//, '') + '#Intent;scheme=https;package=com.android.chrome;S.browser_fallback_url=' + encodeURIComponent(LINK) + ';end">Открыть в Chrome</a>';
  if (ios && inApp) {
    steps = step(1, I.dots, 'Вы открыли тур внутри Telegram / WhatsApp / Instagram — здесь установить нельзя. Нажмите <b>«Открыть в Safari»</b>:' + SAFARI + '<small>Не открылось? Нажмите «Скопировать ссылку», откройте <b>Safari</b> и вставьте ссылку в строку адреса.</small>' + COPY) +
      step(2, I.share, 'Тур откроется в <b>Safari</b>.') +
      step(3, I.share, 'В Safari нажмите <b>«Поделиться»</b> — квадрат со стрелкой вверх.') +
      step(4, I.plus, 'Пролистайте вниз и нажмите <b>«На экран „Домой“»</b>, потом <b>«Добавить»</b>.') + LAST(5);
  } else if (ios && !iosOther) {
    steps = step(1, I.share, (ipad ? 'Нажмите кнопку <b>«Поделиться»</b> — квадрат со стрелкой вверх, <b>справа вверху</b>.' : 'Нажмите кнопку <b>«Поделиться»</b> — квадрат со стрелкой вверх, <b>внизу экрана</b>.') + '<small>Не видно кнопки? Нажмите <b>⋯</b> рядом с адресом сайта, там будет «Поделиться». Открыли ссылку из Telegram или WhatsApp и кнопки «На экран „Домой“» нет — скопируйте ссылку, откройте тур в Safari:' + SAFARI + 'или скопируйте ссылку и вставьте её в Safari:' + COPY + '</small>') +
      step(2, I.plus, 'Пролистайте список вниз и нажмите <b>«На экран „Домой“»</b>.') +
      step(3, I.ok, 'Справа вверху нажмите <b>«Добавить»</b>.') + LAST(4);
  } else if (iosOther) {
    steps = step(1, I.share, 'Нажмите значок <b>«Поделиться»</b> (квадрат со стрелкой) — <b>справа в строке с адресом</b>.<small>Если его нет — откройте эту страницу в <b>Safari</b>.</small>') +
      step(2, I.plus, 'Нажмите <b>«На экран „Домой“»</b>.') + step(3, I.ok, 'Нажмите <b>«Добавить»</b>.') + LAST(4);
  } else if (android && inApp) {
    steps = step(1, I.dots, 'Вы открыли тур внутри Telegram / WhatsApp / Instagram — здесь установить нельзя. Нажмите <b>«Открыть в Chrome»</b>:' + CHROME + '<small>Не открылось? Нажмите <b>⋮</b> справа вверху → <b>«Открыть в браузере»</b>. Или скопируйте ссылку и вставьте её в Chrome:</small>' + COPY) +
      step(2, I.dots, 'В Chrome нажмите <b>⋮</b> справа вверху → <b>«Установить приложение»</b> или <b>«Добавить на главный экран»</b>.') +
      step(3, I.ok, 'Нажмите <b>«Установить»</b>.') + LAST(4);
  } else if (android && samsung) {
    steps = step(1, I.menu, 'Нажмите <b>☰ (три полоски)</b> — <b>внизу справа</b>.') +
      step(2, I.plus, 'Нажмите <b>«Добавить страницу на»</b> → <b>«Главный экран»</b>.') + step(3, I.ok, 'Нажмите <b>«Добавить»</b>.') + LAST(4);
  } else if (android) {
    steps = step(1, I.dots, 'Нажмите <b>⋮ (три точки)</b> — <b>справа вверху</b>' + (yandex ? ' или внизу' : '') + '.') +
      step(2, I.plus, 'Нажмите <b>«Установить приложение»</b> или <b>«Добавить на главный экран»</b>.') +
      step(3, I.ok, 'Нажмите <b>«Установить»</b>.') + LAST(4);
  } else if (mac && safari && +((/Version\/(\d+)/.exec(ua) || [0, 17])[1]) < 17) {
    note = 'Эта версия Safari не умеет устанавливать программы с сайта. Откройте эту страницу в <b>Google Chrome</b> — там справа в строке адреса будет значок <b>«Установить»</b>. Или обновите macOS до версии 14 и новее.';
  } else if (mac && safari) {
    steps = step(1, I.menu, 'Вверху экрана нажмите меню <b>«Файл»</b>.') +
      step(2, I.plus, 'Нажмите <b>«Добавить в Dock»</b>.') + step(3, I.ok, 'Нажмите <b>«Добавить»</b>.') +
      step(4, I.home, 'Готово! Значок <b>«Новый Квартал»</b> — в Dock внизу экрана. Открывайте тур с него.');
  } else if (firefox) {
    note = 'Firefox не умеет устанавливать программы с сайта. Откройте эту страницу в <b>' + (android ? 'Chrome' : mac ? 'Safari или Chrome' : 'Edge или Chrome') + '</b> и установите тур оттуда.' + COPY;
  } else {
    steps = step(1, I.inst, 'Справа в строке с адресом нажмите значок <b>«Установить»</b> (монитор со стрелкой).<small>Нет значка? Нажмите <b>⋮</b> справа вверху → <b>«Установить»</b> (или «Приложения» → «Установить»).</small>') +
      step(2, I.ok, 'Нажмите <b>«Установить»</b>.') +
      step(3, I.home, 'Готово! Тур откроется отдельным окном, значок будет на рабочем столе.');
  }

  var CSS = '.ni-ok{background:#e9f8ee;border-radius:12px;padding:10px 12px;color:#1d1d1f !important}.ni-had{font-size:13px !important;text-align:center}' +
    '.ni{--f:-apple-system,BlinkMacSystemFont,"SF Pro Text","Helvetica Neue",Onest,sans-serif;position:fixed;inset:0;z-index:200;display:flex;align-items:center;justify-content:center;padding:16px;' +
    'background:rgba(20,20,22,.35);-webkit-backdrop-filter:blur(8px);backdrop-filter:blur(8px);opacity:0;visibility:hidden;transition:opacity .4s ease,visibility 0s .4s;font-family:var(--f)}' +
    '.ni.on{opacity:1;visibility:visible;transition:opacity .4s ease}' +
    '.ni-box{width:100%;max-width:440px;max-height:100%;overflow:auto;background:rgba(250,250,252,.97);color:#1d1d1f;border-radius:24px;padding:22px 22px 18px;box-shadow:0 20px 60px rgba(0,0,0,.25);transform:translateY(14px) scale(.98);transition:transform .45s cubic-bezier(.2,.8,.2,1)}' +
    '.ni.on .ni-box{transform:none}' +
    '.ni-top{display:flex;gap:14px;align-items:center;margin-bottom:6px}.ni-top img{width:52px;height:52px;border-radius:12px;box-shadow:0 2px 8px rgba(0,0,0,.15);flex:none}' +
    '.ni h3{margin:0;font-size:20px;font-weight:600;letter-spacing:-.02em;line-height:1.2}.ni p{margin:10px 0 4px;font-size:14.5px;line-height:1.4;color:#6e6e73}' +
    '.ni ol{list-style:none;margin:14px 0 6px;padding:0;display:flex;flex-direction:column;gap:10px}' +
    '.ni li{display:flex;gap:12px;align-items:flex-start;background:#fff;border-radius:16px;padding:12px;box-shadow:0 1px 3px rgba(0,0,0,.06)}' +
    '.ni-n{flex:none;width:24px;height:24px;border-radius:50%;background:#0071e3;color:#fff;font-size:13px;font-weight:600;display:flex;align-items:center;justify-content:center;margin-top:8px}' +
    '.ni-i{flex:none;width:40px;height:40px;border-radius:10px;background:#f2f2f7;display:flex;align-items:center;justify-content:center}' +
    '.ni-i svg{width:24px;height:24px;fill:none;stroke:#0071e3;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}.ni-i svg.f,.ni-i svg .f{fill:#0071e3;stroke:none}' +
    '.ni-t{font-size:15px;line-height:1.38;padding-top:2px}.ni-t b{font-weight:600}.ni-t small{display:block;margin-top:5px;font-size:13px;color:#6e6e73}' +
    '.ni-btns{display:flex;flex-direction:column;gap:8px;margin-top:14px}' +
    '.ni button{font:500 16px/1 var(--f);letter-spacing:-.01em;border:0;border-radius:14px;padding:14px;cursor:pointer;-webkit-tap-highlight-color:transparent}' +
    '.ni-go{background:#0071e3;color:#fff}.ni-later{background:#e8e8ed;color:#1d1d1f}.ni-done{background:none;color:#0071e3;padding:8px !important;font-size:14px !important}' +
    '.ni-link{display:flex;flex-direction:column;gap:8px;margin-top:9px}.ni-url{display:block;font:500 14px/1.3 ui-monospace,Menlo,monospace;color:#1d1d1f;background:#f2f2f7;border-radius:10px;padding:9px 10px;-webkit-user-select:all;user-select:all;word-break:break-all}' +
    '.ni .ni-open{display:block;margin:10px 0 4px;text-align:center;text-decoration:none;background:#0071e3;color:#fff;font:600 16px/1 var(--f);border-radius:14px;padding:15px}.ni small .ni-open{font-size:15px}' +
    '.ni .ni-copy{background:#0071e3;color:#fff;padding:12px;font-size:15px}.ni .ni-copy.ok{background:#34c759}' +
    '.ni-arrow{position:fixed;z-index:201;width:46px;height:46px;border-radius:50%;background:#0071e3;color:#fff;display:none;align-items:center;justify-content:center;font-size:24px;box-shadow:0 6px 20px rgba(0,113,227,.45);animation:niB 1.1s ease-in-out infinite;pointer-events:none}' +
    '.ni-arrow.on{display:flex}@keyframes niB{50%{transform:translateY(8px)}}' +
    '.ni-chip{position:fixed;z-index:150;left:50%;bottom:calc(max(10px,env(safe-area-inset-bottom)) + 24px);transform:translateX(-50%);display:none;align-items:center;gap:8px;background:rgba(250,250,252,.92);color:#1d1d1f;border:0;border-radius:999px;padding:11px 18px;font:500 14px/1 -apple-system,BlinkMacSystemFont,"SF Pro Text",Onest,sans-serif;box-shadow:0 6px 24px rgba(0,0,0,.16);cursor:pointer;white-space:nowrap}' +
    '.ni-chip b{color:#0071e3;font-weight:500}.ni-chip.on{display:flex}';
  var st = document.createElement('style'); st.textContent = CSS; document.head.appendChild(st);

  var box = document.createElement('div'); box.className = 'ni';
  box.innerHTML = '<div class="ni-box" role="dialog" aria-label="Установить тур">' +
    '<div class="ni-top"><img src="m/icon-180.png" alt=""><h3>Установите тур на ' + (dev === 'компьютер' || dev === 'Mac' ? 'свой ' + dev : 'свой ' + dev) + '</h3></div>' +
    '<p>Тур работает <b style="color:#1d1d1f;font-weight:600">только как программа</b> — на весь экран и сразу, без загрузки. Установка бесплатная и займёт 10 секунд.</p>' +
    (note ? '<p>' + note + '</p>' : '<div class="ni-auto" hidden><div class="ni-btns"><button class="ni-go">Установить</button></div><p style="text-align:center;font-size:13px">Нажмите «Установить» — и ещё раз «Установить» в окошке.</p></div><ol>' + steps + '</ol>') +
    '<p class="ni-ok" hidden></p><p class="ni-had">Уже установили? Откройте тур значком <b style="color:#1d1d1f;font-weight:600">«Новый Квартал»</b> ' + (dev === 'Mac' ? 'в Dock или в Launchpad' : dev === 'компьютер' ? 'на рабочем столе или в меню «Пуск»' : 'на экране телефона') + '.</p></div>';
  var chip = document.createElement('button'); chip.className = 'ni-chip'; chip.innerHTML = '＋ Установить тур на ' + dev + ' <b>Как?</b>';
  var arrow = document.createElement('div'); arrow.className = 'ni-arrow'; arrow.textContent = '↓';
  function add() { document.body.appendChild(box); document.body.appendChild(chip); document.body.appendChild(arrow); }
  if (document.body) add(); else document.addEventListener('DOMContentLoaded', add);

  var gate = document.getElementById('gate');
  function onGate() { return gate && gate.classList.contains('on'); }
  function open() { box.classList.add('on'); chip.classList.remove('on'); try { sessionStorage.setItem('nk-ins-shown', '1'); } catch (e) {} }
  function close() { box.classList.remove('on'); arrow.classList.remove('on'); sync(); }
  function sync() { chip.classList.toggle('on', !gone && onGate() && !box.classList.contains('on')); }
  function point() {                                        // iPhone в Safari: стрелка прямо на кнопку «Поделиться» внизу
    if (ios && !iosOther && !ipad) { arrow.style.left = 'calc(50% - 23px)'; arrow.style.bottom = 'max(8px, env(safe-area-inset-bottom))'; arrow.classList.add('on'); }
  }
  var gone = false;
  function never() {                                       // установили: окно остаётся (тур во вкладке не открывается) — говорим, где значок
    gone = true; mark(); chip.classList.remove('on');
    var ok = box.querySelector('.ni-ok'); if (ok) { ok.hidden = false; ok.innerHTML = '<b style="color:#1d1d1f;font-weight:600">✓ Тур установлен.</b> Откройте его значком «Новый Квартал» ' + (dev === 'Mac' ? 'в Dock или в Launchpad' : dev === 'компьютер' ? 'на рабочем столе' : 'на экране') + '.'; }
    var a = box.querySelector('.ni-auto'); if (a) a.hidden = true;
  }
  box.addEventListener('click', function (e) {
    if (e.target.closest('.ni-copy')) copyLink(e.target.closest('.ni-copy'));
    else if (e.target.closest('.ni-go') && deferred) {
      deferred.prompt(); deferred.userChoice.then(function (c) { if (c && c.outcome === 'accepted') never(); }).catch(function () {}); deferred = null;
    }
  });
  function copyLink(b) {                                    // копируем ссылку; если буфер недоступен — выделяем текст, чтобы скопировать вручную
    function ok() { b.textContent = 'Скопировано ✓ Теперь откройте Safari'; b.classList.add('ok'); }
    function manual() {
      var t = document.createElement('textarea'); t.value = LINK; t.setAttribute('readonly', ''); t.style.cssText = 'position:fixed;top:0;left:0;opacity:0';
      document.body.appendChild(t); t.select(); t.setSelectionRange(0, LINK.length);
      var done = false; try { done = document.execCommand('copy'); } catch (x) {} document.body.removeChild(t);
      if (done) ok(); else { var u = b.parentNode.querySelector('.ni-url'); if (u && window.getSelection) { var r = document.createRange(); r.selectNodeContents(u); var sel = getSelection(); sel.removeAllRanges(); sel.addRange(r); } b.textContent = 'Нажмите на ссылку и выберите «Скопировать»'; }
    }
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(LINK).then(ok, manual); else manual();
  }
  chip.addEventListener('click', function (e) { e.stopPropagation(); open(); });

  // Chrome/Edge/Samsung: системное окно установки — одной кнопкой
  var deferred = null;
  window.addEventListener('beforeinstallprompt', function (e) {
    e.preventDefault(); deferred = e;
    var a = box.querySelector('.ni-auto'); if (a) { a.hidden = false; var ol = box.querySelector('ol'); if (ol) ol.style.display = 'none'; }
    var h = box.querySelector('.ni-auto + ol'); if (h) h.style.display = 'none';
  });
  window.addEventListener('appinstalled', never);
  // Android Chrome: если уже установлен — не показываем
  if (navigator.getInstalledRelatedApps) navigator.getInstalledRelatedApps().then(function (l) { if (l && l.length) never(); }).catch(function () {});

  // окно установки — сразу и навсегда (пока тур не открыт как программа)
  function show() { box.classList.add('on'); }
  if (document.body) setTimeout(show, 30); else document.addEventListener('DOMContentLoaded', function () { setTimeout(show, 30); });
  window.NKInstall = { open: open };
})();
