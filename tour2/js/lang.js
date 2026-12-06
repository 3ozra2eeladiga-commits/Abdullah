/* Кнопка RU / EN: весь тур мгновенно на английском и обратно — без перезагрузки и без задержек.
   Как работает: все надписи на странице сверяются со словарём ниже и подменяются на английские; новые надписи
   (панорамы, карточки квартир, лифт, приборы дрона) переводятся сразу, как появились. Обратно — возвращаются русские.
   Голос диктора записан по-русски, поэтому в английском режиме он выключается (музыка и звуки остаются). */
(function () {
  'use strict';
  var D = {
    // общее, кнопки
    'Войти': 'Enter', 'ВОЙТИ': 'ENTER', 'Начать': 'Start', 'Назад': 'Back', 'Обратно': 'Back', 'Дальше': 'Next', 'Закрыть': 'Close', 'Нажмите': 'Tap',
    'Коснитесь, чтобы начать': 'Tap to start', 'Посмотреть сначала': 'Watch from the start', 'Этот шаг в работе': 'This step is in progress',
    'Загружаем тур': 'Loading the tour', 'Загружаем полёт': 'Loading the flight', 'Загружаем панораму…': 'Loading panorama…', 'Тур загружен ✓': 'Tour loaded ✓',
    'Загружается один раз — потом тур открывается сразу': 'Loads once — then the tour opens instantly', 'Видео и панорамы в высоком качестве': 'Video and panoramas in high quality',
    'Поверните устройство': 'Rotate your device', 'Работает только горизонтально': 'Works in landscape only', 'Пока загружаем тур:': 'Loading the tour:',
    'Не удалось загрузить панораму — нажмите «Назад» и попробуйте ещё раз': 'Couldn’t load the panorama — tap “Back” and try again',
    'Ведите пальцем, чтобы осмотреться': 'Drag to look around', 'Поворачивать телефоном': 'Turn with your phone', 'Обычный режим': 'Normal mode',
    'День': 'Day', 'Ночь': 'Night', 'День или ночь': 'Day or night', 'Голос диктора': 'Narrator voice', 'Попробуйте сами — нажмите «Ночь» или «День»': 'Try it — tap “Night” or “Day”',
    'Так терраса выглядит ночью': 'This is the terrace at night', 'Показать:': 'Show:', 'Планировка': 'Floor plan', 'Планировка квартиры': 'Apartment floor plan',
    'Планировка из проекта': 'Floor plan from the project', 'планировка из проекта': 'floor plan from the project', 'Планировка этой квартиры скоро появится': 'The floor plan for this apartment is coming soon',
    'планировка уточняется': 'floor plan to be confirmed', 'Прогулка по квартире 360°': 'Apartment walk-through 360°', 'Прогулка по квартире — скоро': 'Apartment walk-through — coming soon',
    'Квартира': 'Apartment', 'Квартиры': 'Apartments', 'КВАРТИРЫ': 'APARTMENTS', '1-комн.': '1-bed', '2-комн.': '2-bed', '3-комн.': '3-bed',
    '1-комнатная': '1-bedroom', '2-комнатная': '2-bedroom', '3-комнатная': '3-bedroom', 'Евро-двушка': 'Euro 2-room', 'окна во двор': 'windows onto the courtyard', 'окна во двор и на улицу': 'windows onto the courtyard and street',
    'ремонт «Бордо» ✦': '“Bordeaux” interior ✦', 'Бордо ✦': 'Bordeaux ✦', '✦ Дизайн-проект «Бордо»': '✦ “Bordeaux” design project', 'Квартира с дизайном «Бордо»': 'Apartment with the “Bordeaux” design',
    'Глубокий бордовый бархат, графит и золотые акценты. Тёплый, благородный интерьер — для тех, кто любит уют и стиль.': 'Deep burgundy velvet, graphite and gold accents. A warm, refined interior for those who love comfort and style.',
    'Смотреть дизайн «Бордо» 360°': 'See the “Bordeaux” design 360°',
    'Тур создан в студии': 'Tour created by the studio', 'код · видео · 3D-тур — собственная разработка студии · vizkod.ru': 'code · video · 3D tour — developed in-house by the studio · vizkod.ru',
    'Музыка: Kevin MacLeod (incompetech.com) · CC BY 4.0': 'Music: Kevin MacLeod (incompetech.com) · CC BY 4.0',
    'на весь экран:': 'full screen:', 'Поделиться': 'Share', 'На экран «Домой»': 'Add to Home Screen',
    // ЖК, адрес
    'ЖК': 'RESIDENCE', 'ЖК «Новый Квартал» · Моздок': '“Novy Kvartal” residence · Mozdok', 'ЖК «НОВЫЙ КВАРТАЛ»': '“NOVY KVARTAL” RESIDENCE', 'ЖК «Новый Квартал» среди облаков': '“Novy Kvartal” above the clouds',
    'Новый Квартал': 'Novy Kvartal', 'Новый Квартал — тур': 'Novy Kvartal — tour', 'ГРАДОСФЕРА': 'GRADOSFERA',
    'Моздок · ул. Шевченко, 20': 'Mozdok · 20 Shevchenko St.', 'МОЗДОК · УЛ. ШЕВЧЕНКО, 20': 'MOZDOK · 20 SHEVCHENKO ST.', 'ул. Шевченко, 20': '20 Shevchenko St.', 'Адрес': 'Address',
    'БИЗНЕС-КЛАСС': 'BUSINESS CLASS', 'Сдача': 'Completion', 'СДАЧА · I КВ. 2028': 'COMPLETION · Q1 2028', 'I кв. 2028': 'Q1 2028', '8 этажей · сдача I кв. 2028': '8 floors · completion Q1 2028',
    'Этажей': 'Floors', '8 ЭТАЖЕЙ': '8 FLOORS', 'Объект': 'Property', 'Тип': 'Type', 'Высота дома': 'Building height',
    // точки тура
    'Облака': 'Clouds', 'облака': 'clouds', 'Двор': 'Courtyard', 'двор': 'courtyard', 'ДВОР': 'COURTYARD', 'Кровля': 'Roof', 'кровля': 'roof', 'КРОВЛЯ': 'ROOF', 'Кино': 'Cinema',
    'Башня': 'Tower', 'башня': 'tower', 'Фасад': 'Facade', 'ФАСАД': 'FACADE', 'Паркинг': 'Parking', 'ПАРКИНГ': 'PARKING', 'Крыша': 'Roof', 'Лифт': 'Lift',
    'Без машин': 'Car-free', 'Двор без машин': 'Car-free courtyard', 'двор без машин': 'car-free courtyard', 'Двор без машин 360°': 'Car-free courtyard 360°', 'ЗАКРЫТЫЙ ДВОР · БЕЗ МАШИН': 'PRIVATE COURTYARD · CAR-FREE',
    'закрытый двор': 'private courtyard', 'закрытый, без машин': 'private, car-free', 'остаётся без машин': 'stays car-free', 'Машины': 'Cars', 'только под землёй': 'underground only',
    'Машины — только в подземном паркинге. Двор — для людей': 'Cars stay in the underground parking. The courtyard is for people',
    'Детская площадка': 'Playground', 'Детская площадка · сад · свет': 'Playground · garden · lights', 'площадка, сад': 'playground, garden', 'Для детей': 'For kids', 'Для взрослых': 'For adults',
    'Терраса': 'Terrace', 'Вечера': 'Evenings', 'Вечера на крыше': 'Evenings on the roof', 'Кино на крыше': 'Rooftop cinema', 'кино на крыше': 'rooftop cinema', 'Кино под открытым небом': 'Open-air cinema', 'под открытым небом': 'open-air',
    'Лаунж · перголы · закат над городом': 'Lounge · pergolas · sunset over the city', 'ЛАУНЖ · ТЕРРАСЫ': 'LOUNGE · TERRACES', 'лаунж · террасы': 'lounge · terraces', 'лаунж на крыше': 'rooftop lounge', 'Лаунж под перголой': 'Lounge under the pergola',
    'Перголы': 'Pergolas', 'Пергола': 'Pergola', 'сад, свет': 'garden, lights', 'Вид': 'View', 'закат над городом': 'sunset over the city', 'Шезлонги': 'Sun loungers',
    'Стеклянная башня': 'Glass tower', 'СТЕКЛЯННАЯ БАШНЯ': 'GLASS TOWER', 'стеклянная': 'glass', 'Окна': 'Windows', 'ОКНА': 'WINDOWS', 'панорамные': 'floor-to-ceiling', 'ПАНОРАМНЫЕ': 'FLOOR-TO-CEILING',
    'Потолки': 'Ceilings', 'ПОТОЛКИ': 'CEILINGS', 'тёмный кирпич': 'dark brick', 'ТЁМНЫЙ КИРПИЧ': 'DARK BRICK', 'Подсветка': 'Lighting', 'ПОДСВЕТКА': 'LIGHTING', 'архитектурная': 'architectural', 'АРХИТЕКТУРНАЯ': 'ARCHITECTURAL',
    'коммерция': 'commercial', 'КОММЕРЦИЯ': 'COMMERCIAL', 'Весь фасад': 'Whole facade',
    'Подземный паркинг': 'Underground parking', 'подземный паркинг': 'underground parking', 'ПОДЗЕМНЫЙ ПАРКИНГ': 'UNDERGROUND PARKING', 'Подземный паркинг 360°': 'Underground parking 360°', 'Подземный': 'Underground', 'подземный': 'underground',
    'подземный, тёплый': 'underground, warm', 'ПОДЗЕМНЫЙ · ЛИФТ НА ЭТАЖ': 'UNDERGROUND · LIFT TO YOUR FLOOR', 'из-под двора': 'under the courtyard', 'Паркинг · 360°': 'Parking · 360°',
    'Лифт на этаж': 'Lift to your floor', 'с паркинга на этаж': 'from parking to your floor', 'Лифт с паркинга прямо на этаж': 'Lift from the parking straight to your floor',
    'Машино-места': 'Parking spaces', 'Зарядка': 'Charging', 'Своя зарядка': 'Own charger', 'Безопасность': 'Security', 'Свет': 'Lighting', 'Ворота': 'Gate', 'Въезд': 'Entrance',
    // приборы дрона
    'ВЫС': 'ALT', 'ДИСТ': 'DIST', 'СКОР': 'SPD', 'м': 'm', 'м/с': 'm/s', 'м²': 'm²', 'З': 'W', 'В': 'E', 'С': 'N', 'Ю': 'S',
    'Связь с дроном установлена': 'Drone link established', 'Курс': 'Heading', 'На месте': 'Arrived', 'Точка': 'Point', 'Набор': 'Climb', 'Снижение': 'Descent', 'Над домом': 'Above the building', 'Сверху': 'From above',
    'ГЕНЕРАЛЬНЫЙ ПЛАН · М 1:500': 'SITE PLAN · 1:500', 'ЛИСТ 1': 'SHEET 1', '1 ЭТАЖ': 'GROUND FLOOR', '1 этаж': 'Ground floor',
    // кнопки переходов
    'Во двор': 'To the courtyard', 'На крышу': 'To the roof', 'На фасад': 'To the facade', 'К дому': 'To the building', 'В лифт': 'Into the lift', 'Войти в лифт': 'Enter the lift', 'Назад в лифт': 'Back to the lift',
    'В паркинг': 'To the parking', 'К въезду': 'To the entrance', 'К детской площадке': 'To the playground', 'К качелям и перголе': 'To the swings and pergola', 'Выйти во двор': 'Exit to the courtyard', 'Выход во двор': 'Exit to the courtyard',
    'Выйти · к фасаду': 'Exit · to the facade', 'Вход в дом · к фасаду': 'Building entrance · to the facade', 'Подъезд · лифт': 'Entrance · lift', 'Взлететь над домом': 'Fly above the building', 'Куда едем?': 'Where to?',
    'Дальше — башня и выбор квартиры.': 'Next — the tower and choosing an apartment.', 'Открываем': 'Opening',
    // паркинг 360
    'Въезд в паркинг': 'Parking entrance', 'Въезд с улицы': 'Entrance from the street', 'Центральный проезд': 'Central driveway', 'Лифтовый холл': 'Lift lobby', 'Ваше место': 'Your space',
    'Автоматические секционные ворота, внутри светло и сухо в любую погоду': 'Automatic sectional gate — bright and dry inside in any weather',
    'Пандус с улицы и автоматические ворота — машина заезжает прямо под дом': 'A ramp from the street and an automatic gate — drive right under the building',
    'Ряды мест с разметкой по обе стороны широкого проезда': 'Marked spaces on both sides of a wide driveway', 'Яркие линейные светильники по всему паркингу': 'Bright linear lights throughout the parking',
    'Зарядная станция для электромобиля прямо у места': 'An EV charging station right at your space', 'Зарядные станции для электромобилей прямо у мест': 'EV charging stations right at the spaces', 'Зарядные станции для электромобилей у мест': 'EV charging stations at the spaces',
    'Своё машино-место у колонны — широкое, с разметкой': 'Your own space by a column — wide and marked',
    // двор и крыша 360
    'Качели и сад': 'Swings and garden', 'Качели и песочница': 'Swings and sandbox', 'качели, горка': 'swings, slide', 'Скамейки · качели · горка': 'Benches · swings · slide', 'скамейки в тени': 'benches in the shade',
    'Сад': 'Garden', 'Цветники': 'Flower beds', 'Розы и кустарники вдоль дорожек': 'Roses and shrubs along the paths', 'Газоны, берёзы, цветники и лавочки в глубине двора': 'Lawns, birches, flower beds and benches deep in the courtyard',
    'Мягкое покрытие, горка, домик и песочница — прямо под окнами': 'Soft surface, slide, playhouse and sandbox — right under the windows', 'Мягкое покрытие, качели, горка, карусель': 'Soft surface, swings, slide, merry-go-round',
    'Тень, стол и лавки — для отдыха и встреч с соседями': 'Shade, a table and benches — to relax and meet the neighbours',
    'Диваны, столик и гирлянды — тёплые вечера с соседями прямо на крыше': 'Sofas, a table and string lights — warm evenings with the neighbours right on the roof',
    'Зонты и шезлонги — отдыхать и загорать над городом': 'Umbrellas and sun loungers — relax and sunbathe above the city',
    'Вид на горы': 'Mountain view', 'В ясную погоду с крыши видно Кавказский хребет': 'On a clear day you can see the Caucasus range from the roof',
    // квартиры 360
    'Зал': 'Living room', 'Гостиная': 'Living room', 'Гостиная в башне': 'Living room in the tower', 'Кухня': 'Kitchen', 'Кухня-гостиная': 'Kitchen-living room', 'Спальня': 'Bedroom', 'Вторая спальня': 'Second bedroom',
    'Санузел': 'Bathroom', 'Туалет': 'WC', 'Лоджия': 'Loggia', 'Вторая лоджия': 'Second loggia', 'Прихожая': 'Hallway', 'Гардероб': 'Wardrobe', 'Шкаф': 'Wardrobe', 'Шкаф-купе': 'Sliding wardrobe',
    'Окно': 'Window', 'Ванна': 'Bathtub', 'Раковина': 'Sink', 'Стиральная машина': 'Washing machine', 'Техника': 'Appliances', 'ТВ-зона': 'TV area', 'Обеденная зона': 'Dining area', 'Рабочее место': 'Workspace',
    'Ванна со стеклянной шторкой и душем': 'Bathtub with a glass screen and shower', 'Встроенная ванна в мраморе': 'Built-in marble bathtub',
    'Встроенные духовые шкафы и холодильник в колонне, варочная панель и мойка': 'Built-in ovens and fridge in a column, hob and sink',
    'Встроенный холодильник, духовка, индукционная плита, вытяжка, мойка и посудомойка': 'Built-in fridge, oven, induction hob, hood, sink and dishwasher',
    'Встроенный шкаф во всю высоту': 'Full-height built-in wardrobe', 'Встроенный шкаф с зеркальной дверью, полка для обуви и банкетка': 'Built-in wardrobe with a mirrored door, shoe shelf and bench', 'Встроенный шкаф у входа': 'Built-in wardrobe by the entrance',
    'Круглый стол на 3–4 человека у окна': 'Round table for 3–4 by the window', 'Круглый стол на четверых': 'Round table for four',
    'Застеклённая лоджия, вид на частный сектор Моздока': 'Glazed loggia overlooking Mozdok’s private houses', 'Тёплая застеклённая лоджия, вид на частные дома и тополя': 'Warm glazed loggia overlooking private houses and poplars',
    'Вид с 5 этажа на частный сектор Моздока': 'View from the 5th floor over Mozdok’s private houses', 'Окно на южный фасад, справа от стеклянной башни': 'Window on the south facade, right of the glass tower',
    'Полукруглое остекление от пола до потолка, вид на частный сектор Моздока': 'Semicircular floor-to-ceiling glazing overlooking Mozdok’s private houses',
    'Письменный стол у стены, свет из башни': 'A desk by the wall, light from the tower', 'Под столешницей рядом с раковиной': 'Under the counter next to the sink',
    'Стеновая панель из дуба, телевизор и низкая тумба': 'Oak wall panel, TV and a low cabinet', 'Тумба с раковиной и зеркало с подсветкой': 'Vanity with a sink and a backlit mirror',
    // Новый год
    'С Новым годом': 'Happy New Year', 'С наступающим Новым годом': 'Happy New Year to come', 'Ваша новая мечта': 'Your new dream', 'встречайте праздник в новом доме': 'celebrate in your new home'
  };
  var LOW = {}; Object.keys(D).forEach(function (k) { LOW[k.toLowerCase()] = D[k]; });
  function num(s) { return s.replace(/(\d),(\d)/g, '$1.$2'); }
  function leaf(s) {
    if (!s) return s;
    if (D.hasOwnProperty(s)) return D[s];
    var l = s.toLowerCase(); if (LOW.hasOwnProperty(l)) { var e = LOW[l]; return s === s.toUpperCase() && /[А-ЯЁ]/.test(s) ? e.toUpperCase() : s === l ? e.toLowerCase() : e; }
    var m;
    if ((m = /^([\d\s.,–-]+)\s?м²$/.exec(s))) return num(m[1]) + ' m²';
    if ((m = /^([≈~]?\s?[\d\s.,–-]+)\s?м$/.exec(s))) return num(m[1]) + ' m';
    if ((m = /^(\d+) этаж$/i.exec(s))) return (s === s.toUpperCase() ? 'FLOOR ' : 'Floor ') + m[1];
    if ((m = /^(Ваше место|Место) (\d+)$/.exec(s))) return (m[1] === 'Место' ? 'Space ' : 'Your space ') + m[2];
    if ((m = /^(Снижение|Набор) (.+)$/.exec(s))) return D[m[1]] + ' ' + tr(m[2]);
    if ((m = /^(\d+) видео и 7 панорам 360°$/.exec(s))) return m[1] + ' videos and 7 panoramas 360°';
    if ((m = /^([\d\s.,]+) МБ$/.exec(s))) return num(m[1]) + ' MB';
    if ((m = /^квартира ([\d,]+) м²$/i.exec(s))) return (s[0] === 'к' ? 'apartment ' : 'Apartment ') + num(m[1]) + ' m²';
    if ((m = /^Точка (\d+\/\d+)$/.exec(s))) return 'Point ' + m[1];
    if ((m = /^(.+?)(…)$/.exec(s)) && D[m[1]]) return D[m[1]] + '…';
    return s;
  }
  function tr(s) {                                  // фраза → английский: целиком, иначе по частям (· → :)
    var t = leaf(s); if (t !== s) return t;
    var seps = [' · ', ' → ', ': ', ' — '];
    for (var i = 0; i < seps.length; i++) if (s.indexOf(seps[i]) > 0) { var p = s.split(seps[i]), q = p.map(tr); if (q.join() !== p.join()) return q.join(seps[i]); }
    if (/^[\d\s.,]+$/.test(s)) return num(s);
    return s;
  }
  function trText(v) {                              // сохраняем пробелы по краям
    if (!/[А-Яа-яЁё]/.test(v)) return v;
    var m = /^(\s*)([\s\S]*?)(\s*)$/.exec(v); var t = tr(m[2]); return t === m[2] ? v : m[1] + t + m[3];
  }

  var L = 'ru', ORIG = new WeakMap(), SET = new WeakMap(), ATTR = ['aria-label', 'title', 'alt', 'placeholder'];
  function skip(n) { var e = n.nodeType === 1 ? n : n.parentNode; return !e || e.closest && e.closest('script,style,.ni,.lgb,.xm-t'); }
  function doText(n) {
    if (skip(n)) return;
    var v = n.nodeValue;
    if (L === 'en') {
      if (SET.get(n) !== v) ORIG.set(n, v);           // новый текст (или поменяли из кода) — запоминаем русский
      var o = ORIG.get(n), t = trText(o); if (t !== v) { n.nodeValue = t; } SET.set(n, t);
    } else if (ORIG.has(n) && SET.get(n) === v) { n.nodeValue = ORIG.get(n); ORIG.delete(n); SET.delete(n); }
  }
  function doAttr(e) {
    if (skip(e)) return;
    ATTR.forEach(function (a) {
      if (!e.hasAttribute(a)) return; var key = 'data-ru-' + a, v = e.getAttribute(a);
      if (L === 'en') { var o = e.hasAttribute(key) && e.getAttribute('data-en-' + a) === v ? e.getAttribute(key) : v; e.setAttribute(key, o); var t = trText(o); e.setAttribute('data-en-' + a, t); if (t !== v) e.setAttribute(a, t); }
      else if (e.hasAttribute(key)) { if (e.getAttribute('data-en-' + a) === v) e.setAttribute(a, e.getAttribute(key)); e.removeAttribute(key); e.removeAttribute('data-en-' + a); }
    });
  }
  function walk(root) {
    if (root.nodeType === 3) { doText(root); return; }
    if (root.nodeType !== 1) return;
    doAttr(root);
    var w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT), n;
    while ((n = w.nextNode())) { if (n.nodeType === 3) doText(n); else doAttr(n); }
  }
  var mo = new MutationObserver(function (list) {
    if (L !== 'en') return; mo.disconnect();
    list.forEach(function (r) {
      if (r.type === 'characterData') doText(r.target);
      else if (r.type === 'attributes') doAttr(r.target);
      else [].forEach.call(r.addedNodes, walk);
    });
    watch();
  });
  function watch() { mo.observe(document.body, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ATTR }); }
  var voWas = null;
  function set(lang, quiet) {
    L = lang === 'en' ? 'en' : 'ru'; mo.disconnect(); walk(document.body); if (L === 'en') watch();
    document.documentElement.lang = L; window.NKLang = L;
    try { localStorage.setItem('nk-lang', L); } catch (e) {}
    if (btn) { btn.textContent = L === 'en' ? 'RU' : 'EN'; btn.setAttribute('aria-label', L === 'en' ? 'Русский язык' : 'English'); }
    if (window.NKVo) {                              // голос русский: в английском режиме молчит, при возврате — как было
      if (L === 'en') { if (voWas === null) voWas = NKVo.off(); NKVo.mute(true); }
      else if (voWas !== null) { NKVo.mute(voWas); voWas = null; }
      var vb = document.getElementById('hVo'); if (vb) vb.classList.toggle('off', NKVo.off());
    }
    if (!quiet && window.NKSfx) NKSfx('click', 0.5);
  }
  var btn = null;
  function init() {
    btn = document.createElement('button'); btn.type = 'button'; btn.className = 'lgb'; btn.textContent = 'EN';
    var vo = document.getElementById('hVo'); if (vo && vo.parentNode) vo.parentNode.insertBefore(btn, vo.nextSibling); else document.body.appendChild(btn);
    btn.addEventListener('click', function (e) { e.stopPropagation(); set(L === 'en' ? 'ru' : 'en'); });
    var saved = null; try { saved = localStorage.getItem('nk-lang'); } catch (e) {}
    var want = saved || (/^(ru|uk|be|kk|ky|uz|tg|az|hy|ka)/i.test(navigator.language || 'ru') ? 'ru' : 'en');
    if (want === 'en') set('en', true);
  }
  if (window.NKWeb) return;                          // во вкладке браузера тура нет — там своё окно установки с языком
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
  window.NKLangSet = set; window.NKTr = tr;
})();
