/* ЧЕРНОВИК «простой вход»: одна кнопка «Выбрать тур» → спокойные кнопки-вещи → раздел: видео (картинка сразу,
   видео плавно поверх), полоса месяцев с числом туров, список туров. Карточка тура открывается как обычно (app.js). */
(function(){
 const W=[['t:hike','boots','Пешком','hike_loop4'],['t:bus','camera','Экскурсии','exc_loop'],['t:horse','bridle','Верхом','horse_loop4'],['t:ski','ski','Горные лыжи','ski_loop4'],['t:rest','mug','Ретрит и отдых','rest_loop'],['all:','pack','Все туры','all_loop2']];
 const MS3=['Янв','Фев','Мар','Апр','Май','Июн','Июл','Авг','Сен','Окт','Ноя','Дек'],MN=['январь','февраль','март','апрель','май','июнь','июль','август','сентябрь','октябрь','ноябрь','декабрь'];
 const sp=document.createElement('div');sp.className='sp';sp.innerHTML='<div class="sp-box" role="dialog" aria-modal="true"><button class="sp-x" type="button" aria-label="Закрыть">✕</button><div class="sp-in"></div></div>';document.body.appendChild(sp);
 const box=sp.querySelector('.sp-in'),scr=sp.querySelector('.sp-box');
 scr.addEventListener("scroll",()=>scr.classList.toggle("scr",scr.scrollTop>40),{passive:true});
 const open=()=>{sp.classList.add('on');document.documentElement.style.overflow='hidden'};
 const close=()=>{sp.classList.remove('on');document.documentElement.style.overflow='';box.innerHTML=''};
 sp.addEventListener('click',e=>{if(e.target===sp||e.target.closest('.sp-x'))close()});
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&sp.classList.contains('on')&&$('md').hidden)close()});
 const inM=(t,m)=>!m||!t.m||t.m.includes(m);
 /* фильтры «С кем» и «Куда» (данные — FOR в data.js, из анкеты Умара). «Как» — это сами разделы-кнопки, «Когда» — полоса месяцев */
 const F={w:'',p:'',j:false},fo=t=>(typeof FOR!=='undefined'&&FOR[t.id])||{w:[],p:[],j:''};
 const WH=[['fam','С детьми'],['pair','Вдвоём'],['fr','С друзьями'],['solo','Один'],['corp','Компанией'],['school','Школьники'],['stud','Студенты']];
 const PL=['Архыз','Домбай','Теберда','Эльбрус','Мара и Хурзук','Кавминводы','Дагестан','Осетия','Чечня и Ингушетия'].map(x=>[x,x,t=>fo(t).p.includes(x)])
  .concat([['kchr','Карачаево-Черкесия',t=>t.rg.includes('kchr')],['kbr','Кабардино-Балкария',t=>t.rg.includes('kbr')]]);
 const okW=(t,w)=>!w||fo(t).w.includes(w),okP=(t,p)=>{if(!p)return true;const x=PL.find(y=>y[0]===p);return !x||x[2](t)},okJ=(t,j)=>!j||fo(t).j==='y';
 const ok=t=>okW(t,F.w)&&okP(t,F.p)&&okJ(t,F.j);
 window.spFilter=(w,p)=>{F.w=w||'';F.p=p||'';F.j=false};
 function chips(all,menu){
  const ch=(attr,v,l,n,on)=>`<button type="button" ${attr}="${v}"${on?' class="on"':''}${n||on?'':' disabled'}><b>${l}</b><i>${n}</i></button>`;
  const w=WH.map(([v,l])=>[v,l,all.filter(t=>okW(t,v)&&okP(t,menu?'':F.p)&&okJ(t,F.j)).length]).filter(x=>x[2]||F.w===x[0]);
  const pl=PL.map(([v,l,f])=>[v,l,all.filter(t=>f(t)&&okW(t,menu?'':F.w)&&okJ(t,F.j)).length]).filter(x=>x[2]||F.p===x[0]);
  const jn=all.filter(t=>fo(t).j==='y'&&okW(t,F.w)&&okP(t,F.p)).length;
  return `<div class="sp-fl"><div class="sp-fr"><span>С кем</span><div class="sp-ch">${w.map(x=>ch('data-fw',x[0],x[1],x[2],!menu&&F.w===x[0])).join('')}</div></div>
<div class="sp-fr"><span>Куда</span><div class="sp-ch">${pl.map(x=>ch('data-fp',x[0],x[1],x[2],!menu&&F.p===x[0])).join('')}</div></div>
${menu?'':`<div class="sp-fr sp-fx">${jn||F.j?ch('data-fj','1','С джипингом',jn,F.j):''}${F.w||F.p||F.j?'<button type="button" class="sp-rs" data-fr="1">Сбросить фильтры</button>':''}</div>`}</div>`}
 const tours=n=>`${n} ${plural(n,'тур','тура','туров')}`;
 /* видео разделов грузятся целиком ещё на заставке («Загрузка …%» ждёт их), потом играют сразу и в полном качестве */
 window.SP_WAIT=!(window.LITE&&LITE());const BLOB={},size={},got={};const preload=()=>{};
 const pct=()=>{const L=W.length;let s=0;W.forEach(w=>{const f=w[3];s+=size[f]?Math.min(1,(got[f]||0)/size[f]):(BLOB[f]?1:0)});window.SP_PCT=s/L*100};
 if(window.onLite)onLite(()=>{window.SP_WAIT=false;window.SP_READY=true;window.SP_PCT=100});
 /* медленный интернет: если за 5 с видео не догрузились наполовину — лёгкий режим */
 setTimeout(()=>{if(!window.SP_READY&&(window.SP_PCT||0)<50&&window.goLite)goLite('slow')},5000);
 if(window.SP_WAIT)Promise.all(W.map(w=>{const f=w[3],u=`gear/${f}.mp4`;return fetch(u).then(async r=>{if(!r.ok)throw 0;size[f]=+r.headers.get('content-length')||0;
   if(!r.body||!size[f]){BLOB[f]=URL.createObjectURL(await r.blob());pct();return}
   const rd=r.body.getReader(),parts=[];for(;;){const {done,value}=await rd.read();if(done)break;parts.push(value);got[f]=(got[f]||0)+value.length;pct()}
   BLOB[f]=URL.createObjectURL(new Blob(parts,{type:'video/mp4'}));pct()}).catch(()=>{BLOB[f]=u;pct()})})).then(()=>{window.SP_PCT=100;window.SP_READY=true});
 function hero(f,alt){if(window.LITE&&LITE())return `<div class="sp-hd"><img src="gear/${f}_sp.webp" alt="${alt}"></div>`;const v=`<div class="sp-hd"><img src="gear/${f}_sp.webp" alt="${alt}"><video muted loop playsinline autoplay preload="auto" src="${BLOB[f]||`gear/${f}.mp4`}" aria-hidden="true"></video></div>`;return v}
 function startHero(){const v=box.querySelector('.sp-hd video');if(!v)return;const on=()=>v.classList.add('on');v.addEventListener('playing',on,{once:true});if(window.kick)kick(v);else v.play().catch(()=>{});if(!v.paused&&v.readyState>2)on()}
 function cats(){
  box.innerHTML=`<p class="sp-st">МАГТУР · ${tours(T.length)}</p><h3>Подберём тур</h3>${chips(T,true)}<h4 class="sp-h4">Или как хотите отдыхать</h4><div class="sp-cats">${W.map(w=>`<button type="button" class="sp-cat" data-k="${w[0]}"><img class="sp-i" src="gear/${w[1]}.webp" alt=""><b>${w[2]}</b><small>${tours(pick(w[0]).length)}</small></button>`).join('')}</div>`;
  box.querySelectorAll('.sp-cat').forEach(b=>b.onclick=()=>cat(b.dataset.k,0));
  box.querySelectorAll('[data-fw]').forEach(b=>b.onclick=()=>{spFilter(b.dataset.fw,'');cat('all:',0)});
  box.querySelectorAll('[data-fp]').forEach(b=>b.onclick=()=>{spFilter('',b.dataset.fp);cat('all:',0)});scr.scrollTop=0;preload()}
 function cat(k,m){
  const w=W.find(x=>x[0]===k),all=pick(k).slice().sort((a,b)=>(a.price||1e9)-(b.price||1e9)),CX=CATX[k]||CATX['all:'];
  const base=all.filter(ok),cnt=MS3.map((_,i)=>base.filter(t=>inM(t,i+1)).length),L=base.filter(t=>inM(t,m));
  const keep=box.querySelector('.sp-hd')&&box.dataset.k===k;
  const strip=`<div class="sp-ms" role="group" aria-label="Месяц"><button type="button" data-m="0"${m?'':' class="on"'}><b>Все</b><i>${base.length}</i></button>${MS3.map((s,i)=>`<button type="button" data-m="${i+1}"${cnt[i]?'':' disabled'}${m===i+1?' class="on"':''}><b>${s}</b><i>${cnt[i]||'—'}</i></button>`).join('')}</div>`;
  const none=`<div class="sp-none"><b>Таких туров пока нет</b><small>Расскажите, что хотите, — МАГТУР соберёт тур под вас</small><a class="sp-tg" href="https://t.me/MAGTOURsales" target="_blank" rel="noopener">Написать в Telegram</a><button type="button" class="sp-rs" data-fr="1">Сбросить фильтры</button></div>`;
  const body=`${chips(all,false)}<p class="sp-st">${m?MN[m-1]+' · ':''}${tours(L.length)}</p>${strip}<div class="sp-l">${L.length?L.map((t,i)=>trRow(t,i,0)).join(''):none}</div>`;
  if(keep){box.querySelector('.sp-body').innerHTML=body}
  else{box.dataset.k=k;box.innerHTML=`<button class="sp-back" type="button"><span>←</span>Все разделы</button>${hero(w[3],w[2])}<h3>${w[2]}</h3><p class="sp-p">${CX[1]}</p><div class="sp-body">${body}</div>`;
   box.querySelector('.sp-back').onclick=cats;scr.scrollTop=0;startHero()}
  box.querySelectorAll('.sp-ms button').forEach(b=>b.onclick=()=>{const v=+b.dataset.m;cat(k,v===m?0:v)});
  const re=()=>cat(k,m&&cnt[m-1]?m:0);
  box.querySelectorAll('.sp-body [data-fw]').forEach(b=>b.onclick=()=>{F.w=F.w===b.dataset.fw?'':b.dataset.fw;re()});
  box.querySelectorAll('.sp-body [data-fp]').forEach(b=>b.onclick=()=>{F.p=F.p===b.dataset.fp?'':b.dataset.fp;re()});
  box.querySelectorAll('.sp-body [data-fj]').forEach(b=>b.onclick=()=>{F.j=!F.j;re()});
  box.querySelectorAll('.sp-body [data-fr]').forEach(b=>b.onclick=()=>{spFilter();re()});
  const on=box.querySelector('.sp-ms .on');if(on&&m)on.scrollIntoView({inline:'center',block:'nearest'})}
 document.addEventListener('click',e=>{const b=e.target.closest('[data-sp]');if(!b)return;e.preventDefault();
  if(typeof closeAll==='function')closeAll();open();cats()});
 /* «Выбрать тур» мигает (2 вспышки): через ~1,8 с после входа, ещё раз через ~6 с, и каждый раз, когда человек
    вернулся к ней прокруткой. После нажатия — больше не мигает (человек уже понял). */
 (function(){const b=document.querySelector('.sp-cta');if(!b)return;let used=false,seen=true,inside=false,away=false;
  const blink=()=>{if(used||!seen||!inside||sp.classList.contains('on'))return;b.classList.remove('blink');void b.offsetWidth;b.classList.add('blink')};
  if('IntersectionObserver' in window)new IntersectionObserver(e=>{const v=e[0].isIntersecting&&e[0].intersectionRatio>.6;
   if(v&&!seen&&away)setTimeout(blink,350);if(!e[0].isIntersecting)away=true;seen=v},{threshold:[0,.6,1]}).observe(b);
  b.addEventListener('animationend',e=>{if(e.animationName==='spBlink')b.classList.remove('blink')});
  b.addEventListener('click',()=>{used=true;b.classList.remove('blink')});
  const start=()=>{inside=true;setTimeout(blink,1800);setTimeout(blink,7800)};const g=$('inGo');if(g)g.addEventListener('click',start,{once:true});else start()})();
 /* полоска прокрутки справа: на странице (тёмная) и внутри окна разделов (золотая). Ползунок едет вниз/вверх
    вместе с прокруткой, его можно тянуть пальцем. */
 function bar(cls,S,ok,place){const b=document.createElement('div');b.className='sp-sb '+cls;b.setAttribute('aria-hidden','true');b.innerHTML='<i></i>';document.body.appendChild(b);
  const th=b.firstChild;let hide,drag=null;
  const pos=()=>{place&&place(b);const H=b.clientHeight,all=S.h(),h=Math.max(52,H*S.v()/Math.max(1,all));th.style.height=h+'px';th.style.transform=`translateY(${(H-h)*Math.min(1,S.y()/Math.max(1,all-S.v()))}px)`};
  const show=()=>{if(!ok()){b.classList.remove('on','act');return}pos();b.classList.add('on','act');clearTimeout(hide);hide=setTimeout(()=>{if(!drag)b.classList.remove('act')},1300)};
  th.addEventListener('pointerdown',e=>{e.preventDefault();th.setPointerCapture(e.pointerId);drag={y:e.clientY,s:S.y()};b.classList.add('act')});
  th.addEventListener('pointermove',e=>{if(!drag)return;const H=b.clientHeight-th.offsetHeight;S.to(drag.s+(e.clientY-drag.y)/Math.max(1,H)*(S.h()-S.v()))});
  const up=()=>{drag=null;show()};th.addEventListener('pointerup',up);th.addEventListener('pointercancel',up);
  addEventListener('resize',pos);return {show,hide:()=>b.classList.remove('on','act')}}
 const de=document.documentElement;
 const pg=bar('pg',{y:()=>scrollY,h:()=>de.scrollHeight,v:()=>innerHeight,to:y=>scrollTo(0,y)},()=>!de.classList.contains('locked')&&!sp.classList.contains('on')&&$('md').hidden);
 addEventListener('scroll',pg.show,{passive:true});
 const sb=bar('box',{y:()=>scr.scrollTop,h:()=>scr.scrollHeight,v:()=>scr.clientHeight,to:y=>scr.scrollTop=y},()=>sp.classList.contains('on')&&scr.scrollHeight>scr.clientHeight+40&&$('md').hidden,
  b=>{const r=scr.getBoundingClientRect();b.style.top=(r.top+70)+'px';b.style.height=Math.max(80,r.height-100)+'px';b.style.right=(innerWidth-r.right+4)+'px'});
 scr.addEventListener('scroll',sb.show,{passive:true});
 new MutationObserver(()=>{if(!sp.classList.contains('on'))sb.hide();else pg.hide()}).observe(sp,{attributes:true,attributeFilter:['class']});
 {const g=$('inGo');const go=()=>setTimeout(pg.show,1400);if(g)g.addEventListener('click',go,{once:true});else go()}
 /* сайт сохраняется в телефоне: повторный заход — мгновенно, даже без интернета */
 if('serviceWorker' in navigator&&location.protocol==='https:'&&/vizkod\.ru$/.test(location.hostname))addEventListener('load',()=>navigator.serviceWorker.register('sw.js').catch(()=>{}));
})();
/* вход из поиска: страница тура (tours/<тур>/) или ?tour=ID — после «Войти» сразу открывается карточка тура;
   подборка (tours/<вид>/) — окно «Выбрать тур» сразу на нужном разделе. Это тот же сайт, просто открытый «на месте» */
(function(){const q=new URLSearchParams(location.search).get('tour'),id=String(window.OPEN_TOUR||q||''),sec=window.SP_OPEN,sf=window.SP_F;
 /* у страниц в tours/ адрес основы — корень сайта (<base>), поэтому ссылки-якоря (#tours…) листаем сами */
 if(document.querySelector('base'))document.addEventListener('click',e=>{const a=e.target.closest('a[href^="#"]');if(!a)return;e.preventDefault();
  const el=a.getAttribute('href').length>1&&document.getElementById(a.getAttribute('href').slice(1));if(el)el.scrollIntoView({behavior:'smooth'})});
 const ok=/^\d+$/.test(id)&&T.some(t=>t.id==id);if(!ok&&!sec)return;
 const run=()=>{const pre=document.getElementById('seoPre');if(pre)pre.remove();
  if(ok){const b=document.createElement('button');b.className='tr';b.dataset.id=id;b.hidden=true;document.body.appendChild(b);b.click();b.remove()}
  else{if(sf&&window.spFilter)spFilter(sf.w,sf.p);const c=document.querySelector('.sp-cta');if(c)c.click();if(sec!=='menu')setTimeout(()=>{const k=document.querySelector(`.sp-cat[data-k="${sec}"]`);if(k)k.click()},60)}};
 const wait=()=>{if(document.documentElement.classList.contains('locked'))return setTimeout(wait,200);setTimeout(run,700)};
 const g=document.getElementById('inGo');if(g)g.addEventListener('click',()=>setTimeout(wait,300),{once:true});else addEventListener('load',wait)})();
