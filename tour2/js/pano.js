/* Панорамы 360° (круговые, кадр 4:1 на внутренней стороне цилиндра): паркинг, моё место, лифт.
   Смотреть: пальцем / мышью, или «Поворачивать телефоном». На панораме — подписи-точки (как в 3D-модели):
   инфо-точка показывает пояснение, точка-переход ведёт в другую панораму.
   Наружу: window.NKPano = { open(id, { root, onBack }), close() }. Нужен THREE (js/three.min.js). */
window.NKPano = (function () {
  'use strict';
  var BASE = (document.currentScript && document.currentScript.src || '').replace(/js\/pano\.js.*$/, '');
  // f — место по ширине кадра (0…1, слева направо), v — по высоте (0 верх … 1 низ)
  var SCENES = {
    park: { img: 'pano/p1.jpg?v=2', t: 'Подземный паркинг', start: 0.69, spots: [
      { f: 0.69, v: 0.50, t: 'Лифт на этаж', go: 'lift' },
      { f: 0.255, v: 0.36, t: 'Ваше место 27', go: 'spot' },
      { f: 0.126, v: 0.50, t: 'Зарядка', d: 'Зарядные станции для электромобилей у мест' },
      { f: 0.6, v: 0.66, t: 'Центральный проезд', go: 'aisle' },
      { f: 0.775, v: 0.56, t: 'Въезд в паркинг', go: 'ramp' },
      { f: 0.03, v: 0.30, t: 'Свет', d: 'Яркие линейные светильники по всему паркингу' }
    ] },
    spot: { img: 'pano/p2.jpg?v=2', t: 'Ваше место', start: 0.45, spots: [
      { f: 0.377, v: 0.30, t: 'Место 27', d: 'Своё машино-место у колонны — широкое, с разметкой' },
      { f: 0.517, v: 0.50, t: 'Своя зарядка', d: 'Зарядная станция для электромобиля прямо у места' },
      { f: 0.79, v: 0.47, t: 'Лифт на этаж', go: 'lift' }
    ] },
    ramp: { img: 'pano/p4.jpg?v=2', t: 'Въезд в паркинг', start: 0.55, spots: [
      { f: 0.56, v: 0.52, t: 'Въезд с улицы', d: 'Пандус с улицы и автоматические ворота — машина заезжает прямо под дом' },
      { f: 0.5, v: 0.24, t: 'Ворота', d: 'Автоматические секционные ворота, внутри светло и сухо в любую погоду' },
      { f: 0.26, v: 0.5, t: 'Лифт на этаж', go: 'lift' },
      { f: 0.79, v: 0.56, t: 'Центральный проезд', go: 'aisle' },
      { f: 0.16, v: 0.56, t: 'Паркинг', go: 'park' }
    ] },
    aisle: { img: 'pano/p5.jpg?v=2', t: 'Центральный проезд', start: 0.76, spots: [
      { f: 0.5, v: 0.5, t: 'Лифт на этаж', go: 'lift' },
      { f: 0.705, v: 0.37, t: 'Ваше место 27', go: 'spot' },
      { f: 0.355, v: 0.52, t: 'Зарядка', d: 'Зарядные станции для электромобилей прямо у мест' },
      { f: 0.8, v: 0.6, t: 'Машино-места', d: 'Ряды мест с разметкой по обе стороны широкого проезда' },
      { f: 0.11, v: 0.52, t: 'К въезду', go: 'ramp' }
    ] },
    yard1: { img: 'pano/y1.jpg?v=2', imgN: 'pano/y1n.jpg?v=1', t: 'Двор без машин', start: 0.33, spots: [
      { f: 0.18, v: 0.6, t: 'Детская площадка', d: 'Мягкое покрытие, горка, домик и песочница — прямо под окнами' },
      { f: 0.29, v: 0.68, t: 'К качелям и перголе', go: 'yard2' },
      { f: 0.56, v: 0.55, t: 'Пергола', d: 'Тень, стол и лавки — для отдыха и встреч с соседями' },
      { f: 0.7, v: 0.72, t: 'Без машин', d: 'Машины — только в подземном паркинге. Двор — для людей' },
      { f: 0.97, v: 0.62, t: 'Сад', d: 'Газоны, берёзы, цветники и лавочки в глубине двора' },
      { f: 0.735, v: 0.5, t: 'Подъезд · лифт', lift: 'yard' }
    ] },
    yard2: { img: 'pano/y2.jpg?v=2', imgN: 'pano/y2n.jpg?v=1', t: 'Качели и сад', start: 0.7, spots: [
      { f: 0.16, v: 0.52, t: 'Пергола', d: 'Тень, стол и лавки — для отдыха и встреч с соседями' },
      { f: 0.48, v: 0.66, t: 'Цветники', d: 'Розы и кустарники вдоль дорожек' },
      { f: 0.59, v: 0.53, t: 'Вход в дом · к фасаду', exit: true },
      { f: 0.79, v: 0.62, t: 'К детской площадке', go: 'yard1' },
      { f: 0.94, v: 0.6, t: 'Качели и песочница', d: 'Мягкое покрытие, качели, горка, карусель' }
    ] },
    roof: { img: 'pano/r1.jpg?v=1', t: 'Крыша', start: 0.6, spots: [
      { f: 0.575, v: 0.66, t: 'Лаунж под перголой', d: 'Диваны, столик и гирлянды — тёплые вечера с соседями прямо на крыше' },
      { f: 0.47, v: 0.47, t: 'Вид на горы', d: 'В ясную погоду с крыши видно Кавказский хребет' },
      { f: 0.85, v: 0.62, t: 'Шезлонги', d: 'Зонты и шезлонги — отдыхать и загорать над городом' },
      { f: 0.236, v: 0.55, t: 'Лифт', lift: 'roof' },
      { f: 0.635, v: 0.3, t: 'Взлететь над домом', fly: true }
    ] },
    // квартира 1-комн. 45,64 м² (1К-4, планировка проекта): комнаты сняты из 3D-модели квартиры по чертежу, ремонт и мебель — пример
    k1a_hall: { img: 'pano/k1a_hall.jpg?v=5', t: 'Прихожая · 4,44 м²', sph: 1, start: 0.5, spots: [
      { f: 0.49, v: 0.56, t: 'Кухня', go: 'k1a_kitchen' },
      { f: 0.63, v: 0.56, t: 'Зал', go: 'k1a_living' },
      { f: 0.345, v: 0.56, t: 'Санузел', go: 'k1a_bath' },
      { f: 0.83, v: 0.5, t: 'Шкаф-купе', d: 'Встроенный шкаф с зеркальной дверью, полка для обуви и банкетка' },
      { f: 0.03, v: 0.5, t: 'Выйти · к фасаду', exit: true }
    ] },
    k1a_living: { img: 'pano/k1a_living.jpg?v=5', t: 'Зал · 19,25 м²', sph: 1, start: 0.47, spots: [
      { f: 0.5, v: 0.58, t: 'Лоджия', go: 'k1a_loggia' },
      { f: 0.105, v: 0.56, t: 'Прихожая', go: 'k1a_hall' },
      { f: 0.76, v: 0.45, t: 'ТВ-зона', d: 'Стеновая панель из дуба, телевизор и низкая тумба' },
      { f: 0.03, v: 0.5, t: 'Шкаф', d: 'Встроенный шкаф во всю высоту' }
    ] },
    k1a_kitchen: { img: 'pano/k1a_kitchen.jpg?v=5', t: 'Кухня · 13,66 м²', sph: 1, start: 0.42, spots: [
      { f: 0.035, v: 0.56, t: 'Прихожая', go: 'k1a_hall' },
      { f: 0.33, v: 0.5, t: 'Техника', d: 'Встроенный холодильник, духовка, индукционная плита, вытяжка, мойка и посудомойка' },
      { f: 0.6, v: 0.47, t: 'Окно', d: 'Вид с 5 этажа на частный сектор Моздока' },
      { f: 0.6, v: 0.66, t: 'Обеденная зона', d: 'Круглый стол на 3–4 человека у окна' }
    ] },
    k1a_bath: { img: 'pano/k1a_bath.jpg?v=5', t: 'Санузел · 4,80 м²', sph: 1, start: 0.42, spots: [
      { f: 0.84, v: 0.56, t: 'Прихожая', go: 'k1a_hall' },
      { f: 0.49, v: 0.7, t: 'Стиральная машина', d: 'Под столешницей рядом с раковиной' },
      { f: 0.63, v: 0.6, t: 'Ванна', d: 'Ванна со стеклянной шторкой и душем' }
    ] },
    k1a_loggia: { img: 'pano/k1a_loggia.jpg?v=5', t: 'Лоджия · 3,49 м²', sph: 1, start: 0.45, spots: [
      { f: 0.88, v: 0.58, t: 'Зал', go: 'k1a_living' },
      { f: 0.45, v: 0.5, t: 'Вид', d: 'Тёплая застеклённая лоджия, вид на частные дома и тополя' }
    ] },
    // 2-комн. 86,56 м² в круглой стеклянной башне (планировка 2h): все комнаты сняты из 3D-модели по чертежу, расположение как там
    k2h_living: { img: 'pano/k2h_living.jpg?v=1', t: 'Гостиная в башне · 31,39 м²', sph: 1, start: 0.47, spots: [
      { f: 0.5, v: 0.45, t: 'Стеклянная башня', d: 'Полукруглое остекление от пола до потолка, вид на частный сектор Моздока' },
      { f: 0.82, v: 0.56, t: 'Рабочее место', d: 'Письменный стол у стены, свет из башни' },
      { f: 0.05, v: 0.56, t: 'Прихожая', go: 'k2h_hall' }
    ] },
    k2h_hall: { img: 'pano/k2h_hall.jpg?v=1', t: 'Прихожая · 15,57 м²', sph: 1, start: 0.5, spots: [
      { f: 0.585, v: 0.53, t: 'Гостиная', go: 'k2h_living' },
      { f: 0.47, v: 0.53, t: 'Спальня', go: 'k2h_bed' },
      { f: 0.525, v: 0.6, t: 'Кухня', go: 'k2h_kitchen' },
      { f: 0.69, v: 0.56, t: 'Санузел', go: 'k2h_bath' },
      { f: 0.87, v: 0.5, t: 'Гардероб', d: 'Встроенный шкаф у входа' },
      { f: 0.03, v: 0.5, t: 'Выйти · к фасаду', exit: true }
    ] },
    k2h_kitchen: { img: 'pano/k2h_kitchen.jpg?v=1', t: 'Кухня · 14,49 м²', sph: 1, start: 0.5, spots: [
      { f: 0.49, v: 0.56, t: 'Лоджия', go: 'k2h_loggia' },
      { f: 0.08, v: 0.56, t: 'Прихожая', go: 'k2h_hall' },
      { f: 0.8, v: 0.5, t: 'Техника', d: 'Встроенные духовые шкафы и холодильник в колонне, варочная панель и мойка' },
      { f: 0.36, v: 0.62, t: 'Обеденная зона', d: 'Круглый стол на четверых' }
    ] },
    k2h_loggia: { img: 'pano/k2h_loggia.jpg?v=1x', t: 'Лоджия · 3,79 м²', sph: 1, start: 0.5, spots: [
      { f: 0.93, v: 0.56, t: 'Кухня', go: 'k2h_kitchen' },
      { f: 0.5, v: 0.47, t: 'Вид', d: 'Застеклённая лоджия, вид на частный сектор Моздока' }
    ] },
    k2h_bed: { img: 'pano/k2h_bed.jpg?v=1', t: 'Спальня · 16,22 м²', sph: 1, start: 0.45, spots: [
      { f: 0.18, v: 0.56, t: 'Прихожая', go: 'k2h_hall' },
      { f: 0.62, v: 0.47, t: 'Окно', d: 'Окно на южный фасад, справа от стеклянной башни' },
      { f: 0.84, v: 0.5, t: 'Шкаф', d: 'Встроенный шкаф во всю высоту' }
    ] },
    k2h_bath: { img: 'pano/k2h_bath.jpg?v=1', t: 'Санузел · 5,10 м²', sph: 1, start: 0.47, spots: [
      { f: 0.93, v: 0.56, t: 'Прихожая', go: 'k2h_hall' },
      { f: 0.34, v: 0.62, t: 'Ванна', d: 'Встроенная ванна в мраморе' },
      { f: 0.62, v: 0.55, t: 'Раковина', d: 'Тумба с раковиной и зеркало с подсветкой' }
    ] },
    // квартира 3a: все комнаты из 3D-модели, кнопки на дверях (apt/spots.js)
    k3a_living: { img: 'pano/k3a_living.jpg?v=1', t: 'Зал · 20,53 м²', sph: 1, start: 0.5, spots: [
      { f: 0.516, v: 0.56, t: 'Лоджия', go: 'k3a_loggia' },
      { f: 0.993, v: 0.56, t: 'Прихожая', go: 'k3a_hall' }
    ] },
    k3a_kitchen: { img: 'pano/k3a_kitchen.jpg?v=1', t: 'Кухня · 16,65 м²', sph: 1, start: 0.5, spots: [
      { f: 0.917, v: 0.56, t: 'Прихожая', go: 'k3a_hall' }
    ] },
    k3a_bed: { img: 'pano/k3a_bed.jpg?v=1', t: 'Спальня · 17,36 м²', sph: 1, start: 0.5, spots: [
      { f: 0.956, v: 0.56, t: 'Прихожая', go: 'k3a_hall' }
    ] },
    k3a_bed2: { img: 'pano/k3a_bed2.jpg?v=1', t: 'Вторая спальня · 16,64 м²', sph: 1, start: 0.5, spots: [
      { f: 0.132, v: 0.56, t: 'Прихожая', go: 'k3a_hall' }
    ] },
    k3a_bath: { img: 'pano/k3a_bath.jpg?v=1', t: 'Санузел · 5,27 м²', sph: 1, start: 0.5, spots: [
      { f: 0.174, v: 0.56, t: 'Прихожая', go: 'k3a_hall' }
    ] },
    k3a_wc: { img: 'pano/k3a_wc.jpg?v=1', t: 'Туалет · 3,04 м²', sph: 1, start: 0.5, spots: [
      { f: 0.128, v: 0.56, t: 'Прихожая', go: 'k3a_hall' }
    ] },
    k3a_loggia: { img: 'pano/k3a_loggia.jpg?v=1x', t: 'Лоджия · 3,88 м²', sph: 1, start: 0.5, spots: [
      { f: 0.966, v: 0.56, t: 'Зал', go: 'k3a_living' }
    ] },
    k3a_hall: { img: 'pano/k3a_hall.jpg?v=1', t: 'Прихожая · 21,07 м²', sph: 1, start: 0.5, spots: [
      { f: 0.247, v: 0.56, t: 'Туалет', go: 'k3a_wc' },
      { f: 0.287, v: 0.64, t: 'Кухня', go: 'k3a_kitchen' },
      { f: 0.448, v: 0.56, t: 'Зал', go: 'k3a_living' },
      { f: 0.448, v: 0.64, t: 'Вторая спальня', go: 'k3a_bed2' },
      { f: 0.499, v: 0.56, t: 'Санузел', go: 'k3a_bath' },
      { f: 0.538, v: 0.64, t: 'Спальня', go: 'k3a_bed' },
      { f: 0.999, v: 0.5, t: 'Выйти · к фасаду', exit: true }
    ] },
    // квартира 1b: все комнаты из 3D-модели, кнопки на дверях (apt/spots.js)
    k1b_living: { img: 'pano/k1b_living.jpg?v=1', t: 'Зал · 19,86 м²', sph: 1, start: 0.5, spots: [
      { f: 0.511, v: 0.56, t: 'Лоджия', go: 'k1b_loggia' },
      { f: 0.874, v: 0.56, t: 'Прихожая', go: 'k1b_hall' }
    ] },
    k1b_kitchen: { img: 'pano/k1b_kitchen.jpg?v=1', t: 'Кухня · 13,68 м²', sph: 1, start: 0.5, spots: [
      { f: 0.980, v: 0.56, t: 'Прихожая', go: 'k1b_hall' }
    ] },
    k1b_bath: { img: 'pano/k1b_bath.jpg?v=1', t: 'Санузел · 4,84 м²', sph: 1, start: 0.5, spots: [
      { f: 0.125, v: 0.56, t: 'Прихожая', go: 'k1b_hall' }
    ] },
    k1b_loggia: { img: 'pano/k1b_loggia.jpg?v=1', t: 'Лоджия · 3,88 м²', sph: 1, start: 0.5, spots: [
      { f: 0.927, v: 0.56, t: 'Зал', go: 'k1b_living' }
    ] },
    k1b_hall: { img: 'pano/k1b_hall.jpg?v=1x', t: 'Прихожая · 4,24 м²', sph: 1, start: 0.5, spots: [
      { f: 0.369, v: 0.56, t: 'Зал', go: 'k1b_living' },
      { f: 0.500, v: 0.56, t: 'Кухня', go: 'k1b_kitchen' },
      { f: 0.646, v: 0.56, t: 'Санузел', go: 'k1b_bath' },
      { f: 0.000, v: 0.5, t: 'Выйти · к фасаду', exit: true }
    ] },
    // квартира 1d: все комнаты из 3D-модели, кнопки на дверях (apt/spots.js)
    k1d_living: { img: 'pano/k1d_living.jpg?v=1', t: 'Зал · 21,50 м²', sph: 1, start: 0.5, spots: [
      { f: 0.509, v: 0.56, t: 'Лоджия', go: 'k1d_loggia' },
      { f: 0.859, v: 0.56, t: 'Прихожая', go: 'k1d_hall' }
    ] },
    k1d_kitchen: { img: 'pano/k1d_kitchen.jpg?v=1', t: 'Кухня · 13,77 м²', sph: 1, start: 0.5, spots: [
      { f: 0.975, v: 0.56, t: 'Прихожая', go: 'k1d_hall' }
    ] },
    k1d_bath: { img: 'pano/k1d_bath.jpg?v=1', t: 'Санузел · 4,84 м²', sph: 1, start: 0.5, spots: [
      { f: 0.100, v: 0.56, t: 'Прихожая', go: 'k1d_hall' }
    ] },
    k1d_loggia: { img: 'pano/k1d_loggia.jpg?v=1', t: 'Лоджия · 3,95 м²', sph: 1, start: 0.5, spots: [
      { f: 0.935, v: 0.56, t: 'Зал', go: 'k1d_living' }
    ] },
    k1d_hall: { img: 'pano/k1d_hall.jpg?v=1x', t: 'Прихожая · 4,20 м²', sph: 1, start: 0.5, spots: [
      { f: 0.344, v: 0.56, t: 'Зал', go: 'k1d_living' },
      { f: 0.500, v: 0.56, t: 'Кухня', go: 'k1d_kitchen' },
      { f: 0.675, v: 0.56, t: 'Санузел', go: 'k1d_bath' },
      { f: 0.000, v: 0.5, t: 'Выйти · к фасаду', exit: true }
    ] },
    // квартира 1c: все комнаты из 3D-модели, кнопки на дверях (apt/spots.js)
    k1c_living: { img: 'pano/k1c_living.jpg?v=2', t: 'Зал · 19,98 м²', sph: 1, start: 0.5, spots: [
      { f: 0.512, v: 0.56, t: 'Лоджия', go: 'k1c_loggia' },
      { f: 0.864, v: 0.56, t: 'Прихожая', go: 'k1c_hall' }
    ] },
    k1c_kitchen: { img: 'pano/k1c_kitchen.jpg?v=2', t: 'Кухня · 13,78 м²', sph: 1, start: 0.5, spots: [
      { f: 0.903, v: 0.56, t: 'Прихожая', go: 'k1c_hall' }
    ] },
    k1c_bath: { img: 'pano/k1c_bath.jpg?v=2', t: 'Санузел · 4,86 м²', sph: 1, start: 0.5, spots: [
      { f: 0.103, v: 0.56, t: 'Прихожая', go: 'k1c_hall' }
    ] },
    k1c_loggia: { img: 'pano/k1c_loggia.jpg?v=2', t: 'Лоджия · 3,83 м²', sph: 1, start: 0.5, spots: [
      { f: 0.942, v: 0.56, t: 'Зал', go: 'k1c_living' }
    ] },
    k1c_hall: { img: 'pano/k1c_hall.jpg?v=2x', t: 'Прихожая · 4,44 м²', sph: 1, start: 0.5, spots: [
      { f: 0.348, v: 0.56, t: 'Зал', go: 'k1c_living' },
      { f: 0.487, v: 0.56, t: 'Кухня', go: 'k1c_kitchen' },
      { f: 0.658, v: 0.56, t: 'Санузел', go: 'k1c_bath' },
      { f: 0.000, v: 0.5, t: 'Выйти · к фасаду', exit: true }
    ] },
    // квартира 2e: все комнаты из 3D-модели, кнопки на дверях (apt/spots.js)
    k2e_studio: { img: 'pano/k2e_studio.jpg?v=1', t: 'Кухня-гостиная · 18,38 м²', sph: 1, start: 0.5, spots: [
      { f: 0.953, v: 0.56, t: 'Прихожая', go: 'k2e_hall' }
    ] },
    k2e_bed: { img: 'pano/k2e_bed.jpg?v=1', t: 'Спальня · 14,62 м²', sph: 1, start: 0.5, spots: [
      { f: 0.090, v: 0.56, t: 'Прихожая', go: 'k2e_hall' },
      { f: 0.558, v: 0.56, t: 'Лоджия', go: 'k2e_loggia' }
    ] },
    k2e_bath: { img: 'pano/k2e_bath.jpg?v=1', t: 'Санузел · 5,58 м²', sph: 1, start: 0.5, spots: [
      { f: 0.803, v: 0.56, t: 'Прихожая', go: 'k2e_hall' }
    ] },
    k2e_loggia: { img: 'pano/k2e_loggia.jpg?v=1', t: 'Лоджия · 2,60 м²', sph: 1, start: 0.5, spots: [
      { f: 0.953, v: 0.56, t: 'Спальня', go: 'k2e_bed' }
    ] },
    k2e_hall: { img: 'pano/k2e_hall.jpg?v=1', t: 'Прихожая · 10,88 м²', sph: 1, start: 0.5, spots: [
      { f: 0.314, v: 0.56, t: 'Санузел', go: 'k2e_bath' },
      { f: 0.405, v: 0.56, t: 'Кухня-гостиная', go: 'k2e_studio' },
      { f: 0.472, v: 0.56, t: 'Спальня', go: 'k2e_bed' },
      { f: 1.000, v: 0.5, t: 'Выйти · к фасаду', exit: true }
    ] },
    // квартира 2a: все комнаты из 3D-модели, кнопки на дверях (apt/spots.js)
    k2a_living: { img: 'pano/k2a_living.jpg?v=1', t: 'Зал · 20,09 м²', sph: 1, start: 0.5, spots: [
      { f: 0.005, v: 0.56, t: 'Прихожая', go: 'k2a_hall' }
    ] },
    k2a_kitchen: { img: 'pano/k2a_kitchen.jpg?v=1', t: 'Кухня · 12,66 м²', sph: 1, start: 0.5, spots: [
      { f: 0.993, v: 0.56, t: 'Прихожая', go: 'k2a_hall' }
    ] },
    k2a_bed: { img: 'pano/k2a_bed.jpg?v=1', t: 'Спальня · 10,21 м²', sph: 1, start: 0.5, spots: [
      { f: 0.015, v: 0.56, t: 'Прихожая', go: 'k2a_hall' },
      { f: 0.615, v: 0.56, t: 'Лоджия', go: 'k2a_loggia' }
    ] },
    k2a_bath: { img: 'pano/k2a_bath.jpg?v=1', t: 'Санузел · 4,28 м²', sph: 1, start: 0.5, spots: [
      { f: 0.912, v: 0.56, t: 'Прихожая', go: 'k2a_hall' }
    ] },
    k2a_loggia: { img: 'pano/k2a_loggia.jpg?v=1', t: 'Лоджия · 3,88 м²', sph: 1, start: 0.5, spots: [
      { f: 0.910, v: 0.56, t: 'Спальня', go: 'k2a_bed' }
    ] },
    k2a_hall: { img: 'pano/k2a_hall.jpg?v=1', t: 'Прихожая · 13,33 м²', sph: 1, start: 0.5, spots: [
      { f: 0.260, v: 0.56, t: 'Санузел', go: 'k2a_bath' },
      { f: 0.347, v: 0.56, t: 'Спальня', go: 'k2a_bed' },
      { f: 0.464, v: 0.56, t: 'Зал', go: 'k2a_living' },
      { f: 0.613, v: 0.56, t: 'Кухня', go: 'k2a_kitchen' },
      { f: 0.000, v: 0.5, t: 'Выйти · к фасаду', exit: true }
    ] },
    // квартира 2b: все комнаты из 3D-модели, кнопки на дверях (apt/spots.js)
    k2b_living: { img: 'pano/k2b_living.jpg?v=2', t: 'Зал · 19,94 м²', sph: 1, start: 0.5, spots: [
      { f: 0.506, v: 0.56, t: 'Лоджия', go: 'k2b_loggia' },
      { f: 0.878, v: 0.56, t: 'Прихожая', go: 'k2b_hall' }
    ] },
    k2b_kitchen: { img: 'pano/k2b_kitchen.jpg?v=2', t: 'Кухня · 14,56 м²', sph: 1, start: 0.5, spots: [
      { f: 0.926, v: 0.56, t: 'Прихожая', go: 'k2b_hall' }
    ] },
    k2b_bed: { img: 'pano/k2b_bed.jpg?v=2', t: 'Спальня · 17,36 м²', sph: 1, start: 0.5, spots: [
      { f: 0.114, v: 0.56, t: 'Прихожая', go: 'k2b_hall' }
    ] },
    k2b_bath: { img: 'pano/k2b_bath.jpg?v=2', t: 'Санузел · 4,30 м²', sph: 1, start: 0.5, spots: [
      { f: 0.191, v: 0.56, t: 'Прихожая', go: 'k2b_hall' }
    ] },
    k2b_loggia: { img: 'pano/k2b_loggia.jpg?v=2', t: 'Лоджия · 3,05 м²', sph: 1, start: 0.5, spots: [
      { f: 0.972, v: 0.56, t: 'Зал', go: 'k2b_living' }
    ] },
    k2b_hall: { img: 'pano/k2b_hall.jpg?v=2x', t: 'Прихожая · 9,29 м²', sph: 1, start: 0.5, spots: [
      { f: 0.501, v: 0.56, t: 'Зал', go: 'k2b_living' },
      { f: 0.540, v: 0.64, t: 'Спальня', go: 'k2b_bed' },
      { f: 0.749, v: 0.56, t: 'Кухня', go: 'k2b_kitchen' },
      { f: 0.971, v: 0.56, t: 'Санузел', go: 'k2b_bath' },
      { f: 0.426, v: 0.5, t: 'Выйти · к фасаду', exit: true }
    ] },
    // квартира 2c: все комнаты из 3D-модели, кнопки на дверях (apt/spots.js)
    k2c_living: { img: 'pano/k2c_living.jpg?v=1', t: 'Зал · 20,53 м²', sph: 1, start: 0.5, spots: [
      { f: 0.509, v: 0.56, t: 'Вторая лоджия', go: 'k2c_loggia2' },
      { f: 0.892, v: 0.56, t: 'Прихожая', go: 'k2c_hall' }
    ] },
    k2c_kitchen: { img: 'pano/k2c_kitchen.jpg?v=1', t: 'Кухня · 13,97 м²', sph: 1, start: 0.5, spots: [
      { f: 0.045, v: 0.56, t: 'Прихожая', go: 'k2c_hall' }
    ] },
    k2c_bed: { img: 'pano/k2c_bed.jpg?v=1', t: 'Спальня · 14,17 м²', sph: 1, start: 0.5, spots: [
      { f: 0.142, v: 0.56, t: 'Прихожая', go: 'k2c_hall' },
      { f: 0.621, v: 0.56, t: 'Лоджия', go: 'k2c_loggia' }
    ] },
    k2c_bath: { img: 'pano/k2c_bath.jpg?v=1', t: 'Санузел · 4,28 м²', sph: 1, start: 0.5, spots: [
      { f: 0.175, v: 0.56, t: 'Прихожая', go: 'k2c_hall' }
    ] },
    k2c_loggia: { img: 'pano/k2c_loggia.jpg?v=1', t: 'Лоджия · 3,83 м²', sph: 1, start: 0.5, spots: [
      { f: 0.924, v: 0.56, t: 'Спальня', go: 'k2c_bed' }
    ] },
    k2c_loggia2: { img: 'pano/k2c_loggia2.jpg?v=1', t: 'Вторая лоджия · 4,20 м²', sph: 1, start: 0.5, spots: [
      { f: 0.959, v: 0.56, t: 'Зал', go: 'k2c_living' }
    ] },
    k2c_hall: { img: 'pano/k2c_hall.jpg?v=1', t: 'Прихожая · 8,51 м²', sph: 1, start: 0.5, spots: [
      { f: 0.249, v: 0.56, t: 'Зал', go: 'k2c_living' },
      { f: 0.285, v: 0.64, t: 'Спальня', go: 'k2c_bed' },
      { f: 0.493, v: 0.56, t: 'Кухня', go: 'k2c_kitchen' },
      { f: 0.681, v: 0.56, t: 'Санузел', go: 'k2c_bath' },
      { f: 1.000, v: 0.5, t: 'Выйти · к фасаду', exit: true }
    ] },
    // квартира 2d: все комнаты из 3D-модели, кнопки на дверях (apt/spots.js)
    k2d_living: { img: 'pano/k2d_living.jpg?v=1', t: 'Зал · 20,84 м²', sph: 1, start: 0.5, spots: [
      { f: 0.513, v: 0.56, t: 'Лоджия', go: 'k2d_loggia' },
      { f: 0.950, v: 0.56, t: 'Прихожая', go: 'k2d_hall' }
    ] },
    k2d_kitchen: { img: 'pano/k2d_kitchen.jpg?v=1', t: 'Кухня · 15,60 м²', sph: 1, start: 0.5, spots: [
      { f: 0.025, v: 0.56, t: 'Прихожая', go: 'k2d_hall' }
    ] },
    k2d_bed: { img: 'pano/k2d_bed.jpg?v=1', t: 'Спальня · 16,80 м²', sph: 1, start: 0.5, spots: [
      { f: 0.116, v: 0.56, t: 'Прихожая', go: 'k2d_hall' }
    ] },
    k2d_bath: { img: 'pano/k2d_bath.jpg?v=1', t: 'Санузел · 5,58 м²', sph: 1, start: 0.5, spots: [
      { f: 0.874, v: 0.56, t: 'Прихожая', go: 'k2d_hall' }
    ] },
    k2d_loggia: { img: 'pano/k2d_loggia.jpg?v=1', t: 'Лоджия · 4,20 м²', sph: 1, start: 0.5, spots: [
      { f: 0.023, v: 0.56, t: 'Зал', go: 'k2d_living' }
    ] },
    k2d_hall: { img: 'pano/k2d_hall.jpg?v=1', t: 'Прихожая · 12,62 м²', sph: 1, start: 0.5, spots: [
      { f: 0.411, v: 0.56, t: 'Зал', go: 'k2d_living' },
      { f: 0.440, v: 0.64, t: 'Спальня', go: 'k2d_bed' },
      { f: 0.497, v: 0.56, t: 'Санузел', go: 'k2d_bath' },
      { f: 0.579, v: 0.56, t: 'Кухня', go: 'k2d_kitchen' },
      { f: 0.005, v: 0.5, t: 'Выйти · к фасаду', exit: true }
    ] },
    // квартира 2f: все комнаты из 3D-модели, кнопки на дверях (apt/spots.js)
    k2f_living: { img: 'pano/k2f_living.jpg?v=1', t: 'Зал · 21,24 м²', sph: 1, start: 0.5, spots: [
      { f: 0.016, v: 0.56, t: 'Прихожая', go: 'k2f_hall' },
      { f: 0.509, v: 0.56, t: 'Лоджия', go: 'k2f_loggia' }
    ] },
    k2f_kitchen: { img: 'pano/k2f_kitchen.jpg?v=1', t: 'Кухня · 16,12 м²', sph: 1, start: 0.5, spots: [
      { f: 0.020, v: 0.56, t: 'Прихожая', go: 'k2f_hall' }
    ] },
    k2f_bed: { img: 'pano/k2f_bed.jpg?v=1', t: 'Спальня · 16,80 м²', sph: 1, start: 0.5, spots: [
      { f: 0.117, v: 0.56, t: 'Прихожая', go: 'k2f_hall' }
    ] },
    k2f_bath: { img: 'pano/k2f_bath.jpg?v=1', t: 'Санузел · 5,58 м²', sph: 1, start: 0.5, spots: [
      { f: 0.817, v: 0.56, t: 'Прихожая', go: 'k2f_hall' }
    ] },
    k2f_loggia: { img: 'pano/k2f_loggia.jpg?v=1', t: 'Лоджия · 3,86 м²', sph: 1, start: 0.5, spots: [
      { f: 0.959, v: 0.56, t: 'Зал', go: 'k2f_living' }
    ] },
    k2f_hall: { img: 'pano/k2f_hall.jpg?v=1', t: 'Прихожая · 12,65 м²', sph: 1, start: 0.5, spots: [
      { f: 0.356, v: 0.56, t: 'Зал', go: 'k2f_living' },
      { f: 0.440, v: 0.56, t: 'Спальня', go: 'k2f_bed' },
      { f: 0.508, v: 0.56, t: 'Санузел', go: 'k2f_bath' },
      { f: 0.590, v: 0.56, t: 'Кухня', go: 'k2f_kitchen' },
      { f: 0.000, v: 0.5, t: 'Выйти · к фасаду', exit: true }
    ] },
    // квартира 2g: все комнаты из 3D-модели, кнопки на дверях (apt/spots.js)
    k2g_living: { img: 'pano/k2g_living.jpg?v=1', t: 'Зал · 20,53 м²', sph: 1, start: 0.5, spots: [
      { f: 0.506, v: 0.56, t: 'Лоджия', go: 'k2g_loggia' },
      { f: 0.951, v: 0.56, t: 'Прихожая', go: 'k2g_hall' }
    ] },
    k2g_kitchen: { img: 'pano/k2g_kitchen.jpg?v=1', t: 'Кухня · 16,94 м²', sph: 1, start: 0.5, spots: [
      { f: 0.480, v: 0.56, t: 'Вторая лоджия', go: 'k2g_loggia2' },
      { f: 0.947, v: 0.56, t: 'Прихожая', go: 'k2g_hall' }
    ] },
    k2g_bed: { img: 'pano/k2g_bed.jpg?v=1', t: 'Спальня · 17,36 м²', sph: 1, start: 0.5, spots: [
      { f: 0.108, v: 0.56, t: 'Прихожая', go: 'k2g_hall' }
    ] },
    k2g_bath: { img: 'pano/k2g_bath.jpg?v=1', t: 'Санузел · 5,27 м²', sph: 1, start: 0.5, spots: [
      { f: 0.800, v: 0.56, t: 'Прихожая', go: 'k2g_hall' }
    ] },
    k2g_loggia: { img: 'pano/k2g_loggia.jpg?v=1', t: 'Лоджия · 3,88 м²', sph: 1, start: 0.5, spots: [
      { f: 0.981, v: 0.56, t: 'Зал', go: 'k2g_living' }
    ] },
    k2g_loggia2: { img: 'pano/k2g_loggia2.jpg?v=1', t: 'Вторая лоджия · 4,09 м²', sph: 1, start: 0.5, spots: [
      { f: 0.940, v: 0.56, t: 'Кухня', go: 'k2g_kitchen' }
    ] },
    k2g_hall: { img: 'pano/k2g_hall.jpg?v=1', t: 'Прихожая · 13,30 м²', sph: 1, start: 0.5, spots: [
      { f: 0.411, v: 0.56, t: 'Зал', go: 'k2g_living' },
      { f: 0.442, v: 0.64, t: 'Спальня', go: 'k2g_bed' },
      { f: 0.509, v: 0.56, t: 'Санузел', go: 'k2g_bath' },
      { f: 0.583, v: 0.56, t: 'Кухня', go: 'k2g_kitchen' },
      { f: 0.964, v: 0.5, t: 'Выйти · к фасаду', exit: true }
    ] },
    lift: { img: 'pano/p3.jpg?v=1', t: 'Лифтовый холл', start: 0.47, spots: [
      { f: 0.44, v: 0.48, t: 'Войти в лифт', lift: 'hall' },
      { f: 0.72, v: 0.55, t: 'В паркинг', go: 'park' }
    ] }
  };

  var CSS = '.pano{--ap-f:-apple-system,BlinkMacSystemFont,"SF Pro Text","Helvetica Neue",sans-serif;--ap-bg:rgba(250,250,252,.86);--ap-tx:#1d1d1f;--ap-mu:#6e6e73;--ap-bl:#0071e3;' +
    'position:fixed;inset:0;z-index:60;background:#0d0d0f;opacity:0;visibility:hidden;transition:opacity .7s ease,visibility 0s .7s;touch-action:none;-webkit-user-select:none;user-select:none}' +
    '.pano.on{opacity:1;visibility:visible;transition:opacity .7s ease}' +
    '.pano canvas{position:absolute;inset:0;width:100%;height:100%;display:block;cursor:grab}.pano canvas:active{cursor:grabbing}' +
    '.pano.dark>*{opacity:0!important;transition:opacity .85s ease!important;pointer-events:none!important}.pano.dark{transition:opacity 1.1s ease .15s,visibility 0s 1.25s;background:#000}' +
    '.pano .pano-dn{left:auto;right:max(16px,env(safe-area-inset-right));top:58px;z-index:6;opacity:1;pointer-events:auto;transform:none;display:none}.pano.hasn .pano-dn{display:flex}.pano.inlift .pano-dn{display:none}' +
    '.pano-note{position:absolute;left:50%;bottom:calc(14px + env(safe-area-inset-bottom));transform:translateX(-50%);padding:7px 13px;border-radius:999px;background:rgba(20,20,22,.5);-webkit-backdrop-filter:blur(12px);backdrop-filter:blur(12px);color:rgba(255,255,255,.88);font:500 12px var(--ap-f);white-space:nowrap;pointer-events:none;display:none;transition:opacity .9s}.pano.apt .pano-note{display:block}.pano.noteoff .pano-note{opacity:0}' +
    '.pano.fade canvas{animation:panoIn .8s ease}@keyframes panoIn{from{opacity:0}to{opacity:1}}' +
    '.pano-spots{position:absolute;inset:0;pointer-events:none}' +
    '.pano .pin{opacity:1;transition:none;position:absolute;left:0;top:0;display:flex;align-items:center;gap:9px;background:none;border:0;padding:0;font:500 14px/1 var(--ap-f);letter-spacing:-.01em;cursor:pointer;pointer-events:auto;-webkit-tap-highlight-color:transparent}' +
    '.pano .pin i{position:relative;width:12px;height:12px;border-radius:50%;background:#fff;box-shadow:0 0 0 4px rgba(255,255,255,.3);flex:none}' +
    '.pano .pin i::after{content:"";position:absolute;inset:-8px;border-radius:50%;border:1px solid rgba(255,255,255,.75);animation:panoPing 2.6s ease-out infinite}' +
    '@keyframes panoPing{0%{transform:scale(.6);opacity:1}100%{transform:scale(1.8);opacity:0}}' +
    '.pano .pin span{background:var(--ap-bg);color:var(--ap-tx);padding:10px 16px;border-radius:999px;white-space:nowrap;box-shadow:0 4px 18px rgba(0,0,0,.16)}' +
    '.pano .pin.go i,.pano .pin.out i{width:30px;height:30px;display:grid;place-items:center;box-shadow:0 4px 14px rgba(0,0,0,.25)}.pano .pin.go i svg,.pano .pin.out i svg{width:16px;height:16px}' +
    '.pano .pin.go i{background:var(--ap-bl);box-shadow:0 0 0 4px rgba(0,113,227,.28),0 4px 14px rgba(0,0,0,.25)}.pano .pin.go i::after{border-color:rgba(0,113,227,.8)}' +
    '.pano .pin.go span{background:var(--ap-bl);color:#fff;font-weight:600}' +
    '.pano .pin.out i{background:#1d1d1f;box-shadow:0 0 0 4px rgba(255,255,255,.35),0 4px 14px rgba(0,0,0,.3)}.pano .pin.out i::after{border-color:rgba(255,214,140,.9)}' +
    '.pano .pin.out span{background:rgba(22,22,24,.84);color:#fff;font-weight:600;-webkit-backdrop-filter:blur(10px);backdrop-filter:blur(10px)}' +
    '.pano .pin.info span{font-size:13px}' +
    '.pano .pin-tip{position:absolute;z-index:3;width:240px;transform:translateY(-100%);background:var(--ap-bg);color:var(--ap-mu);border-radius:18px;padding:14px 16px;font:400 13px/1.4 var(--ap-f);box-shadow:0 8px 30px rgba(0,0,0,.18);opacity:0;pointer-events:none;transition:opacity .3s}' +
    '.pano .pin-tip b{display:block;color:var(--ap-tx);font-size:15px;font-weight:600;margin-bottom:3px}.pano .pin-tip.on{opacity:1}' +
    '.pano-top{position:absolute;left:max(16px,env(safe-area-inset-left));top:max(14px,env(safe-area-inset-top));display:flex;gap:8px;align-items:center}' +
    '.pano-chip{background:var(--ap-bg);color:var(--ap-tx);border:0;border-radius:999px;padding:10px 16px;font:500 14px/1 var(--ap-f);letter-spacing:-.01em;box-shadow:0 4px 18px rgba(0,0,0,.18);cursor:pointer;display:inline-flex;align-items:center;gap:6px}' +
    '.pano-chip b{color:var(--ap-bl);font-weight:500}.pano-back i{font-style:normal;font-size:20px;line-height:12px;margin-top:-2px;color:var(--ap-bl)}.pano-title{cursor:default}' +
    '.pano-gyro{position:absolute;right:max(16px,env(safe-area-inset-right));top:max(14px,env(safe-area-inset-top))}' +
    '.pano-sch{position:absolute;left:50%;top:calc(50% + 40px);width:min(56vw,720px,calc((100vh - 150px) * 1.777));transform:translate(-50%,-50%) scale(.96);opacity:0;transition:opacity .6s,transform .8s;z-index:6;pointer-events:none;border-radius:18px;overflow:hidden;background:#0b0d12;box-shadow:0 20px 60px rgba(0,0,0,.45),0 0 0 1px rgba(255,255,255,.12)}.pano-sch.on{opacity:1;transform:translate(-50%,-50%) scale(1);pointer-events:auto}.pano-sch video{display:block;width:100%;aspect-ratio:16/9}.pano-sch small{position:absolute;left:14px;top:12px;z-index:1;font:600 11px/1 var(--ap-f);letter-spacing:.16em;text-transform:uppercase;color:#f4c99a;background:rgba(0,0,0,.45);padding:6px 10px;border-radius:999px}.pano-msg{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);max-width:min(440px,80vw);background:var(--ap-bg);color:var(--ap-tx);border-radius:16px;padding:12px 18px;font:500 14px/1.35 var(--ap-f);text-align:center;box-shadow:0 6px 24px rgba(0,0,0,.25);opacity:0;pointer-events:none;transition:opacity .4s;z-index:7}.pano-msg.on{opacity:1}.pano-hint{position:absolute;left:50%;bottom:max(22px,env(safe-area-inset-bottom));transform:translateX(-50%);background:var(--ap-bg);color:var(--ap-mu);border-radius:999px;padding:10px 18px;font:400 13px/1 var(--ap-f);box-shadow:0 4px 18px rgba(0,0,0,.18);transition:opacity .8s;white-space:nowrap}' +
    '.pano.touched .pano-hint{opacity:0}' +
    '.pano-load{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;color:#ddd;font:400 14px var(--ap-f);background:#0d0d0f;opacity:0;pointer-events:none;transition:opacity .4s}' +
    '.pano.loading .pano-load{opacity:1}' +
    '.pano-tr{position:absolute;right:max(16px,env(safe-area-inset-right));top:calc(max(14px,env(safe-area-inset-top)) + 50px);z-index:6;display:none}.pano.two .pano-tr{display:block}' +
    '.pano-nav{display:none;flex-basis:100%;gap:6px;align-items:stretch;width:max-content;max-width:calc(100vw - 32px);margin-top:2px}' +
    '.pano.nav .pano-nav{display:flex}.pano.nav .pano-back,.pano.nav .pano-tr{display:none}.pano.inlift .pano-nav{display:none}.pano-top{flex-wrap:wrap;max-width:calc(100% - 32px)}' +
    '.pano-nav em{font:600 10px/1 var(--ap-f);letter-spacing:.14em;text-transform:uppercase;color:rgba(255,255,255,.55);padding:0 4px 0 13px;display:flex;align-items:center;font-style:normal}' +
    '.pano-navi{display:inline-flex;align-items:stretch;border-radius:999px;overflow:hidden;background:rgba(22,22,24,.6);-webkit-backdrop-filter:blur(14px);backdrop-filter:blur(14px);border:1px solid rgba(255,255,255,.2);box-shadow:0 3px 12px rgba(0,0,0,.2)}' +
    '.pano-nav button{background:none;border:0;border-left:1px solid rgba(255,255,255,.16);color:#fff;font:500 12px/1 var(--ap-f);letter-spacing:.01em;padding:7px 11px;cursor:pointer;display:flex;align-items:center;gap:7px;white-space:nowrap;-webkit-tap-highlight-color:transparent}' +
    '.pano-nav button:first-child{border-left:0;padding-left:13px}.pano-nav button:last-child{padding-right:13px}.pano-nav button:active{background:rgba(255,255,255,.14)}.pano-nav svg{width:13px;height:13px;flex:none;opacity:.85}' +
    '@media (max-width:520px){.pano-nav em{display:none}.pano.nav .pano-gyro{top:calc(max(14px,env(safe-area-inset-top)) + 90px);right:auto;left:max(16px,env(safe-area-inset-left))}}' +
    '.pano-go{background:var(--ap-bl);color:#fff;font-weight:600}.pano-go b{color:#fff}.pano.inlift .pano-tr{display:none}' +
    '.pano-top,.pano-gyro{z-index:6}.pano.inlift .pano-gyro,.pano.inlift .pano-hint{display:none}' +
    '.pano-lv{position:absolute;inset:0;z-index:5;background:#0d0d0f;opacity:0;visibility:hidden;transition:opacity .45s ease,visibility 0s .45s}' +
    '.pano-lv.on{opacity:1;visibility:visible;transition:opacity .45s ease}' +
    '.pano-lv video{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;opacity:0}.pano-lv video.on{opacity:1}' +
    '.pano-lb{position:absolute;left:50%;bottom:max(26px,env(safe-area-inset-bottom));transform:translateX(-50%);display:flex;flex-wrap:wrap;justify-content:center;gap:10px;width:max-content;max-width:calc(100% - 32px);opacity:0;pointer-events:none;transition:opacity .4s}' +
    '.pano-lv.ask .pano-lb{opacity:1;pointer-events:auto}' +
    '.pano-lb p{flex-basis:100%;text-align:center;margin:0 0 2px;color:#fff;font:500 15px/1.2 var(--ap-f);text-shadow:0 1px 8px rgba(0,0,0,.6)}' +
    '.pano-lb .pano-chip{padding:13px 20px;font-size:15px}';
  (function () { var st = document.createElement('style'); st.textContent = CSS; document.head.appendChild(st); })();
  var R, scene, cam, cyl, sph, nad, nadM, NADA = 58 * Math.PI / 180, capMeshes = [], mat, root, cv, ui, tip, raf = 0, cur = null, onBack = null, texCache = {};
  var r = 10, H = 2 * Math.PI * r / 4, yaw = 0, pitch = 0, vYaw = 0, maxP = 0, minP = 0, down = false, lx = 0, ly = 0, touched = false;
  var gyroOn = false, g0 = null, hist = [], caps = [], onFly = null, onExit = null, onHome = null, lmode = null, base = { two: false, bl: 'Назад' };
  var lv, lvA, lvB, lb, lvFront = null, lvTok = 0, navEl, gyAct = false;
  // паркинг и двор: вместо «Обратно» — строка переходов по туру (тёмная, не похожа на синие кнопки внутри панорамы)
  var NAVG = { park: 'p', spot: 'p', ramp: 'p', aisle: 'p', lift: 'p', yard1: 'y', yard2: 'y' };
  var NIC = { f: '<svg viewBox="0 0 24 24"><path d="M5 21V5l7-2v18M12 9l7 2v10M3 21h18M8 8v.01M8 12v.01M8 16v.01M15.5 14v.01M15.5 17.5v.01" fill="none" stroke="#fff" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    y: '<svg viewBox="0 0 24 24"><path d="M12 21v-7M12 14c-3.3 0-6-2.4-6-5.4S8.7 3 12 3s6 2.6 6 5.6S15.3 14 12 14zM5 21h14" fill="none" stroke="#fff" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    p: '<svg viewBox="0 0 24 24"><rect x="4" y="4" width="16" height="16" rx="4" fill="none" stroke="#fff" stroke-width="1.7"/><path d="M10 16.5v-9h2.8a2.7 2.7 0 0 1 0 5.4H10" fill="none" stroke="#fff" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    h: '<svg viewBox="0 0 24 24"><path d="M3 9.5h4l1.5 2h7l1.5-2h4M8.5 11.5 6 16M15.5 11.5 18 16M10 14.5h4" fill="none" stroke="#fff" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/><circle cx="5" cy="8" r="2" fill="none" stroke="#fff" stroke-width="1.5"/><circle cx="19" cy="8" r="2" fill="none" stroke="#fff" stroke-width="1.5"/></svg>' };
  function nav(id) {
    var g = NAVG[id]; root.classList.toggle('nav', !!g); if (!g) return;
    var list = [['f', 'Фасад', function () { exitOut(); }],
      g === 'p' ? ['y', 'Двор', function () { setMode(null); hist.push(cur); show('yard1'); }] : ['p', 'Паркинг', function () { setMode(null); hist.push(cur); show('park'); }],
      ['h', 'Сверху', function () { setMode(null); tip.classList.remove('on'); root.classList.add('dark'); setTimeout(function () { var f = onHome || onExit; if (f) f(); else back(); }, 900); }]];
    navEl.innerHTML = ''; var box = el('div', 'pano-navi'); navEl.appendChild(box);
    list.forEach(function (x) { var b = el('button', '', NIC[x[0]] + '<span>' + x[1] + '</span>'); b.addEventListener('click', function (e) { e.stopPropagation(); x[2](); }); box.appendChild(b); });
  }
  // гироскоп как в DeviceOrientationControls (кватернионы): без скачков, когда телефон проходит вертикаль, и сглаживание — без дрожи
  var D2R = Math.PI / 180, zee, eul, eul2, q0, q1, qT, qS = null;
  function el(tag, cls, html) { var e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; }
  function build(container) {
    root = el('div', 'pano'); container.appendChild(root);
    cv = el('canvas'); root.appendChild(cv);
    ui = el('div', 'pano-spots'); root.appendChild(ui);
    tip = el('div', 'pin-tip'); root.appendChild(tip);
    var top = el('div', 'pano-top');
    top.appendChild(el('button', 'pano-chip pano-back', '<i>‹</i><span>Назад</span>'));
    top.appendChild(el('span', 'pano-chip pano-title', 'Паркинг · 360°'));
    navEl = el('div', 'pano-nav'); top.appendChild(navEl);
    root.appendChild(top);
    var tr = el('div', 'pano-tr'); tr.appendChild(el('button', 'pano-chip pano-go', '<span>На фасад</span> <b>›</b>')); root.appendChild(tr);   // вторая кнопка: на большой фасад
    tr.firstChild.addEventListener('click', function () { if (lmode) lmode.go(); else exitOut(); });
    var gy = el('button', 'pano-chip pano-gyro', 'Поворачивать телефоном <b>›</b>'); root.appendChild(gy);
    // «День / Ночь» — там, где есть ночная панорама (двор без машин, качели и сад); та же кнопка, что в туре
    var src = document.getElementById('hDN');
    if (src) {
      dnEl = el('div', 'dnb pano-dn', src.innerHTML.replace(/id="dn([SM])"/g, 'id="pdn$1"').replace(/url\(#dn([SM])\)/g, 'url(#pdn$1)'));
      dnEl.querySelectorAll('[id]').forEach(function (x) { if (!/^pdn/.test(x.id)) x.removeAttribute('id'); });
      root.appendChild(dnEl);
      dnEl.addEventListener('click', function (e) {
        e.stopPropagation(); var b = e.target.closest('button'); if (!b) return;
        var want = b.dataset.m === 'night'; if (want === !!window.NK_NIGHT) return;
        if (window.NKDayNight) NKDayNight(want); else window.NK_NIGHT = want;
        dnMark(); if (cur && SCENES[cur] && SCENES[cur].imgN) show(cur);   // та же точка — ночная (или дневная) панорама
      });
    }
    root.appendChild(el('div', 'pano-hint', 'Ведите пальцем, чтобы осмотреться'));
    root.appendChild(el('div', 'pano-msg'));
    root.appendChild(el('div', 'pano-load', '<span>Загружаем панораму…</span>'));
    lv = el('div', 'pano-lv'); lvA = el('video'); lvB = el('video'); lvA.crossOrigin = lvB.crossOrigin = 'anonymous'; lb = el('div', 'pano-lb');
    [lvA, lvB].forEach(function (v) { v.muted = true; v.defaultMuted = true; v.playsInline = true; v.setAttribute('playsinline', ''); v.setAttribute('muted', ''); v.preload = 'auto'; lv.appendChild(v); });
    lv.appendChild(lb); root.appendChild(lv);
    top.firstChild.addEventListener('click', function () { if (lmode) lmode.back(); else back(); });
    gy.addEventListener('click', function () {
      if (gyAct) { gyroOff(); return; }                       // второе нажатие — выйти из режима, снова листаем пальцем
      // телефон не дал данных датчика (на iPhone когда-то нажали «Запретить» или окно не показалось) — раньше кнопка просто молчала;
      // теперь возвращаем её и коротко объясняем, что сделать
      var no = function () { gyroOff(); var m = root.querySelector('.pano-msg'); m.textContent = 'Телефон не дал доступ к датчику движения. Закройте тур полностью, откройте снова и нажмите «Разрешить»'; m.classList.add('on'); clearTimeout(m._t); m._t = setTimeout(function () { m.classList.remove('on'); }, 6000); };
      var go = function () { gyAct = true; gyroOn = false; addEventListener('deviceorientation', onOri); gy.innerHTML = '<b>‹</b> Обычный режим'; setTimeout(function () { if (gyAct && !gyroOn) no(); }, 1500); };
      if (window.DeviceOrientationEvent && DeviceOrientationEvent.requestPermission) DeviceOrientationEvent.requestPermission().then(function (s) { if (s === 'granted') go(); else no(); }).catch(go);
      else go();
    });
    R = new THREE.WebGLRenderer({ canvas: cv, antialias: true, preserveDrawingBuffer: true });   // кадр можно скопировать (VR-режим)
    R.setPixelRatio(Math.min(2, window.devicePixelRatio || 1));
    if (R.outputEncoding !== undefined) R.outputEncoding = THREE.sRGBEncoding;
    scene = new THREE.Scene(); cam = new THREE.PerspectiveCamera(62, 1, 0.1, 100);
    mat = new THREE.MeshBasicMaterial({ side: THREE.BackSide, transparent: true, opacity: 1 });
    cyl = new THREE.Mesh(new THREE.CylinderGeometry(r, r, H, 128, 1, true), mat); scene.add(cyl);
    // квартиры: полная круговая панорама 2:1 на шаре (как в кадре cyl: начало кадра спереди, по кругу вправо)
    sph = new THREE.Mesh(new THREE.SphereGeometry(r, 96, 64), mat); sph.rotation.y = Math.PI / 2; sph.visible = false; scene.add(sph);
    // «заплатка» под ногами: на круговых снимках пол прямо внизу размазан воронкой — закрываем его мягким кругом цвета пола
    // (цвет берём из пола этого же снимка чуть выше пятна, к центру — плавно в общий цвет, края прозрачные)
    nadM = new THREE.MeshBasicMaterial({ side: THREE.BackSide, transparent: true, depthWrite: false });
    nad = new THREE.Mesh(new THREE.SphereGeometry(r * 0.99, 96, 16, 0, Math.PI * 2, Math.PI - NADA, NADA), nadM);
    nad.rotation.y = Math.PI / 2; nad.visible = false; nad.renderOrder = 2; scene.add(nad);
    // «крышка» сверху и снизу: продолжение краёв кадра (потолок/пол), чтобы можно было посмотреть вверх и вниз
    var CH = r * 0.75;
    [[0, r, H / 2 + CH / 2], [r, 0, -H / 2 - CH / 2]].forEach(function (c) {
      var m = new THREE.MeshBasicMaterial({ side: THREE.BackSide, color: 0x2a2a2c });
      var me = new THREE.Mesh(new THREE.CylinderGeometry(c[0], c[1], CH, 128, 1, true), m); me.position.y = c[2]; scene.add(me); caps.push(m); capMeshes.push(me);
    });
    zee = new THREE.Vector3(0, 0, 1); eul = new THREE.Euler(); eul2 = new THREE.Euler(); q0 = new THREE.Quaternion();
    q1 = new THREE.Quaternion(-Math.sqrt(0.5), 0, 0, Math.sqrt(0.5)); qT = new THREE.Quaternion();
    function k() { return cam.fov * Math.PI / 180 / innerHeight; }
    var SPD = 1.4;   // по горизонтали палец ведёт панораму быстрее (просьба хозяина)
    cv.addEventListener('pointerdown', function (e) { down = true; lx = e.clientX; ly = e.clientY; vYaw = 0; try { cv.setPointerCapture(e.pointerId); } catch (x) {}
      if (!touched) { touched = true; root.classList.add('touched'); } tip.classList.remove('on'); });
    cv.addEventListener('pointermove', function (e) { if (!down) return;
      var dx = e.clientX - lx, dy = e.clientY - ly; lx = e.clientX; ly = e.clientY;
      yaw += dx * k() * SPD; pitch = Math.max(minP, Math.min(maxP, pitch + dy * k())); vYaw = dx * k() * SPD * 0.25; });
    ['pointerup', 'pointercancel'].forEach(function (t) { cv.addEventListener(t, function () { down = false; }); });
    addEventListener('resize', size);
  }
  function size() {
    if (!R) return;
    var w = root.clientWidth || innerWidth, h = root.clientHeight || innerHeight; R.setSize(w, h, false); cam.aspect = w / h;
    cam.fov = vrFov || (w < h ? 75 : 62); cam.updateProjectionMatrix();
    lim();
  }
  // пределы наклона: вверх/вниз — только чуть-чуть, чтобы край кадра (растянутая «крышка») не был виден; квартиры-шары — ±30°
  function lim() {
    var sp = !!(cur && SCENES[cur] && SCENES[cur].sph), half = cam.fov / 2;
    var e = Math.max(1.5, Math.atan(H / 2 / r) / D2R - half);                                          // край кадра ровно у края экрана
    // квартиры: вниз — только пока низ экрана не дошёл до 31° (ниже ещё и мягкая «заплатка») под горизонтом; ниже на шаре пол под ногами размазан (жалоба хозяина)
    maxP = (sp ? 30 : e) * D2R; minP = -(sp ? Math.max(3, 31 - half) : e) * D2R;
  }
  function gyroOff() {
    removeEventListener('deviceorientation', onOri); gyAct = false; gyroOn = false; g0 = null; qS = null; vYaw = 0;
    pitch = Math.max(minP, Math.min(maxP, pitch));
    if (root) root.querySelector('.pano-gyro').innerHTML = 'Поворачивать телефоном <b>›</b>';
  }
  function onOri(e) {
    if (!gyAct || e.alpha == null || e.beta == null) return;
    var ang = (screen.orientation && typeof screen.orientation.angle === 'number') ? screen.orientation.angle : (window.orientation || 0);
    eul.set(e.beta * D2R, e.alpha * D2R, -e.gamma * D2R, 'YXZ');
    qT.setFromEuler(eul); qT.multiply(q1); qT.multiply(q0.setFromAxisAngle(zee, -ang * D2R));
    gyroOn = true;
  }
  // края кадра → «крышка»: верхний/нижний ряд панорамы плавно переходит в средний цвет потолка/пола
  function nadTex(img) {                            // NADA = 58°: круг начинается на 32° ниже горизонта, к 44° — уже полностью закрыт
    try {
      var W = 256, N = 64, c = document.createElement('canvas'); c.width = W; c.height = 4;
      var x = c.getContext('2d'), y0 = Math.round(img.height * (0.5 + 27 / 180)), hh = Math.max(2, Math.round(img.height * 4 / 180));
      x.drawImage(img, 0, y0, img.width, hh, 0, 0, W, 1);                    // полоса пола на 27–31° ниже горизонта — ещё чёткая
      var d = x.getImageData(0, 0, W, 1).data, col = [], avg = [0, 0, 0], i, j, k;
      for (i = 0; i < W; i++) { var a = [0, 0, 0], n = 0; for (var q = -10; q <= 10; q++) { var ii = ((i + q) % W + W) % W; for (k = 0; k < 3; k++) a[k] += d[ii * 4 + k]; n++; } col.push([a[0] / n, a[1] / n, a[2] / n]); for (k = 0; k < 3; k++) avg[k] += d[i * 4 + k] / W; }
      var cc = document.createElement('canvas'); cc.width = W; cc.height = N; var y = cc.getContext('2d'), im = y.createImageData(W, N);
      for (j = 0; j < N; j++) {
        var f = j / (N - 1), al = Math.min(1, f / 0.2); al = al * al * (3 - 2 * al);   // верх полосы = край круга (прозрачно), низ = точка под ногами
        var m = Math.min(1, f * 1.6);
        for (i = 0; i < W; i++) { for (k = 0; k < 3; k++) im.data[(j * W + i) * 4 + k] = col[i][k] + (avg[k] - col[i][k]) * m; im.data[(j * W + i) * 4 + 3] = 255 * al; }
      }
      y.putImageData(im, 0, 0);
      var t = new THREE.CanvasTexture(cc); t.wrapS = THREE.RepeatWrapping; t.repeat.x = -1; if (THREE.sRGBEncoding && R.outputEncoding !== undefined) t.encoding = THREE.sRGBEncoding; return t;
    } catch (e) { return null; }
  }
  function capTex(img) {
    try {
      var W = 512, c = document.createElement('canvas'); c.width = W; c.height = 8;
      var x = c.getContext('2d'); x.drawImage(img, 0, 0, img.width, 3, 0, 0, W, 1); x.drawImage(img, 0, img.height - 3, img.width, 3, 0, 1, W, 1);
      var d = x.getImageData(0, 0, W, 2).data, out = [];
      [0, 1].forEach(function (row) {
        var avg = [0, 0, 0]; for (var i = 0; i < W; i++) for (var k = 0; k < 3; k++) avg[k] += d[(row * W + i) * 4 + k] / W;
        var cc = document.createElement('canvas'), N = 64; cc.width = W; cc.height = N;
        var y = cc.getContext('2d'), im = y.createImageData(W, N);
        for (var j = 0; j < N; j++) {
          var t = row === 0 ? j / (N - 1) : 1 - j / (N - 1); t = t * t * (3 - 2 * t);   // 0 у полюса (средний цвет) … 1 у края кадра
          for (var i2 = 0; i2 < W; i2++) for (var k2 = 0; k2 < 3; k2++) im.data[(j * W + i2) * 4 + k2] = avg[k2] + (d[(row * W + i2) * 4 + k2] - avg[k2]) * t;
          for (var i3 = 0; i3 < W; i3++) im.data[(j * W + i3) * 4 + 3] = 255;
        }
        y.putImageData(im, 0, 0);
        var t2 = new THREE.CanvasTexture(cc); t2.wrapS = THREE.RepeatWrapping; t2.repeat.x = -1;
        if ('colorSpace' in t2) t2.colorSpace = 'srgb'; else t2.encoding = THREE.sRGBEncoding;
        out.push(t2);
      });
      return out;
    } catch (e) { return null; }
  }
  function tex(src, cb) {
    if (texCache[src]) { if (texCache[src].ok) cb(texCache[src].t); else texCache[src].wait.push(cb); return; }
    var o = texCache[src] = { ok: false, wait: [cb] }, tries = 0;
    var done = function () { o.ok = true; o.wait.forEach(function (f) { f(o.t); }); o.wait = []; };
    var fail = function () {                         // не загрузилась (плохая связь, телефону не хватило памяти) — ещё раз, потом сдаёмся, но не зависаем
      if (++tries < 3) { setTimeout(function () { o.t.image = null; new THREE.ImageLoader().load((window.NK_CDN || BASE) + src + (src.indexOf('?') < 0 ? '?' : '&') + 'r=' + tries, function (img) { o.t.image = img; o.t.needsUpdate = true; done(); }, undefined, fail); }, 800); return; }
      delete texCache[src]; var w = o.wait; o.wait = []; w.forEach(function (f) { f(null); });
    };
    o.t = new THREE.TextureLoader().load((window.NK_CDN || BASE) + src, done, undefined, fail);
    o.t.wrapS = THREE.RepeatWrapping; o.t.repeat.x = -1;
    if ('colorSpace' in o.t) o.t.colorSpace = 'srgb'; else o.t.encoding = THREE.sRGBEncoding;
    o.t.anisotropy = R.capabilities.getMaxAnisotropy();
  }
  function yawOf(f) { return 2 * Math.PI * (1 - f) + Math.PI; }   // поворот камеры, чтобы смотреть в точку f кадра
  function spots(id) {
    ui.innerHTML = ''; tip.classList.remove('on');
    SCENES[id].spots.forEach(function (s) {
      if (s.go && SCENES[s.go].ready === false) return;
      // три вида: пояснение (белая точка), переход в другую панораму (синяя стрелка), выход/лифт/полёт (тёмная, значок дома)
      var kind = s.go ? 'go' : (s.exit || s.lift || s.fly) ? 'out' : 'info';
      var ic = kind === 'go' ? '<i><svg viewBox="0 0 24 24"><path d="M9 5l7 7-7 7" fill="none" stroke="#fff" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></svg></i>'
        : kind === 'out' ? '<i><svg viewBox="0 0 24 24"><path d="M4 11.2 12 4.5l8 6.7V20h-5.2v-5.6H9.2V20H4z" fill="#fff"/></svg></i>' : '<i></i>';
      var b = el('button', 'pin ' + kind, ic + '<span>' + s.t + '</span>'); b._o = kind === 'info' ? 6 : 15;
      var th = 2 * Math.PI * (1 - s.f);
      if (SCENES[id].sph) { var la = Math.PI * (0.5 - s.v); b._p = new THREE.Vector3(r * Math.cos(la) * Math.sin(th), r * Math.sin(la), r * Math.cos(la) * Math.cos(th)); }
      else b._p = new THREE.Vector3(r * Math.sin(th), H * (0.5 - s.v), r * Math.cos(th));
      b.addEventListener('click', function (e) {
        e.stopPropagation();
        if (s.go) { roomSnd(s.go); hist.push(cur); if (SCENES[s.go].sph) root.classList.add('step'); show(s.go, function () { root.classList.remove('step'); }); return; }
        if (s.lift) { liftIn(s.lift); return; }
        if (s.fly) { flyUp(); return; }
        if (s.exit) { exitOut(s.t); return; }
        tip.innerHTML = '<b>' + s.t + '</b>' + s.d; tip.classList.add('on');
        var rc = b.getBoundingClientRect();
        tip.style.left = Math.max(12, Math.min(root.clientWidth - 252, rc.left + rc.width / 2 - 120)) + 'px';
        if (rc.top - 12 - tip.offsetHeight < 64) { tip.style.transform = 'none'; tip.style.top = (rc.bottom + 12) + 'px'; }
        else { tip.style.transform = ''; tip.style.top = (rc.top - 12) + 'px'; }
      });
      ui.appendChild(b);
    });
  }
  // переход в комнату квартиры — свой короткий звук: кухня — чашка, ванная — капли, лоджия — ветер и птица…
  var RSND = { kitchen: 'rkitchen', studio: 'rkitchen', bath: 'rbath', wc: 'rbath', loggia: 'rloggia', loggia2: 'rloggia', bed: 'rbed', bed2: 'rbed', living: 'rliving', hall: 'rhall' };
  function roomSnd(id) { var m = /^k\d[a-z]_([a-z0-9]+)$/.exec(id), k = m && RSND[m[1]]; if (k && window.NKSfx) NKSfx(k, k === 'rhall' ? 0.9 : 0.6, 0.05); }
  // паркинг: один раз за заход, пока диктор говорит, — 3–4 секунды «Схемы» из 3D-модели (как всё устроено: зал, лифты на этажи), потом плавно уходит
  var schDone = false, schT = 0;
  function scheme() {
    schDone = true;
    var box = el('div', 'pano-sch', '<small>Схема паркинга</small>'), v = document.createElement('video');
    v.crossOrigin = 'anonymous'; v.muted = true; v.defaultMuted = true; v.playsInline = true; v.setAttribute('playsinline', ''); v.setAttribute('muted', ''); v.preload = 'auto';
    v.src = (window.NK_CDN || BASE) + 'm/park_scheme.mp4?v=1'; box.appendChild(v); root.appendChild(box);
    var gone = false, t0 = Date.now();
    var hide = function () { if (gone) return; gone = true; clearTimeout(schT); box.classList.remove('on'); setTimeout(function () { box.remove(); }, 800); };
    var go = function () {
      if (gone || !isOn() || NAVG[cur] !== 'p') return hide();
      if (v.readyState < 3) { if (Date.now() - t0 > 6000) return hide(); schT = setTimeout(go, 200); return; }   // плохая связь — не показываем вовсе
      v.playbackRate = 0.85; var pr = v.play(); if (pr && pr.catch) pr.catch(hide);
      box.classList.add('on');
    };
    v.addEventListener('ended', hide); v.addEventListener('error', hide); box.addEventListener('click', hide);
    schT = setTimeout(go, 1600);
  }
  function im(sc) { return window.NK_NIGHT && sc.imgN ? sc.imgN : sc.img; }   // ночью — ночная панорама, если она есть
  function show(id, cb) {
    if (lmode && lmode.id !== id) setMode(null);
    cur = id; var sc = SCENES[id]; prep(id); nav(id); if (id === 'lift') warm(['in']);
    if (window.NKVo) { var vk = NAVG[id] === 'p' ? 'park' : NAVG[id] === 'y' ? 'yard' : id === 'roof' ? 'roof' : (/^k\d[a-z]_/.test(id) ? id.slice(0, 3) : ''); if (vk) NKVo.say(vk, 0.7); }   // озвучка: одна фраза на паркинг / двор / крышу / квартиру
    if (NAVG[id] === 'p' && !schDone) scheme();
    root.querySelector('.pano-title').textContent = sc.t + ' · 360°'; root.classList.toggle('hasn', !!sc.imgN); dnMark();
    root.classList.add('loading'); ui.innerHTML = '';
    tex(im(sc), function (t) {
      if (cur !== id) return;
      if (!t) {                                       // панорама не загрузилась: не висим на последнем кадре лифта — показываем сообщение и кнопки
        root.classList.remove('loading'); var ld = root.querySelector('.pano-load span'); if (ld) ld.textContent = 'Не удалось загрузить панораму — нажмите «Назад» и попробуйте ещё раз';
        root.classList.add('loading'); if (cb) cb(); return;
      }
      var sp = !!sc.sph; root.classList.toggle('apt', sp); if (sp && !noteT) noteT = setTimeout(function () { root.classList.add('noteoff'); }, 5000);   // подпись «Пример ремонта…» — первые 5 с в квартире, потом плавно уходит sph.visible = sp; cyl.visible = !sp; capMeshes.forEach(function (m) { m.visible = !sp; });
      lim();
      mat.map = t; mat.needsUpdate = true; root.classList.remove('loading');
      if (t.image && !t._caps) t._caps = capTex(t.image) || 1;
      if (sp && t.image && !t._nad) t._nad = nadTex(t.image) || 1;
      nadM.map = sp && t._nad && t._nad !== 1 ? t._nad : null; nadM.needsUpdate = true; nad.visible = !!nadM.map;
      caps.forEach(function (m, j) { m.map = t._caps && t._caps.length ? t._caps[j] : null; m.color.set(m.map ? 0xffffff : 0x2a2a2c); m.needsUpdate = true; });
      yaw = yawOf(sc.start); pitch = 0; vYaw = touched ? 0 : 0.0006; g0 = null;
      root.classList.remove('fade'); void root.offsetWidth; root.classList.add('fade');
      spots(id); if (cb) cb();
    });
  }
  /* ---------- лифт: видео поверх панорамы ----------
     холл → (in) → кабина с кнопками → (yard) выход во двор / (roof) крыша; обратно — те же видео задом наперёд (*_r).
     «Взлететь над домом» (fly) — с крыши плавный взлёт, дальше тур летит сам (onFly). */
  var noteT = 0, dnEl = null;
  function dnMark() { if (!dnEl) return; var n = !!window.NK_NIGHT; dnEl.classList.toggle('night', n); [].forEach.call(dnEl.querySelectorAll('button'), function (b) { b.classList.toggle('on', (b.dataset.m === 'night') === n); }); }
  var LVV = '2';
  function lurl(n) { return (window.NK_CDN || BASE) + 'f/l_' + n + '.mp4?v=' + LVV; }
  function warm(list) { list.forEach(function (n) { try { fetch(lurl(n)).catch(function () {}); } catch (e) {} }); }
  function lplay(n, done) {
    var tok = ++lvTok, v = lvFront === lvA ? lvB : lvA, fired = false;
    lv.classList.remove('ask'); lv.classList.add('on'); root.classList.add('inlift'); tip.classList.remove('on');
    v.onended = null; v.src = lurl(n);
    var fin = function () { if (fired || tok !== lvTok) return; fired = true; clearInterval(w); done(); };
    var shown = function () { if (tok !== lvTok) return; v.classList.add('on'); if (lvFront && lvFront !== v) { var o = lvFront; setTimeout(function () { if (lvFront !== o) { o.classList.remove('on'); o.pause(); } }, 120); } lvFront = v; };
    v.addEventListener('playing', function h() { v.removeEventListener('playing', h); setTimeout(shown, 40); liftSnd(n, v); });
    v.onended = fin; v.onerror = fin;
    var last = -1, still = 0, w = setInterval(function () {      // сторож: если видео встало — не зависаем
      if (tok !== lvTok) { clearInterval(w); return; }
      if (v.currentTime === last) still++; else still = 0; last = v.currentTime;
      if (still > 24 || (v.duration && v.currentTime >= v.duration - 0.05)) fin();
    }, 250);
    var p = v.play(); if (p && p.catch) p.catch(function () {});
  }
  // звуки лифта по таймингу видео: «дин», двери открываются / закрываются (секунды от начала ролика)
  var LSND = { in: [['lding', 0.5, 0.5], ['ldoor', 0.8, 0.8], ['ldoor', 3.0, 0.6]], in_r: [['lding', 0.1, 0.5], ['ldoor', 1.2, 0.8], ['ldoor', 3.8, 0.6]],
    yard: [['lding', 0.05, 0.5], ['ldoor', 0.3, 0.8]], roof: [['lding', 0.05, 0.5], ['ldoor', 0.3, 0.8]], yard_r: [['ldoor', 3.5, 0.7]], roof_r: [['ldoor', 3.5, 0.7]] };
  function liftSnd(n, v) { var l = LSND[n]; if (!l || !window.NKSfx) return; var t0 = v.currentTime || 0; l.forEach(function (x) { if (x[1] >= t0) NKSfx(x[0], x[2], x[1] - t0); }); }
  function lask(title, btns) {
    lb.innerHTML = '<p>' + title + '</p>';
    btns.forEach(function (x) { var b = el('button', 'pano-chip', x[0] + ' <b>›</b>'); b.addEventListener('click', function (e) { e.stopPropagation(); x[1](); }); lb.appendChild(b); });
    lv.classList.add('ask');
  }
  function ltitle(t) { root.querySelector('.pano-title').textContent = t; }
  function liftIn(from) { ltitle('Лифт'); warm(['yard', 'roof', 'in_r']); lplay(from === 'hall' ? 'in' : from + '_r', cab); }
  function cab() {
    ltitle('Лифт'); warm(['yard', 'roof', 'in_r']);
    lask('Куда едем?', [['Двор без машин', function () { pre('yard1'); lplay('yard', yexit); }], ['Крыша', function () { warm(['roof_r']); pre('roof'); lplay('roof', function () { lout('roof'); }); }], ['Паркинг', function () { lplay('in_r', function () { lout('lift'); }); }]]);
  }
  function yexit() { ltitle('Выход во двор'); warm(['yard_r']); lask('Двор без машин', [['Выйти во двор', function () { lout('yard1', yardTwo); }], ['Назад в лифт', function () { lplay('yard_r', cab); }]]); }
  function pre(id) { if (SCENES[id]) tex(im(SCENES[id]), function () {}); }   // пока едет лифт — панорама уже грузится
  // двор, куда вышли из лифта: вместо «Назад» две кнопки — «‹ В лифт» и «К дому ›» (второй кадр тура, дом издалека)
  function setMode(m) {
    lmode = m; root.classList.toggle('two', m ? true : base.two);
    root.querySelector('.pano-back span').textContent = m ? m.bl : base.bl;
    root.querySelector('.pano-go span').textContent = m ? m.gl : 'На фасад';
  }
  function yardTwo() {
    setMode({ id: 'yard1', bl: 'В лифт', gl: 'К дому',
      back: function () { setMode(null); liftIn('yard'); },
      go: function () { setMode(null); tip.classList.remove('on'); root.classList.add('dark'); setTimeout(function () { var f = onHome; if (f) f(); else back(); }, 900); } });
  }
  function lout(id, then) {                                 // выход из лифта: пока грузится панорама — подпись «Открываем…», и не дольше 20 с
    lb.innerHTML = '<p>Открываем · ' + (SCENES[id] ? SCENES[id].t : '') + '…</p>'; lv.classList.add('ask');
    var tok = lvTok, gone = false, out = function () { if (gone) return; gone = true; if (tok !== lvTok) return; lvTok++; lv.classList.remove('on', 'ask'); root.classList.remove('inlift'); };
    var guard = setTimeout(out, 20000);
    show(id, function () { clearTimeout(guard); if (then) then(); setTimeout(out, 80); });
  }
  // «Взлететь над домом»: без склейки двух разных террас — экран мягко уходит в темноту, из темноты проявляется вид с дрона
  function exitOut() {                               // «Вход в дом / Выйти» — плавно в темноту и к большому фасаду
    tip.classList.remove('on'); root.classList.add('dark');
    setTimeout(function () { var f = onExit; if (f) f(); else back(); }, 900);
  }
  function flyUp() {
    ltitle('Над домом'); tip.classList.remove('on'); root.classList.add('dark');
    setTimeout(function () { var f = onFly; if (f) f(); else back(); }, 900);
  }
  function lreset() { lvTok++; if (!lv) return; lv.classList.remove('on', 'ask'); root.classList.remove('inlift'); [lvA, lvB].forEach(function (v) { try { v.pause(); v.onended = null; v.classList.remove('on'); } catch (e) {} }); lvFront = null; }
  // VR-режим (js/vr.js): голова ведёт камеру — vrLook.dy (поворот за кадр) и vrLook.p (наклон); угол обзора как в очках
  var vrLook = null, vrFov = 0;
  function loop() { raf = requestAnimationFrame(loop); draw(); }
  function draw() {
    if (vrLook) { yaw += vrLook.dy; vrLook.dy = 0; pitch = Math.max(minP, Math.min(maxP, vrLook.p)); }   // ниже/выше края снимка не пускаем — пол не смазывается
    else if (gyroOn) {
      if (!qS) qS = qT.clone(); else qS.slerp(qT, 0.1);           // сглаживание: дрожь руки не видна
      eul2.setFromQuaternion(qS, 'YXZ');
      if (!g0) g0 = { y: yaw - eul2.y, p: 0 };
      if (!down) { yaw = eul2.y + g0.y; pitch = eul2.x + g0.p; }
      else { g0.y = yaw - eul2.y; g0.p = Math.max(minP, Math.min(maxP, pitch)) - eul2.x; }   // пальцем двигаем — поправка без «мёртвой зоны»
    }
    else if (!down) { yaw += vYaw; vYaw = vYaw * 0.95 + (touched ? 0 : 0.0006) * 0.05; }
    if (!vrLook) pitch = Math.max(minP, Math.min(maxP, pitch));
    cam.rotation.set(0, 0, 0); cam.rotateY(yaw); cam.rotateX(pitch); cam.updateMatrixWorld();
    R.render(scene, cam);
    var w = root.clientWidth, h = root.clientHeight, v = new THREE.Vector3();
    [].forEach.call(ui.children, function (b) {
      v.copy(b._p).project(cam);
      var vis = v.z < 1 && Math.abs(v.x) < 1.15 && Math.abs(v.y) < 1.15;
      b.style.display = vis ? '' : 'none';
      if (vis) b.style.transform = 'translate(' + ((v.x + 1) / 2 * w).toFixed(1) + 'px,' + ((1 - v.y) / 2 * h).toFixed(1) + 'px) translate(' + (-b._o) + 'px,-50%)';
    });
  }
  function back() {                                    // «Назад» — сразу к фасаду, из любой панорамы
    var f = onBack; close(); if (f) f();
  }
  function open(id, o) {
    o = o || {};
    if (!root) build(o.root || document.body);
    onBack = o.onBack || null; onFly = o.onFly || null; onExit = o.onExit || null; onHome = o.onHome || null; hist = []; lmode = null; clearTimeout(noteT); noteT = 0; if (root) root.classList.remove('noteoff'); base = { two: !!o.two, bl: o.backLabel || 'Назад' }; root.querySelector('.pano-go span').textContent = 'На фасад'; lreset(); root.classList.remove('dark');
    root.classList.toggle('two', !!o.two);                                  // с точки «Двор»: «Обратно» + «На фасад»
    root.querySelector('.pano-back span').textContent = o.backLabel || 'Назад';
    root.classList.add('on'); size();
    cancelAnimationFrame(raf); raf = requestAnimationFrame(loop);
    show(id || 'park');
  }
  // держим в памяти только текущую панораму и те, куда из неё есть кнопки; остальные выгружаем — телефону легче, не вылетает
  function prep(id) {
    var keep = {}; keep[im(SCENES[id])] = 1;
    SCENES[id].spots.forEach(function (s) { if (s.go && SCENES[s.go]) keep[im(SCENES[s.go])] = 1; });
    Object.keys(texCache).forEach(function (src) {
      if (keep[src] || !texCache[src].ok) return;
      try { var tt = texCache[src].t, cp = tt._caps; tt.dispose(); if (cp && cp.forEach) cp.forEach(function (c) { c.dispose(); }); } catch (e) {}
      delete texCache[src];
    });
    Object.keys(keep).forEach(function (src) { tex(src, function () {}); });
  }
  function close() {
    if (!root) return;
    cancelAnimationFrame(raf); root.classList.remove('on'); tip.classList.remove('on'); lreset(); if (window.NKVo) NKVo.stop();
    if (root.classList.contains('dark')) setTimeout(function () { if (!root.classList.contains('on')) root.classList.remove('dark'); }, 1400);
    gyroOff();
  }
  function preload() { if (window.THREE && R) Object.keys(SCENES).forEach(function (k) { tex(im(SCENES[k]), function () {}); }); }
  function vr(look, fov) {                             // look: {dy, p} или null — выключить
    vrLook = look || null; vrFov = look ? (fov || 80) : 0; if (look) gyroOff(); size();
  }
  function isOn() { return !!(root && root.classList.contains('on')); }
  return { open: open, close: close, preload: preload, SCENES: SCENES, vr: vr, lim: function () { return [minP, maxP]; }, frame: function () { if (isOn()) draw(); }, isOn: isOn };
})();
