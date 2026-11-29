/* Маленькие живые сцены для «главы» в панели туров (рисунок кодом, SVG 80×80).
   Герой — тот же человек в клетчатой рубашке, что внизу с лампой. Ключ = data-c вещи. */
(function(){
const SKIN='#e0ad87',BEARD='#5a3a24',HAIR='#4b2f1d',SHIRT='#9b3426',STR='#5a1a14',JEANS='#2f3b52',INK='#2b241c';
/* человечек: x,y — центр головы; s — масштаб */
const head=(x,y,s=1)=>`<circle cx="${x}" cy="${y}" r="${4*s}" fill="${SKIN}"/><path d="M${x-3.3*s} ${y+1.6*s} q${3.3*s} ${4*s} ${6.6*s} 0 q${-3.3*s} ${1.2*s} ${-6.6*s} 0z" fill="${BEARD}"/><path d="M${x-4*s} ${y-1.6*s} q${4*s} ${-4.6*s} ${8*s} 0 q${-4*s} ${-1.4*s} ${-8*s} 0z" fill="${HAIR}"/><circle cx="${x-1.4*s}" cy="${y-.2*s}" r="${.45*s}" fill="${INK}"/><circle cx="${x+1.4*s}" cy="${y-.2*s}" r="${.45*s}" fill="${INK}"/>`;
const shirt=(x,y,w,h)=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="2.6" fill="${SHIRT}"/><path d="M${x} ${y+h*.45}h${w}M${x+w*.5} ${y}v${h}" stroke="${STR}" stroke-width="1" opacity=".7"/>`;
const mtn=`<path d="M0 54 L16 34 L26 42 L40 24 L56 42 L68 32 L80 44 L80 80 L0 80Z" fill="#cdd5d8"/><path d="M40 24 L35 30 L39 29 L42 32 L45 28Z M16 34 L13 38 L16 37 L18 39Z" fill="#fff"/>`;
const sun=(x=62,y=17)=>`<circle class="sc-sun" cx="${x}" cy="${y}" r="6.5" fill="#f6c86a"/>`;

window.SCENES={
 /* Пешком: идёт в гору с палкой и рюкзаком */
 't:hike':`<svg viewBox="0 0 80 80">${sun()}${mtn}<path d="M0 72 C24 68 52 60 80 52 L80 80 L0 80Z" fill="#c8b38c"/>
  <path d="M6 71 C26 67 50 61 74 54" stroke="#a8915f" stroke-width="1" stroke-dasharray="2 3" fill="none"/>
  <g class="sc-bob"><g class="sc-l1"><path d="M37 51 L34 62" stroke="${JEANS}" stroke-width="3.2" stroke-linecap="round"/></g>
  <g class="sc-l2"><path d="M37 51 L40 61" stroke="${JEANS}" stroke-width="3.2" stroke-linecap="round"/></g>
  <rect x="28.5" y="39" width="5.5" height="11" rx="2" fill="#56653f"/>${shirt(32.5,38,9,14)}
  <path d="M40 42 L45 47" stroke="${SHIRT}" stroke-width="2.8" stroke-linecap="round"/><path d="M45 44 L47.5 62" stroke="${INK}" stroke-width="1.3" stroke-linecap="round"/>${head(37.5,33.5)}</g></svg>`,

 /* Эльбрус: двуглавая вершина, альпинист поднимается по верёвке к флагу */
 'r:kbr':`<svg viewBox="0 0 80 80">${sun(14,15)}<path d="M0 80 L0 66 L18 46 L30 30 L37 37 L46 25 L58 38 L80 62 L80 80Z" fill="#c9d3d8"/>
  <path d="M18 46 L30 30 L37 37 L46 25 L58 38 L53 42 L49 37 L44 43 L38 40 L33 45 L27 41 L22 47Z" fill="#fff"/>
  <path d="M46 25 V15" stroke="${INK}" stroke-width="1.1"/><path class="sc-flag" d="M46 15 L54 17.5 L46 20Z" fill="${SHIRT}"/>
  <path class="sc-rope" d="M64 60 L56 47 L50 35" stroke="#e8a33a" stroke-width="1.2" stroke-dasharray="2 2" fill="none"/>
  <g class="sc-climb"><path d="M58 53 L56 59 M58 53 L61 58.5" stroke="${JEANS}" stroke-width="2.2" stroke-linecap="round"/>${shirt(55.5,45,5.5,8.5)}
  <path d="M60 47 L63 43" stroke="${SHIRT}" stroke-width="2" stroke-linecap="round"/><path d="M62 44 L65 40 L63 39" stroke="${INK}" stroke-width="1.1" fill="none"/>${head(58.2,41.8,.65)}</g></svg>`,

 /* Верхом: всадник на скачущей лошади */
 't:horse':`<svg viewBox="0 0 80 80">${sun()}${mtn}<path d="M0 66 C30 62 50 64 80 60 L80 80 L0 80Z" fill="#b9a678"/>
  <g class="sc-gallop"><g class="sc-h1"><path d="M30 52 L27 63 M34 53 L36 63" stroke="#5e3a20" stroke-width="2.2" stroke-linecap="round"/></g>
  <g class="sc-h2"><path d="M46 52 L49 63 M50 51 L53 61" stroke="#5e3a20" stroke-width="2.2" stroke-linecap="round"/></g>
  <ellipse cx="40" cy="48" rx="13" ry="6.5" fill="#7a4a2a"/><path d="M50 46 C52 41 54 37 57 34 L61 36 C59 40 57 44 55 49Z" fill="#7a4a2a"/>
  <path d="M56 33 C59 31 64 32 66 35 C67 37 65 39 62.5 38.4 L57.5 37.5Z" fill="#7a4a2a"/><path d="M57.5 32.6 L58.5 30 L59.8 32.4Z" fill="#7a4a2a"/><path d="M27 46 C22 47 20 52 21 56" stroke="#3e2614" stroke-width="2.4" fill="none" stroke-linecap="round"/>
  <path d="M55 37 C52 35 50 38 49 41" stroke="#3e2614" stroke-width="2" fill="none"/>
  <path d="M39 44 L37 53" stroke="${JEANS}" stroke-width="3" stroke-linecap="round"/>${shirt(35.5,31,8,13)}<path d="M42 35 L50 41" stroke="${SHIRT}" stroke-width="2.4" stroke-linecap="round"/>${head(39.5,27)}</g></svg>`,

 /* Горные лыжи: спуск по склону со снежной пылью */
 't:ski':`<svg viewBox="0 0 80 80">${sun(16,15)}<path d="M0 50 L22 30 L36 40 L54 22 L80 44 L80 80 L0 80Z" fill="#cdd5d8"/><path d="M0 34 L80 66 L80 80 L0 80Z" fill="#fbfbf8"/>
  <path d="M8 38 C24 46 30 48 44 54" stroke="#dfe6ea" stroke-width="2" fill="none"/>
  <g class="sc-ski"><circle class="sc-spray" cx="30" cy="47" r="1.4" fill="#fff"/><circle class="sc-spray s2" cx="27" cy="45" r="1" fill="#fff"/>
  <g transform="rotate(22 40 50)"><path d="M30 58 H50" stroke="${INK}" stroke-width="1.6" stroke-linecap="round"/>
  <path d="M38 50 L35 57 M42 50 L44 57" stroke="${JEANS}" stroke-width="3" stroke-linecap="round"/>${shirt(35.5,39,9,12)}
  <path d="M44 43 L49 49 M49 46 L53 58" stroke="${INK}" stroke-width="1.2" stroke-linecap="round"/><path d="M44 43 L48 47" stroke="${SHIRT}" stroke-width="2.6" stroke-linecap="round"/>${head(40,34.5)}</g></g></svg>`,

 /* Экскурсии: машина едет по горной дороге */
 't:bus':`<svg viewBox="0 0 80 80">${sun()}${mtn}<g class="sc-trees"><path d="M8 62 L12 50 L16 62Z M58 62 L62 48 L66 62Z M88 62 L92 50 L96 62Z" fill="#5d7348"/></g>
  <rect x="0" y="62" width="80" height="10" fill="#8d8a84"/><path class="sc-road" d="M0 67 H80" stroke="#f3eee4" stroke-width="1.2" stroke-dasharray="6 5"/>
  <g class="sc-van"><path d="M22 50 h26 c4 0 7 4 8 9 v4 h-34Z" fill="#f4f1ea"/><rect x="22" y="56" width="34" height="2.4" fill="${SHIRT}"/>
  <path d="M25 52 h8 v4 h-8Z M35 52 h8 v4 h-8Z M45 52 h3 c2 0 4 2 5 4 h-8Z" fill="#6f8a99"/>
  <g class="sc-wheel" style="transform-origin:30px 63px"><circle cx="30" cy="63" r="3.6" fill="${INK}"/><path d="M27 63h6M30 60v6" stroke="#8d8a84" stroke-width="1"/></g>
  <g class="sc-wheel" style="transform-origin:50px 63px"><circle cx="50" cy="63" r="3.6" fill="${INK}"/><path d="M47 63h6M50 60v6" stroke="#8d8a84" stroke-width="1"/></g></g></svg>`,

 /* Ретрит и отдых: сидит у костра с кружкой, пар поднимается */
 't:rest':`<svg viewBox="0 0 80 80">${sun(16,16)}${mtn}<path d="M0 60 H80 V80 H0Z" fill="#9fb8c4"/><path d="M0 64 H80 V80 H0Z" fill="#c8b38c"/>
  <rect x="22" y="58" width="22" height="5" rx="2.5" fill="#6b4a2c"/>
  <path d="M30 57 L27 64 M34 57 L36 64" stroke="${JEANS}" stroke-width="3" stroke-linecap="round"/>${shirt(28,44,9,14)}
  <path d="M36 49 L41 47" stroke="${SHIRT}" stroke-width="2.6" stroke-linecap="round"/><rect x="40.5" y="44" width="4" height="5" rx="1" fill="#e9e2d4"/>
  <path class="sc-steam" d="M42 42 c-2-3 2-4 0-7" stroke="#fff" stroke-width="1.1" fill="none" stroke-linecap="round"/>${head(32.5,39.5)}
  <g class="sc-fire"><path d="M58 64 C54 58 58 54 59 50 C61 54 64 57 61 64Z" fill="#f39c33"/><path d="M59 64 C57 60 59 58 60 56 C61 58 62 61 60.5 64Z" fill="#ffe08a"/></g>
  <path d="M53 65 L66 62 M53 62 L66 65" stroke="#5a3d22" stroke-width="1.8" stroke-linecap="round"/></svg>`,

 /* Все туры: рассвет над горами, тропа рисуется */
 'all:':`<svg viewBox="0 0 80 80"><circle class="sc-rise" cx="40" cy="40" r="9" fill="#f6c86a"/>
  <path d="M0 58 L18 34 L30 46 L44 26 L60 46 L70 38 L80 48 L80 80 L0 80Z" fill="#c4ced3"/><path d="M44 26 L39 32 L43 31 L46 34 L49 30Z M18 34 L15 38 L18 37 L20 39Z" fill="#fff"/>
  <path d="M0 66 C20 62 40 66 80 60 L80 80 L0 80Z" fill="#c8b38c"/>
  <path class="sc-trail" d="M8 76 C20 70 26 64 36 60 S52 52 60 46" stroke="${SHIRT}" stroke-width="1.6" stroke-dasharray="3 3" fill="none" stroke-linecap="round"/>
  <path d="M60 46 V39" stroke="${INK}" stroke-width="1"/><path class="sc-flag" style="transform-origin:60px 41px" d="M60 39 L66 41 L60 43Z" fill="${SHIRT}"/></svg>`
};

/* одна строка о том, что это за отдых */
window.SCENE_TEXT={
 'all:':'Все наши маршруты по Кавказу — выберите, что по душе.',
 'r:kbr':'Приэльбрусье: ледники, канатные дороги и самая высокая вершина Европы.',
 't:hike':'Пешие маршруты к озёрам, водопадам и перевалам — в своём темпе, с гидом.',
 't:ski':'Склоны Эльбруса, Домбая и Архыза — для новичков и опытных.',
 't:horse':'Конные прогулки по горным тропам — даже если вы впервые в седле.',
 't:bus':'Поездки по главным местам Кавказа — красиво и без долгой ходьбы.',
 't:rest':'Спокойный отдых в горах: тишина, чай с видом и никакой спешки.'
};
})();
