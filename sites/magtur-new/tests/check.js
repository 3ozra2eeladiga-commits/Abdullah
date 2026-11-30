// Автопроверка сайта МАГТУР перед каждой выкладкой.
// Запуск:  node sites/magtur-new/tests/check.js
// Если что-то сломано — печатает ✗ и завершается с кодом 1. Выкладывать только при «ВСЁ ХОРОШО».
const {chromium,webkit,devices}=require('playwright');
const fs=require('fs'),path=require('path');
const ROOT=path.resolve(__dirname,'..');
const PAGE=process.argv[2]||'tree.html';
let bad=0;const ok=(cond,msg)=>{console.log((cond?'  ✓ ':'  ✗ ')+msg);if(!cond)bad++};

const SCREENS=[
  ['ПК 1440×900',{viewport:{width:1440,height:900}}],
  ['Монитор 1920×1080',{viewport:{width:1920,height:1080}}],
  ['Большой монитор 2560×1440',{viewport:{width:2560,height:1440}}],
  ['iPhone 13',devices['iPhone 13']],
  ['узкий 375',{viewport:{width:375,height:700},isMobile:true,hasTouch:true}],
  ['iPhone Max 430',{viewport:{width:430,height:900},isMobile:true,hasTouch:true}],
  ['совсем узкий 308',{viewport:{width:308,height:600},isMobile:true,hasTouch:true}],
  // настоящий движок Safari (как в iPhone). Если WebKit не установлен — см. README
  ['Safari iPhone 13',{...devices['iPhone 13'],engine:'webkit'}],
  ['Safari iPhone SE',{...devices['iPhone SE'],engine:'webkit'}],
  ['Safari iPhone 13 горизонтально',{...devices['iPhone 13 landscape'],engine:'webkit'}],
];

// нажать на элемент так же, как палец: прокрутить к нему и кликнуть (вещи качаются, поэтому без ожидания «покоя»)
const tap=(p,sel)=>p.evaluate(sel=>{const e=typeof sel==='string'?document.querySelector(sel):sel;if(!e)return false;
  e.scrollIntoView({block:'center'});e.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true}));e.click();return true},sel);

async function open(b,opt){
  const c=await b.newContext(opt);
  await c.route('http://site.test/**',r=>{const p=path.join(ROOT,decodeURIComponent(new URL(r.request().url()).pathname));
    fs.existsSync(p)&&fs.statSync(p).isFile()?r.fulfill({path:p}):r.fulfill({status:404,body:''})});
  const p=await c.newPage();const errs=[],miss=[];
  p.on('pageerror',e=>errs.push(e.message));
  p.on('console',m=>{if(m.type()==='error'&&!/Failed to load resource/.test(m.text()))errs.push(m.text())});
  p.on('response',r=>{if(r.status()>=400)miss.push(r.url().replace('http://site.test/',''))});
  await p.goto('http://site.test/'+PAGE);
  return {c,p,errs,miss};
}

(async()=>{
  const B={chromium:await chromium.launch()};
  try{B.webkit=await webkit.launch()}catch(e){console.log('⚠ WebKit (Safari) не запустился: '+e.message.split('\n')[0]);bad++}
  for(const [name,o] of SCREENS){
    const {engine='chromium',...opt}=o;const b=B[engine];if(!b)continue;
    console.log('\n'+name);
    const {c,p,errs,miss}=await open(b,opt);
    // 1. Заставка: кнопка «Войти в лес» включается
    let ready=true;
    try{await p.waitForFunction(()=>!document.getElementById('inGo').disabled,{timeout:40000})}catch(e){ready=false}
    ok(ready,'заставка загрузилась, кнопка «Войти» активна');
    const gb=await p.evaluate(()=>{const r=document.getElementById('inGo').getBoundingClientRect();return r.top>=0&&r.bottom<=innerHeight});
    ok(gb,'кнопка «Войти» целиком на экране');
    if(ready){await p.click('#inGo');await p.waitForTimeout(1500)}
    // 2. Нет горизонтальной прокрутки
    const H=await p.evaluate(()=>document.documentElement.scrollHeight);
    for(let y=0;y<H;y+=500){await p.evaluate(y=>scrollTo(0,y),y);await p.waitForTimeout(30)}
    await p.evaluate(()=>scrollTo(0,0));await p.waitForTimeout(400);
    const w=await p.evaluate(()=>[document.documentElement.scrollWidth,innerWidth]);
    ok(w[0]<=w[1],`нет сдвига вбок (ширина ${w[0]} ≤ ${w[1]})`);
    // 2б. Тексты и кнопки целиком на экране (не обрезаны краем)
    const cut=await p.evaluate(()=>{const out=[];const W=innerWidth;
      document.querySelectorAll('.uh,.uh>*,.rvq .rvw.cur p,.lman,.ufoot a,.foot2,.credits summary,.side h2,.side p,.top2 a,.top2 b,.tg').forEach(e=>{
        const r=e.getBoundingClientRect();if(!r.width||getComputedStyle(e).visibility==='hidden')return;
        if(r.left<-1||r.right>W+1)out.push((e.className||e.tagName)+' ['+Math.round(r.left)+'…'+Math.round(r.right)+']')});return out});
    ok(cut.length===0,'тексты и кнопки не обрезаны краем экрана'+(cut.length?': '+cut.slice(0,5).join(', '):''));
    // 3. Снаряжение висит на ветках (верёвка касается коры)
    const off=await p.evaluate(()=>{const out=[];document.querySelectorAll('.seg .gi').forEach(g=>{if(!g.offsetParent)return;
      const r=g.getBoundingClientRect();if(r.width<5)out.push((g.dataset.c||'?')+' пустое')});return out});
    ok(off.length===0,'все вещи на дереве видны'+(off.length?': '+off.join(', '):''));
    // 4. Клик по вещи открывает панель туров; на телефоне панель не уезжает (fixed)
    await tap(p,'.gi');await p.waitForTimeout(500);
    const pn=await p.evaluate(()=>{const x=document.querySelector('.panel.on');if(!x)return null;const r=x.getBoundingClientRect();return {pos:getComputedStyle(x).position,n:x.querySelectorAll('.tr').length,l:r.left,r:r.right,W:innerWidth}});
    ok(pn&&pn.n>0,'панель туров открылась'+(pn?` (${pn.n} туров)`:''));
    if(pn&&opt.isMobile!==undefined&&(opt.viewport?.width||390)<=760)ok(pn.pos==='fixed','на телефоне панель закреплена (fixed)');
    if(pn)ok(pn.l>=-1&&pn.r<=pn.W+1,'панель не вылезает за экран');
    // 5. Клик по туру открывает карточку тура с фото
    if(pn){await tap(p,'.panel.on .tr');await p.waitForTimeout(500);
      const md=await p.evaluate(()=>!document.getElementById('md').hidden&&document.querySelectorAll('#mdIn img').length);
      ok(md>0,'карточка тура открылась, фото: '+md);
      const xr=await p.evaluate(()=>{const r=document.getElementById('mdX').getBoundingClientRect();return r.top>=0&&r.bottom<=innerHeight});
      ok(xr,'крестик карточки сразу виден на экране');
      await p.goBack();await p.waitForTimeout(400);
      ok(await p.evaluate(()=>document.getElementById('md').hidden&&location.pathname.endsWith('tree.html')),'кнопка «Назад» закрывает карточку и остаётся на сайте');
      await tap(p,'.panel.on .tr');await p.waitForTimeout(500);
      const pr=await p.evaluate(()=>{const bx=document.getElementById('mdProgBox');if(!bx)return {};const d=bx.querySelector('.pd');d.open=true;const s=document.getElementById('mdIn');s.scrollTop=s.scrollHeight;
        const x=document.getElementById('mdX').getBoundingClientRect(),bb=document.getElementById('mdBook').getBoundingClientRect();return {days:bx.querySelectorAll('.pd').length,open:d.open,xv:x.top>=0&&x.bottom<=innerHeight&&x.right<=innerWidth,bv:bb.top>=0&&bb.bottom<=innerHeight}});
      ok(pr.bv===true,'кнопка «Хочу этот тур» видна и внизу программы');
      ok(pr.days>0&&pr.open,'программа по дням сразу в карточке ('+(pr.days||0)+' дней)');
      ok(pr.xv===true,'крестик карточки виден и после прокрутки');
      const hb=await p.evaluate(()=>{document.getElementById('mdBook').click();return {md:document.getElementById('md').hidden,bk:!document.getElementById('bks').hidden,tour:!document.getElementById('bksTour').hidden}});
      ok(hb.md&&hb.bk&&hb.tour,'«Хочу этот тур» сразу открывает заявку с выбранным туром');
      await tap(p,'#bksX');
      await tap(p,'#mdX');await p.waitForTimeout(200)}
    await p.evaluate(()=>closeAll&&closeAll()).catch(()=>{});
    // 6. Гид: клик по медальону открывает его карточку
    if(await tap(p,'.gm')){await p.waitForTimeout(500);
      ok(await p.evaluate(()=>!!document.querySelector('.panel.on .gcard')),'карточка гида открылась');
      await p.evaluate(()=>closeAll()).catch(()=>{})}
    // 7. Бревно открывает кольца
    await tap(p,'#sliceBtn');await p.waitForTimeout(600);
    ok(await p.evaluate(()=>!document.getElementById('rg').hidden),'кольца (бревно) открываются');
    await p.keyboard.press('Escape');await p.evaluate(()=>{const r=document.getElementById('rg');r.hidden=true;r.classList.remove('on')});
    // 8. Нажатие на поле «Имя» открывает окно записи (без зума)
    await tap(p,'#fName');await p.waitForTimeout(500);
    const bk=await p.evaluate(()=>({open:!document.getElementById('bks').hidden,inside:document.getElementById('bks').contains(document.getElementById('form')),fs:parseFloat(getComputedStyle(document.getElementById('fName')).fontSize)}));
    ok(bk.open&&bk.inside,'окно записи открывается');
    ok(bk.fs>=16,`шрифт полей ≥16px (iPhone не зумит): ${bk.fs}`);
    await tap(p,'#bksX');
    // 9. Отзывы: цитата под землёй, стрелка/точка переключает отзыв
    const rv=await p.evaluate(()=>{const q=document.querySelector('.rvq');if(!q)return null;const cur=()=>[...q.querySelectorAll('.rvw')].findIndex(a=>a.classList.contains('cur'));
      const d=q.querySelectorAll('.rvd button');d[2].click();const a=cur();d[4].click();const b=cur();const r=q.querySelector('.rvw.cur').getBoundingClientRect();return {n:q.querySelectorAll('.rvw').length,a,b,w:r.width}});
    ok(rv&&rv.n>=6&&rv.a===2&&rv.b===4&&rv.w>100,'отзывы показываются цитатой и переключаются');
    // 10. Нет ошибок и потерянных файлов
    ok(errs.length===0,'нет ошибок в консоли'+(errs.length?': '+errs.slice(0,3).join(' | '):''));
    ok(miss.length===0,'все файлы найдены'+(miss.length?': '+[...new Set(miss)].slice(0,5).join(', '):''));
    await c.close();
  }
  for(const b of Object.values(B))await b.close();
  console.log(bad?`\n✗ НАЙДЕНО ПРОБЛЕМ: ${bad}. Не выкладывать.`:'\n✓ ВСЁ ХОРОШО — можно выкладывать.');
  process.exit(bad?1:0);
})();
