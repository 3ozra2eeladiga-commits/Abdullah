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
 const tours=n=>`${n} ${plural(n,'тур','тура','туров')}`;
 /* видео разделов грузятся целиком ещё на заставке («Загрузка …%» ждёт их), потом играют сразу и в полном качестве */
 window.SP_WAIT=true;const BLOB={},size={},got={};const preload=()=>{};
 const pct=()=>{const L=W.length;let s=0;W.forEach(w=>{const f=w[3];s+=size[f]?Math.min(1,(got[f]||0)/size[f]):(BLOB[f]?1:0)});window.SP_PCT=s/L*100};
 Promise.all(W.map(w=>{const f=w[3],u=`gear/${f}.mp4`;return fetch(u).then(async r=>{if(!r.ok)throw 0;size[f]=+r.headers.get('content-length')||0;
   if(!r.body||!size[f]){BLOB[f]=URL.createObjectURL(await r.blob());pct();return}
   const rd=r.body.getReader(),parts=[];for(;;){const {done,value}=await rd.read();if(done)break;parts.push(value);got[f]=(got[f]||0)+value.length;pct()}
   BLOB[f]=URL.createObjectURL(new Blob(parts,{type:'video/mp4'}));pct()}).catch(()=>{BLOB[f]=u;pct()})})).then(()=>{window.SP_PCT=100;window.SP_READY=true});
 function hero(f,alt){const v=`<div class="sp-hd"><img src="gear/${f}_sp.webp" alt="${alt}"><video muted loop playsinline autoplay preload="auto" src="${BLOB[f]||`gear/${f}.mp4`}" aria-hidden="true"></video></div>`;return v}
 function startHero(){const v=box.querySelector('.sp-hd video');if(!v)return;const on=()=>v.classList.add('on');v.addEventListener('playing',on,{once:true});if(window.kick)kick(v);else v.play().catch(()=>{});if(!v.paused&&v.readyState>2)on()}
 function cats(){
  box.innerHTML=`<p class="sp-st">МАГТУР · ${tours(T.length)}</p><h3>Как хотите отдыхать?</h3><div class="sp-cats">${W.map(w=>`<button type="button" class="sp-cat" data-k="${w[0]}"><img class="sp-i" src="gear/${w[1]}.webp" alt=""><b>${w[2]}</b><small>${tours(pick(w[0]).length)}</small></button>`).join('')}</div>`;
  box.querySelectorAll('.sp-cat').forEach(b=>b.onclick=()=>cat(b.dataset.k,0));scr.scrollTop=0;preload()}
 function cat(k,m){
  const w=W.find(x=>x[0]===k),all=pick(k).slice().sort((a,b)=>(a.price||1e9)-(b.price||1e9)),CX=CATX[k]||CATX['all:'];
  const cnt=MS3.map((_,i)=>all.filter(t=>inM(t,i+1)).length),L=all.filter(t=>inM(t,m));
  const keep=box.querySelector('.sp-hd')&&box.dataset.k===k;
  const strip=`<div class="sp-ms" role="group" aria-label="Месяц"><button type="button" data-m="0"${m?'':' class="on"'}><b>Все</b><i>${all.length}</i></button>${MS3.map((s,i)=>`<button type="button" data-m="${i+1}"${cnt[i]?'':' disabled'}${m===i+1?' class="on"':''}><b>${s}</b><i>${cnt[i]||'—'}</i></button>`).join('')}</div>`;
  const body=`<p class="sp-st">${m?MN[m-1]+' · ':''}${tours(L.length)}</p>${strip}<div class="sp-l">${L.map((t,i)=>trRow(t,i,0)).join('')}</div>`;
  if(keep){box.querySelector('.sp-body').innerHTML=body}
  else{box.dataset.k=k;box.innerHTML=`<button class="sp-back" type="button"><span>←</span>Все разделы</button>${hero(w[3],w[2])}<h3>${w[2]}</h3><p class="sp-p">${CX[1]}</p><div class="sp-body">${body}</div>`;
   box.querySelector('.sp-back').onclick=cats;scr.scrollTop=0;startHero()}
  box.querySelectorAll('.sp-ms button').forEach(b=>b.onclick=()=>{const v=+b.dataset.m;cat(k,v===m?0:v)});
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
 /* полоска справа: показывает, где ты на дереве — ползунок едет вниз/вверх вместе с прокруткой; его можно тянуть пальцем */
 (function(){const bar=document.createElement('div');bar.className='sp-sb';bar.setAttribute('aria-hidden','true');bar.innerHTML='<i></i>';document.body.appendChild(bar);
  const th=bar.firstChild;let hide,drag=null;
  const max=()=>Math.max(1,document.documentElement.scrollHeight-innerHeight);
  const pos=()=>{const H=bar.clientHeight,h=Math.max(34,H*innerHeight/document.documentElement.scrollHeight);th.style.height=h+'px';th.style.transform=`translateY(${(H-h)*Math.min(1,scrollY/max())}px)`};
  const show=()=>{if(document.documentElement.classList.contains('locked')||sp.classList.contains('on'))return;bar.classList.add('on','act');clearTimeout(hide);hide=setTimeout(()=>{if(!drag)bar.classList.remove('act')},1200)};
  addEventListener('scroll',()=>{pos();show()},{passive:true});addEventListener('resize',pos);
  th.addEventListener('pointerdown',e=>{e.preventDefault();th.setPointerCapture(e.pointerId);drag={y:e.clientY,s:scrollY};bar.classList.add('act')});
  th.addEventListener('pointermove',e=>{if(!drag)return;const H=bar.clientHeight-th.offsetHeight;scrollTo(0,drag.s+(e.clientY-drag.y)/Math.max(1,H)*max())});
  const up=()=>{drag=null;show()};th.addEventListener('pointerup',up);th.addEventListener('pointercancel',up);
  const g=$('inGo');const go=()=>setTimeout(()=>{pos();show()},1400);if(g)g.addEventListener('click',go,{once:true});else go()})();
})();
