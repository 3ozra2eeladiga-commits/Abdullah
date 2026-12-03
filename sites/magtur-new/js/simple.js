/* ЧЕРНОВИК «простой вход»: «Подобрать тур» — 2 вопроса и готовый список; «Все туры» — большие живые разделы
   (видео со зверями, как на дереве) → раздел: видео, описание, туры. Карточка тура открывается как обычно (app.js). */
(function(){
 const W=[['t:hike','boots','Пешком'],['t:bus','camera','Экскурсии'],['t:horse','bridle','Верхом'],['t:ski','ski','Горные лыжи'],['t:rest','mug','Ретрит и отдых']];
 const ico=k=>{const w=W.find(x=>x[0]===k);return `<img class="sp-i" src="gear/${w?w[1]:'pack'}.webp" alt="">`};
 const MN=['Январь','Февраль','Март','Апрель','Май','Июнь','Июль','Август','Сентябрь','Октябрь','Ноябрь','Декабрь'];
 const sp=document.createElement('div');sp.className='sp';sp.innerHTML='<div class="sp-box" role="dialog" aria-modal="true"><button class="sp-x" type="button" aria-label="Закрыть">✕</button><div class="sp-in"></div></div>';document.body.appendChild(sp);
 const box=sp.querySelector('.sp-in'),scr=sp.querySelector('.sp-box');let A={};
 const open=()=>{sp.classList.add('on');document.documentElement.style.overflow='hidden'};
 const close=()=>{sp.classList.remove('on');document.documentElement.style.overflow='';box.innerHTML=''};
 sp.addEventListener('click',e=>{if(e.target===sp||e.target.closest('.sp-x'))close()});
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&sp.classList.contains('on')&&$('md').hidden)close()});
 const inM=(t,m)=>!m||!t.m||t.m.includes(m);
 const cnt=k=>pick(k).length;
 const vid=(k,cls)=>{const s=STILL[k];return s?`<video class="${cls}" autoplay muted loop playsinline preload="metadata" poster="gear/${s[0]}.webp" aria-label="${s[1]}"><source src="gear/${s[0]}.mp4" type="video/mp4"><source src="gear/${s[0]}.webm" type="video/webm"></video>`:''};
 const go=()=>{scr.scrollTop=0;box.querySelectorAll('video').forEach(v=>window.kick?kick(v):v.play&&v.play().catch(()=>{}))};
 const list=a=>`<div class="sp-l">${a.map((t,i)=>trRow(t,i,0)).join('')}</div>`;
 /* разделы — большие живые карточки */
 function cats(){
  box.innerHTML=`<p class="sp-st">МАГТУР · ${T.length} ${plural(T.length,'тур','тура','туров')}</p><h3>Как хотите отдыхать?</h3><div class="sp-cats">${W.map(w=>`<button type="button" class="sp-cat" data-k="${w[0]}">${ico(w[0])}<span><b>${w[2]}</b><small>${cnt(w[0])} ${plural(cnt(w[0]),'тур','тура','туров')}</small></span></button>`).join('')}<button type="button" class="sp-cat" data-k="all:">${ico('all:')}<span><b>Все туры сразу</b><small>${T.length} ${plural(T.length,'тур','тура','туров')}</small></span></button></div>`;
  box.querySelectorAll('.sp-cat').forEach(b=>b.onclick=()=>cat(b.dataset.k));go()}
 function cat(k,back){
  const L=pick(k).slice().sort((a,b)=>(a.price||1e9)-(b.price||1e9)),w=W.find(x=>x[0]===k),nm=w?w[2]:'Все туры',CX=CATX[k]||CATX['all:'];
  box.innerHTML=`<button class="sp-back" type="button">← ${back||'все разделы'}</button><div class="sp-hd">${vid(k,'sp-hv')}</div><p class="sp-st">${L.length} ${plural(L.length,'тур','тура','туров')}</p><h3>${nm}</h3><p class="sp-p">${CX[1]}</p>${list(L)}`;
  box.querySelector('.sp-back').onclick=()=>back?step(1):cats();go()}
 /* подбор: 2 вопроса */
 function step(n){
  const st=`<p class="sp-st">Вопрос ${n} из 2</p>`;
  if(n===1){box.innerHTML=st+`<h3>Как хотите отдыхать?</h3><div class="sp-cats">${W.map(w=>`<button type="button" class="sp-cat" data-v="${w[0]}">${ico(w[0])}<span><b>${w[2]}</b></span></button>`).join('')}<button type="button" class="sp-cat" data-v="">${ico('all:')}<span><b>Пока не знаю</b><small>покажем всё</small></span></button></div>`}
  if(n===2){box.innerHTML=st+`<h3>Когда собираетесь?</h3><div class="sp-o m">${MN.map((m,i)=>`<button type="button" data-v="${i+1}">${m.slice(0,3)}</button>`).join('')}<button type="button" class="w" data-v="">Ещё не решили</button></div><button class="sp-back" type="button">← назад</button>`;
   box.querySelector('.sp-back').onclick=()=>step(1)}
  box.querySelectorAll('[data-v]').forEach(b=>b.onclick=()=>{const v=b.dataset.v;if(n===1){A.k=v;step(2)}else{A.m=+v||0;result()}});go()}
 function result(){
  const base=A.k?pick(A.k):T;let r=base.filter(t=>inM(t,A.m)),note='';
  if(!r.length){r=base;note=`В этот месяц такого тура нет — вот все, с их сезонами.`}
  r=r.slice().sort((a,b)=>(a.price||1e9)-(b.price||1e9));
  const w=W.find(x=>x[0]===A.k),sum=[w?w[2]:'Любой отдых',A.m?MN[A.m-1]:'Любой месяц'];
  box.innerHTML=`<div class="sp-hd">${vid(A.k||'all:','sp-hv')}</div><p class="sp-st">Подобрали для вас</p><h3>${r.length} ${plural(r.length,'тур','тура','туров')}</h3><div class="sp-sum">${sum.map(s=>`<span>${s}</span>`).join('')}</div>${note?`<p class="sp-note">${note}</p>`:''}${list(r)}<button class="sp-again" type="button">Подобрать заново</button>`;
  box.querySelector('.sp-again').onclick=()=>{A={};step(1)};go()}
 document.addEventListener('click',e=>{const b=e.target.closest('[data-sp]');if(!b)return;e.preventDefault();
  if(typeof closeAll==='function')closeAll();open();if(b.dataset.sp==='pick'){A={};step(1)}else cats()});
})();
