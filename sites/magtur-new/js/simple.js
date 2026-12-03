/* ЧЕРНОВИК «простой вход»: «Подобрать тур» — 3 вопроса и готовый список; «Все туры» — весь список с фильтром по виду.
   Карточка тура открывается как обычно (клик по .tr обрабатывает app.js). */
(function(){
 const W=[['hike','Пешком','gear/boots.webp','походы к озёрам и водопадам'],['bus','Экскурсии','gear/camera.webp','без долгой ходьбы'],['horse','Верхом','gear/bridle.webp','конные прогулки'],['ski','Горные лыжи','gear/ski.webp','Домбай и Архыз'],['rest','Спокойный отдых','gear/mug.webp','ретрит и здоровье']];
 const MN=['Январь','Февраль','Март','Апрель','Май','Июнь','Июль','Август','Сентябрь','Октябрь','Ноябрь','Декабрь'];
 const B=[[60000,'до 60 000 ₽'],[80000,'до 80 000 ₽'],[120000,'до 120 000 ₽'],[0,'Не важно']];
 const sp=document.createElement('div');sp.className='sp';sp.innerHTML='<div class="sp-box" role="dialog" aria-modal="true"><button class="sp-x" type="button" aria-label="Закрыть">✕</button><div class="sp-in"></div></div>';document.body.appendChild(sp);
 const box=sp.querySelector('.sp-in');let A={};
 const open=()=>{sp.classList.add('on');document.documentElement.style.overflow='hidden'};
 const close=()=>{sp.classList.remove('on');document.documentElement.style.overflow=''};
 sp.addEventListener('click',e=>{if(e.target===sp||e.target.closest('.sp-x'))close()});
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&sp.classList.contains('on')&&$('md').hidden)close()});
 const inM=(t,m)=>!m||!t.m||t.m.includes(m);
 const list=a=>`<div class="sp-l">${a.map((t,i)=>trRow(t,i,0)).join('')}</div>`;
 function step(n){
  const st=`<p class="sp-st">Вопрос ${n} из 3</p>`;
  if(n===1)box.innerHTML=st+`<h3>Как хотите отдыхать?</h3><div class="sp-o">${W.map(w=>`<button type="button" data-v="${w[0]}"><img src="${w[2]}" alt=""><span>${w[1]}</span><small>${w[3]}</small></button>`).join('')}<button type="button" data-v="">Пока не знаю<small>покажем всё</small></button></div>`;
  if(n===2)box.innerHTML=st+`<h3>Когда собираетесь?</h3><div class="sp-o m">${MN.map((m,i)=>`<button type="button" data-v="${i+1}">${m.slice(0,3)}</button>`).join('')}<button type="button" class="w" data-v="">Ещё не решили</button></div><button class="sp-back" type="button" data-b="1">← назад</button>`;
  if(n===3)box.innerHTML=st+`<h3>Бюджет на человека?</h3><div class="sp-o">${B.map(b=>`<button type="button" data-v="${b[0]}">${b[1]}</button>`).join('')}</div><button class="sp-back" type="button" data-b="2">← назад</button>`;
  box.querySelectorAll('.sp-o button').forEach(b=>b.onclick=()=>{const v=b.dataset.v;if(n===1)A.type=v;if(n===2)A.m=+v||0;if(n===3)A.max=+v||0;n<3?step(n+1):result()});
  const bk=box.querySelector('.sp-back');if(bk)bk.onclick=()=>step(+bk.dataset.b);
  sp.querySelector('.sp-box').scrollTop=0}
 function result(){
  const ok=(t,c)=>(!A.type||t.type===A.type)&&(c.m?inM(t,A.m):1)&&(c.p?(!A.max||t.price<=A.max):1);
  let r=T.filter(t=>ok(t,{m:1,p:1})),note='';
  if(!r.length){r=T.filter(t=>ok(t,{m:1}));note='Точно под этот бюджет туров нет — вот ближайшие по цене.'}
  if(!r.length){r=T.filter(t=>ok(t,{}));note='В этот месяц такого тура нет — вот что есть в другие месяцы.'}
  r.sort((a,b)=>(a.price||1e9)-(b.price||1e9));
  const sum=[A.type?W.find(w=>w[0]===A.type)[1]:'Любой отдых',A.m?MN[A.m-1]:'Любой месяц',A.max?B.find(b=>b[0]===A.max)[1]:'Любой бюджет'];
  box.innerHTML=`<p class="sp-st">Подобрали для вас</p><h3>${r.length} ${plural(r.length,'тур','тура','туров')}</h3><div class="sp-sum">${sum.map(s=>`<span>${s}</span>`).join('')}</div>${note?`<p class="sp-note">${note}</p>`:''}${list(r)}<button class="sp-again" type="button">Изменить ответы</button>`;
  box.querySelector('.sp-again').onclick=()=>{A={};step(1)};sp.querySelector('.sp-box').scrollTop=0}
 function all(k){
  const r=T.filter(t=>!k||t.type===k).sort((a,b)=>(a.price||1e9)-(b.price||1e9));
  box.innerHTML=`<p class="sp-st">МАГТУР</p><h3>Все туры</h3><div class="sp-ch"><button type="button" data-k=""${k?'':' class="on"'}>Все · ${T.length}</button>${W.map(w=>{const n=T.filter(t=>t.type===w[0]).length;return n?`<button type="button" data-k="${w[0]}"${k===w[0]?' class="on"':''}>${w[1]} · ${n}</button>`:''}).join('')}</div>${list(r)}`;
  box.querySelectorAll('.sp-ch button').forEach(b=>b.onclick=()=>{all(b.dataset.k);const c=box.querySelector('.sp-ch .on');c&&c.scrollIntoView({inline:'center',block:'nearest'})})}
 document.addEventListener('click',e=>{const b=e.target.closest('[data-sp]');if(!b)return;e.preventDefault();
  if(typeof closeAll==='function')closeAll();if(b.dataset.sp==='pick'){A={};step(1)}else all('');open()});
})();
