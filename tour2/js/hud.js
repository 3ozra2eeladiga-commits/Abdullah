/* Интерфейс «программы полёта» после «Войти»: вкладки-точки, данные дома на каждой точке, телеметрия дрона, журнал.
   Данные дома — настоящие (из проекта). Высота/дистанция/курс — оформление полёта, плавно меняются при перелёте.
   Наружу: window.NKHud = { start(), arrive(i), fly(from, to), stop() } */
window.NKHud = (function () {
  'use strict';
  var $ = function (id) { return document.getElementById(id); };
  var P = [   // точка: заголовок панели, строки [ключ, значение], телеметрия: высота, дистанция до дома, курс
    { t: 'Объект', rows: [['Этажей', '8'], ['Квартиры', '45,64–104,44 м²'], ['Сдача', 'I кв. 2028'], ['Адрес', 'ул. Шевченко, 20']], alt: 420, dst: 1250, hdg: 214 },
    { t: 'Двор', rows: [['Двор', 'закрытый, без машин'], ['Паркинг', 'подземный'], ['Лифт', 'с паркинга на этаж'], ['Для детей', 'площадка, сад']], alt: 68, dst: 150, hdg: 238 },
    { t: 'Кровля', rows: [['Терраса', 'лаунж на крыше'], ['Перголы', 'сад, свет'], ['Высота дома', '≈ 27 м'], ['Вид', 'закат над городом']], alt: 34, dst: 22, hdg: 262 },
    { t: 'Вечера', rows: [['Кино', 'под открытым небом'], ['Подсветка', 'архитектурная'], ['Кровля', 'лаунж · террасы']], alt: 31, dst: 38, hdg: 121 },
    { t: 'Фасад', rows: [['Башня', 'стеклянная'], ['Окна', 'панорамные'], ['Потолки', '3,2 м'], ['Фасад', 'тёмный кирпич'], ['1 этаж', 'коммерция']], alt: 46, dst: 95, hdg: 198 }
  ];
  var NAMES = ['облака', 'двор', 'кровля', 'кино на крыше', 'башня'];
  var hud = $('hud'), tabs, rose, raf = 0, t0 = 0, last = 0, lastTxt = 0, timers = [];
  var cur = { alt: P[0].alt, dst: P[0].dst, hdg: P[0].hdg }, tgt = { alt: P[0].alt, dst: P[0].dst, hdg: P[0].hdg }, spd = 0, flying = false;
  function later(fn, ms) { timers.push(setTimeout(fn, ms)); }
  // компас — по центру сверху; если ряд кнопок (День/Ночь, звук, EN, VR) доходит до центра — компас встаёт сразу за ним, не налезая
  function placeComp() {
    var c = $('hComp'); if (!c) return;
    c.style.left = ''; c.style.marginLeft = '';
    var cr = c.getBoundingClientRect(), right = 0;
    document.querySelectorAll('#hDN, #hVo, .lgb, .vrb').forEach(function (e) { var b = e.getBoundingClientRect(); if (b.width && b.top < cr.bottom && b.bottom > cr.top) right = Math.max(right, b.right); });
    if (right && cr.left < right + 14) { c.style.left = (right + 14) + 'px'; c.style.marginLeft = '0'; }
  }
  addEventListener('resize', placeComp); addEventListener('orientationchange', function () { setTimeout(placeComp, 300); });
  function init() {
    setTimeout(placeComp, 50); setTimeout(placeComp, 1500);
    tabs = [].slice.call($('hTabs').children);
    var g = $('hRose'), s = '';
    for (var d = 0; d < 360; d += 10) {
      var r0 = d % 90 === 0 ? 30 : (d % 30 === 0 ? 36 : 39), a = d * Math.PI / 180;
      s += '<line x1="' + (Math.sin(a) * r0).toFixed(1) + '" y1="' + (-Math.cos(a) * r0).toFixed(1) + '" x2="' + (Math.sin(a) * 43).toFixed(1) + '" y2="' + (-Math.cos(a) * 43).toFixed(1) + '"/>';
    }
    ['С', 'В', 'Ю', 'З'].forEach(function (l, k) { var a = k * Math.PI / 2; s += '<text class="rl" x="' + (Math.sin(a) * 22).toFixed(1) + '" y="' + (-Math.cos(a) * 22).toFixed(1) + '">' + l + '</text>'; });
    g.innerHTML = s; rose = g;
  }
  function log(txt) {
    var el = $('hLog'), p = document.createElement('p'); p.textContent = txt; el.appendChild(p);
    while (el.children.length > 3) el.removeChild(el.firstChild);
    [].forEach.call(el.children, function (c, i, a) { c.classList.toggle('old', i < a.length - 1); });
  }
  function fmt(v, n) { return v.toFixed(n || 0).replace('.', ',').replace(/\B(?=(\d{3})+(?!\d))/g, ' '); }
  function tick(now) {
    raf = requestAnimationFrame(tick);
    var dt = Math.min(0.1, (now - (last || now)) / 1000); last = now;
    var k = 1 - Math.exp(-dt * (flying ? 0.9 : 2.2));
    var dAlt = (tgt.alt - cur.alt) * k, dDst = (tgt.dst - cur.dst) * k;
    cur.alt += dAlt; cur.dst += dDst;
    var dh = ((tgt.hdg - cur.hdg + 540) % 360) - 180; cur.hdg = (cur.hdg + dh * k + 360) % 360;
    var drift = Math.sin(now / 2300) * 1.5;               // на точке камера медленно плывёт — курс чуть «дышит»
    var v = dt ? Math.hypot(dAlt, dDst) / dt : 0; spd += ((flying ? Math.min(17.5, 4 + v * 0.09) : 0.6 + Math.abs(Math.sin(now / 3100)) * 0.5) - spd) * Math.min(1, dt * 3);
    var h = (cur.hdg + drift + 360) % 360;
    rose.setAttribute('transform', 'rotate(' + (-h).toFixed(2) + ')');
    if (now - lastTxt < 100) return; lastTxt = now;
    $('hHdg').textContent = ('00' + Math.round(h) % 360).slice(-3) + '°';
    $('hAlt').textContent = fmt(cur.alt); $('hDst').textContent = fmt(cur.dst); $('hSpd').textContent = fmt(spd, 1);
    var s = Math.floor((now - t0) / 1000);
    $('hTime').textContent = ('0' + Math.floor(s / 60)).slice(-2) + ':' + ('0' + s % 60).slice(-2);
  }
  function panel(i, d) {
    var p = d || P[i], rows = $('hRows');
    $('hPN').textContent = '0' + (i + 1) + ' / 0' + P.length; $('hPT').textContent = p.t;
    rows.innerHTML = p.rows.map(function (r) { return '<div class="h-row"><span class="k">' + r[0] + '</span><span class="v">' + r[1] + '</span></div>'; }).join('');
    $('hPanel').classList.add('on');
    [].forEach.call(rows.children, function (r, j) { later(function () { r.classList.add('on'); }, 350 + j * 220); });
  }
  function start() {
    if (!tabs) init();
    timers.forEach(clearTimeout); timers = [];
    cur = { alt: P[0].alt, dst: P[0].dst, hdg: P[0].hdg }; tgt = { alt: cur.alt, dst: cur.dst, hdg: cur.hdg }; flying = false;
    $('hLog').innerHTML = ''; t0 = performance.now(); last = 0;
    hud.classList.add('on'); cancelAnimationFrame(raf); raf = requestAnimationFrame(tick);
    placeComp(); later(placeComp, 1200);
    later(function () { log('Связь с дроном установлена'); }, 700);
    later(function () { log('Моздок · ул. Шевченко, 20'); }, 1500);
  }
  function arrive(i, d) {
    flying = false; tgt = { alt: P[i].alt, dst: P[i].dst, hdg: P[i].hdg };
    hud.classList.toggle('nocomp', i === 4);                 // на фасаде компас не нужен — он висит прямо на башне
    tabs.forEach(function (x, j) { x.classList.toggle('on', j === i); x.classList.toggle('done', j < i); });
    $('hProg').style.width = (i / (P.length - 1) * 100) + '%';
    hud.classList.toggle('first', i === 0 && !d);            // первая точка: справа наверху пусто (без REC и панели)
    if (i === 0 && !d) $('hPanel').classList.remove('on'); else panel(i, d);
    if (d) log('На месте: ' + d.t.toLowerCase()); else if (i) log('Точка ' + (i + 1) + '/' + P.length + ': ' + NAMES[i]);
  }
  function fly(a, b, label) {
    if (a === b) { flying = true; $('hPanel').classList.remove('on'); log('Курс: ' + String(label || '').toLowerCase()); return; }
    flying = true; tgt = { alt: P[b].alt, dst: P[b].dst, hdg: P[b].hdg };
    hud.classList.toggle('nocomp', b === 4);
    $('hPanel').classList.remove('on');
    log('Курс: ' + NAMES[a] + ' → ' + NAMES[b]);
    var d = P[b].alt - P[a].alt;
    later(function () { log((d < 0 ? 'Снижение ' : 'Набор ') + P[a].alt + ' → ' + P[b].alt + ' м'); }, 1100);
  }
  function stop() { timers.forEach(clearTimeout); timers = []; cancelAnimationFrame(raf); raf = 0; if (hud) hud.classList.remove('on'); }
  return { start: start, arrive: arrive, fly: fly, stop: stop };
})();
