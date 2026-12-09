// Плавная запись тура: время страницы замедлено в SL раз (JS-часы, rAF, таймеры, видео, CSS-анимации),
// потом в монтаже ускоряем обратно — каждое движение получает в SL раз больше кадров.
const {chromium}=require('playwright');const fs=require('fs');
const MODE=process.argv[2], OUT=process.argv[3], SL=4;fs.mkdirSync(OUT,{recursive:true});
(async()=>{const b=await chromium.launch({args:['--autoplay-policy=no-user-gesture-required','--window-size=844,390']});
const c=await b.newContext({viewport:{width:844,height:390},deviceScaleFactor:2,locale:'ru-RU',screen:{width:844,height:390}});
await c.route(/testmode\.js/,r=>r.fulfill({status:200,contentType:'text/javascript',body:''}));
await c.addInitScript(()=>{Object.defineProperty(navigator,'standalone',{get:()=>true});
  const st=document.createElement('style');st.textContent='.vpn,.tbadge,#testBadge,.test-badge{display:none!important}';document.addEventListener('DOMContentLoaded',()=>document.head.appendChild(st));});
const p=await c.newPage();const log=[];const T0=Date.now()/1000;const ev=(n,x,y)=>{const t=Date.now()/1000;log.push({n,t,x,y});console.log(n,(t-T0).toFixed(2),x,y)};
const W=ms=>p.waitForTimeout(ms*SL);
const slow=async()=>{await p.evaluate(S=>{if(window.__slow)return;window.__slow=1;const pn=performance.now.bind(performance),t0=pn(),DN=Date.now,d0=DN();
  performance.now=()=>t0+(pn()-t0)*S;Date.now=()=>Math.round(d0+(DN()-d0)*S);
  const raf=window.requestAnimationFrame.bind(window);window.requestAnimationFrame=cb=>raf(ts=>cb(t0+(ts-t0)*S));
  const sto=window.setTimeout,sti=window.setInterval;window.setTimeout=(f,ms,...a)=>sto(f,(ms||0)/S,...a);window.setInterval=(f,ms,...a)=>sti(f,(ms||0)/S,...a);
  const fix=v=>{try{v.defaultPlaybackRate=S;v.playbackRate=S}catch(e){}};document.querySelectorAll('video,audio').forEach(fix);
  const pl=HTMLMediaElement.prototype.play;HTMLMediaElement.prototype.play=function(){fix(this);return pl.call(this)};
  document.addEventListener('ratechange',e=>{if(e.target.playbackRate!==S)fix(e.target)},true);
  new MutationObserver(m=>m.forEach(r=>r.addedNodes.forEach(n=>{if(n.tagName==='VIDEO'||n.tagName==='AUDIO')fix(n)}))).observe(document,{subtree:true,childList:true});},1/SL);
  const cd=await c.newCDPSession(p);await cd.send('Animation.enable');await cd.send('Animation.setPlaybackRate',{playbackRate:1/SL});};
const at=async(sel)=>p.evaluate(s=>{const e=document.querySelector(s);if(!e)return null;const q=e.getBoundingClientRect();return[q.x+q.width/2,q.y+q.height/2]},sel);
const tap=async(n,xy)=>{if(!xy){console.log('miss',n);return}ev(n,xy[0],xy[1]);await p.mouse.click(xy[0],xy[1]);};
const byText=async(t)=>p.evaluate(t=>{const e=[...document.querySelectorAll('button,.pin')].find(e=>e.textContent.includes(t)&&e.getBoundingClientRect().width>2);if(!e)return null;const q=e.getBoundingClientRect();return[q.x+q.width/2,q.y+q.height/2]},t);
const drag=async(n,x,y,dx,virt)=>{ev(n,x,y);await p.mouse.move(x,y);await p.mouse.down();const steps=Math.round(virt*SL*1000/40);for(let k=1;k<=steps;k++){await p.mouse.move(x+dx*(k/steps-0.5*Math.sin(2*Math.PI*k/steps)/(2*Math.PI)*0),y);await p.waitForTimeout(40)}await p.mouse.up();ev(n+'_end',x+dx,y)};
const ready=async()=>p.waitForFunction(()=>{const r=document.querySelector('.pano');return r&&r.classList.contains('on')&&!r.classList.contains('loading')},null,{timeout:120000}).catch(()=>{});
await p.goto('https://gradosfera.com/tour2-test/');await p.waitForFunction(()=>document.getElementById('gateBtn'));await p.waitForTimeout(1500);
await p.click('#gateBtn');await p.waitForFunction(()=>document.getElementById('enter').classList.contains('on'),null,{timeout:90000});
await slow();
const cdp=await c.newCDPSession(p);let n=0;
cdp.on('Page.screencastFrame',async f=>{fs.writeFileSync(OUT+'/f'+String(n).padStart(5,'0')+'_'+f.metadata.timestamp.toFixed(3)+'.jpg',Buffer.from(f.data,'base64'));n++;cdp.send('Page.screencastFrameAck',{sessionId:f.sessionId}).catch(()=>{})});
await cdp.send('Page.startScreencast',{format:'jpeg',quality:92,maxWidth:1688,maxHeight:780,everyNthFrame:1});
ev('start0',0,0);await W(1000);
await tap('tap_enter',await at('#enter'));await W(7500);
await tap('tap_yard',await at('#tower'));await W(7500);ev('yard_view',0,0);
if(MODE==='R2'){
  await tap('tap_roof',await at('#tower'));await W(9000);ev('roof_view',0,0);
  await tap('tap_kino',await at('#tower'));await W(9000);ev('kino_view',0,0);
  await tap('tap_facade',await at('#tower'));await W(9000);ev('facade_view',0,0);
  await tap('tap_night',await byText('Ночь'));await W(4500);ev('night_view',0,0);
  await tap('tap_day',await byText('День'));await W(3500);
  const ap=await p.evaluate(()=>{const ps=[...document.querySelectorAll('#apts polygon')];let best=null;for(const q of ps){const r=q.getBoundingClientRect();if(r.width<4)continue;const cx=r.left+r.width/2,cy=r.top+r.height/2;const sc=Math.abs(cx-innerWidth*0.5)+Math.abs(cy-innerHeight*0.4);if(!best||sc<best[2])best=[cx,cy,sc]}return best});
  await tap('tap_apt',ap);await W(2500);
  await tap('tap_acgo',await at('#acGo'));await W(3000);
  await tap('tap_plgo',await at('#plGo'));await ready();ev('pano_on',0,0);await W(1500);
  await drag('drag_a',650,220,-300,4.0);await W(800);
}else{
  await tap('tap_y360',await byText('Двор без машин 360'));await ready();ev('y360_view',0,0);await W(1200);
  await drag('drag_y',650,220,-300,3.5);await W(800);
  await tap('tap_park',await byText('Паркинг'));await ready();ev('park_view',0,0);await W(1200);
  await drag('drag_p',650,220,-300,3.5);await W(800);
}
await W(800);ev('end',0,0);
await cdp.send('Page.stopScreencast');fs.writeFileSync(OUT+'/log.json',JSON.stringify({T0,SL,log}));console.log('frames',n);await b.close()})();
