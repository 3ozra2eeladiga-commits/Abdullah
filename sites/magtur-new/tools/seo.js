/* МАГТУР — страницы для поисковиков (Яндекс, Google).
   Собирает из js/data.js и js/programs.js обычные HTML-страницы, которые поисковик читает сразу, без скриптов:
   tours/ — каталог; tours/<тур>/ — страница каждого тура; tours/<вид>/ и tours/<регион>/ — подборки; sitemap.xml, robots.txt.
   Каждая страница — это сам сайт МАГТУР (копия simple.html): после «Войти» сразу открывается этот тур / раздел.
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

/* ——— каждая страница = сам сайт МАГТУР (копия simple.html) ———
   Человек из поиска видит наше дерево, жмёт «Войти» — и сразу открывается карточка тура (или нужный раздел).
   Текст для поисковика лежит в той же карточке/окне, которое человек и так увидит: ничего не прячем и не подменяем. */
const TPL=fs.readFileSync(ROOT+'/simple.html','utf8');
const ORG={'@type':'TravelAgency','@id':BASE+'/#org',name:'МАГТУР',legalName:'ООО «МАГТУР»',url:BASE+'/',logo:BASE+'/icon.png',telephone:'+7 905 492-88-41',email:'cool.magtour@yandex.ru',
 address:{'@type':'PostalAddress',addressRegion:'Карачаево-Черкесская Республика',addressCountry:'RU'},sameAs:['https://t.me/MAGTOURsales'],foundingDate:'2013'};
const must=(h,x)=>{if(!h.includes(x))throw 'в simple.html не найдено: '+x;return x};
function page({url,ttl,desc,img,h1,ld,crumbs,md,pre,open}){
 const canon=BASE+'/'+url,up='../'.repeat(url.split('/').filter(Boolean).length);
 const bc={'@type':'BreadcrumbList',itemListElement:crumbs.map((x,i)=>({'@type':'ListItem',position:i+1,name:x[0],item:BASE+'/'+x[1]}))};
 let h=TPL.replace(/<meta name="description"[^>]*>\n?/,"");
 h=h.replace(must(h,'<meta charset="utf-8">'),`<meta charset="utf-8">\n<base href="${up}">`);
 h=h.replace(/<title>[^<]*<\/title>/,`<title>${esc(ttl)}</title>`);
 h=h.replace(/<meta name="robots"[^>]*>(\n<meta name="description"[^>]*>)?/,`<meta name="robots" content="${INDEX?'index,follow,max-image-preview:large':'noindex,nofollow'}">
<meta name="description" content="${esc(desc)}">
<link rel="canonical" href="${canon}">
<meta property="og:type" content="website"><meta property="og:site_name" content="МАГТУР"><meta property="og:locale" content="ru_RU">
<meta property="og:title" content="${esc(h1)}"><meta property="og:description" content="${esc(desc)}">
<meta property="og:url" content="${canon}"><meta property="og:image" content="${BASE}/${img}"><meta name="twitter:card" content="summary_large_image">`);
 h=h.replace(must(h,'</head>'),`<script type="application/ld+json">${JSON.stringify({'@context':'https://schema.org','@graph':[ORG,bc,...ld]}).replace(/</g,'\\u003c')}</script>\n<script>${open}</script>\n</head>`);
 if(md)h=h.replace(must(h,'<div id="mdIn"></div>'),`<div id="mdIn">${md}</div>`);
 if(pre)h=h.replace(must(h,'</body>'),`<section id="seoPre" hidden>${pre}</section>\n</body>`);
 return h}
const li=a=>`<ul>${a.map(x=>`<li>${esc(x)}</li>`).join('')}</ul>`;
const tLink=t=>`<li><a href="tours/${t.slug}/">${esc(t.name)}</a> — ${esc(t.reg)}, ${days(t)}, ${season(t)}${t.price?`, от ${rub(t.price)}`:''}.${t.I.d?' '+esc(t.I.d):''}</li>`;

const out=(rel,html)=>{const f=path.join(ROOT,rel);fs.mkdirSync(path.dirname(f),{recursive:true});fs.writeFileSync(f,html)};
const urls=[];

/* ——— страница тура ——— */
for(const t of T){
 const I=t.I,D=DET[t.id]||{},P=PROG[t.id]||[],G=(GAL[t.id]||[]).slice(0,6),rv=revOf(t),url=`tours/${t.slug}/`;
 const route=(I.r||'').split('➔').map(s=>s.trim()).filter(Boolean),where=t.reg;
 const near=T.filter(x=>x!==t&&(x.type===t.type||x.rg.some(r=>t.rg.includes(r)))).sort((a,b)=>(b.type===t.type)-(a.type===t.type)).slice(0,3);
 const ttl=`${title(t)} — ${TYPEK[t.type].toLowerCase()}, ${where}, ${days(t)} ${YEAR} | МАГТУР`;
 const desc=String(I.d||'').replace(/\s+/g,' ');
 const d160=(`${TYPEK[t.type]} «${title(t)}»: ${where}, ${days(t)}, ${season(t)}.${t.price?` От ${rub(t.price).replace(/\u00a0/g,' ')}.`:''} `+desc).slice(0,200).replace(/\s+\S*$/,'')+'…';
 const months=t.m&&t.m.length<12?t.m.map(m=>MP[m-1]):null;
 const faq=[
  [`Сколько стоит тур «${title(t)}»?`, t.price?`Стоимость — от ${rub(t.price)} за человека${t.old&&t.old>t.price?` (обычная цена ${rub(t.old)})`:''}.`:'Стоимость уточняйте у менеджера МАГТУР.'],
  [`Когда можно поехать?`, months?`Тур проходит в ${months.length>1?months.slice(0,-1).join(', ')+' и '+months[months.length-1]:months[0]}. Точные даты заездов ${YEAR} года — у менеджера МАГТУР.`:`Круглый год, в удобные вам даты.`],
  [`Насколько это сложно?`, I.s?`Сложность ${I.s} из 10${c.DIFF[t.diff]?`, нагрузка ${c.DIFF[t.diff]}`:''}. Возраст — от ${I.a||t.age} лет.`:`Нагрузка — ${c.DIFF[t.diff]||'для всех'}. Возраст — от ${I.a||t.age} лет.`],
  ...(I.g?[[`Сколько человек в группе?`,`До ${I.g} ${plural(I.g,'человека','человек','человек')}. С группой едет гид МАГТУР.`]]:[])];
 const trip={'@type':'TouristTrip','@id':BASE+'/'+url+'#trip',name:t.name,description:desc||d160,image:[BASE+'/'+t.img,...G.map(g=>BASE+'/img/gal/'+g)],
  touristType:TYPEK[t.type],provider:{'@id':BASE+'/#org'},url:BASE+'/'+url,
  ...(route.length?{itinerary:{'@type':'ItemList',numberOfItems:route.length,itemListElement:route.map((r,i)=>({'@type':'ListItem',position:i+1,item:{'@type':'Place',name:r}}))}}:{}),
  ...(t.price?{offers:{'@type':'Offer',price:t.price,priceCurrency:'RUB',availability:'https://schema.org/InStock',url:BASE+'/'+url,seller:{'@id':BASE+'/#org'}}}:{})};
 const faqLd={'@type':'FAQPage',mainEntity:faq.map(([q,a])=>({'@type':'Question',name:q,acceptedAnswer:{'@type':'Answer',text:a.replace(/\u00a0/g,' ')}}))};
 /* текст карточки тура — то же, что человек видит в карточке после «Войти» (её потом заменяет красивая версия) */
 const md=`<article class="seo-tour"><img src="${t.img}" alt="${esc(t.name)} — ${esc(where)}"><h1>${esc(t.name)}</h1>
<p>${esc(TYPEK[t.type])} · ${esc(where)} · ${days(t)}${t.n?` / ${t.n} ${plural(t.n,'ночь','ночи','ночей')}`:''} · ${season(t)} · от ${I.a||t.age} лет${I.g?` · группа до ${I.g}`:''}${t.price?` · от ${rub(t.price)}`:''}</p>
${desc?`<p>${esc(desc)}</p>`:''}${I.n?`<p>${esc(I.n)}</p>`:''}
${route.length?`<h2>Маршрут</h2><p>${route.map(esc).join(' → ')}</p>`:''}
${P.length?`<h2>Программа тура по дням</h2>${P.map(d=>`<h3>${esc(d[0])}: ${esc(cap(d[1]))}</h3><p>${esc(d[2]).replace(/\n/g,'<br>')}</p>`).join('')}`:''}
${D.inc?`<h2>Входит в стоимость</h2>${li(D.inc)}`:''}${D.exc?`<h2>Не входит</h2>${li(D.exc)}`:''}${D.extra?`<h2>Доплаты</h2>${li(D.extra)}`:''}${D.bring?`<h2>Что взять с собой</h2>${li(D.bring)}`:''}
${rv.length?`<h2>Отзывы</h2>${rv.map(r=>`<blockquote>«${esc(r.text)}» — ${esc(r.who)}, ${esc(r.what)}</blockquote>`).join('')}`:''}
<h2>Частые вопросы</h2>${faq.map(([q,a])=>`<h3>${esc(q)}</h3><p>${esc(a)}</p>`).join('')}
${near.length?`<h2>Похожие туры</h2><ul>${near.map(tLink).join('')}</ul>`:''}</article>`;
 out(url+'index.html',page({url,ttl,desc:d160,img:t.img,h1:t.name,ld:[trip,faqLd],md,open:`window.OPEN_TOUR=${t.id}`,
  crumbs:[['МАГТУР',''],['Туры','tours/'],[TYPE[t.type][1].replace(/ (по Кавказу|на Кавказе|в горах Кавказа|в Домбай и Архыз)$/,''),`tours/${TYPE[t.type][0]}/`],[title(t),url]]}));
 urls.push([url,0.8]);
}

/* ——— подборки: сайт сразу открывает окно «Выбрать тур» на нужном разделе ——— */
function list(url,h1,intro,L,crumbs,ttl,sec,sf){
 out(url+'index.html',page({url,ttl,desc:(intro+` ${L.length} ${plural(L.length,'программа','программы','программ')} на ${YEAR} год — цены, даты и маршруты.`).slice(0,200),img:L[0].img,h1,crumbs,open:`window.SP_OPEN=${JSON.stringify(sec)}${sf?';window.SP_F='+JSON.stringify(sf):''}`,
  ld:[{'@type':'ItemList',name:h1,numberOfItems:L.length,itemListElement:L.map((t,i)=>({'@type':'ListItem',position:i+1,url:BASE+'/tours/'+t.slug+'/',name:t.name}))}],
  pre:`<h1>${esc(h1)}</h1><p>${esc(intro)}</p><ul>${L.map(tLink).join('')}</ul>`}));
 urls.push([url,0.7]);
}
list('tours/',`Авторские туры по Кавказу ${YEAR}`,'МАГТУР с 2013 года возит людей в горы Кавказа: пешие маршруты, экскурсии, конные и горнолыжные туры, ретриты. Небольшие группы, свои гиды, проживание и трансфер включены.',T,[['МАГТУР',''],['Туры','tours/']],`Туры по Кавказу ${YEAR} — авторские туры от МАГТУР, цены и программы`,'menu');
for(const [k,v] of Object.entries(TYPE)){const L=T.filter(t=>t.type===k);if(L.length)list(`tours/${v[0]}/`,`${v[1]} ${YEAR}`,v[2],L,[['МАГТУР',''],['Туры','tours/'],[v[1],`tours/${v[0]}/`]],`${v[1]} ${YEAR} — цены и программы | МАГТУР`,'t:'+k)}
for(const [k,v] of Object.entries(REGN)){const L=T.filter(t=>t.rg.includes(k));if(L.length)list(`tours/${v[0]}/`,`${v[1]} ${YEAR}`,v[2],L,[['МАГТУР',''],['Туры','tours/'],[v[1],`tours/${v[0]}/`]],`${v[1]} ${YEAR} — цены и программы | МАГТУР`,'all:')}

/* курорты и сценарии (из анкеты Умара, FOR в data.js) — только где есть хотя бы 2 тура */
const FO=t=>(c.FOR&&c.FOR[t.id])||{w:[],p:[],j:''};
const PLACES=[['Архыз','arhyz','Туры в Архыз','Архыз: Софийские озёра, долина Дукки, обсерватория и горнолыжный курорт. Пешие, экскурсионные и горнолыжные туры с гидом.'],
 ['Домбай','dombay','Туры в Домбай','Домбай и Тебердинский заповедник: ледники, водопады, канатные дороги и горнолыжные склоны.'],
 ['Эльбрус','elbrus','Туры на Эльбрус и в Приэльбрусье','Приэльбрусье: Чегет, Приют 11, водопады и озёра у подножия самой высокой горы России.']];
for(const [p,slug,h,intro] of PLACES){const L=T.filter(t=>FO(t).p.includes(p));if(L.length>=2)list(`tours/${slug}/`,`${h} ${YEAR}`,intro,L,[['МАГТУР',''],['Туры','tours/'],[h,`tours/${slug}/`]],`${h} ${YEAR} — цены и программы | МАГТУР`,'all:',{p})}
const SCEN=[['fam','semeynye-tury','Семейные туры на Кавказ','Туры, в которые можно поехать с детьми: понятная нагрузка, гостиницы с удобствами, гид рядом. Минимальный возраст указан у каждого тура.'],
 ['corp','korporativnye-tury','Корпоративные туры на Кавказ','Горы для команды: пешие маршруты, экскурсии и конные прогулки для групп от 6 человек. Программу соберём под ваши даты и задачи.'],
 ['school','shkolnye-tury','Туры для школьников на Кавказ','Экскурсионные программы для школьных групп: главные места Кавказа без сложных подъёмов, с гидом и трансфером.']];
for(const [w,slug,h,intro] of SCEN){const L=T.filter(t=>FO(t).w.includes(w));if(L.length>=2)list(`tours/${slug}/`,`${h} ${YEAR}`,intro,L,[['МАГТУР',''],['Туры','tours/'],[h,`tours/${slug}/`]],`${h} ${YEAR} — цены и программы | МАГТУР`,'all:',{w})}

/* главная: открыть/закрыть для поиска вместе со всеми */
for(const f of ['simple.html','index.html']){const p=ROOT+'/'+f;if(fs.existsSync(p))fs.writeFileSync(p,fs.readFileSync(p,'utf8').replace(/<meta name="robots" content="[^"]*">/,`<meta name="robots" content="${INDEX?'index,follow,max-image-preview:large':'noindex,nofollow'}">`))}

/* ——— карта сайта и правила для роботов ——— */
fs.writeFileSync(ROOT+'/sitemap.xml',`<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
<url><loc>${BASE}/</loc><lastmod>${TODAY}</lastmod><priority>1.0</priority></url>
${urls.map(([u,p])=>`<url><loc>${BASE}/${u}</loc><lastmod>${TODAY}</lastmod><priority>${p}</priority></url>`).join('\n')}
</urlset>
`);
fs.writeFileSync(ROOT+'/robots.txt',INDEX?`User-agent: *\nAllow: /\nDisallow: /tools/\nDisallow: /tests/\n\nSitemap: ${BASE}/sitemap.xml\n`:`# демо-версия: поисковикам закрыто. На своём домене: node tools/seo.js --base https://адрес --index\nUser-agent: *\nDisallow: /\n`);
console.log(`готово: ${urls.length} страниц, адрес ${BASE}, ${INDEX?'ОТКРЫТО для поиска':'закрыто для поиска (демо)'}`);
