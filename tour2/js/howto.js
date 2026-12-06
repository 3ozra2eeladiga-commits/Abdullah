/* Анимация «куда нажимать» в окне установки: нарисованный телефон/компьютер, палец (или курсор) нажимает кнопки по шагам,
   появляется значок «Новый Квартал», по нему — вход в тур. Без видеофайлов: всё рисуется здесь (несколько КБ), идёт по кругу.
   NKHowto.mount(контейнер, вид, язык): вид — 'ios' (Safari), 'android' (Chrome), 'mac' (Safari, «Добавить в Dock»), 'win' (Chrome/Edge). */
(function () {
  'use strict';
  var CSS =
    '.hw{position:relative;margin:12px 0 4px;border-radius:18px;background:#ece9e2;overflow:hidden}' +
    '.hw-in{position:absolute;left:0;top:0;transform-origin:0 0}' +
    '.hw *{box-sizing:border-box}.hw-l{position:absolute;inset:0}' +
    '.hw-cap{position:absolute;left:10px;right:10px;bottom:10px;height:46px;display:flex;align-items:center;gap:10px;padding:0 14px;border-radius:14px;background:#fff;box-shadow:0 4px 14px rgba(0,0,0,.08);font:600 16px/1.15 -apple-system,BlinkMacSystemFont,"SF Pro Text",Onest,sans-serif;color:#1d1d1f;z-index:99}' +
    '.hw-cap em{font-style:normal;flex:none;width:26px;height:26px;border-radius:50%;background:#0a84ff;color:#fff;font-size:14px;display:flex;align-items:center;justify-content:center}.hw-cap.ok em{background:#34c759}' +
    '.hw-tap{position:absolute;width:44px;height:44px;margin:-22px 0 0 -22px;border-radius:50%;background:rgba(255,255,255,.55);border:2px solid #fff;box-shadow:0 0 0 1px rgba(0,0,0,.15),0 4px 14px rgba(0,0,0,.3);z-index:98;pointer-events:none;opacity:0}' +
    '.hw-cur{position:absolute;width:22px;height:30px;margin:-2px 0 0 -3px;z-index:98;pointer-events:none;opacity:0}' +
    '.hw-ring{position:absolute;width:44px;height:44px;margin:-22px 0 0 -22px;border-radius:50%;border:3px solid #0a84ff;z-index:97;pointer-events:none;opacity:0}' +
    '.hw-hl{position:absolute;border-radius:10px;box-shadow:0 0 0 3px #0a84ff,0 0 16px rgba(10,132,255,.6);z-index:96;pointer-events:none;opacity:0}' +
    // телефон
    '.hw-ph{position:absolute;left:34px;top:14px;width:292px;height:600px;border-radius:46px;background:#111;padding:9px;box-shadow:0 14px 34px rgba(0,0,0,.22),inset 0 0 0 2px #333}' +
    '.hw-sc{position:relative;width:100%;height:100%;border-radius:38px;overflow:hidden;background:#fff;font-family:-apple-system,BlinkMacSystemFont,"SF Pro Text",Roboto,Onest,sans-serif;color:#111}' +
    '.hw-isl{position:absolute;left:50%;top:9px;width:84px;height:24px;margin-left:-42px;border-radius:14px;background:#000;z-index:70}' +
    '.hw-st{position:absolute;left:0;right:0;top:0;height:42px;display:flex;justify-content:space-between;align-items:center;padding:6px 28px 0;font-size:13px;font-weight:600;z-index:69}' +
    '.hw-pg{background:#f3f0e9 url(m/sky5.webp) center/cover}' +
    '.hw-card{position:absolute;left:18px;right:18px;top:110px;background:rgba(255,255,255,.96);border-radius:16px;padding:13px;box-shadow:0 8px 20px rgba(0,0,0,.12)}' +
    '.hw-card div{display:flex;gap:10px;align-items:center;font-size:13px;font-weight:600;line-height:1.2}.hw-card img{width:34px;height:34px;border-radius:8px}' +
    '.hw-card i{display:block;height:7px;border-radius:4px;background:#e6e6ea;margin-top:9px}' +
    '.hw-bar{position:absolute;left:10px;right:10px;bottom:26px;height:46px;border-radius:23px;background:rgba(250,250,252,.95);box-shadow:0 4px 18px rgba(0,0,0,.16);display:flex;align-items:center;padding:0 6px 0 16px;font-size:14px}' +
    '.hw-bar span{flex:1;text-align:center}.hw-bar b{width:36px;height:36px;display:flex;align-items:center;justify-content:center;color:#0a84ff;font-size:18px;letter-spacing:1px}' +
    '.hw-menu{position:absolute;border-radius:14px;background:rgba(248,248,250,.98);box-shadow:0 10px 30px rgba(0,0,0,.22);overflow:hidden;opacity:0;z-index:20}' +
    '.hw-mi{display:flex;justify-content:space-between;align-items:center;padding:11px 14px;font-size:14px;border-top:1px solid rgba(0,0,0,.07);white-space:nowrap}.hw-mi:first-child{border:0}.hw-mi u{text-decoration:none;color:#0a84ff;font-size:15px}' +
    '.hw-sheet{position:absolute;left:0;right:0;bottom:0;height:420px;border-radius:18px 18px 0 0;background:#f2f2f7;z-index:21;box-shadow:0 -6px 24px rgba(0,0,0,.18);overflow:hidden;transform:translateY(440px)}' +
    '.hw-sht{display:flex;gap:10px;align-items:center;padding:16px 14px 10px;font-size:14px;font-weight:600}.hw-sht img{width:40px;height:40px;border-radius:9px}.hw-sht small{display:block;font-size:12px;font-weight:400;color:#8e8e93}' +
    '.hw-apps{display:flex;gap:12px;padding:6px 14px 12px}.hw-apps i{width:46px;height:46px;border-radius:12px;display:block}' +
    '.hw-list{margin:0 12px;background:#fff;border-radius:12px;overflow:hidden}' +
    '.hw-dlg{position:absolute;inset:0;background:#f2f2f7;z-index:22;transform:translateY(100%)}' +
    '.hw-dh{display:flex;justify-content:space-between;align-items:center;gap:6px;padding:50px 22px 12px 14px;font-size:12px;white-space:nowrap}.hw-dh u{text-decoration:none;color:#0a84ff}.hw-dh b{color:#0a84ff}' +
    '.hw-box{margin:8px 14px;background:#fff;border-radius:12px;padding:12px;display:flex;gap:12px;align-items:center;font-size:15px;font-weight:600}.hw-box img{width:54px;height:54px;border-radius:12px}.hw-box small{display:block;font-size:12px;font-weight:400;color:#8e8e93}' +
    '.hw-tgl{margin:8px 14px;background:#fff;border-radius:12px;padding:12px;display:flex;justify-content:space-between;align-items:center;font-size:14px}.hw-tgl s{width:44px;height:26px;border-radius:13px;background:#34c759;position:relative;flex:none}.hw-tgl s:after{content:"";position:absolute;right:2px;top:2px;width:22px;height:22px;border-radius:50%;background:#fff}' +
    '.hw-home{background:linear-gradient(160deg,#5b7fb8,#a37ab8 55%,#e6a37a);opacity:0;z-index:30}' +
    '.hw-grid{position:absolute;left:18px;right:18px;top:60px;display:grid;grid-template-columns:repeat(4,1fr);row-gap:18px;justify-items:center}' +
    '.hw-ap{width:52px;text-align:center}.hw-ap i,.hw-ap img{display:block;width:52px;height:52px;border-radius:13px;box-shadow:0 2px 6px rgba(0,0,0,.2)}.hw-ap s{display:block;text-decoration:none;font-size:9.5px;color:#fff;margin-top:4px;white-space:nowrap;text-shadow:0 1px 2px rgba(0,0,0,.4)}' +
    '.hw-dock{position:absolute;left:12px;right:12px;bottom:12px;height:74px;border-radius:28px;background:rgba(255,255,255,.28);display:flex;justify-content:space-around;align-items:center}.hw-dock i{width:52px;height:52px;border-radius:13px;display:block}' +
    '.hw-tour{background:#000 url(m/sky5.webp) center/cover;opacity:0;z-index:40}' +
    '.hw-tour p{position:absolute;left:0;right:0;bottom:22%;text-align:center;color:#fff;font:400 26px Georgia,serif;text-shadow:0 2px 10px rgba(0,0,0,.5);margin:0}' +
    // Android
    '.hw-abar{position:absolute;left:0;right:0;top:36px;height:54px;background:#fff;display:flex;align-items:center;gap:8px;padding:0 6px 0 12px;box-shadow:0 1px 0 rgba(0,0,0,.08);z-index:5}' +
    '.hw-abar span{flex:1;height:38px;border-radius:19px;background:#f1f3f4;display:flex;align-items:center;padding:0 14px;font-size:14px;color:#202124}.hw-abar b{width:36px;height:36px;display:flex;align-items:center;justify-content:center;font-size:22px;color:#444}' +
    '.hw-adlg{position:absolute;left:24px;right:24px;top:210px;border-radius:24px;background:#fff;padding:20px;z-index:22;box-shadow:0 12px 40px rgba(0,0,0,.3);opacity:0}' +
    '.hw-adlg h4{margin:0 0 14px;font-size:18px;font-weight:500}.hw-adlg div{display:flex;gap:12px;align-items:center;font-size:15px}.hw-adlg img{width:44px;height:44px;border-radius:10px}.hw-adlg small{display:block;color:#5f6368;font-size:12px}' +
    '.hw-adlg p{display:flex;justify-content:flex-end;gap:22px;margin:20px 4px 0;font-size:15px;font-weight:600;color:#1a73e8}' +
    '.hw-scrim{position:absolute;inset:0;background:rgba(0,0,0,.35);opacity:0;z-index:21}' +
    // компьютер
    '.hw-lap{position:absolute;left:14px;top:16px;width:552px;height:350px;border-radius:14px;background:#1c1c1e;padding:10px;box-shadow:0 14px 34px rgba(0,0,0,.22)}' +
    '.hw-lap:after{content:"";position:absolute;left:-14px;right:-14px;bottom:-12px;height:12px;border-radius:0 0 12px 12px;background:#c9c9ce}' +
    '.hw-ds{position:relative;width:100%;height:100%;border-radius:6px;overflow:hidden;background:linear-gradient(160deg,#4f6f9f,#8d6fa8 60%,#d99a74);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Onest,sans-serif;color:#111}' +
    '.hw-mbar{position:absolute;left:0;right:0;top:0;height:22px;background:rgba(240,240,244,.92);display:flex;align-items:center;gap:14px;padding:0 10px;font-size:12px;z-index:25}.hw-mbar b{font-weight:600}' +
    '.hw-win{position:absolute;left:30px;top:36px;right:30px;bottom:46px;border-radius:9px;background:#fff;overflow:hidden;box-shadow:0 10px 30px rgba(0,0,0,.3);z-index:2}' +
    '.hw-wt{height:38px;background:#ececf0;display:flex;align-items:center;gap:8px;padding:0 10px;font-size:12px}.hw-wt i{width:11px;height:11px;border-radius:50%;display:block}' +
    '.hw-wt span{flex:1;height:26px;border-radius:7px;background:#fff;display:flex;align-items:center;justify-content:space-between;padding:0 6px 0 10px;color:#333}' +
    '.hw-wt span b{width:24px;height:22px;display:flex;align-items:center;justify-content:center;border-radius:5px}' +
    '.hw-wp{position:absolute;left:0;right:0;top:38px;bottom:0;background:#f3f0e9 url(m/sky5.webp) center/cover}' +
    '.hw-pop{position:absolute;width:250px;border-radius:12px;background:#fff;padding:14px;z-index:24;box-shadow:0 10px 30px rgba(0,0,0,.3);opacity:0;font-size:13px}' +
    '.hw-pop h4{margin:0 0 10px;font-size:14px;font-weight:600}.hw-pop div{display:flex;gap:10px;align-items:center}.hw-pop img{width:36px;height:36px;border-radius:8px}.hw-pop small{display:block;color:#666;font-size:11px}' +
    '.hw-pop p{display:flex;justify-content:flex-end;gap:8px;margin:12px 0 0}.hw-pop p span{padding:6px 12px;border-radius:7px;background:#eee;font-size:12px}.hw-pop p span.go{background:#0a84ff;color:#fff;font-weight:600}' +
    '.hw-mdock{position:absolute;left:50%;bottom:6px;height:40px;transform:translateX(-50%);border-radius:12px;background:rgba(255,255,255,.35);display:flex;gap:7px;align-items:center;padding:0 8px;z-index:26}.hw-mdock i,.hw-mdock img{width:30px;height:30px;border-radius:7px;display:block}' +
    '.hw-task{position:absolute;left:0;right:0;bottom:0;height:34px;background:rgba(30,30,40,.85);display:flex;justify-content:center;gap:8px;align-items:center;z-index:26}.hw-task i,.hw-task img{width:22px;height:22px;border-radius:5px;display:block}' +
    '.hw-dico{position:absolute;left:14px;top:14px;display:flex;flex-direction:column;gap:14px;z-index:1}.hw-dico i,.hw-dico img{display:block;width:34px;height:34px;border-radius:8px;margin:0 auto}.hw-dico s{display:block;text-decoration:none;color:#fff;font-size:9px;text-align:center;margin-top:3px;text-shadow:0 1px 2px rgba(0,0,0,.5);white-space:nowrap}' +
    '.hw-twin{position:absolute;left:30px;top:30px;right:30px;bottom:40px;border-radius:9px;overflow:hidden;background:#000 url(m/sky5.webp) center/cover;z-index:28;opacity:0;box-shadow:0 10px 30px rgba(0,0,0,.35)}' +
    '.hw-twin p{position:absolute;left:0;right:0;bottom:20%;text-align:center;color:#fff;font:400 24px Georgia,serif;text-shadow:0 2px 10px rgba(0,0,0,.5);margin:0}';

  var ICO = 'm/icon-180.png';
  var COL = ['#ff3b30', '#ff9f0a', '#ffd60a', '#34c759', '#5ac8fa', '#0a84ff', '#5e5ce6', '#af52de', '#ff2d55', '#8e8e93', '#30b0c7', '#a2845e', '#64d2ff', '#ffcc00'];

  function cl(x) { return x < 0 ? 0 : x > 1 ? 1 : x; }
  function ease(x) { x = cl(x); return x < .5 ? 2 * x * x : 1 - Math.pow(-2 * x + 2, 2) / 2; }
  function back(x) { x = cl(x); var c = 1.7; return 1 + (c + 1) * Math.pow(x - 1, 3) + c * Math.pow(x - 1, 2); }
  function seg(t, a, b) { return cl((t - a) / (b - a)); }

  // ---------- сцены ----------
  function phoneShell(inner, light) {
    return '<div class="hw-ph"><div class="hw-sc"><div class="hw-isl"></div><div class="hw-st"><span>9:41</span><span>▮▮▮ ◔</span></div>' + inner + '</div></div>';
  }
  function homeGrid(T) {
    var N = T(['Камера', 'Фото', 'Карты', 'Погода', 'Почта', 'Заметки', 'Часы', 'Музыка', 'Книги', 'Настройки', 'Файлы', 'Калькулятор', 'Здоровье', 'Подкасты'],
      ['Camera', 'Photos', 'Maps', 'Weather', 'Mail', 'Notes', 'Clock', 'Music', 'Books', 'Settings', 'Files', 'Calculator', 'Health', 'Podcasts']);
    var h = ''; for (var i = 0; i < 14; i++) h += '<div class="hw-ap"><i style="background:' + COL[i] + '"></i><s>' + N[i] + '</s></div>';
    return '<div class="hw-l hw-home" data-k="home"><div class="hw-grid">' + h + '<div class="hw-ap" data-k="newAp"><img src="' + ICO + '" alt=""><s>Новый Квартал</s></div></div>' +
      '<div class="hw-dock"><i style="background:#34c759"></i><i style="background:#0a84ff"></i><i style="background:#fff"></i><i style="background:#ff9f0a"></i></div></div>';
  }
  function pageCard(T, dev) {
    return '<div class="hw-card"><div><img src="' + ICO + '" alt="">' + T('Установите тур<br>на свой ' + dev, 'Install the tour<br>on your ' + dev) + '</div><i></i><i style="width:80%"></i><i style="width:60%"></i></div>';
  }

  var SC = {};
  // iPhone / iPad — Safari: «•••» → «Поделиться» → «На экран „Домой“» → «Добавить» → значок → тур
  SC.ios = {
    W: 360, H: 690, cursor: false, T: 15.5,
    html: function (T) {
      return phoneShell(
        '<div class="hw-l hw-pg">' + pageCard(T, 'iPhone') + '<div class="hw-bar"><u style="text-decoration:none;font-weight:600;width:24px">аА</u><span>gradosfera.com</span><b data-k="more">•••</b></div></div>' +
        '<div class="hw-menu" data-k="menu" style="right:12px;bottom:80px;width:214px;transform-origin:90% 100%"><div class="hw-mi" data-k="shareR">' + T('Поделиться', 'Share') + '<u data-k="share">⬆︎</u></div><div class="hw-mi">' + T('Добавить закладку', 'Add Bookmark') + '<u>📖</u></div><div class="hw-mi">' + T('В избранное', 'Add to Favorites') + '<u>☆</u></div><div class="hw-mi">' + T('Найти на странице', 'Find on Page') + '<u>⌕</u></div></div>' +
        '<div class="hw-sheet" data-k="sheet"><div class="hw-sht"><img src="' + ICO + '" alt=""><div>Новый Квартал<small>gradosfera.com</small></div></div>' +
        '<div class="hw-apps"><i style="background:#2d9cdb"></i><i style="background:#34c759"></i><i style="background:#5ac8fa"></i><i style="background:#ff9f0a"></i><i style="background:#af52de"></i></div>' +
        '<div class="hw-list" data-k="list"><div class="hw-mi">' + T('Скопировать', 'Copy') + '<u>⧉</u></div><div class="hw-mi">' + T('Добавить в список чтения', 'Add to Reading List') + '<u>◎</u></div><div class="hw-mi">' + T('Добавить закладку', 'Add Bookmark') + '<u>📖</u></div><div class="hw-mi">' + T('В избранное', 'Add to Favorites') + '<u>☆</u></div>' +
        '<div class="hw-mi" data-k="homeR">' + T('На экран «Домой»', 'Add to Home Screen') + '<u data-k="homeB">⊞</u></div><div class="hw-mi">' + T('Разметка', 'Markup') + '<u>✎</u></div></div></div>' +
        '<div class="hw-dlg" data-k="dlg"><div class="hw-dh"><u>' + T('Отменить', 'Cancel') + '</u><span>' + T('На экран «Домой»', 'Add to Home Screen') + '</span><b data-k="add">' + T('Добавить', 'Add') + '</b></div>' +
        '<div class="hw-box"><img src="' + ICO + '" alt=""><div>Новый Квартал<small>gradosfera.com</small></div></div><div class="hw-tgl">' + T('Открыть как веб-приложение', 'Open as Web App') + '<s></s></div></div>' +
        homeGrid(T) + '<div class="hw-l hw-tour" data-k="tour"><p>Новый Квартал</p></div>');
    },
    caps: function (T) {
      return [[0, '1', T('Нажмите «•••» внизу', 'Tap “•••” at the bottom')], [2.6, '2', T('Нажмите «Поделиться»', 'Tap “Share”')], [4.8, '3', T('«На экран „Домой“»', '“Add to Home Screen”')],
        [7.6, '4', T('Нажмите «Добавить»', 'Tap “Add”')], [9.8, '5', T('Откройте значок', 'Open the icon')], [13, '✓', T('Готово — тур на весь экран', 'Done — full-screen tour'), 1]];
    },
    taps: [[0.4, 'more', 1.2], [2.2, 'share', 2.6, 'shareR'], [4.9, 'homeB', 6.2, 'homeR'], [7.4, 'add', 8.3], [10.6, 'newAp', 11.8]],
    render: function (t, E) {
      var m = ease(seg(t, 1.5, 1.9)) * (1 - seg(t, 2.9, 3.0)); E.menu.style.opacity = m; E.menu.style.transform = 'scale(' + (0.85 + 0.15 * m) + ')';
      var sh = ease(seg(t, 3.0, 3.5)) * (t < 8.8 ? 1 : 0); E.sheet.style.transform = 'translateY(' + (1 - sh) * 440 + 'px)';
      E.list.style.transform = 'translateY(' + (-60 * ease(seg(t, 4.0, 4.6))) + 'px)';
      var d = ease(seg(t, 6.6, 7.0)) * (1 - seg(t, 8.8, 9.0)); E.dlg.style.transform = 'translateY(' + (1 - d) * 100 + '%)';
      homeTour(t, E, 8.8, 9.4, 12.2);
    }
  };
  // Android — Chrome: «⋮» → «Установить приложение» → «Установить» → значок → тур
  SC.android = {
    W: 360, H: 690, cursor: false, T: 14,
    html: function (T) {
      return phoneShell(
        '<div class="hw-l hw-pg" style="top:90px">' + pageCard(T, T('телефон', 'phone')).replace('top:110px', 'top:40px') + '</div>' +
        '<div class="hw-abar"><span>gradosfera.com/tour2</span><b data-k="dots">⋮</b></div>' +
        '<div class="hw-menu" data-k="menu" style="right:8px;top:42px;width:236px;border-radius:8px;transform-origin:95% 0"><div class="hw-mi">' + T('Новая вкладка', 'New tab') + '</div><div class="hw-mi">' + T('История', 'History') + '</div><div class="hw-mi">' + T('Скачанные файлы', 'Downloads') + '</div><div class="hw-mi">' + T('Закладки', 'Bookmarks') + '</div>' +
        '<div class="hw-mi" data-k="instR">' + T('Установить приложение', 'Install app') + '<u data-k="inst">⊕</u></div><div class="hw-mi">' + T('Поделиться…', 'Share…') + '</div><div class="hw-mi">' + T('Настройки', 'Settings') + '</div></div>' +
        '<div class="hw-scrim" data-k="scrim"></div><div class="hw-adlg" data-k="dlg"><h4>' + T('Установить приложение?', 'Install app?') + '</h4><div><img src="' + ICO + '" alt=""><span>Новый Квартал<small>gradosfera.com</small></span></div>' +
        '<p><span>' + T('Отмена', 'Cancel') + '</span><span data-k="add">' + T('Установить', 'Install') + '</span></p></div>' +
        homeGrid(T).replace('<div class="hw-dock">', '<div class="hw-dock" style="border-radius:20px">') + '<div class="hw-l hw-tour" data-k="tour"><p>Новый Квартал</p></div>');
    },
    caps: function (T) {
      return [[0, '1', T('Нажмите «⋮» справа вверху', 'Tap “⋮” top right')], [2.4, '2', T('«Установить приложение»', '“Install app”')], [4.6, '3', T('Нажмите «Установить»', 'Tap “Install”')],
        [7.0, '4', T('Откройте значок', 'Open the icon')], [11.4, '✓', T('Готово — тур на весь экран', 'Done — full-screen tour'), 1]];
    },
    taps: [[0.4, 'dots', 1.2], [2.6, 'inst', 3.6, 'instR'], [5.2, 'add', 6.0], [8.6, 'newAp', 9.8]],
    render: function (t, E) {
      var m = ease(seg(t, 1.3, 1.6)) * (1 - seg(t, 3.7, 3.8)); E.menu.style.opacity = m; E.menu.style.transform = 'scale(' + (0.9 + 0.1 * m) + ')';
      var d = ease(seg(t, 3.9, 4.3)) * (1 - seg(t, 6.2, 6.4)); E.dlg.style.opacity = d; E.dlg.style.transform = 'scale(' + (0.92 + 0.08 * d) + ')'; E.scrim.style.opacity = d;
      homeTour(t, E, 6.5, 7.1, 10.2);
    }
  };
  function homeTour(t, E, hA, popA, tourA) {
    var h = seg(t, hA, hA + 0.5); E.home.style.opacity = h;
    var p = back(seg(t, popA, popA + 0.6)); E.newAp.style.transform = 'scale(' + p + ')'; E.newAp.style.opacity = cl(p * 2);
    var tr = ease(seg(t, tourA, tourA + 0.7)), a = E.rel(E.newAp);
    E.tour.style.opacity = tr; E.tour.style.transformOrigin = a.x + 'px ' + a.y + 'px'; E.tour.style.transform = 'scale(' + (0.15 + 0.85 * tr) + ')'; E.tour.style.borderRadius = (1 - tr) * 40 + 'px';
    if (E.st) { E.st.style.color = h > .5 ? '#fff' : '#000'; E.st.style.opacity = tr > .5 ? 0 : 1; }
  }
  // Mac — Safari: меню «Файл» → «Добавить в Dock…» → «Добавить» → значок в Dock → тур
  SC.mac = {
    W: 580, H: 450, cursor: true, T: 13,
    html: function (T) {
      return '<div class="hw-lap"><div class="hw-ds">' +
        '<div class="hw-mbar"><b></b><b>Safari</b><span data-k="file">' + T('Файл', 'File') + '</span><span>' + T('Правка', 'Edit') + '</span><span>' + T('Вид', 'View') + '</span><span>' + T('История', 'History') + '</span></div>' +
        '<div class="hw-win"><div class="hw-wt"><i style="background:#ff5f57"></i><i style="background:#febc2e"></i><i style="background:#28c840"></i><span>gradosfera.com/tour2<b></b></span></div><div class="hw-wp">' + pageCard(T, 'Mac').replace('top:110px', 'top:40px;left:120px;right:120px') + '</div></div>' +
        '<div class="hw-menu" data-k="menu" style="left:64px;top:22px;width:220px;border-radius:8px;font-size:12px;transform-origin:0 0"><div class="hw-mi" style="padding:7px 12px;font-size:12px">' + T('Новое окно', 'New Window') + '</div><div class="hw-mi" style="padding:7px 12px;font-size:12px">' + T('Новая вкладка', 'New Tab') + '</div><div class="hw-mi" style="padding:7px 12px;font-size:12px">' + T('Открыть файл…', 'Open File…') + '</div>' +
        '<div class="hw-mi" data-k="dockR" style="padding:7px 12px;font-size:12px">' + T('Добавить в Dock…', 'Add to Dock…') + '<u data-k="dock" style="font-size:12px">⊞</u></div><div class="hw-mi" style="padding:7px 12px;font-size:12px">' + T('Закрыть окно', 'Close Window') + '</div></div>' +
        '<div class="hw-pop" data-k="dlg" style="left:150px;top:90px"><h4>' + T('Добавить в Dock', 'Add to Dock') + '</h4><div><img src="' + ICO + '" alt=""><span>Новый Квартал<small>gradosfera.com</small></span></div><p><span>' + T('Отменить', 'Cancel') + '</span><span class="go" data-k="add">' + T('Добавить', 'Add') + '</span></p></div>' +
        '<div class="hw-mdock"><i style="background:#0a84ff"></i><i style="background:#34c759"></i><i style="background:#ff9f0a"></i><i style="background:#af52de"></i><i style="background:#ff3b30"></i><img data-k="newAp" src="' + ICO + '" alt=""></div>' +
        '<div class="hw-twin" data-k="tour"><p>Новый Квартал</p></div></div></div>';
    },
    caps: function (T) {
      return [[0, '1', T('Меню «Файл» вверху', '“File” menu at the top')], [2.2, '2', T('«Добавить в Dock…»', '“Add to Dock…”')], [4.4, '3', T('Нажмите «Добавить»', 'Click “Add”')],
        [6.4, '4', T('Значок — в Dock внизу', 'The icon is in the Dock')], [10.2, '✓', T('Готово — тур открыт', 'Done — the tour is open'), 1]];
    },
    taps: [[0.6, 'file', 1.3], [2.6, 'dock', 3.4, 'dockR'], [5.0, 'add', 5.8], [8.0, 'newAp', 9.2]],
    render: function (t, E) {
      var m = seg(t, 1.35, 1.5) * (1 - seg(t, 3.5, 3.6)); E.menu.style.opacity = m;
      var d = ease(seg(t, 3.7, 4.1)) * (1 - seg(t, 6.0, 6.2)); E.dlg.style.opacity = d; E.dlg.style.transform = 'scale(' + (0.94 + 0.06 * d) + ')';
      var p = back(seg(t, 6.4, 7.0)); E.newAp.style.transform = 'scale(' + p + ')'; E.newAp.style.opacity = cl(p * 2);
      var tr = ease(seg(t, 9.5, 10.2)); E.tour.style.opacity = tr; E.tour.style.transform = 'scale(' + (0.6 + 0.4 * tr) + ')'; E.tour.style.transformOrigin = '50% 100%';
    }
  };
  // Windows (и Mac с Chrome) — Chrome/Edge: значок «Установить» в строке адреса → «Установить» → значок на рабочем столе → тур
  SC.win = {
    W: 580, H: 450, cursor: true, T: 12.5,
    html: function (T) {
      return '<div class="hw-lap"><div class="hw-ds" style="background:linear-gradient(160deg,#1f5fa8,#3d8bd9 60%,#8fc3ee)">' +
        '<div class="hw-dico"><div><i style="background:#e8e8e8"></i><s>' + T('Корзина', 'Recycle Bin') + '</s></div><div><i style="background:#ffd166"></i><s>' + T('Документы', 'Documents') + '</s></div><div data-k="newAp"><img src="' + ICO + '" alt=""><s>Новый Квартал</s></div></div>' +
        '<div class="hw-win" style="top:20px;bottom:44px;left:86px;right:20px"><div class="hw-wt"><span>gradosfera.com/tour2<b data-k="inst">⊕</b></span><i style="background:#ccc;border-radius:3px"></i><i style="background:#ccc;border-radius:3px"></i></div><div class="hw-wp">' + pageCard(T, T('компьютер', 'computer')).replace('top:110px', 'top:40px;left:120px;right:120px') + '</div></div>' +
        '<div class="hw-pop" data-k="dlg" style="right:24px;top:64px"><h4>' + T('Установить приложение?', 'Install app?') + '</h4><div><img src="' + ICO + '" alt=""><span>Новый Квартал<small>gradosfera.com</small></span></div><p><span class="go" data-k="add">' + T('Установить', 'Install') + '</span><span>' + T('Отмена', 'Cancel') + '</span></p></div>' +
        '<div class="hw-task"><i style="background:#0a84ff"></i><i style="background:#ffd166"></i><i style="background:#34c759"></i><img data-k="tb" src="' + ICO + '" alt=""></div>' +
        '<div class="hw-twin" data-k="tour" style="top:20px;left:86px;right:20px"><p>Новый Квартал</p></div></div></div>';
    },
    caps: function (T) {
      return [[0, '1', T('Значок «Установить» в адресе', '“Install” icon in the address bar')], [2.2, '2', T('Нажмите «Установить»', 'Click “Install”')], [4.4, '3', T('Значок — на рабочем столе', 'The icon is on the desktop')],
        [9.6, '✓', T('Готово — тур открыт', 'Done — the tour is open'), 1]];
    },
    taps: [[0.8, 'inst', 1.6], [3.0, 'add', 3.8], [6.6, 'newAp', 8.0]],
    render: function (t, E) {
      var d = ease(seg(t, 1.7, 2.1)) * (1 - seg(t, 3.9, 4.1)); E.dlg.style.opacity = d; E.dlg.style.transform = 'scale(' + (0.94 + 0.06 * d) + ')';
      var p = back(seg(t, 4.4, 5.0)); E.newAp.style.transform = 'scale(' + p + ')'; E.newAp.style.opacity = cl(p * 2); E.tb.style.opacity = cl(p * 2);
      var tr = ease(seg(t, 8.6, 9.3)); E.tour.style.opacity = tr; E.tour.style.transform = 'scale(' + (0.6 + 0.4 * tr) + ')';
    }
  };


  // Открыли из Telegram / WhatsApp: «Скопировать ссылку» → открыть Safari / Chrome → вставить ссылку → дальше обычная установка
  function preScene(andr) {
    var BR = andr ? 'Chrome' : 'Safari';
    return {
      T: 8.6,
      html: function (T) {
        var dockIco = andr
          ? '<i style="background:#34c759"></i><i style="background:#0a84ff"></i><span data-k="pBr" style="width:52px;height:52px;border-radius:50%;background:conic-gradient(#ea4335 0 33%,#fbbc05 0 66%,#34a853 0);display:flex;align-items:center;justify-content:center"><i style="width:22px;height:22px;border-radius:50%;background:#4285f4;border:3px solid #fff"></i></span><i style="background:#ff9f0a"></i>'
          : '<i style="background:#34c759"></i><span data-k="pBr" style="width:52px;height:52px;border-radius:13px;background:linear-gradient(#fff,#e9eef7);display:flex;align-items:center;justify-content:center;font-size:34px;color:#0a84ff">🧭</span><i style="background:#0a84ff"></i><i style="background:#ff9f0a"></i>';
        return phoneShell(
          '<div class="hw-l" style="background:#fff">' +
            '<div style="position:absolute;left:0;right:0;top:38px;height:44px;display:flex;align-items:center;justify-content:space-between;padding:0 16px;font-size:14px;background:#f6f6f6;border-bottom:1px solid #e5e5ea;z-index:3"><b style="color:#2aabee;font-weight:500">' + T('Закрыть', 'Close') + '</b><span>gradosfera.com</span><b style="color:#2aabee">⋯</b></div>' +
            '<div class="hw-l hw-pg" style="top:82px"><div class="hw-card" style="top:30px"><div><img src="' + ICO + '" alt="">' + T('Установите тур', 'Install the tour') + '</div>' +
            '<p style="margin:10px 0 8px;font-size:11.5px;color:#555;line-height:1.35">' + T('Вы открыли тур внутри Telegram / WhatsApp — здесь установить нельзя.', 'You opened the tour inside Telegram / WhatsApp — it can’t be installed here.') + '</p>' +
            '<span data-k="pCopy" style="display:block;text-align:center;padding:11px;border-radius:12px;background:#0a84ff;color:#fff;font-size:14px;font-weight:600">' + T('Скопировать ссылку', 'Copy link') + '</span></div></div></div>' +
          '<div class="hw-l hw-home" data-k="pHome"><div class="hw-grid" style="opacity:.9">' + Array(13).join('<div class="hw-ap"><i style="background:rgba(255,255,255,.35)"></i><s>&nbsp;</s></div>') + '</div><div class="hw-dock">' + dockIco + '</div></div>' +
          '<div class="hw-l" data-k="pBrw" style="background:#fff;opacity:0;z-index:31">' +
            (andr ? '<div class="hw-abar" style="z-index:3"><span data-k="pBar" style="color:#5f6368">' + T('Введите запрос или URL', 'Search or type URL') + '</span><b>⋮</b></div>'
                  : '<div class="hw-bar" style="z-index:3"><span data-k="pBar" style="color:#8e8e93">' + T('Поиск или имя сайта', 'Search or enter website') + '</span></div>') +
            '<div data-k="pPaste" style="position:absolute;' + (andr ? 'left:14px;right:14px;top:96px;border-radius:14px;background:#f1f3f4;padding:12px 14px;font-size:13px;color:#202124' : 'left:70px;bottom:82px;border-radius:10px;background:#1c1c1e;color:#fff;padding:10px 14px;font-size:14px') + ';opacity:0;z-index:4">' +
            (andr ? T('Ссылка, которую вы скопировали:', 'Link you copied:') + '<br><b style="color:#1a73e8">gradosfera.com/tour2</b>' : T('Вставить и перейти', 'Paste and Go')) + '</div>' +
            '<div class="hw-l hw-pg" data-k="pLoad" style="opacity:0">' + pageCard(T, andr ? T('телефон', 'phone') : 'iPhone') + '</div></div>');
      },
      caps: function (T) {
        return [[0, 1, T('Нажмите «Скопировать ссылку»', 'Tap “Copy link”')], [1.9, 2, T('Откройте ' + BR, 'Open ' + BR)], [3.9, 3, T('Нажмите на строку адреса', 'Tap the address bar')],
          [5.3, 4, andr ? T('Нажмите на скопированную ссылку', 'Tap the copied link') : T('«Вставить и перейти»', '“Paste and Go”')], [7.2, '→', T('Тур открылся в ' + BR + '. Дальше:', 'The tour is open in ' + BR + '. Next:')]];
      },
      taps: [[0.5, 'pCopy', 1.3], [2.9, 'pBr', 3.5], [4.3, 'pBar', 4.9], [5.9, 'pPaste', 6.6]],
      render: function (t, E) {
        var ok = t > 1.3; E.pCopy.textContent = ok ? T0('Скопировано ✓', 'Copied ✓') : T0('Скопировать ссылку', 'Copy link'); E.pCopy.style.background = ok ? '#34c759' : '#0a84ff';
        E.pHome.style.opacity = seg(t, 1.9, 2.3) * (1 - seg(t, 3.6, 3.9));
        var b = seg(t, 3.6, 3.9); E.pBrw.style.opacity = b; E.pBrw.style.transform = 'scale(' + (0.9 + 0.1 * b) + ')';
        E.pPaste.style.opacity = seg(t, 5.0, 5.2) * (1 - seg(t, 6.7, 6.8));
        if (t > 6.7) { E.pBar.textContent = 'gradosfera.com'; E.pBar.style.color = '#111'; } else { E.pBar.textContent = andr ? T0('Введите запрос или URL', 'Search or type URL') : T0('Поиск или имя сайта', 'Search or enter website'); E.pBar.style.color = '#8e8e93'; }
        E.pLoad.style.opacity = seg(t, 6.8, 7.2); if (E.st) E.st.style.color = E.pHome.style.opacity > .5 ? '#fff' : '#000';
      }
    };
  }
  var T0 = function (ru) { return ru; };
  function chain(P, M) {                                   // сначала сцена «из Telegram», потом обычная установка; номера шагов продолжаются
    var n = P.caps(function (r) { return r; }).filter(function (c) { return typeof c[1] === 'number'; }).length;
    return {
      W: M.W, H: M.H, cursor: M.cursor, T: P.T + M.T,
      html: function (T) { return M.html(T) + '<div class="hw-l" data-k="preL" style="z-index:60">' + P.html(T) + '</div>'; },
      caps: function (T) { return P.caps(T).concat(M.caps(T).map(function (c) { return [c[0] + P.T, /^\d+$/.test(c[1]) ? String(+c[1] + n) : c[1], c[2], c[3]]; })); },
      taps: P.taps.concat(M.taps.map(function (p) { return [p[0] + P.T, p[1], p[2] + P.T, p[3]]; })),
      render: function (t, E) {
        var pre = t < P.T; E.preL.style.display = pre ? '' : 'none';
        if (pre) { E.st = E.preL.querySelector('.hw-st'); P.render(t, E); M.render(0, E); } else { E.st = E.mainSt; M.render(t - P.T, E); }
      }
    };
  }
  var cur = null;
  function mount(host, kind, lang) {
    if (!document.getElementById('hw-css')) { var st = document.createElement('style'); st.id = 'hw-css'; st.textContent = CSS; document.head.appendChild(st); }
    if (cur) { cur.stop(); cur = null; }
    var T = function (ru, en) { return lang === 'en' ? en : ru; }; T0 = T;
    var pk = /_tg$/.test(kind), S = SC[kind.replace(/_tg$/, '')]; if (!S || !host) return;
    if (pk) S = chain(preScene(kind === 'android_tg'), S);
    var root = document.createElement('div'); root.className = 'hw';
    var inner = document.createElement('div'); inner.className = 'hw-in'; inner.style.width = S.W + 'px'; inner.style.height = S.H + 'px';
    inner.innerHTML = S.html(T) + '<div class="hw-hl"></div><div class="hw-ring"></div>' + (S.cursor
      ? '<svg class="hw-cur" viewBox="0 0 22 30"><path d="M2 2v22l6-5 4 9 4-2-4-9h8z" fill="#fff" stroke="#111" stroke-width="1.6" stroke-linejoin="round"/></svg>'
      : '<div class="hw-tap"></div>') + '<div class="hw-cap"><em></em><span></span></div>';
    root.appendChild(inner); host.innerHTML = ''; host.appendChild(root);
    var E = {}; [].forEach.call(inner.querySelectorAll('[data-k]'), function (n) { E[n.getAttribute('data-k')] = n; });
    E.st = E.mainSt = inner.querySelector('.hw-st');
    var hl = inner.querySelector('.hw-hl'), ring = inner.querySelector('.hw-ring'), fin = inner.querySelector(S.cursor ? '.hw-cur' : '.hw-tap'), cap = inner.querySelector('.hw-cap');
    var k = 1;
    function fit() { var w = root.clientWidth || 300; k = w / S.W; inner.style.transform = 'scale(' + k + ')'; root.style.height = Math.round(S.H * k) + 'px'; }
    fit();
    E.rel = function (el) {
      var r = el.getBoundingClientRect(), s = inner.getBoundingClientRect();
      return { x: (r.left - s.left + r.width / 2) / k, y: (r.top - s.top + r.height / 2) / k, w: r.width / k, h: r.height / k, l: (r.left - s.left) / k, t: (r.top - s.top) / k };
    };
    var caps = S.caps(T), lastC = -1;
    function render(t) {
      S.render(t, E);
      var pts = S.taps.map(function (p) { var r = E.rel(E[p[1]]); return { a: p[0], x: r.x, y: r.y, at: p[2], row: p[3] ? E.rel(E[p[3]]) : r }; });
      var x = S.W * 0.6, y = S.H, vis = 0, press = 0, hr = null, ha = 0;
      for (var i = 0; i < pts.length; i++) {
        var p = pts[i], q = pts[i - 1];
        if (t >= p.a - 0.7 && t <= p.at + 0.5) {
          var f = q ? [q.x, q.y] : [S.W * 0.6, S.H], e = ease(seg(t, p.a - 0.7, p.a));
          x = f[0] + (p.x - f[0]) * e; y = f[1] + (p.y - f[1]) * e;
          vis = cl(seg(t, p.a - 0.7, p.a - 0.3) + (q ? 1 : 0)) * (1 - seg(t, p.at + 0.25, p.at + 0.5));
          press = seg(t, p.at - 0.15, p.at) * (1 - seg(t, p.at, p.at + 0.2));
          if (t > p.a && t < p.at + 0.3) { hr = p.row; ha = seg(t, p.a, p.a + 0.25) * (1 - seg(t, p.at + 0.1, p.at + 0.3)); }
          break;
        }
      }
      fin.style.left = x + 'px'; fin.style.top = y + 'px'; fin.style.opacity = vis; fin.style.transform = 'scale(' + (1 - 0.22 * press) + ')';
      var rt = -1; pts.forEach(function (p) { if (t >= p.at && t < p.at + 0.6) { rt = (t - p.at) / 0.6; ring.style.left = p.x + 'px'; ring.style.top = p.y + 'px'; } });
      ring.style.opacity = rt < 0 ? 0 : 1 - rt; ring.style.transform = 'scale(' + (rt < 0 ? 1 : 1 + rt * 1.2) + ')';
      if (hr) { hl.style.left = hr.l - 4 + 'px'; hl.style.top = hr.t - 4 + 'px'; hl.style.width = hr.w + 8 + 'px'; hl.style.height = hr.h + 8 + 'px'; hl.style.borderRadius = (hr.w < 70 ? 14 : 9) + 'px'; }
      hl.style.opacity = ha;
      var ci = 0; caps.forEach(function (c, j) { if (t >= c[0]) ci = j; });
      if (ci !== lastC) { lastC = ci; cap.firstChild.textContent = String(caps[ci][1]); cap.lastChild.textContent = caps[ci][2]; cap.classList.toggle('ok', !!caps[ci][3]); }
    }
    var raf = 0, t0 = 0, on = true;
    function frame(now) { if (!on) return; if (!t0) t0 = now; if (root.isConnected) { if (!root.clientWidth) { raf = requestAnimationFrame(frame); return; } render(((now - t0) / 1000) % S.T); } raf = requestAnimationFrame(frame); }
    raf = requestAnimationFrame(frame);
    window.addEventListener('resize', fit);
    cur = { stop: function () { on = false; cancelAnimationFrame(raf); window.removeEventListener('resize', fit); }, render: render, fit: fit, T: S.T };
    return cur;
  }
  window.NKHowto = { mount: mount, kinds: Object.keys(SC) };
})();
