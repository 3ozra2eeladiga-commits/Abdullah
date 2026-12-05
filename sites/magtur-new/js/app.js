/* живые картинки в шапке раздела (видео по кругу): раздел → [файл в gear/, описание] */
const STILL={'all:':['all_loop2','Все наши звери в туристическом лагере: белка, козлёнок, лисы, сурки'],'r:kbr':['elbrus_loop4','Сурки на смотровой у Эльбруса: один кутается в плед, другой смотрит в бинокль, малыш катается в снегу'],'t:ski':['ski_loop4','Белка на скамейке с лыжами и кофе'],'t:horse':['horse_loop4','Козлёнок жуёт сено у коновязи с седлом'],'t:hike':['hike_loop4','Лиса с лисятами у рюкзаков под указателем маршрутов'],'t:bus':['exc_loop','Козлята-туры у старой «буханки» с чемоданами и табасаранским ковром'],'t:rest':['rest_loop','Медвежонок с книгой качается в гамаке, рядом ёжик у яблок']};
/* цена тура: 88 000 ₽ */
const rub=n=>n.toLocaleString('ru-RU').replace(/\s/g,'\u00a0')+'\u00a0₽';
/* --vh = 1% ВИДИМОЙ высоты экрана (без панелей браузера) — для окон на телефоне */
(function(){const f=()=>document.documentElement.style.setProperty('--vh',(window.visualViewport?visualViewport.height:innerHeight)/100+'px');f();addEventListener('resize',f);window.visualViewport&&visualViewport.addEventListener('resize',f)})();
/* МАГТУР — логика страницы. Каждый раздел начинается с комментария-заголовка.
   Порядок: счётчики → вещи и списки → гиды → свечение/тексты → кольца → заставка и звук → пара-подсказки → новогоднее → отзывы → заявка → форма. */
const NOW=new Date().getFullYear();document.querySelectorAll('.yrs').forEach(e=>e.textContent=NOW-2013);
document.querySelectorAll('.gi').forEach(b=>{b.querySelector('em').textContent=b.dataset.c==='wear:'?'4 сезона':pick(b.dataset.c).length});
let openC='';
const MQ=matchMedia('(max-width:760px)'),SEGS=[...document.querySelectorAll('.seg')];
function placeGuides(){const m=MQ.matches,to=m?SEGS[4]:SEGS[2];
 ['.gi[data-c="wear:"]','.gi[data-c="t:rest"]'].forEach(q=>{const e=document.querySelector(q);to.insertBefore(e,to.querySelector('.panel'))})}
placeGuides();MQ.addEventListener('change',()=>{placeGuides();hang()});
function side(p,b){const sr=b.closest('.seg').getBoundingClientRect(),r=b.getBoundingClientRect(),right=(r.left+r.width/2-sr.left)/sr.width>.5;p.classList.toggle('L',right);p.classList.toggle('R',!right);const t=Math.max(2,Math.min(60,(r.top-sr.top)/sr.height*100-8));p.style.top=t+'%'}
function closeAll(){openC='';document.querySelectorAll('.panel video').forEach(v=>{try{v.pause()}catch(e){}});document.querySelectorAll('.panel.bigp').forEach(x=>x.classList.remove('bigp'));document.querySelectorAll('.gdb,.gm').forEach(x=>x.classList.remove('on'));document.querySelectorAll('.panel').forEach(p=>{p.classList.remove('on');p.innerHTML=''});document.querySelectorAll('.gi').forEach(x=>x.classList.remove('on'));document.body.classList.remove('gear-on')}
document.querySelectorAll('.seg .gi').forEach(b=>b.addEventListener('click',()=>{
  if(openC===b.dataset.c){closeAll();return}closeAll();openC=b.dataset.c;b.classList.add('on');document.body.classList.add('gear-on');
  const p=b.closest('.seg').querySelector('.panel'),L=pick(openC),nm=b.querySelector('img').alt;side(p,b);
  if(openC==='wear:'){p.innerHTML=wearHTML();p.classList.add('bigp');p.classList.add('on');return}
  const k=openC,CX=CATX[k]||CATX['all:'];
  const FI=['t:hike','r:kbr','t:horse','t:ski','t:bus','t:rest','all:'].indexOf(k),fv=(FI<0?0:FI)%3+1,fm=FI%2?' m':'';
  p.innerHTML=`<div class="ch">${STILL[k]?`<div class="ch-still"><video autoplay muted loop playsinline preload="auto" poster="gear/${STILL[k][0]}.webp" aria-label="${STILL[k][1]}"><source src="gear/${STILL[k][0]}.mp4" type="video/mp4"><source src="gear/${STILL[k][0]}.webm" type="video/webm"></video><button type="button" class="glx ch-x" aria-label="Свернуть">✕</button></div><div class="ch-cap2"><small>${L.length} ${plural(L.length,'тур','тура','туров')}</small><h3>${nm}</h3></div>`:`<div class="ch-ban"><img src="img/cat/${CX[0]}.webp" alt=""><div class="ch-cap"><small>${L.length} ${plural(L.length,'тур','тура','туров')}</small><h3>${nm}</h3></div><button type="button" class="glx ch-x" aria-label="Свернуть">✕</button></div>`}<p class="ch-p">${CX[1]}</p></div>${L.map((t,ti)=>trRow(t,ti,L.length)).join('')}<div class="tr-end" style="--k:${Math.min(L.length,8)}"><div class="tr-end-h"><img src="icon.png" alt=""><div><b>Не нашли подходящий?</b><small>МАГТУР соберёт тур под вас — под ваши даты, место, компанию и силы</small></div></div><button type="button" class="btn solid" data-act="book" data-k="${k}">Подобрать тур</button>${k!=='all:'?`<button type="button" class="tr-end-a" data-act="all">Смотреть все ${T.length} ${plural(T.length,'тур','тура','туров')} →</button>`:''}</div>`;
  p.classList.toggle('bigp',L.length<=3);useReadyVideo(p,k);p.classList.add('on')}));
document.addEventListener('click',e=>{if(e.target.closest('.glx')){closeAll();return}if(!openC)return;if(e.target.closest('.panel,.gi,.gdb,.gm,.md'))return;closeAll()});
document.addEventListener('keydown',e=>{if(e.key==='Escape')closeAll()});
const AL=new Map();
async function alpha(img){if(AL.has(img.src))return AL.get(img.src);await img.decode().catch(()=>{});const w=600,h=Math.round(img.naturalHeight*w/img.naturalWidth),c=document.createElement('canvas');c.width=w;c.height=h;const x=c.getContext('2d');x.drawImage(img,0,0,w,h);let d;try{d=x.getImageData(0,0,w,h).data}catch(e){return null}const o={w,h,d};AL.set(img.src,o);return o}

/* y of the branch (longest opaque run) in column cx of a segment image */
function branchY(img,A,cx){const r=img.getBoundingClientRect(),sc=r.width/A.w,ix=Math.round((cx-r.left)/sc);if(ix<2||ix>A.w-3)return null;
 let best=[0,0],run=0;const YM=Math.round(A.h*(+img.dataset.my||1));for(let y=0;y<YM;y++){let a=0;for(let k=-2;k<=2;k++)a+=A.d[(y*A.w+ix+k)*4+3];if(a>5*120){run++;if(run>best[0])best=[run,y]}else run=0}
 return best[0]<2?null:r.top+(best[1]-best[0]/2)*sc}
let cx0=0;
/* branch line straight from the picture: y as a fraction of the image height at a given x fraction (no screen maths) */
function branchFrac(img,A,xf){const ix=Math.round(xf*A.w);if(ix<2||ix>A.w-3)return null;const YM=Math.round(A.h*(+img.dataset.my||1));
 let best=[0,0],run=0;for(let y=0;y<YM;y++){let a=0;for(let k=-2;k<=2;k++)a+=A.d[(y*A.w+ix+k)*4+3];if(a>5*120){run++;if(run>best[0])best=[run,y]}else run=0}
 return best[0]<2?null:(best[1]-best[0]/2)/A.h}
const xfOf=(el,seg)=>{const m=MQ.matches,v=el.style.getPropertyValue(m?'--xm':'--x')||el.style.getPropertyValue('--x');return parseFloat(v)/100};
/* подпись вещи не должна вылезать за край экрана: сдвигаем её внутрь (вещь остаётся на ветке) */
function fitTags(){document.querySelectorAll('.gi .tg').forEach(t=>{t.style.translate='';const r=t.getBoundingClientRect();if(!r.width)return;const W=innerWidth,m=6;
 const d=r.right>W-m?W-m-r.right:(r.left<m?m-r.left:0);if(d)t.style.translate=Math.round(d)+'px 0'})}
addEventListener('resize',()=>setTimeout(fitTags,200));
async function hang(){for(const im of document.querySelectorAll('img.tsg'))await alpha(im);for(const g of document.querySelectorAll('.seg .gi img'))await alpha(g);
 for(const seg of document.querySelectorAll('.seg')){const img=seg.querySelector('img.tsg'),A=AL.get(img.src);if(!A)continue;
  for(const g of seg.querySelectorAll('.gi')){const im=g.querySelector('img'),B=AL.get(im.src);let ax=.5;
   if(B){let y0=-1;for(let y=0;y<B.h&&y0<0;y++)for(let x=0;x<B.w;x++)if(B.d[(y*B.w+x)*4+3]>140){y0=y;break}
    let sx=0,n=0;for(let y=y0;y<Math.min(B.h,y0+6);y++)for(let x=0;x<B.w;x++)if(B.d[(y*B.w+x)*4+3]>140){sx+=x;n++}if(n)ax=sx/n/B.w}
   g.style.setProperty('--ax',ax);const yf=branchFrac(img,A,xfOf(g,seg));if(yf!=null)g.style.setProperty('--y',(yf*100-.15)+'%');g.style.setProperty('--dl',(-((cx0++)*1.7)%6)+'s')}}
 for(const m of document.querySelectorAll('.gm')){const seg=m.closest('.seg'),img=seg.querySelector('img.tsg'),A=AL.get(img.src);if(!A)continue;
  const yf=branchFrac(img,A,xfOf(m,seg));if(yf!=null)m.style.setProperty('--y',(yf*100-.2)+'%');m.style.setProperty('--dl',(-((cx0++)*1.3)%6)+'s')}
 const hero=$('hero'),hi=hero.querySelector('img.tsg'),HA=AL.get(hi.src);
 for(const rp of hero.querySelectorAll('.sign .rp')){const r=rp.getBoundingClientRect(),y=branchY(hi,HA,r.left+r.width/2);if(y!=null)rp.style.setProperty('--rl',Math.max(16,Math.round(r.bottom-y))+'px')}}
addEventListener('load',()=>{const ci=$('cplImg');if(ci){const ld=()=>{if(window.LITE&&LITE())return;const a=new Image();a.onload=()=>{ci.src=a.src};a.src=ci.dataset.anim},g=$('inGo');if(g)g.addEventListener('click',()=>setTimeout(ld,9000),{once:true});else setTimeout(ld,6000)}hang().then(()=>{xmas();fitTags();window.__hw=innerWidth;
 /* плавность: заранее распаковать все картинки дерева и вещей, пока идёт заставка — иначе телефон делает это в момент входа и подтормаживает */
 const pics=[...document.querySelectorAll('.page img')].filter(i=>i.loading!=='lazy');
 return Promise.race([Promise.all(pics.map(i=>i.decode?i.decode().catch(()=>{}):0)),new Promise(r=>setTimeout(r,6000))])}).then(()=>{window.SITE_READY=true;window.dispatchEvent(new Event('siteready'))})});let rz;addEventListener('resize',()=>{clearTimeout(rz);rz=setTimeout(()=>hang().then(()=>{xmas();}),150)});
/* выход гида «как героя»: фото мягко приближается с бликом, число считается и вспыхивает золотом, звучит короткий тёплый аккорд (у каждого гида свой) */
function guideHero(p,i){const b=p.querySelector('.gnum b');if(b){const t=b.dataset.n,m=t.match(/^(\D*)(\d+)(\D*)$/);
  if(m&&!matchMedia('(prefers-reduced-motion: reduce)').matches){const N=+m[2],t0=performance.now(),D=1300;const f=now=>{const k=Math.min(1,(now-t0)/D),e=1-Math.pow(1-k,3);b.textContent=m[1]+Math.round(N*e)+m[3];if(k<1)requestAnimationFrame(f);else{b.textContent=t;b.classList.add('glow')}};b.textContent=m[1]+'0'+m[3];setTimeout(()=>requestAnimationFrame(f),250)}}
 const ctx=window.__actx,out=window.__amaster;if(!ctx||!out)return;try{if(ctx.state!=='running')ctx.resume();
  const t=ctx.currentTime+.05,base=[55,49,58.3,51.9][i%4];
  const o=ctx.createOscillator(),g=ctx.createGain();o.type='sine';o.frequency.setValueAtTime(base*1.6,t);o.frequency.exponentialRampToValueAtTime(base,t+.35);
  g.gain.setValueAtTime(0,t);g.gain.linearRampToValueAtTime(.16,t+.02);g.gain.exponentialRampToValueAtTime(.0008,t+1.8);o.connect(g);g.connect(out);o.start(t);o.stop(t+1.9);
  [base*2,base*3].forEach((fr,k)=>{const p2=ctx.createOscillator(),g2=ctx.createGain(),lp=ctx.createBiquadFilter();p2.type='sawtooth';p2.frequency.value=fr;lp.type='lowpass';lp.frequency.value=420;
   g2.gain.setValueAtTime(0,t);g2.gain.linearRampToValueAtTime(.018,t+.5);g2.gain.exponentialRampToValueAtTime(.0006,t+2.6);p2.connect(lp);lp.connect(g2);g2.connect(out);p2.start(t);p2.stop(t+2.7)})}catch(e){}}
const G=[['g_greb_new','Александр Гребенюк','Эксперт по маршрутам','≈200','восхождений за 30 лет','Руководит Региональным научно-спортивным центром СКФО. Проверяет каждый маршрут на безопасность.'],
 ['g_umar_new','Умар Айдинов','Основатель МАГТУР','20+','лет в туризме','Собрал команду в 2013 году и сам придумывает маршруты. Возглавляет Региональный союз туриндустрии СКФО.'],
 ['g_ush_new2','Мария Ушакова','Эксперт по маршрутам','20+','восхождений','Альпинистка и спортивный скалолаз. Отвечает за то, чтобы маршрут был по силам вашей группе.'],
 ['g_hub_new','Абдуррахман Хубиев','Гид-инструктор','5642','метра — его Эльбрус','В команде с первого дня. Инструктор по горному туризму и горным лыжам, сам стоял на вершине Эльбруса.']];
if($('gd'))$('gd').innerHTML=G.map((g,i)=>`<button type="button" class="gdb" data-g="${i}"><img src="img/${g[0]}.jpg" alt="${g[1]}" loading="lazy"><b>${g[1]}</b><small>${g[2]}</small></button>`).join('');
document.querySelectorAll('.gdb,.gm').forEach(b=>b.addEventListener('click',()=>{const i=+b.dataset.g,g=G[i],p=b.closest('.seg').querySelector('.panel');side(p,b);
  const was=b.classList.contains('on');closeAll();if(was)return;b.classList.add('on');openC='g'+i;
  p.innerHTML=`<img class="pfir g${i%2?' m':''}" src="gear/fir${i%3+1}.webp" alt="" aria-hidden="true" style="--fr:${[-4,5,-6,3][i%4]}deg"><div class="glh"><b>Гид</b><button type="button" class="glx">Свернуть ✕</button></div><div class="gcard hero"><span class="gph"><img src="img/${g[0]}.jpg" alt=""></span><div><h3>${g[1]}</h3><small>${g[2]}</small></div></div><div class="gnum"><b data-n="${g[3]}">${g[3]}</b><span>${g[4]}</span></div><p class="gtxt">${g[5]}</p>`;
  guideHero(p,i);
  p.classList.add('on')}));
document.addEventListener('click',e=>{const r=e.target.closest('.tr');if(!r)return;const t=T.find(x=>x.id==r.dataset.id);
  const P=window.PROG&&PROG[t.id],AC=ACC[t.id];
  $('mdIn').innerHTML=`<div class="md-top">${galHTML(t)}<div class="md-hero"><small>${TYPES[t.type]} · ${t.reg}</small><h3>${t.name}</h3></div></div>
  <div class="md-b${AC?' md-snow':''}">${AC?AC.map(([n,s,y,w,r],i)=>`<img class="md-acc" src="gear/sk_${n}.webp" alt="" aria-hidden="true" style="${s}:${-Math.round(w*.4)}px;top:${y}%;width:${w}px;--ar:${r}deg;--d:${.3+i*.18}s">`).join(''):''}
  <div class="md-f2">${[[MI.cal,t.d+' '+plural(t.d,'день','дня','дней'),t.n+' '+plural(t.n,'ночь','ночи','ночей')],[MI.sea,period(t),'сезон'],[MI.age,'от '+t.age+' лет','возраст'],[MI.mt,DIFF[t.diff]||'для всех','нагрузка']].map(f=>`<div><i>${f[0]}</i><b>${f[1]}</b><small>${f[2]}</small></div>`).join('')}</div>
  ${progHTML(t)}${detHTML(t)}${P?pdfHTML(t):''}${skiHTML(t)}</div>
  <div class="md-bar"><div>${t.price?`<b class="md-pr">${rub(t.price)}${t.old?` <s>${rub(t.old)}</s>`:''}</b>`:''}<small>${t.d} ${plural(t.d,'день','дня','дней')} · ${period(t)}</small></div><button class="btn solid" type="button" id="mdBook">Хочу этот тур</button></div>`;
  $('md').hidden=false;if(!(history.state&&history.state.md))history.pushState({md:1},'');$('mdIn').scrollTop=0;startGal();mdNudge();skiInit();$('mdBook').onclick=()=>{mdHide();if(history.state&&history.state.md)history.replaceState(null,'');window.openBooking&&openBooking(t.id)}});
/* программа тура по дням — прямо в карточке, без перехода на другой сайт */
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
/* значок дня: по словам в заголовке и тексте дня (самолёт, дорога, водопад, озеро, лошадь, горы, канатка, лыжи, экскурсия, еда, отдых, тропа) */
const PI={
 plane:'<path d="M2.5 13.5l19-6.5-3 2.5-5 9-2-1 1-6-5.5 1.8-1.5 2.4-1.6-.4.9-3.1-2.3-1.7z"/>',
 home:'<path d="M3 11l9-7 9 7"/><path d="M5 10v10h14V10"/><path d="M10 20v-6h4v6"/>',
 car:'<path d="M3 15l1.6-5.2A2 2 0 0 1 6.5 8.4h11a2 2 0 0 1 1.9 1.4L21 15v3.5H3z"/><circle cx="7.5" cy="18.5" r="1.8"/><circle cx="16.5" cy="18.5" r="1.8"/><path d="M5 12.5h14"/>',
 fall:'<path d="M3 4h18"/><path d="M7 4v9M12 4v12M17 4v8"/><path d="M4 19c2-1.5 4-1.5 6 0s4 1.5 6 0 4-1.5 4-1.5"/>',
 lake:'<path d="M3 13l5-6 3 3.5L14 7l7 6"/><path d="M3 17c2 1 4 1 6 0s4-1 6 0 4 1 6 0"/><path d="M5 20.5c2 .8 4 .8 6 0s4-.8 6 0"/>',
 horse:'<path d="M6 21v-5.5l-2-2 3.5-7L11 4l1 2.5h3l3.5 3-1.5 2-2.5-1-2 3.5V21"/><path d="M10 21v-4.5"/>',
 peak:'<path d="M2 20l7-12 4 6 2.5-3.5L22 20z"/><path d="M7.2 11l1.8-3 2 3"/>',
 cable:'<path d="M2 5l20 4"/><path d="M12 7v3"/><rect x="8" y="10" width="8" height="7" rx="1.5"/><path d="M8 13.5h8"/>',
 ski:'<circle cx="15" cy="4.5" r="1.8"/><path d="M5 20l14-5"/><path d="M8 13l3-4 3.5 1.5 1 3.5-3 1.5"/><path d="M11 9l-2.5-2"/>',
 tower:'<path d="M8 21V7l4-4 4 4v14"/><path d="M6 21h12"/><path d="M11 10h2M11 14h2"/>',
 food:'<path d="M3 12h18a9 9 0 0 1-18 0z"/><path d="M8 8c0-1.5 1-1.5 1-3M12 8c0-1.5 1-1.5 1-3M16 8c0-1.5 1-1.5 1-3"/>',
 rest:'<circle cx="12" cy="12" r="4"/><path d="M12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22M4.9 4.9l1.8 1.8M17.3 17.3l1.8 1.8M4.9 19.1l1.8-1.8M17.3 6.7l1.8-1.8"/>',
 trail:'<path d="M4 20c3-1 4-4 7-5s3-4 6-6 3-3 3-3"/><circle cx="4" cy="20" r="1.3"/><path d="M18 3.5l2 1.5-1 2"/>'};
const PR=[['home',/отъезд|возвращ|домой|выезд в москву|до свидания|прощ/i],['plane',/аэропорт|прил[её]т|прибыти|встреча группы|встреча в |^встреча/i],['cable',/канат|подъ[её]мник|кресельн/i],['ski',/катани|склон|лыж|сноуб/i],
 ['horse',/седл|конн|лошад|верхом|джигит/i],['fall',/водопад/i],['lake',/озер|озёр|река|термал|источник/i],['peak',/ледник|эльбрус|вершин|пик |чегет|перевал|плато|хреб/i],
 ['tower',/экскурс|музей|город|крепост|башн|аул|храм|мечет|кр[её]пост|махачкал|владикавказ|дербент|грозн|ессентук|железновод|пятигорск|кисловодск|нальчик|черкесск|лермонтов/i],['food',/ужин|обед|кухн|хычин|застол|дегустац/i],
 ['rest',/отдых|свободн|сауна|спа|йога|релакс|отключ|диагност|тишин/i],['car',/трансфер|переезд|выезд|автобус|дорог|джип/i],['trail',/./]];
const pIcon=(d,i,n)=>{const s=d[1]+' '+d[2],P=PR.slice(0,-1),Q=P.filter(([k])=>k!=='home'&&k!=='plane');let k=i===0?(/выезд/i.test(d[1])?'car':'plane'):i===n-1&&/отъезд|возвращ|домой|выезд/i.test(s)?'home':null;k=k||(P.find(([,re])=>re.test(d[1]))||Q.find(([,re])=>re.test(s))||PR[PR.length-1])[0];return `<i class="pd-i" aria-hidden="true"><svg viewBox="0 0 24 24">${PI[k]}</svg></i>`};
/* лыжные вещи в карточке тура (снег, вид сверху): [файл, сторона, верх %, ширина, поворот] — у каждого тура свой набор */
const ACC={18:[['jacket','right',0,170,-14],['cone','right',44,105,-14],['boots','right',72,130,10],['glove','left',92,120,-20]],19:[['gog','right',0,160,14],['skis','right',40,170,-8],['cone','right',76,105,18],['helm','left',91,120,-12]]};
const MI={cal:'<svg viewBox="0 0 24 24"><rect x="3.5" y="5" width="17" height="15" rx="3"/><path d="M3.5 10h17M8 3v4M16 3v4"/></svg>',sea:'<svg viewBox="0 0 24 24"><path d="M12 2.5v19M4 7l16 10M20 7L4 17M9.5 3.8L12 6l2.5-2.2M9.5 20.2L12 18l2.5 2.2"/></svg>',age:'<svg viewBox="0 0 24 24"><circle cx="12" cy="7.5" r="3.5"/><path d="M5 20.5c.8-4 3.6-6 7-6s6.2 2 7 6"/></svg>',mt:'<svg viewBox="0 0 24 24"><path d="M2.5 20l6.5-11 4 6 2.5-3.5L21.5 20z"/><path d="M7.5 11.5l1.5 1 1.5-1"/></svg>'};
function progHTML(t){const D=window.PROG&&PROG[t.id];if(!D||!D.length)return'';
 return `<section class="md-prog" id="mdProgBox"><h4>Программа <span>${t.d} ${plural(t.d,'день','дня','дней')}</span></h4><div class="tl">${D.map((d,i)=>`<details class="pd"><summary>${pIcon(d,i,D.length)}<em>${esc(d[0])}</em><b>${esc(d[1])}</b></summary><p>${esc(d[2]).replace(/\n/g,'<br>')}</p></details>`).join('')}</div></section>`}
/* PDF программы (pdf/magtur-{id}.pdf, собирается tools/make_pdf.js) — скачать заранее, в горах откроется без интернета */
const pdfHTML=t=>`<a class="md-pdf" href="pdf/magtur-${t.id}.pdf" download="МАГТУР — ${esc(short(t.name))} — программа.pdf"><i aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M12 3.5v11"/><path d="M7.5 10.5L12 15l4.5-4.5"/><path d="M4.5 16.5v2.5a1.5 1.5 0 0 0 1.5 1.5h12a1.5 1.5 0 0 0 1.5-1.5v-2.5"/></svg></i><span><b>Программа в PDF</b><small>Сохраните на телефон — в горах откроется без интернета</small></span><em>~1 МБ</em></a>`;
/* подсказка «листайте вниз»: карточка сама чуть съезжает вниз и возвращается (2 раза, второй — через 3,5 с);
   если человек уже трогает или листает — не мешаем */
let NUD=0;function mdNudge(){const el=$('mdIn');clearTimeout(NUD);if(matchMedia('(prefers-reduced-motion: reduce)').matches)return;
 let stop=false;const off=()=>{stop=true};['touchstart','wheel','pointerdown'].forEach(e=>el.addEventListener(e,off,{once:true,passive:true}));
 const go=(n)=>{if(stop||$('md').hidden||el.scrollTop>4||el.scrollHeight<=el.clientHeight+60)return;
  const H=Math.min(90,innerHeight*.11),T=1300,t0=performance.now();
  (function f(now){if(stop){el.scrollTop=0;return}const k=Math.min(1,(now-t0)/T);el.scrollTop=H*Math.sin(Math.PI*k)*(1-.15*k);if(k<1)requestAnimationFrame(f);else{el.scrollTop=0;if(n>1)NUD=setTimeout(()=>go(n-1),3500)}})(t0)};
 NUD=setTimeout(()=>go(2),1100)}
/* Карта трасс курорта (лыжные туры): настоящие трассы из OpenStreetMap (js/ski.js), цвет = сложность,
   линии прорисовываются, по длинным трассам «едут» лыжники-точки; нажатие на трассу — название, длина, высота */
/* официальные цифры курортов (сайт МАГТУР) */
const SKO={dombay:{top:'3 168',km:'16+',lifts:11,long:'7 км',mix:'3 зелёные · 3 синие · 4 красные · 1 чёрная'},arkhyz:{top:'3 030',km:'27',lifts:9,long:'4,4 км',mix:'4 зелёные · 5 синих · 5 красных · 2 чёрные'}};
const SKR={18:'dombay',19:'arkhyz'},SKC=['#3f9a5a','#2f6fc0','#c9413a','#1d1a17','#d9822b'],SKN=['учебная','простая','средняя','сложная','фрирайд'];
const SKT={dombay:{nm:'Домбая',why:'Чем хорош Домбай',pts:['Старейший горнолыжный курорт Кавказа: здесь катаются с середины прошлого века.','Трассы идут через пихтовый лес Тебердинского заповедника — красиво и меньше ветра.','Наверху — гора Мусса-Ачитара и вид на Домбай-Ульген и Главный Кавказский хребет.'],one:'характер, лес и виды'},
 arkhyz:{nm:'Архыза',why:'Чем хорош Архыз',pts:['Современный курорт: новые гондолы и широкие ухоженные трассы.','Много простых и средних трасс — спокойно новичкам и семьям, есть где разогнаться опытным.','Трассы названы в честь космоса: рядом крупнейшая обсерватория России в Нижнем Архызе.'],one:'простор, новые подъёмники и длинные спокойные спуски'}};
function skiHTML(t){const k=SKR[t.id],S=window.SKI&&SKI[k];if(!S)return'';const X=SKT[k],o=SKT[k==='dombay'?'arkhyz':'dombay'];
 const O=SKO[k];const path=p=>'M'+p.p.map(q=>q.join(',')).join('L');
 const long=S.pistes.map((p,i)=>[p.l,i]).sort((a,b)=>b[0]-a[0]).slice(0,7).map(a=>a[1]);
 return `<section class="md-ski" data-k="${k}"><h4>Трассы ${X.nm} <span>карта</span></h4>
 <div class="sk-st"><div><b>${O.top} м</b><small>высшая точка</small></div><div><b>${O.km} км</b><small>трасс</small></div><div><b>${O.lifts}</b><small>канатных дорог</small></div><div><b>${O.long}</b><small>самый длинный спуск</small></div></div><p class="sk-mix">${O.mix}</p>
 <div class="sk-map"><svg viewBox="-20 -20 ${S.w+40} ${S.h+40}" preserveAspectRatio="xMidYMid meet">
  <g class="sk-l">${S.lifts.map(l=>`<path d="M${l.p[0]}L${l.p[1]}"/><circle cx="${l.p[0][0]}" cy="${l.p[0][1]}" r="4"/><circle cx="${l.p[1][0]}" cy="${l.p[1][1]}" r="4"/>`).join('')}</g>
  <g class="sk-p">${S.pistes.map((p,i)=>`<path id="skp${i}" d="${path(p)}" pathLength="1" stroke="${SKC[p.d]}"${p.d===4?' class="fr"':''}/>`).join('')}</g>
  <g class="sk-h">${S.pistes.map((p,i)=>`<path d="${path(p)}" data-i="${i}"/>`).join('')}</g>
  <g class="sk-r">${long.map((i,j)=>`<circle r="7"><animateMotion dur="${(5+S.pistes[i].l*2.2).toFixed(1)}s" begin="${(1.5+j*.9).toFixed(1)}s" repeatCount="indefinite" calcMode="linear"><mpath href="#skp${i}"/></animateMotion></circle>`).join('')}</g>
 </svg><div class="sk-tip" hidden></div><span class="sk-hint">Нажмите на трассу</span></div>
 <div class="sk-lg">${[0,1,2,3,4].filter(d=>S.pistes.some(p=>p.d===d)).map(d=>`<span><i style="background:${SKC[d]}"></i>${SKN[d]}</span>`).join('')}<span><i class="lf"></i>подъёмник</span></div>
 <div class="sk-why"><b>${X.why}</b><ul>${X.pts.map(x=>`<li>${x}</li>`).join('')}</ul><p>Оба курорта крутые, просто разные: <em>Домбай</em> — ${SKT.dombay.one}; <em>Архыз</em> — ${SKT.arkhyz.one}.</p></div>
 <small class="sk-src">Цифры курорта — МАГТУР. Рисунок трасс — © участники OpenStreetMap.</small></section>`}
function skiInit(){const m=document.querySelector('#mdIn .sk-map');if(!m)return; const io=new IntersectionObserver(es=>{if(es[0].isIntersecting){m.classList.add('on');io.disconnect()}},{root:$('mdIn'),threshold:.25});io.observe(m);
 const D=SKI[m.closest('.md-ski').dataset.k],tip=m.querySelector('.sk-tip');
 m.querySelector('.sk-h').addEventListener('click',e=>{const h=e.target.closest('[data-i]');if(!h)return;const i=+h.dataset.i,p=D.pistes[i];
  m.querySelectorAll('.sk-p path').forEach((x,j)=>x.classList.toggle('dim',j!==i));m.classList.add('sel');
  tip.innerHTML=`<i style="background:${SKC[p.d]}"></i><b>${esc(p.n||'Трасса без названия')}</b><small>${SKN[p.d]} · ${p.l.toFixed(1).replace('.',',')} км · ${p.t} → ${p.b} м · перепад ${p.t-p.b} м</small>`;tip.hidden=false});
 m.addEventListener('click',e=>{if(!e.target.closest('[data-i]')&&!e.target.closest('.sk-tip')){m.classList.remove('sel');m.querySelectorAll('.sk-p path').forEach(x=>x.classList.remove('dim'));tip.hidden=true}})}
/* закрыть карточку: крестик, тап мимо, Esc и кнопка «Назад» браузера/свайп назад */
const mdHide=()=>{$('md').hidden=true;clearInterval(GT)};
const mdClose=()=>{if(history.state&&history.state.md)history.back();else mdHide()};
addEventListener('popstate',()=>{if(!$('md').hidden)mdHide()});
$('mdX').onclick=mdClose;$('md').onclick=e=>{if(e.target===$('md'))mdClose()};
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!$('md').hidden)mdClose()});
let GT;
function galHTML(t){const L=[t.img,...(GAL[t.id]||[]).map(f=>'img/gal/'+f)];
 return `<div class="mg"><div class="mtrack" id="mtrack">${L.map((u,i)=>`<img src="${u}" alt="" ${i>1?'loading="lazy"':''}>`).join('')}</div>
 <button class="mnav p" type="button" aria-label="Назад">‹</button><button class="mnav n" type="button" aria-label="Вперёд">›</button>
 <div class="mdots">${L.map((u,i)=>`<i class="${i?'':'on'}"></i>`).join('')}</div><span class="mcnt">${L.length} фото</span></div>`}
function startGal(){const tr=$('mtrack');if(!tr)return;const dots=[...document.querySelectorAll('.mdots i')],n=dots.length;let i=0,hold=0;
 let gt=0;const go=k=>{i=(k+n)%n;gt=Date.now();tr.scrollTo({left:i*tr.clientWidth,behavior:'smooth'})};
 tr.addEventListener('scroll',()=>{const k=Math.round(tr.scrollLeft/tr.clientWidth);if(k!==i&&Date.now()-gt>800)i=k;dots.forEach((d,j)=>d.classList.toggle('on',j===(Date.now()-gt>800?k:i)))},{passive:true});
 ['pointerdown','touchstart','wheel'].forEach(ev=>tr.addEventListener(ev,()=>{hold=Date.now()},{passive:true}));
 document.querySelector('.mnav.p').onclick=()=>{hold=Date.now();go(i-1)};document.querySelector('.mnav.n').onclick=()=>{hold=Date.now();go(i+1)};
 dots.forEach((d,j)=>d.onclick=()=>{hold=Date.now();go(j)});
 /* короткое касание фото (не свайп): правая часть — следующее фото, левая четверть — предыдущее */
 let px=0,py=0,pt=0;tr.addEventListener('pointerdown',e=>{px=e.clientX;py=e.clientY;pt=Date.now()},{passive:true});
 tr.addEventListener('pointerup',e=>{if(Math.abs(e.clientX-px)>8||Math.abs(e.clientY-py)>8||Date.now()-pt>450)return;
  const r=tr.getBoundingClientRect();hold=Date.now();go(e.clientX-r.left<r.width*.25?i-1:i+1)});
 clearInterval(GT);GT=setInterval(()=>{if($('md').hidden){clearInterval(GT);return}if(Date.now()-hold>6000)go(i+1)},3800)}

/* 1. sequential glow of gear */
function pingSeq(list){list.forEach((g,i)=>setTimeout(()=>{if(g.classList.contains('on'))return;g.classList.remove('ping');void g.offsetWidth;g.classList.add('ping')},i*520))}
document.querySelectorAll('.gi').forEach(g=>g.addEventListener('animationend',e=>{if(e.animationName==='pglow')g.classList.remove('ping')}));
const segIO=new IntersectionObserver(es=>es.forEach(e=>{if(e.isIntersecting)pingSeq([...e.target.querySelectorAll('.gi')].sort((a,b)=>parseFloat(getComputedStyle(a).left)-parseFloat(getComputedStyle(b).left)))}),{threshold:.45});
SEGS.slice(1).forEach(sg=>segIO.observe(sg));
document.querySelectorAll('a[href="#tours"]').forEach(a=>a.addEventListener('click',()=>setTimeout(()=>pingSeq([...SEGS[1].querySelectorAll('.gi')]),700)));
/* 3. side texts come out from behind the trunk */
const sideIO=new IntersectionObserver(es=>es.forEach(e=>e.target.classList.toggle('in',e.isIntersecting)),{threshold:.25,rootMargin:'0px 0px -8% 0px'});
document.querySelectorAll('.side').forEach(el=>{el.classList.add('rv');sideIO.observe(el)});
/* 4. rings */
(function(){const g=$('rings'),N=NOW-2013;const CX=48.38,CY=47.5;let h=`<circle class="c0" cx="${CX}" cy="${CY}" r="1.4" style="--i:0"/>`;
 for(let i=1;i<=N;i++){const r=2.4+i*(42.5-2.4)/N;h+=`<circle cx="${CX}" cy="${CY}" r="${r.toFixed(2)}" style="--i:${i}"/>`}g.innerHTML=h;
 let yt;const open=()=>{$('rg').hidden=false;const rg=$('rg');rg.classList.remove('on');void rg.offsetWidth;rg.classList.add('on');let y=2013;$('rgYr').textContent=y;clearInterval(yt);
  setTimeout(()=>{yt=setInterval(()=>{y++;$('rgYr').textContent=y;if(y>=NOW)clearInterval(yt)},420)},300)};
 const close=()=>{$('rg').hidden=true;$('rg').classList.remove('on');clearInterval(yt)};
 $('sliceBtn').addEventListener('click',e=>{e.stopPropagation();open()});$('rootBtn').addEventListener('click',e=>{e.stopPropagation();open()});$('sliceBtn').addEventListener('keydown',e=>{if(e.key==='Enter')open()});
 $('rgX').onclick=close;document.querySelectorAll('.rg-disc,.mt').forEach(el=>el.addEventListener('click',e=>{e.stopPropagation();open()}));$('rg').addEventListener('click',e=>{if(e.target===$('rg'))close()});document.addEventListener('keydown',e=>{if(e.key==='Escape')close()})})();

/* ===== intro + sound ===== */
(function(){const intro=$('intro0'),go=$('inGo'),P=$('inP'),bird=$('bird'),br=$('inBr'),stage=$('inStage');let animDone=false,landed=false;
 /* ждём только то, что видно сразу (заставка + верх дерева); остальное догружается после входа — на медленном интернете не висим */
 const imgs=[...document.querySelectorAll('#intro0 img,#hero img,#tours img')];let shown=0;
 let disp=0.1;const t0=performance.now();
 const target=()=>{const n=imgs.filter(i=>i.complete).length,real=Math.min(n/imgs.length*100,window.SP_WAIT?(window.SP_PCT||0):100),spOk=!window.SP_WAIT||window.SP_READY||performance.now()-t0>25000,ready=spOk&&((window.SITE_READY&&animDone)||(animDone&&imgs.every(i=>i.complete)&&performance.now()-t0>2500)||performance.now()-t0>6000);const timeCap=Math.min(97,(performance.now()-t0)/45);return ready?100:Math.min(97,real,Math.max(timeCap,0.1))};
 const fmt=v=>(v>=100?'100':v.toFixed(1).replace('.',','))+'%';
 (function step(){const tg=target();disp+=Math.max(0.1,(tg-disp)*.06)*(disp<tg?1:0);if(disp>tg)disp=tg;if(disp<0.1)disp=0.1;
  if(!P.classList.contains('hint'))P.textContent=(disp<100?'загружаем лес… ':'лес готов · ')+fmt(disp);
  go.style.setProperty('--p',Math.min(100,disp).toFixed(1)+'%');if(disp<100)go.textContent='Загрузка '+Math.floor(disp)+'%';
  if(disp>=100){go.disabled=false;go.classList.add('ready');go.textContent='Войти в лес';return}requestAnimationFrame(step)})();
 async function place(){await br.decode().catch(()=>{});const A=await alpha(br),sr=stage.getBoundingClientRect(),r=br.getBoundingClientRect(),x=r.left+r.width*.62,y=branchY(br,A,x)||r.top+r.height*.5;
  const bw=bird.offsetWidth,bh=bw*80/120;stage.style.setProperty('--lx',(x-sr.left-bw*.5)+'px');stage.style.setProperty('--ly',(y-sr.top-bh*.86)+'px');
  bird.style.setProperty('--lx',(x-sr.left-bw*.5)+'px');bird.style.setProperty('--ly',(y-sr.top-bh*.86)+'px');bird.style.setProperty('--sx',(sr.width+80)+'px');bird.style.setProperty('--sy',(-sr.top-120)+'px');
  bird.classList.add('fly')}
 bird.addEventListener('animationend',e=>{if(e.animationName==='fly'){bird.classList.add('landed');landed=true;setTimeout(()=>animDone=true,500)}});
 place();setTimeout(()=>{animDone=true},9000);
 /* sound: wind at the top of the tree, birds and a faint river lower; distant hawk; music */
 let ctx,G={},on=false,BUF={};const snd=$('snd');
/* files are downloaded early; the AudioContext itself is created inside the tap (iPhone requires that) */
 const KEYS=['wind','forest','music','river','hawk','drop','birds'],raw={},LATE=['music','river','hawk','birds'],F=k=>fetch('audio/'+(k==='forest'?'forest2':k)+'.mp3').then(r=>r.arrayBuffer()).catch(()=>null);KEYS.forEach(k=>{if(!LATE.includes(k)&&!(window.LITE&&LITE()))raw[k]=F(k)});
 const ready={};/* звуки распаковываются по очереди, не все сразу: так вход в лес не подтормаживает (сначала лёгкие, музыка — когда заставка уже исчезла) */
 const DELAY={drop:0,wind:0,forest:700,music:1400,river:2000,hawk:2400,birds:2800,silence:0};
 function decodeAll(){KEYS.forEach(k=>ready[k]=(raw[k]=raw[k]||F(k)).then(b=>new Promise(r=>setTimeout(()=>r(b),DELAY[k]||0))).then(b=>b?new Promise((ok,no)=>ctx.decodeAudioData(b.slice(0),ok,no)):null).then(x=>{if(x)BUF[k]=x}).catch(e=>console.warn('audio',k,e)))}
 let master;function chain(k,buf,lp){const src=ctx.createBufferSource();src.buffer=buf;src.loop=true;src.loopStart=.06;src.loopEnd=buf.duration-.06;const g=ctx.createGain();g.gain.value=0;
  if(lp){const f=ctx.createBiquadFilter();f.type='lowpass';f.frequency.value=lp;f.Q.value=.4;src.connect(f);f.connect(g)}else src.connect(g);g.connect(master);src.start(0,.06);G[k]=g}
 const ss=(a,b,x)=>{x=Math.min(1,Math.max(0,(x-a)/(b-a)));return x*x*(3-2*x)};
 const scrollP=()=>{const max=document.documentElement.scrollHeight-innerHeight;return max>0?scrollY/max:0};
 function level(){const p=scrollP();return {wind:.03+.36*(1-ss(.08,.5,p)),forest:.05+.38*ss(.22,.7,p),river:.006+.025*ss(.55,.97,p),music:.38}}
 let musicIn=false;function mix(){if(!ctx||!master)return;const v=level(),t=ctx.currentTime;['wind','forest','river'].forEach(k=>{if(G[k])G[k].gain.setTargetAtTime(v[k],t,.9)});if(G.music&&musicIn)G.music.gain.setTargetAtTime(v.music,t,.8)}
 function hawk(){if(!BUF.hawk||!master)return;const src=ctx.createBufferSource();src.buffer=BUF.hawk;const f=ctx.createBiquadFilter();f.type='lowpass';f.frequency.value=4500;const g=ctx.createGain();g.gain.value=.15*(1-.5*scrollP());
  let n=g;if(ctx.createStereoPanner){const pn=ctx.createStereoPanner();pn.pan.value=(Math.random()*1.4-.7);g.connect(pn);n=pn}src.connect(f);f.connect(g);n.connect(master);src.start()}
 function birds(dir=1){if(!BUF.birds||!master)return;const s=ctx.createBufferSource();s.buffer=BUF.birds;const g=ctx.createGain();g.gain.value=.16*(1-.5*scrollP());let n=g;
  if(ctx.createStereoPanner){const pn=ctx.createStereoPanner();pn.pan.setValueAtTime(.6*dir,ctx.currentTime);pn.pan.linearRampToValueAtTime(-.6*dir,ctx.currentTime+3.4);g.connect(pn);n=pn}s.connect(g);n.connect(master);s.start()}
 window.__skySound={hawk:()=>hawk(),birds:d=>birds(d)};
 function hawkLoop(){setTimeout(()=>{hawk();hawkLoop()},18000+Math.random()*20000)}
 function startAudio(){if(!ctx){try{ctx=new (window.AudioContext||window.webkitAudioContext)()}catch(e){return}window.__actx=ctx;decodeAll();ctx.onstatechange=()=>{if(ctx.state!=='running'&&!document.hidden)setTimeout(wake,500)}}
  try{const o=ctx.createOscillator(),g=ctx.createGain();g.gain.value=0;o.connect(g);g.connect(ctx.destination);o.start();o.stop(ctx.currentTime+.05)}catch(e){}
  try{if(navigator.audioSession)navigator.audioSession.type='playback'}catch(e){}try{const sa=new Audio('audio/silence.mp3');sa.loop=true;sa.setAttribute('playsinline','');sa.volume=.01;sa.play().catch(()=>{});window.__silent=sa}catch(e){}ctx.resume();master=ctx.createGain();master.gain.value=1;master.connect(ctx.destination);window.__amaster=master;on=true;snd.hidden=false;snd.classList.remove('off');
  ready.wind.then(()=>{if(!BUF.wind)return;chain('wind',BUF.wind,1600);G.wind.gain.setTargetAtTime(level().wind,ctx.currentTime,.25)});
  ready.forest.then(()=>{if(!BUF.forest)return;chain('forest',BUF.forest);G.forest.gain.setTargetAtTime(level().forest,ctx.currentTime,.3)});
  ready.river.then(()=>{if(!BUF.river)return;chain('river',BUF.river,600);setTimeout(mix,3000)});
  ready.music.then(()=>{if(!BUF.music)return;chain('music',BUF.music);setTimeout(()=>{musicIn=true;G.music.gain.setTargetAtTime(level().music,ctx.currentTime,1.4)},1800)});
  ready.hawk.then(()=>{if(!window.__sky)hawkLoop()});ready.drop.then(()=>{window.__dropBuf=BUF.drop})}
 addEventListener('scroll',mix,{passive:true});
 snd.onclick=()=>{if(!master)return;on=!on;snd.classList.toggle('off',!on);document.documentElement.classList.toggle('muted',!on);master.gain.setTargetAtTime(on?1:0,ctx.currentTime,.3)};
 /* pause when leaving the page, resume on return (iOS needs a touch to resume) */
 function wake(){if(!ctx||!on||!master||document.hidden)return;if(ctx.state!=='running')ctx.resume().catch(()=>{})}
 const WAKE_EV=['touchstart','pointerdown','click','keydown','scroll','wheel'];
 WAKE_EV.forEach(ev=>addEventListener(ev,wake,{passive:true,capture:true}));
 document.addEventListener('visibilitychange',()=>{if(!ctx)return;if(document.hidden){ctx.suspend().catch(()=>{})}else{wake();setTimeout(wake,300)}});
 addEventListener('pagehide',()=>{if(ctx)ctx.suspend().catch(()=>{})});
 addEventListener('pageshow',()=>{wake();hang().then(xmas)});addEventListener('focus',wake);

 go.onclick=()=>{if(go.disabled)return;startAudio();if(innerWidth!==window.__hw)setTimeout(()=>hang().then(()=>{xmas();fitTags();window.__hw=innerWidth}),1300);intro.classList.add('out');document.documentElement.classList.remove('locked');setTimeout(()=>intro.remove(),1200);
  setTimeout(()=>pingSeq([...SEGS[1].querySelectorAll('.gi')]),1500)};
})();

/* couple tips */
(function(){const tip=$('tip'),cpl=$('cpl');const T=['Нажмите на вещь — там туры','Лица — наши гиды','Внизу — наша история','Вопросы? Нажмите на нас ☕'];let i=0,t;
 function show(k){tip.textContent=T[k];tip.classList.add('on')}
 function run(){clearTimeout(t);i=0;show(0);const next=()=>{i++;if(i<T.length){tip.classList.remove('on');t=setTimeout(()=>{show(i);t=setTimeout(next,2600)},700)}else{t=setTimeout(()=>tip.classList.remove('on'),2600)}};t=setTimeout(next,2600)}
 cpl.addEventListener('click',e=>{e.stopPropagation();run()});
 const goBtn=$('inGo');if(goBtn)goBtn.addEventListener('click',()=>setTimeout(run,2600));else setTimeout(run,1500)})();

/* click sound: real water drop recording (CC0, archive.org "The Designer's Choice" collection) — uses the main audio engine */
(function(){function drop(){const ctx=window.__actx,buf=window.__dropBuf;if(!ctx||!buf)return;if(ctx.state!=='running')ctx.resume().catch(()=>{});const s=ctx.createBufferSource();s.buffer=buf;s.playbackRate.value=.94+Math.random()*.12;
  const g=ctx.createGain();g.gain.value=1.25;s.connect(g);g.connect(window.__amaster||ctx.destination);s.start()}
 document.addEventListener('click',e=>{if(e.target.closest('button,a,.gi,.gm,.tr,.slicew,.rootbtn,.gdb,[role=button]'))drop()},true)})();
/* new year: greeting + gentle snow, Nov 15 – Jan 14 */
(function(){const d=new Date(),m=d.getMonth(),day=d.getDate();const before=(m===10&&day>=15)||m===11,after=m===0&&day<=14;if(!before&&!after)return;
 const yr=before?d.getFullYear()+1:d.getFullYear();$('nyT').innerHTML=(before?'С наступающим ':'С Новым ')+'<b>'+yr+'</b>';$('ny').hidden=false;
 document.documentElement.classList.add('xmas');const sn=$('snow');sn.hidden=false;const n=innerWidth<760?22:40;let h='';for(let i=0;i<n;i++){h+=`<i style="left:${(Math.random()*100).toFixed(1)}%;--z:${(3+Math.random()*4).toFixed(1)}px;--d:${(10+Math.random()*10).toFixed(1)}s;--w:${(-Math.random()*20).toFixed(1)}s;--x:${(Math.random()*60-30).toFixed(0)}px"></i>`}sn.innerHTML=h})();

/* xmas: fairy lights along the branches + a few baubles */
function runAt(img,A,cx){const r=img.getBoundingClientRect(),sc=r.width/A.w,ix=Math.round((cx-r.left)/sc);if(ix<2||ix>A.w-3)return null;const YM=Math.round(A.h*(+img.dataset.my||1));
 let best=[0,0],run=0;for(let y=0;y<YM;y++){if(A.d[(y*A.w+ix)*4+3]>140){run++;if(run>best[0])best=[run,y]}else run=0}return best[0]<2?null:{y:r.top+(best[1]-best[0]/2)*sc,len:best[0]*sc}}
function xmas(){if(!document.documentElement.classList.contains('xmas'))return;document.querySelectorAll('.fl,.bb').forEach(e=>e.remove());const mob=innerWidth<760;
 const BB=[[0,.13,'#f0c25a','#9a6a1f',24,40],[0,.86,'#c94b55','#6e1520',22,30],[1,.94,'#5f8f5a','#1f4022',20,36],[2,.08,'#c94b55','#6e1520',22,44],[3,.06,'#f0c25a','#9a6a1f',24,40]];
 SEGS.forEach((seg,si)=>{const img=seg.querySelector('img.tsg'),A=AL.get(img.src);if(!A)return;const sr=seg.getBoundingClientRect(),W=sr.width,H=sr.height;let k=0;
  const step=mob?.03:.016;for(let f=.02;f<.98;f+=step){const cx=sr.left+W*f,rr=runAt(img,A,cx);if(!rr||rr.len>H*.12)continue;if(Math.abs(f-.5)<.09)continue;
   const e=document.createElement('i');e.className='fl'+(k%5==3?' r':'');e.style.left=(f*100)+'%';e.style.top=(rr.y-sr.top+(k%2?2:-2))+'px';e.style.setProperty('--t',(1.8+Math.random()*2.2).toFixed(2)+'s');e.style.setProperty('--w',(-Math.random()*3).toFixed(2)+'s');e.style.setProperty('--b',(mob?5:5.5)+'px');seg.appendChild(e);k++}
  BB.filter(b=>b[0]===si).forEach(([_,f0,c1,c2,sz,l])=>{const f=mob?Math.min(.84,Math.max(.16,f0)):f0;const cx=sr.left+W*f,rr=runAt(img,A,cx);if(!rr)return;const e=document.createElement('span');e.className='bb';e.innerHTML='<i></i><b></b>';e.style.left=(f*100)+'%';e.style.top=(rr.y-sr.top)+'px';
   e.style.setProperty('--c1',c1);e.style.setProperty('--c2',c2);e.style.setProperty('--s',(mob?sz*.75:sz)+'px');e.style.setProperty('--l',(mob?l*.7:l)+'px');e.style.setProperty('--w',(-Math.random()*5).toFixed(2)+'s');seg.appendChild(e)})})}

/* underground roots: draw organic roots from the trunk base down to every review's knot */
/* Отзывы под землёй: одна цитата на тёмной земле, плавно сменяется каждые 8 с; стрелки, точки, свайп пальцем */
(function(){const sec=$('reviews');if(!sec)return;const box=sec.querySelector('.rvs'),A=[...box.querySelectorAll('.rvw')];if(!A.length)return;
 let i=0,T=0;box.classList.add('rvq');
 box.insertAdjacentHTML('beforeend','<button type="button" class="rvn p" aria-label="Предыдущий отзыв">‹</button><button type="button" class="rvn n" aria-label="Следующий отзыв">›</button><div class="rvd">'+A.map((_,k)=>`<button type="button" aria-label="Отзыв ${k+1}"></button>`).join('')+'</div>');
 const D=[...box.querySelectorAll('.rvd button')];
 function show(k){i=(k+A.length)%A.length;A.forEach((a,j)=>a.classList.toggle('cur',j===i));D.forEach((d,j)=>d.classList.toggle('on',j===i))}
 function auto(){clearInterval(T);T=setInterval(()=>{if(!document.hidden)show(i+1)},8000)}
 box.querySelector('.rvn.p').onclick=()=>{show(i-1);auto()};box.querySelector('.rvn.n').onclick=()=>{show(i+1);auto()};
 D.forEach((d,j)=>d.onclick=()=>{show(j);auto()});
 box.addEventListener('mouseenter',()=>clearInterval(T));box.addEventListener('mouseleave',auto);
 let x0=null;box.addEventListener('touchstart',e=>{x0=e.touches[0].clientX},{passive:true});
 box.addEventListener('touchend',e=>{if(x0==null)return;const dx=e.changedTouches[0].clientX-x0;x0=null;if(Math.abs(dx)>40){show(i+(dx<0?1:-1));auto()}},{passive:true});
 show(0);auto()})();

/* booking: tapping the small form opens a full-screen sheet with big fields (no zoom, easy typing) */
(function(){const form=$('form'),home=form.parentNode,next=form.nextSibling,sheet=$('bks');
 /* выбранный тур показываем в окне — и он уходит вместе с заявкой */
 function showTour(){const box=$('bksTour'),t=T.find(x=>x.id==$('fTour').value);if(!box)return;box.hidden=!t;
  if(t)box.innerHTML=`<img src="img/th/t${t.id}.webp" alt=""><span><small>Вы выбрали</small><b>${short(t.name)}</b><em>${t.d} ${plural(t.d,'день','дня','дней')} · ${period(t)}</em></span><button type="button" aria-label="Убрать тур">×</button>`;
  const x=box.querySelector('button');if(x)x.onclick=()=>{$('fTour').value='';showTour()}}
 function open(e){if(sheet.contains(form))return;e&&e.preventDefault();$('bksIn').appendChild(form);showTour();sheet.hidden=false;setTimeout(()=>{if(!$('fName').value)$('fName').focus()},250)}
 window.openBooking=id=>{if(id!=null)$('fTour').value=id;if(sheet.contains(form)){showTour();return}open()};
 function close(){home.insertBefore(form,next);sheet.hidden=true}
 form.addEventListener('pointerdown',e=>{if(!sheet.contains(form))open(e)},true);form.addEventListener('focusin',e=>{if(!sheet.contains(form)){e.target.blur();open()}});
 $('bksX').onclick=close;sheet.addEventListener('click',e=>{if(e.target===sheet)close()});
 document.querySelectorAll('a[href="#book"]').forEach(a=>a.addEventListener('click',e=>{e.preventDefault();open()}));
 form.addEventListener('submit',()=>setTimeout(close,300))})();
/* form */
$('fTour').innerHTML='<option value="">Пока не знаю — помогите выбрать</option>'+T.map(t=>`<option value="${t.id}">${t.name}</option>`).join('');
/* запоминаем имя и телефон на этом телефоне: в следующий раз поля уже заполнены (только у самого человека, никуда не отправляется) */
(function(){try{const s=JSON.parse(localStorage.getItem('mt_me')||'{}');if(s.n&&!$('fName').value)$('fName').value=s.n;if(s.p&&!$('fPhone').value)$('fPhone').value=s.p}catch(e){}})();
$('form').onsubmit=e=>{e.preventDefault();try{localStorage.setItem('mt_me',JSON.stringify({n:$('fName').value.trim(),p:$('fPhone').value.trim()}))}catch(er){}const t=T.find(x=>x.id==$('fTour').value);
  const text=`Здравствуйте! Хочу в тур${t?' «'+short(t.name)+'»':''}.\nИмя: ${$('fName').value}\nКонтакт: ${$('fPhone').value}`;
  window.open('https://t.me/MAGTOURsales?text='+encodeURIComponent(text),'_blank')};



/* Небо. Орёл: пролетает через весь экран вверху (над плакатом), на середине пути кричит и улетает за край.
   Показ: через 7 с после входа и снова при каждом возвращении наверх, не чаще раза в 40 с.
   Птицы: стайка пролетает постоянно — раз в 9–21 с, каждый раз на другой высоте, в другую сторону и другого размера (не под землёй). */
(function(){const box=$('sky'),v=$('skyE'),bv=$('birds');if(!box||!v||matchMedia('(prefers-reduced-motion: reduce)').matches)return;window.__sky=true;
 const src=el=>{if(el.src)return;el.src=el.canPlayType('video/mp4; codecs="avc1.4D401F"')?el.dataset.src:el.dataset.src.replace('.mp4','.webm');el.load()};
 const snd=()=>window.__skySound;const R=(a,b)=>a+Math.random()*(b-a);
 let last=-1e9,away=true,armed=false,flyT=0;
 function fly(){if(!armed||document.hidden||(window.LITE&&LITE()))return;const now=performance.now();if(now-last<40000)return;last=now;away=false;
  box.classList.remove('go');void box.offsetWidth;box.classList.add('go');v.currentTime=0;const p=v.play();if(p&&p.catch)p.catch(()=>{});
  clearTimeout(flyT);setTimeout(()=>snd()&&snd().hawk(),4600);flyT=setTimeout(()=>{v.pause();box.classList.remove('go')},10300)}
 const atTop=()=>scrollY<innerHeight*.7;
 addEventListener('scroll',()=>{if(!armed)return;if(!atTop()){away=true;return}if(away)fly()},{passive:true});
 function flock(){setTimeout(flock,R(9000,21000));if(!armed||document.hidden||!bv||(window.LITE&&LITE()))return;
  const max=document.documentElement.scrollHeight-innerHeight,p=max>0?scrollY/max:0;if(p>.6)return; /* под землёй птиц нет */
  const flip=Math.random()<.5;const bw=innerWidth<760?R(120,170):R(55,85);bv.style.setProperty('--bw',bw.toFixed(0)+'vw');bv.style.setProperty('--bx',(bw>100?-(bw-100)/2+R(-8,8):R(0,100-bw)).toFixed(0)+'vw');bv.style.setProperty('--by',R(-6,40).toFixed(1)+'vh');
  bv.classList.toggle('flip',flip);bv.currentTime=0;const q=bv.play();if(q&&q.catch)q.catch(()=>{});bv.classList.add('on');setTimeout(()=>snd()&&snd().birds(flip?-1:1),300)}
 if(bv)bv.addEventListener('ended',()=>bv.classList.remove('on'));
 const go=$('inGo');if(go)go.addEventListener('click',()=>{if(!(window.LITE&&LITE())){src(v);if(bv)src(bv)}setTimeout(()=>{armed=true;if(atTop())fly()},7000);setTimeout(flock,16000)});
})();

/* человек с лампой: фраза появляется, когда его видно */
(function(){const m=$('lman');if(!m)return;const io=new IntersectionObserver(es=>es.forEach(e=>{if(e.isIntersecting){setTimeout(()=>m.classList.add('in'),700);io.disconnect()}}),{threshold:.6});io.observe(m)})();

/* старые iPhone без overscroll-behavior: на краю списка в панели не даём прокрутке уйти на страницу */
(function(){let y0=0;document.addEventListener('touchstart',e=>{const p=e.target.closest&&e.target.closest('.panel.on');if(p)y0=e.touches[0].clientY},{passive:true});
 document.addEventListener('touchmove',e=>{const p=e.target.closest&&e.target.closest('.panel.on');if(!p)return;const dy=e.touches[0].clientY-y0;
  const top=p.scrollTop<=0,bot=p.scrollTop+p.clientHeight>=p.scrollHeight-1;if((top&&dy>0)||(bot&&dy<0)||p.scrollHeight<=p.clientHeight)e.preventDefault()},{passive:false})})();

/* кнопки в конце списка туров: подобрать тур / все туры */
document.addEventListener('click',e=>{const b=e.target.closest('.tr-end [data-act]');if(!b)return;
  if(b.dataset.act==='book'){const k=b.dataset.k;closeAll();window.openPick&&openPick(k)}
  else{closeAll();const g=document.querySelector('.gi[data-c="all:"]');if(g){g.scrollIntoView({block:'center',behavior:'smooth'});setTimeout(()=>g.click(),450)}}});

/* Подбор тура («Не нашли подходящий?»): короткая анкета — что, куда, откуда, когда, сколько человек.
   Что и места подставляются из раздела, где нажали. Всё уходит одним понятным сообщением в Telegram МАГТУР. */
(function(){const sh=$('pks'),f=$('pform');if(!sh||!f)return;
 const WHAT=[['t:hike','Пешком'],['t:ski','Горные лыжи'],['t:horse','Верхом'],['t:bus','Экскурсии'],['t:rest','Отдых']];
 const WHERE={'t:ski':['Домбай','Архыз','Эльбрус'],'t:hike':['Эльбрус','Домбай','Архыз','Дагестан','Дигория','Кавминводы'],
  't:horse':['Архыз','Домбай','Приэльбрусье'],'t:bus':['Дагестан','Карачаево-Черкесия','Осетия и Чечня','Кавминводы'],
  't:rest':['Кавминводы','Горный аул','Приэльбрусье'],'r:kbr':['Приэльбрусье','Чегем'],'all:':['Домбай','Архыз','Эльбрус','Дагестан','Осетия','Кавминводы']};
 const PPL=['1','2','3–4','5+'];
 const chips=(box,list,multi)=>{box.innerHTML=list.map(v=>`<button type="button" class="pc" data-v="${v}">${v}</button>`).join('');box.dataset.multi=multi?1:''};
 const val=box=>[...box.querySelectorAll('.pc.on')].map(b=>b.dataset.v);
 f.addEventListener('click',e=>{const b=e.target.closest('.pc');if(!b)return;const box=b.parentNode;
  if(!box.dataset.multi)box.querySelectorAll('.pc.on').forEach(x=>x!==b&&x.classList.remove('on'));b.classList.toggle('on');
  if(box.id==='pWhat'){const v=WHAT.find(w=>w[1]===b.dataset.v);places(b.classList.contains('on')&&v?v[0]:'all:')}});
 function places(k){const keep=val($('pWhere'));chips($('pWhere'),[...(WHERE[k]||WHERE['all:']),'Посоветуйте'],true);
  $('pWhere').querySelectorAll('.pc').forEach(b=>keep.includes(b.dataset.v)&&b.classList.add('on'))}
 window.openPick=k=>{k=k||'all:';chips($('pWhat'),WHAT.map(w=>w[1]),false);chips($('pPpl'),PPL,false);
  const w=WHAT.find(x=>x[0]===k);if(w)$('pWhat').querySelector(`[data-v="${w[1]}"]`).classList.add('on');places(k);
  try{const s=JSON.parse(localStorage.getItem('mt_me')||'{}');if(s.n&&!$('pName').value)$('pName').value=s.n;if(s.p&&!$('pPhone').value)$('pPhone').value=s.p}catch(e){}
  sh.hidden=false;sh.querySelector('.bks-box').scrollTop=0};
 const close=()=>{sh.hidden=true};$('pksX').onclick=close;sh.addEventListener('click',e=>{if(e.target===sh)close()});
 f.onsubmit=e=>{e.preventDefault();const n=$('pName').value.trim(),ph=$('pPhone').value.trim();
  try{localStorage.setItem('mt_me',JSON.stringify({n,p:ph}))}catch(er){}
  const what=val($('pWhat'))[0],where=val($('pWhere')).concat($('pWhere2').value.trim()?[$('pWhere2').value.trim()]:[]),from=$('pFrom').value.trim(),when=$('pWhen').value.trim(),ppl=val($('pPpl'))[0];
  const L=['Здравствуйте! Подберите мне, пожалуйста, тур.',
   'Что хочу: '+(what||'пока не решил(а)'),'Куда: '+(where.length?where.join(', '):'посоветуйте'),
   'Откуда еду: '+(from||'—'),'Когда: '+(when||'даты гибкие'),'Сколько человек: '+(ppl||'—'),
   'Имя: '+n,'Контакт: '+ph];
  window.open('https://t.me/MAGTOURsales?text='+encodeURIComponent(L.join('\n')),'_blank');setTimeout(close,300)};
})();

/* затемнение под открытым окном раздела (телефон): отделяет окно от главной; нажатие мимо окна — закрыть */
(function(){const sc=$('scrim');if(sc)sc.addEventListener('click',()=>closeAll())})();

/* iPhone не слушается запрета зума в настройках страницы: щипок всё равно увеличивает, тяжёлая страница
   (видео, размытие) не выдерживает и Safari перезагружает сайт. Поэтому щипок и двойной тап гасим сами. */
(function(){const no=e=>e.preventDefault();['gesturestart','gesturechange','gestureend'].forEach(t=>document.addEventListener(t,no,{passive:false}));
 document.addEventListener('touchmove',e=>{if(e.touches.length>1)e.preventDefault()},{passive:false});
 let last=0;document.addEventListener('touchend',e=>{const n=Date.now();if(n-last<300&&!e.target.closest('input,textarea,select,a,button,[data-i]'))e.preventDefault();last=n},{passive:false})})();

/* заставка: пока грузится, кнопка сама показывает загрузку (заполняется); нажали раньше времени — кнопка качнётся и скажет «секунду» */
(function(){const go=$('inGo'),box=go&&go.parentNode;if(!box)return;
 box.addEventListener('pointerdown',e=>{if(!go.disabled)return;const r=go.getBoundingClientRect();if(e.clientY<r.top-20||e.clientY>r.bottom+20)return;
  go.classList.remove('shake');void go.offsetWidth;go.classList.add('shake');const t=go.textContent;go.dataset.wait='1';
  const P=$('inP');if(P){P.classList.add('hint');P.textContent='Секунду, лес почти загрузился…';clearTimeout(box._h);box._h=setTimeout(()=>P.classList.remove('hint'),2200)}})})();

/* Карточка тура в списке раздела — подробно, как на сайте МАГТУР: фото, дни и вид, группа/возраст/сложность, маршрут, описание, пометка, цена.
   Данные — INFO в data.js; если нет — маршрут собираем из программы по дням. */
const KIND={hike:'Пеший',bus:'Экскурсионный',horse:'Конный',ski:'Горнолыжный',rest:'Отдых'};
function routeOf(t){const I=INFO[t.id];if(I&&I.r)return I.r;const P=window.PROG&&PROG[t.id];if(!P)return'';
 const skip=/свободн|отъезд|возвращ|выезд|домой|прилёт|прилет|встреча|трансфер|отдых|прощан/i;
 return P.map(d=>d[1]).filter(x=>x&&!skip.test(x)).slice(0,6).map(x=>x.charAt(0).toUpperCase()+x.slice(1)).join(' ➔ ')}
function trRow(t,ti,n){const I=INFO[t.id]||{},r=routeOf(t),dn=`${t.d} ${plural(t.d,'день','дня','дней')}${t.n?` / ${t.n} ${plural(t.n,'ночь','ночи','ночей')}`:''}`;
 const chips=[I.g?`группа до ${I.g} человек`:'',`от ${I.a||t.age} лет`,I.s?`<em class="h">сложность: ${I.s}/10</em>`:(DIFF[t.diff]?`<em class="h">нагрузка: ${DIFF[t.diff]}</em>`:'')].filter(Boolean).map(c=>c.startsWith('<em')?c:`<em>${c}</em>`).join('');
 /* кому подходит и где (FOR — из анкеты Умара): «С детьми», «Компаниям», «Школьникам», «Джипинг»; место — вместо республики, если мест одно-два */
 const FO=(typeof FOR!=='undefined'&&FOR[t.id])||{w:[],p:[],j:''},fors=[FO.w.includes('fam')?'С детьми':'',FO.w.includes('corp')?'Компаниям':'',FO.w.includes('school')?'Школьникам':'',FO.j==='y'?'Джипинг':''].filter(Boolean).map(x=>`<em class="f">${x}</em>`).join('');
 const where=FO.p.length&&FO.p.length<=2?FO.p.join(', '):t.reg;
 return `<button type="button" class="tr tr3" data-id="${t.id}"${n>1?` data-n="${ti+1} из ${n}"`:''} style="--k:${Math.min(ti,8)}">
 <span class="t3-w"><img class="t3-i" src="${t.img}" alt="" decoding="async" onload="this.classList.add('ok')">${where?`<span class="t3-rg"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 0 1 13 0c0 5.4-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.3"/></svg>${esc(where)}</span>`:''}</span>
 <span class="t3-b"><small class="t3-k">${dn} · ${KIND[t.type]||''}</small><b class="t3-t">${short(t.name)}</b>
 <span class="t3-c">${chips}${fors}</span>
 ${r?`<span class="t3-r" aria-label="Маршрут: ${esc(r)}">${routeShort(r)}</span>`:''}
 ${I.d?`<span class="t3-d">${esc(I.d)}</span>`:''}
 ${I.n?`<span class="t3-n">${esc(I.n)}</span>`:''}
 <span class="t3-p">${t.price?`<b>от ${rub(t.price)}</b>${t.old?`<s>${rub(t.old)}</s>`:''}`:''}<span class="t3-go">Подробнее →</span></span></span></button>`}

/* маршрут в карточке списка — просто и понятно без прокрутки: старт ··· «ещё N мест» ··· финиш (весь маршрут — в программе тура) */
function routeShort(r){const A=r.split(/\s*[➔→]\s*/).filter(Boolean);if(A.length<=3)return A.map((x,i)=>`<b class="${i===0?'s':i===A.length-1?'e':''}">${esc(x)}</b>`).join('');
 const m=A.length-2;return `<b class="s">${esc(A[0])}</b><em class="t3-more">ещё ${m} ${plural(m,'место','места','мест')} в пути</em><b class="e">${esc(A[A.length-1])}</b>`}

/* Гитарист у ствола: нажали — маленькое облачко с короткой фразой (по очереди), само исчезает через 4 с */
(function(){const g=$('gtr');if(!g)return;g.removeAttribute('aria-hidden');g.setAttribute('role','button');g.setAttribute('aria-label','Гитарист');
 const L=['Я играю — а вы выбирайте тур спокойно 🎶','Не спешите. Горы подождут.','Наслаждайтесь — у вас всё время мира.','Выберете тур — сыграю громче 🙂'];let i=0,T=0;
 const b=document.createElement('span');b.className='gt-say';b.setAttribute('aria-live','polite');g.parentNode.appendChild(b);
 const place=()=>{const r=g.getBoundingClientRect(),P=g.parentNode.getBoundingClientRect();b.style.left=(r.left-P.left+r.width*.1)+'px';b.style.top=(r.top-P.top+r.height*.35)+'px'};
 g.addEventListener('click',e=>{e.stopPropagation();place();b.textContent=L[i++%L.length];b.classList.remove('on');void b.offsetWidth;b.classList.add('on');clearTimeout(T);T=setTimeout(()=>b.classList.remove('on'),4000)})})();

/* Нажали на живое видео в шапке раздела — голос героя: козлёнок блеет, белка цокает (если звук сайта не выключен) */
(function(){const SND={'t:horse':'audio/goat4.mp3','t:ski':'audio/squirrel.mp3','r:kbr':'audio/marmot.mp3','all:':'audio/all.mp3','t:hike':'audio/fox.mp3','t:rest':'audio/bear.mp3','t:bus':'audio/kid.mp3'},RAW={},BUF={},A={};
 /* звук скачан заранее и распакован в память — по нажатию играет сразу, без задержки */
 Object.values(SND).forEach(u=>{RAW[u]=fetch(u).then(r=>r.arrayBuffer()).catch(()=>null);const a=new Audio(u);a.preload='auto';A[u]=a});
 const dec=u=>{const c=window.__actx;if(!c||BUF[u])return;RAW[u].then(b=>b&&c.decodeAudioData(b.slice(0),x=>{BUF[u]=x},()=>{}))};
 const prep=()=>Object.keys(SND).forEach(k=>dec(SND[k]));
 document.addEventListener('pointerdown',prep,{passive:true,capture:true});const iv=setInterval(()=>{if(window.__actx){prep();clearInterval(iv)}},800);
 function play(u){const c=window.__actx,m=window.__amaster;
  if(c&&m&&BUF[u]){if(c.state!=='running')c.resume();const s=c.createBufferSource(),g=c.createGain();g.gain.value=.75;s.buffer=BUF[u];s.connect(g);g.connect(m);s.start();return}
  const a=A[u];a.volume=.75;try{a.currentTime=0}catch(e){}const p=a.play();if(p&&p.catch)p.catch(()=>{})}
 document.addEventListener('pointerdown',e=>{const v=e.target.closest&&e.target.closest('.ch-still video');if(!v||document.documentElement.classList.contains('muted'))return;
  const src=SND[openC];if(!src)return;play(src);
  v.parentNode.classList.remove('bump');void v.offsetWidth;v.parentNode.classList.add('bump')})})();

/* Защита фото от скачивания: без меню «Сохранить картинку», без перетаскивания, без горячих клавиш инструментов разработчика.
   Полностью запретить нельзя (скриншот, меню браузера), но обычному человеку скачать станет сложно. */
(function(){const no=e=>{e.preventDefault();return false};
 document.addEventListener('contextmenu',no);document.addEventListener('dragstart',e=>{if(e.target.closest&&e.target.closest('img,video'))no(e)});
 document.addEventListener('keydown',e=>{const k=(e.key||'').toLowerCase(),m=e.ctrlKey||e.metaKey;
  if(e.key==='F12'||(m&&e.shiftKey&&['i','j','c','k','e','m'].includes(k))||(m&&e.altKey&&['i','j','c','u','k'].includes(k))||(m&&['u','s','p'].includes(k)))no(e)},true);
 /* видео: без кнопки «Скачать» и без «картинки в картинке» (Chrome, Android, Safari) */
 const lock=v=>{v.setAttribute('controlsList','nodownload noplaybackrate noremoteplayback');v.setAttribute('disablePictureInPicture','');v.setAttribute('disableRemotePlayback','');v.removeAttribute('controls')};
 document.querySelectorAll('video').forEach(lock);new MutationObserver(M=>M.forEach(r=>r.addedNodes.forEach(n=>{if(n.nodeType!==1)return;if(n.tagName==='VIDEO')lock(n);n.querySelectorAll&&n.querySelectorAll('video').forEach(lock)}))).observe(document.body,{childList:true,subtree:true});
 /* Android: долгое нажатие на картинку не открывает меню */
 document.addEventListener('touchstart',e=>{const t=e.target;if(t.tagName==='IMG'||t.tagName==='VIDEO')t.style.webkitTouchCallout='none'},{passive:true})})();

/* Заранее, в фоне и без рывков: после входа, когда браузер свободен, по одному загружаем обложки туров и шапки разделов,
   а живые видео разделов (белка, козлёнок, лисёнок) держим готовыми — окно открывается сразу, видео сразу играет */
const VID={};
(function(){let done=false;
 const idle=f=>(window.requestIdleCallback?requestIdleCallback(f,{timeout:1500}):setTimeout(f,200));
 function videos(){if(window.LITE&&LITE())return;const Q=Object.entries(STILL).filter(([k])=>document.querySelector(`.gi[data-c="${k}"]`)).map(([,x])=>x);let qi=0;
  /* по одному: iPhone плохо грузит много видео сразу */
  const one=()=>{if(qi>=Q.length)return;const [n,al]=Q[qi++];if(VID[n]){one();return}const v=document.createElement('video');v.muted=true;v.loop=true;v.playsInline=true;v.setAttribute('playsinline','');v.setAttribute('muted','');v.preload='auto';v.poster='gear/'+n+'.webp';v.setAttribute('aria-label',al);
  v.setAttribute('controlsList','nodownload');v.setAttribute('disablePictureInPicture','');
  v.innerHTML=`<source src="gear/${n}.mp4" type="video/mp4"><source src="gear/${n}.webm" type="video/webm">`;let nx=false;const nextOne=()=>{if(nx)return;nx=true;idle(one)};v.addEventListener('canplaythrough',nextOne,{once:true});v.addEventListener('error',nextOne,{once:true});setTimeout(nextOne,8000);v.load();VID[n]=v};one()}
 function imgs(){if(window.LITE&&LITE())return;const U=new Set();T.forEach(t=>U.add(t.img));Object.keys(CATX).forEach(k=>U.add('img/cat/'+(k==='all:'?'all':k.replace(':','-'))+'.webp'));
  const L=[...U];let i=0;const next=()=>{if(i>=L.length)return;const im=new Image();im.decoding='async';im.onload=im.onerror=next;im.src=L[i++]};next();next()}
 function go(){if(done)return;done=true;idle(videos);setTimeout(()=>imgs1(),1500)}
 let im0=false;const imgs1=()=>{if(im0)return;im0=true;imgs()};const b=$('inGo');if(b)b.addEventListener('click',()=>{setTimeout(imgs1,2600);setTimeout(go,2500)});setTimeout(go,12000)})();
/* окно раздела: вместо нового видео ставим уже загруженное — играет сразу, без «фото, потом видео» */
function useReadyVideo(p,k){const st=STILL[k];if(!st)return;const old=p.querySelector('.ch-still video');if(!old)return;
 const c=VID[st[0]];let v=old;
 /* готовое видео берём, только если оно реально загрузилось; иначе оставляем новое — оно грузится само */
 if(c&&!c.error&&c.readyState>=3){old.replaceWith(c);v=c;try{v.currentTime=0}catch(e){}}
 kick(v)}
/* запуск видео надёжно: сразу, когда сможет, и при первом касании (iPhone в режиме энергосбережения не даёт автозапуск) */
function kick(v){if(!v)return;v.muted=true;v.playsInline=true;const go=()=>{if(!v.isConnected||!v.paused)return;const pr=v.play();if(pr&&pr.catch)pr.catch(()=>{})};
 go();['loadeddata','canplay'].forEach(e=>v.addEventListener(e,go,{once:true}));
 const panel=v.closest('.panel');if(panel){const t=()=>{go();if(!v.paused)['touchstart','pointerdown','scroll'].forEach(e=>panel.removeEventListener(e,t))};['touchstart','pointerdown','scroll'].forEach(e=>panel.addEventListener(e,t,{passive:true}))}
 let n=0;const iv=setInterval(()=>{if(!v.isConnected||++n>10){clearInterval(iv);return}if(v.paused)go();else if(v.readyState<3&&v.networkState===3){v.load();go()}},700)}
/* своя полоса прокрутки для открытого окна раздела: видно, что можно листать, и где ты сейчас */
(function(){const s=document.createElement('div');s.className='sbar';s.innerHTML='<i></i>';document.body.appendChild(s);const th=s.firstChild;let drag=null;
 function tick(){const p=document.querySelector('.panel.on');let show=false;
  if(p&&p.scrollHeight>p.clientHeight+4){const r=p.getBoundingClientRect(),pad=Math.min(22,r.height*.06),H=r.height-pad*2;
   if(H>60){show=true;s.style.left=(r.right-11)+'px';s.style.top=(r.top+pad)+'px';s.style.height=H+'px';
    const h=Math.max(34,H*p.clientHeight/p.scrollHeight),max=p.scrollHeight-p.clientHeight;
    th.style.height=h+'px';th.style.top=((H-h)*Math.min(1,p.scrollTop/max))+'px';s._p=p;s._H=H;s._h=h}}
  s.classList.toggle('on',show);requestAnimationFrame(tick)}
 requestAnimationFrame(tick);
 const go=y=>{const p=s._p;if(!p)return;const r=s.getBoundingClientRect(),f=Math.max(0,Math.min(1,(y-r.top-s._h/2)/(s._H-s._h)));p.scrollTop=f*(p.scrollHeight-p.clientHeight)};
 s.addEventListener('pointerdown',e=>{e.preventDefault();e.stopPropagation();drag=1;s.classList.add('drag');s.setPointerCapture(e.pointerId);go(e.clientY)});
 s.addEventListener('pointermove',e=>{if(drag)go(e.clientY)});
 const up=()=>{drag=null;s.classList.remove('drag')};s.addEventListener('pointerup',up);s.addEventListener('pointercancel',up);
 s.addEventListener('click',e=>e.stopPropagation())})();

/* «Что надеть» — куртка на дереве: советы по одежде на каждый сезон, туры сезона берутся из каталога (месяцы тура) */
function wearHTML(){
 const S=[
  ['Лето','июнь — август','днём +20…+28 в долинах, на высоте 3000 м — около 0 и ветер',[6,7,8],
   ['Слои: лёгкая футболка из синтетики, флиска, мембранная куртка от дождя и ветра','Треккинговые ботинки — разношенные, с хорошей подошвой','Кепка, солнечные очки, крем SPF 50 — в горах солнце жжёт сильнее','Лёгкая шапка и перчатки — на Эльбрусе и у ледников снег даже в июле','Для конных туров: плотные штаны без швов по внутренней стороне и обувь с каблуком']],
  ['Осень','сентябрь — ноябрь','днём +10…+18, утром бывает ноль, в ноябре первый снег',[9,10,11],
   ['Термобельё и тёплая флиска — утро и вечер холодные','Пуховый жилет или лёгкий пуховик, непромокаемая куртка','Водонепроницаемые ботинки — тропы мокрые от росы и дождя','Шапка, бафф и перчатки','Красивее всего Домбай и Архыз в золотой листве — возьмите запасную батарейку для телефона']],
  ['Зима','декабрь — март','в посёлках −5…−10, на склонах до −20 с ветром',[12,1,2,3],
   ['Термобельё, флис, горнолыжная куртка и штаны с мембраной','Маска и шлем (можно взять в прокате), варежки, бафф на шею','Тёплые зимние ботинки на нескользящей подошве','Крем от солнца и гигиеническая помада — снег отражает солнце','Для зимней джигитовки — тёплые штаны и обувь, в которой удобно в стремени']],
  ['Весна','апрель — май','в долинах +12…+22, в горах ещё лежит снег, погода быстро меняется',[4,5],
   ['Ветровка и тёплая кофта — в один день бывает и солнце, и град','Удобная непромокаемая обувь','Лёгкая шапка — на смотровых площадках ветрено','Для КМВ и экскурсий — удобные кроссовки: много ходьбы по городу и паркам','Весной цветут рододендроны и бегут водопады — самое время для фото']]];
 const now=new Date().getMonth()+1;
 const card=([n,mo,t,M,L])=>{const tours=T.filter(x=>x.m&&x.m.some(m=>M.includes(m)));const cur=M.includes(now);
  return `<div class="wr-s${cur?' now':''}"><div class="wr-h"><b>${n}</b><small>${mo}</small>${cur?'<i>сейчас</i>':''}</div><p class="wr-t">${t}</p><ul>${L.map(x=>`<li>${x}</li>`).join('')}</ul>${tours.length?`<p class="wr-k">Туры сезона: ${tours.length}</p><div class="wr-c">${tours.slice(0,6).map(x=>`<span>${short(x.name)}</span>`).join('')}${tours.length>6?`<span>ещё ${tours.length-6}</span>`:''}</div>`:''}</div>`};
 return `<div class="ch"><div class="wr-top"><img src="gear/jacket.webp" alt=""><div><small>4 сезона</small><h3>Что надеть</h3><p>Горы Кавказа меняют погоду за час. Главное правило — слои: снять или надеть, а не мёрзнуть и не потеть.</p></div><button type="button" class="glx ch-x" aria-label="Свернуть">✕</button></div></div>
 <div class="wr">${S.map(card).join('')}</div>
 <div class="wr-all"><b>Всегда с собой:</b> паспорт, наличные (в горах не везде есть терминал), пауэрбанк, личная аптечка, термос, солнечные очки.</div>
 <div class="tr-end" style="--k:4"><div class="tr-end-h"><img src="icon.png" alt=""><div><b>Сомневаетесь, что взять?</b><small>Напишите — гид МАГТУР скажет, что нужно именно в вашем туре</small></div></div><button type="button" class="btn solid" data-act="book" data-k="all:">Подобрать тур</button></div>`}

/* Подробности тура как на сайте МАГТУР: что входит, что оплачивается отдельно, что взять, жильё, встреча */
function detHTML(t){const D=typeof DET!=='undefined'&&DET[t.id];if(!D)return'';const li=a=>`<ul>${a.map(x=>`<li>${esc(x)}</li>`).join('')}</ul>`;
 const box=(cls,ttl,body,open)=>`<details class="dt-b ${cls}"${open?' open':''}><summary>${ttl}</summary>${body}</details>`;
 const paid=[...(D.exc||[]),...(D.extra||[])];
 return `<div class="dt">${D.note?`<p class="dt-n">${esc(D.note)}</p>`:''}
 ${D.inc?box('ok','Входит в стоимость',li(D.inc),1):''}
 ${paid.length?box('pay','Оплачивается отдельно',li(paid),1):''}
 ${D.stay||D.meet?box('stay','Жильё и встреча',`${D.stay?`<p><b>Проживание:</b> ${esc(D.stay)}</p>`:''}${D.meet?`<p><b>Встреча:</b> ${esc(D.meet)}</p>`:''}`,0):''}
 ${D.bring?box('bag','Что взять с собой',li(D.bring),0):''}</div>`}
