/* МАГТУР — страницы для поисковиков (Яндекс, Google).
   Собирает из js/data.js и js/programs.js обычные HTML-страницы, которые поисковик читает сразу, без скриптов:
   tours/ — каталог; tours/<тур>/ — страница каждого тура; tours/<вид>/ и tours/<регион>/ — подборки; sitemap.xml, robots.txt.
   С каждой страницы человек одной кнопкой попадает на основной сайт сразу в нужный тур (index.html?tour=ID).
   Запуск:  node tools/seo.js                                   — демо на vizkod.ru (noindex, поисковики не индексируют)
            node tools/seo.js --base https://адрес-магтура --index  — на своём домене: открыть для поиска */
const fs=require('fs'),path=require('path'),vm=require('vm');
const ROOT=path.join(__dirname,'..'),arg=n=>{const i=process.argv.indexOf(n);return i<0?null:(process.argv[i+1]||true)};
const BASE=String(arg('--base')||'https://vizkod.ru/works/magtur').replace(/\/$/,''),INDEX=!!arg('--index');
const c={};c.window=c;vm.createContext(c);
vm.runInContext(fs.readFileSync(ROOT+'/js/data.js','utf8').replace(/\bconst /g,'var '),c);
vm.runInContext(fs.readFileSync(ROOT+'/js/programs.js','utf8'),c);
const {T,INFO,DET,PROG,GAL,plural}=c,YEAR=2027,TODAY=new Date().toISOString().slice(0,10);
const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,x=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[x]));
const rub=n=>n.toLocaleString('ru-RU').replace(/\s/g,'\u00a0')+'\u00a0₽';
const MF=['январь','февраль','март','апрель','май','июнь','июль','август','сентябрь','октябрь','ноябрь','декабрь'];
const MP=['январе','феврале','марте','апреле','мае','июне','июле','августе','сентябре','октябре','ноябре','декабре'];
const TR={а:'a',б:'b',в:'v',г:'g',д:'d',е:'e',ё:'e',ж:'zh',з:'z',и:'i',й:'y',к:'k',л:'l',м:'m',н:'n',о:'o',п:'p',р:'r',с:'s',т:'t',у:'u',ф:'f',х:'h',ц:'ts',ч:'ch',ш:'sh',щ:'sch',ъ:'',ы:'y',ь:'',э:'e',ю:'yu',я:'ya'};
const slugify=s=>s.toLowerCase().split('').map(x=>TR[x]!=null?TR[x]:x).join('').replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'');
const title=t=>{const m=t.name.match(/«([^»]+)»/);return m?m[1]:t.name};
const days=t=>`${t.d} ${plural(t.d,'день','дня','дней')}`;
const season=t=>!t.m||t.m.length>=12?'круглый год':t.m.length===1?MF[t.m[0]-1]:`${MF[t.m[0]-1]} — ${MF[t.m[t.m.length-1]-1]}`;
const cap=s=>s.replace(/(^|[.!?]\s+)([а-яёa-z])/g,(a,b,x)=>b+x.toUpperCase());

/* подборки: вид отдыха и регион (адрес, заголовок, вступление) */
const TYPE={hike:['peshie-tury','Пешие туры и треккинг по Кавказу','Пешие маршруты к горным озёрам, водопадам и ледникам Кавказа — с гидом, в спокойном темпе, с ночёвкой в гостинице. Есть простые программы для новичков и маршруты посложнее.'],
 bus:['ekskursionnye-tury','Экскурсионные туры по Кавказу','Главные места Кавказа без долгой ходьбы: каньоны, древние башни, горные озёра и курорты Кавминвод. Транспорт, гид и проживание включены.'],
 horse:['konnye-tury','Конные туры на Кавказе','Прогулки верхом по горным тропам Карачаево-Черкесии. Подходят даже тем, кто впервые садится в седло: инструктор научит и будет рядом.'],
 ski:['gornolyzhnye-tury','Горнолыжные туры в Домбай и Архыз','Горные лыжи и сноуборд на курортах Домбай и Архыз. Дорога на автобусе из Москвы, проживание у склонов.'],
 rest:['retrity-i-otdyh','Ретриты и отдых в горах Кавказа','Спокойный отдых: тишина гор, минеральные источники, жизнь кавказского аула. Без спешки и без лишней нагрузки.']};
const REGN={kbr:['kabardino-balkariya','Туры в Кабардино-Балкарию и Приэльбрусье','Приэльбрусье, Чегет, ущелья и водопады Кабардино-Балкарии — у подножия Эльбруса, самой высокой горы России.'],
 kchr:['karachaevo-cherkesiya','Туры в Карачаево-Черкесию: Домбай, Архыз, Теберда','Домбай, Архыз и Тебердинский заповедник: горные озёра, водопады, конные тропы и горнолыжные склоны Карачаево-Черкесии.'],
 dag:['dagestan','Туры в Дагестан','Сулакский каньон, древние аулы, бархан Сарыкум и горные дороги Дагестана — с местными гидами.'],
 oset:['severnaya-osetiya','Туры в Северную Осетию, Чечню и Ингушетию','Даргавс, Дигория, боевые башни и горные озёра Осетии, Чечни и Ингушетии.'],
 kmv:['kavminvody','Туры на Кавказские Минеральные Воды','Пятигорск, Кисловодск, Железноводск и скалистые горы вокруг — курорты Кавминвод с прогулками и экскурсиями.']};
const TYPEK={hike:'Пеший тур',bus:'Экскурсионный тур',horse:'Конный тур',ski:'Горнолыжный тур',rest:'Отдых'};

T.forEach(t=>{t.slug=slugify(title(t).split(':')[0]);t.I=INFO[t.id]||{};});
const dup=T.map(t=>t.slug).filter((s,i,a)=>a.indexOf(s)!==i);if(dup.length)throw 'одинаковые адреса: '+dup;

/* отзывы с основного сайта (Отзовик) — привязываем к туру по названию в подписи */
const REV=[];{const h=fs.readFileSync(ROOT+'/simple.html','utf8');const re=/<article class="rvw"[^>]*>.*?<p>«(.*?)»<\/p><footer><b>(.*?)<\/b><span>(.*?)<\/span><a href="(.*?)"/g;let m;
 while(m=re.exec(h))REV.push({text:m[1],who:m[2],what:m[3],url:m[4]});}
const revOf=t=>REV.filter(r=>r.what.includes('«'+title(t)+'»'));

/* ——— общий каркас страницы ——— */
const CSS='seo.css?v='+require('crypto').createHash('md5').update(fs.readFileSync(ROOT+'/tours/seo.css')).digest('hex').slice(0,8);
const ORG={'@type':'TravelAgency','@id':BASE+'/#org',name:'МАГТУР',legalName:'ООО «МАГТУР»',url:BASE+'/',logo:BASE+'/icon.png',telephone:'+7 905 492-88-41',email:'cool.magtour@yandex.ru',
 address:{'@type':'PostalAddress',addressRegion:'Карачаево-Черкесская Республика',addressCountry:'RU'},sameAs:['https://t.me/MAGTOURsales'],foundingDate:'2013'};
function page({rel,url,ttl,desc,img,h1,body,ld,crumbs}){
 const up='../'.repeat(rel),canon=BASE+'/'+url;
 const bc={'@type':'BreadcrumbList',itemListElement:crumbs.map((x,i)=>({'@type':'ListItem',position:i+1,name:x[0],item:BASE+'/'+x[1]}))};
 return `<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>${esc(ttl)}</title>
<meta name="description" content="${esc(desc)}">
<meta name="robots" content="${INDEX?'index,follow,max-image-preview:large':'noindex,nofollow'}">
<link rel="canonical" href="${canon}">
<meta property="og:type" content="website"><meta property="og:site_name" content="МАГТУР"><meta property="og:locale" content="ru_RU">
<meta property="og:title" content="${esc(h1)}"><meta property="og:description" content="${esc(desc)}">
<meta property="og:url" content="${canon}"><meta property="og:image" content="${BASE}/${img}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="${up}favicon.png" type="image/png"><link rel="apple-touch-icon" href="${up}icon.png">
<link rel="preload" href="${up}fonts/Onest-400-cyrillic.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="${up}fonts/fonts.css"><link rel="stylesheet" href="${up}tours/${CSS}">
<script type="application/ld+json">${JSON.stringify({'@context':'https://schema.org','@graph':[ORG,bc,...ld]}).replace(/</g,'\\u003c')}</script>
</head>
<body>
<header class="top"><a class="logo" href="${up}index.html">МАГТУР</a><span class="tag">Авторские туры по Кавказу · с 2013</span><a class="tg" href="https://t.me/MAGTOURsales" rel="noopener">Написать</a></header>
<nav class="crumbs" aria-label="Навигация">${crumbs.map((x,i)=>i<crumbs.length-1?`<a href="${up}${x[1]}">${esc(x[0])}</a><i>›</i>`:`<span>${esc(x[0])}</span>`).join('')}</nav>
<main>
${body(up)}
</main>
<footer class="ft">
 <nav class="ft-n"><b>Виды туров</b>${Object.entries(TYPE).filter(([k])=>T.some(t=>t.type===k)).map(([k,v])=>`<a href="${up}tours/${v[0]}/">${esc(v[1].replace(/ (по Кавказу|на Кавказе|в горах Кавказа)$/,''))}</a>`).join('')}</nav>
 <nav class="ft-n"><b>Регионы</b>${Object.entries(REGN).map(([k,v])=>`<a href="${up}tours/${v[0]}/">${esc(v[1].replace(/^Туры (в|на) /,'').replace(/^Кавказские/,'Кавказские'))}</a>`).join('')}</nav>
 <div class="ft-c"><b>МАГТУР</b><a href="tel:+79054928841">+7 905 492-88-41</a><a href="https://t.me/MAGTOURsales" rel="noopener">Telegram @MAGTOURsales</a><a href="mailto:cool.magtour@yandex.ru">cool.magtour@yandex.ru</a>
 <small>ООО «МАГТУР» · ИНН 0919004040 · ОГРН 1130919000332 · реестр туроператоров РТО В031-00161-77/02027409</small></div>
</footer>
</body>
</html>
`}
const card=(t,up)=>`<a class="card" href="${up}tours/${t.slug}/"><img src="${up}${t.img}" alt="${esc(t.name)}" loading="lazy" decoding="async" width="600" height="448"><span class="c-b"><small>${esc(TYPEK[t.type])} · ${esc(t.reg)}</small><b>${esc(title(t))}</b><span class="c-f"><em>${days(t)} · ${season(t)}</em>${t.price?`<strong>от ${rub(t.price)}</strong>`:''}</span></span></a>`;
const goMain=(t,up,txt)=>`<a class="go" href="${up}index.html${t?'?tour='+t.id:''}">${txt}<span aria-hidden="true">→</span></a>`;

const out=(rel,html)=>{const f=path.join(ROOT,rel);fs.mkdirSync(path.dirname(f),{recursive:true});fs.writeFileSync(f,html)};
const urls=[];

/* ——— страница тура ——— */
for(const t of T){
 const I=t.I,D=DET[t.id]||{},P=PROG[t.id]||[],G=(GAL[t.id]||[]).slice(0,6),rv=revOf(t),url=`tours/${t.slug}/`;
 const route=(I.r||'').split('➔').map(s=>s.trim()).filter(Boolean);
 const near=T.filter(x=>x!==t&&(x.type===t.type||x.rg.some(r=>t.rg.includes(r)))).sort((a,b)=>(b.type===t.type)-(a.type===t.type)).slice(0,3);
 const where=t.reg;
 const ttl=`${title(t)} — ${TYPEK[t.type].toLowerCase()}, ${where}, ${days(t)} ${YEAR} | МАГТУР`;
 const desc=((I.d||'')+'').replace(/\s+/g,' ').slice(0,1000);
 const d160=(`${TYPEK[t.type]} «${title(t)}»: ${where}, ${days(t)}, ${season(t)}.${t.price?` От ${rub(t.price).replace(/\u00a0/g,' ')}.`:''} `+desc).slice(0,200).replace(/\s+\S*$/,'')+'…';
 const months=t.m&&t.m.length<12?t.m.map(m=>MP[m-1]):null;
 const faq=[
  [`Сколько стоит тур «${title(t)}»?`, t.price?`Стоимость — от ${rub(t.price)} за человека${t.old&&t.old>t.price?` (обычная цена ${rub(t.old)})`:''}. Что входит в цену — смотрите список выше.`:'Стоимость уточняйте у менеджера МАГТУР.'],
  [`Когда можно поехать?`, months?`Тур проходит в ${months.length>1?months.slice(0,-1).join(', ')+' и '+months[months.length-1]:months[0]}. Точные даты заездов ${YEAR} года — на сайте МАГТУР или у менеджера.`:`Круглый год, в удобные вам даты.`],
  [`Насколько это сложно?`, I.s?`Сложность ${I.s} из 10${c.DIFF[t.diff]?`, нагрузка ${c.DIFF[t.diff]}`:''}. Возраст — от ${I.a||t.age} лет.`:`Нагрузка — ${c.DIFF[t.diff]||'для всех'}. Возраст — от ${I.a||t.age} лет.`],
  ...(I.g?[[`Сколько человек в группе?`,`До ${I.g} ${plural(I.g,'человека','человек','человек')}. С группой едет гид МАГТУР.`]]:[])];
 const trip={'@type':'TouristTrip','@id':BASE+'/'+url+'#trip',name:t.name,description:desc||d160,image:[BASE+'/'+t.img,...G.map(g=>BASE+'/img/gal/'+g)],
  touristType:TYPEK[t.type],provider:{'@id':BASE+'/#org'},url:BASE+'/'+url,
  ...(route.length?{itinerary:{'@type':'ItemList',numberOfItems:route.length,itemListElement:route.map((r,i)=>({'@type':'ListItem',position:i+1,item:{'@type':'Place',name:r}}))}}:{}),
  ...(t.price?{offers:{'@type':'Offer',price:t.price,priceCurrency:'RUB',availability:'https://schema.org/InStock',url:BASE+'/'+url,seller:{'@id':BASE+'/#org'}}}:{})};
 const faqLd={'@type':'FAQPage',mainEntity:faq.map(([q,a])=>({'@type':'Question',name:q,acceptedAnswer:{'@type':'Answer',text:a.replace(/\u00a0/g,' ')}}))};
 const li=a=>`<ul>${a.map(x=>`<li>${esc(x)}</li>`).join('')}</ul>`;
 out(url+'index.html',page({rel:2,url,ttl,desc:d160,img:t.img,h1:t.name,ld:[trip,faqLd],
  crumbs:[['МАГТУР','index.html'],['Туры','tours/'],[TYPE[t.type][1].replace(/ (по Кавказу|на Кавказе|в горах Кавказа|в Домбай и Архыз)$/,''),`tours/${TYPE[t.type][0]}/`],[title(t),url]],
  body:up=>`<article class="tour">
<section class="hero"><img src="${up}${t.img}" alt="${esc(t.name)} — ${esc(where)}" width="1200" height="896" fetchpriority="high">
 <div class="h-t"><small>${esc(TYPEK[t.type])} · ${esc(where)}</small><h1>${esc(t.name)}</h1>
 <p class="facts"><span>${days(t)}${t.n?` / ${t.n} ${plural(t.n,'ночь','ночи','ночей')}`:''}</span><span>${season(t)}</span><span>от ${I.a||t.age} лет</span>${I.g?`<span>группа до ${I.g}</span>`:''}${I.s?`<span>сложность ${I.s}/10</span>`:''}</p>
 ${t.price?`<p class="price">от <b>${rub(t.price)}</b>${t.old&&t.old>t.price?` <s>${rub(t.old)}</s>`:''} <small>за человека</small></p>`:''}
 ${goMain(t,up,'Смотреть тур на сайте МАГТУР')}</div></section>
${desc?`<section class="lead"><p>${esc(desc)}</p>${I.n?`<p class="note">${esc(I.n)}</p>`:''}</section>`:''}
${route.length?`<section><h2>Маршрут</h2><ol class="route">${route.map(r=>`<li>${esc(r)}</li>`).join('')}</ol></section>`:''}
${P.length?`<section><h2>Программа тура по дням</h2><div class="days">${P.map(d=>`<div class="day"><h3><em>${esc(d[0])}</em> ${esc(cap(d[1]))}</h3><p>${esc(d[2]).replace(/\n/g,'<br>')}</p></div>`).join('')}</div></section>`:''}
${G.length?`<section><h2>Фото с маршрута</h2><div class="gal">${G.map((g,i)=>`<img src="${up}img/gal/${g}" alt="${esc(title(t))} — фото ${i+1}" loading="lazy" decoding="async" width="900" height="672">`).join('')}</div></section>`:''}
${D.inc||D.exc?`<section class="incl">${D.inc?`<div><h2>Входит в стоимость</h2>${li(D.inc)}</div>`:''}${D.exc?`<div><h2>Не входит</h2>${li(D.exc)}</div>`:''}${D.extra?`<div><h2>Доплаты по желанию</h2>${li(D.extra)}</div>`:''}${D.bring?`<div><h2>Что взять с собой</h2>${li(D.bring)}</div>`:''}</section>`:''}
${rv.length?`<section><h2>Отзывы туристов</h2>${rv.map(r=>`<blockquote class="rv"><p>«${esc(r.text)}»</p><footer>${esc(r.who)} · ${esc(r.what)} · <a href="${esc(r.url)}" rel="noopener nofollow">Отзовик</a></footer></blockquote>`).join('')}</section>`:''}
<section class="faq"><h2>Частые вопросы</h2>${faq.map(([q,a])=>`<details><summary>${esc(q)}</summary><p>${esc(a)}</p></details>`).join('')}</section>
<section class="cta"><h2>Хотите в этот тур?</h2><p>Выберите даты и оставьте заявку на сайте — или напишите менеджеру, он ответит на вопросы.</p>
 ${goMain(t,up,'Выбрать даты и записаться')}<a class="go2" href="https://t.me/MAGTOURsales" rel="noopener">Написать в Telegram</a><a class="go2" href="tel:+79054928841">+7 905 492-88-41</a></section>
${near.length?`<section><h2>Похожие туры</h2><div class="cards">${near.map(x=>card(x,up)).join('')}</div></section>`:''}
</article>`}));
 urls.push([url,0.8]);
}

/* ——— подборки ——— */
function list(url,h1,intro,L,crumbs,ttl){
 out(url+'index.html',page({rel:url.split('/').filter(Boolean).length,url,ttl,desc:(intro+` ${L.length} ${plural(L.length,'программа','программы','программ')} на ${YEAR} год — цены, даты и маршруты.`).slice(0,200),img:L[0].img,h1,crumbs,
  ld:[{'@type':'ItemList',name:h1,numberOfItems:L.length,itemListElement:L.map((t,i)=>({'@type':'ListItem',position:i+1,url:BASE+'/tours/'+t.slug+'/',name:t.name}))}],
  body:up=>`<section class="lst"><h1>${esc(h1)}</h1><p class="lead1">${esc(intro)}</p>
<div class="cards">${L.map(t=>card(t,up)).join('')}</div>
<p class="more">${goMain(null,up,'Открыть сайт МАГТУР')}</p></section>`}));
 urls.push([url,0.7]);
}
list('tours/',`Авторские туры по Кавказу ${YEAR}`,'МАГТУР с 2013 года возит людей в горы Кавказа: пешие маршруты, экскурсии, конные и горнолыжные туры, ретриты. Небольшие группы, свои гиды, проживание и трансфер включены.',T,[['МАГТУР','index.html'],['Туры','tours/']],`Туры по Кавказу ${YEAR} — авторские туры от МАГТУР, цены и программы`);
for(const [k,v] of Object.entries(TYPE)){const L=T.filter(t=>t.type===k);if(L.length)list(`tours/${v[0]}/`,`${v[1]} ${YEAR}`,v[2],L,[['МАГТУР','index.html'],['Туры','tours/'],[v[1],`tours/${v[0]}/`]],`${v[1]} ${YEAR} — цены и программы | МАГТУР`)}
for(const [k,v] of Object.entries(REGN)){const L=T.filter(t=>t.rg.includes(k));if(L.length)list(`tours/${v[0]}/`,`${v[1]} ${YEAR}`,v[2],L,[['МАГТУР','index.html'],['Туры','tours/'],[v[1],`tours/${v[0]}/`]],`${v[1]} ${YEAR} — цены и программы | МАГТУР`)}

/* ——— карта сайта и правила для роботов ——— */
fs.writeFileSync(ROOT+'/sitemap.xml',`<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
<url><loc>${BASE}/</loc><lastmod>${TODAY}</lastmod><priority>1.0</priority></url>
${urls.map(([u,p])=>`<url><loc>${BASE}/${u}</loc><lastmod>${TODAY}</lastmod><priority>${p}</priority></url>`).join('\n')}
</urlset>
`);
fs.writeFileSync(ROOT+'/robots.txt',INDEX?`User-agent: *\nAllow: /\nDisallow: /tools/\nDisallow: /tests/\n\nSitemap: ${BASE}/sitemap.xml\n`:`# демо-версия: поисковикам закрыто. На своём домене: node tools/seo.js --base https://адрес --index\nUser-agent: *\nDisallow: /\n`);
console.log(`готово: ${urls.length} страниц, адрес ${BASE}, ${INDEX?'ОТКРЫТО для поиска':'закрыто для поиска (демо)'}`);
