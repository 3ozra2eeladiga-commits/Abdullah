// Запись настоящего тура (альбомный телефон) через CDP screencast + журнал нажатий
const {chromium}=require('playwright');const fs=require('fs');
const OUT=process.argv[3]||'rec';fs.mkdirSync(OUT,{recursive:true});
(async()=>{const b=await chromium.launch({args:['--autoplay-policy=no-user-gesture-required','--window-size=844,390']});
const c=await b.newContext({viewport:{width:844,height:390},deviceScaleFactor:2,locale:'ru-RU',screen:{width:844,height:390}});
await c.route(/testmode\.js/,r=>r.fulfill({status:200,contentType:'text/javascript',body:''}));
await c.addInitScript(()=>{Object.defineProperty(navigator,'standalone',{get:()=>true});
  const st=document.createElement('style');st.textContent='.vpn,.tbadge,#testBadge,.test-badge{display:none!important}';document.addEventListener('DOMContentLoaded',()=>document.head.appendChild(st));});
const p=await c.newPage();const log=[];const T0=Date.now()/1000;const ev=(n,x,y)=>{const t=Date.now()/1000;log.push({n,t,x,y});console.log(n,(t-T0).toFixed(2),x,y)};
await p.goto(process.argv[2]);await p.waitForFunction(()=>document.getElementById('gateBtn'));await p.waitForTimeout(1500);
await p.click('#gateBtn');await p.waitForFunction(()=>document.getElementById('enter').classList.contains('on'),null,{timeout:90000});
const cdp=await c.newCDPSession(p);let n=0;
cdp.on('Page.screencastFrame',async f=>{fs.writeFileSync(OUT+'/f'+String(n).padStart(5,'0')+'_'+f.metadata.timestamp.toFixed(3)+'.jpg',Buffer.from(f.data,'base64'));n++;cdp.send('Page.screencastFrameAck',{sessionId:f.sessionId}).catch(()=>{})});
await cdp.send('Page.startScreencast',{format:'jpeg',quality:90,maxWidth:1688,maxHeight:780,everyNthFrame:1});
ev('start0',0,0);await p.waitForTimeout(1200);
const r=await p.$eval('#enter',e=>{const q=e.getBoundingClientRect();return[q.x+q.width/2,q.y+q.height/2]});ev('tap_enter',r[0],r[1]);await p.click('#enter');
await p.waitForTimeout(6500);
const pin=await p.evaluate(()=>{const e=document.getElementById('tower');if(!e)return null;const q=e.getBoundingClientRect();return[q.x+q.width/2,q.y+q.height/2]});
console.log('pin',pin);if(pin){ev('tap_pin',pin[0],pin[1]);await p.mouse.click(pin[0],pin[1]);}
await p.waitForFunction(()=>[...document.getElementById('hTabs').children][1].classList.contains('on'),null,{timeout:60000});ev('yard_on',0,0);await p.waitForTimeout(3500);
const tb=await p.evaluate(()=>{const e=[...document.getElementById('hTabs').children][4];const q=e.getBoundingClientRect();e.click();return[q.x+q.width/2,q.y+q.height/2]});ev('tap_tab',tb[0],tb[1]);
await p.waitForFunction(()=>document.querySelectorAll('#apts polygon').length>5&&document.getElementById('apts').classList.contains('on'),null,{timeout:90000});ev('apts_on',0,0);
await p.waitForTimeout(3000);
const ap=await p.evaluate(()=>{const ps=[...document.querySelectorAll('#apts polygon')];let best=null;for(const q of ps){const r=q.getBoundingClientRect();if(r.width<4)continue;const cx=r.left+r.width/2,cy=r.top+r.height/2;const sc=Math.abs(cx-innerWidth*0.5)+Math.abs(cy-innerHeight*0.42);if(!best||sc<best[2])best=[cx,cy,sc]}return best});
ev('tap_apt',ap[0],ap[1]);await p.mouse.click(ap[0],ap[1]);await p.waitForTimeout(2200);
let g=await p.$eval('#acGo',e=>{const q=e.getBoundingClientRect();return[q.x+q.width/2,q.y+q.height/2]});ev('tap_acgo',g[0],g[1]);await p.click('#acGo');await p.waitForTimeout(2600);
g=await p.$eval('#plGo',e=>{const q=e.getBoundingClientRect();return[q.x+q.width/2,q.y+q.height/2]});ev('tap_plgo',g[0],g[1]);await p.click('#plGo');
await p.waitForFunction(()=>{const r=document.querySelector('.pano');return r&&r.classList.contains('on')},null,{timeout:60000}).catch(()=>{});ev('pano_on',0,0);
await p.waitForTimeout(2000);
ev('drag',600,220);await p.mouse.move(600,220);await p.mouse.down();for(let k=0;k<50;k++){await p.mouse.move(600-k*4,220);await p.waitForTimeout(40)}await p.mouse.up();
await p.waitForTimeout(1500);
for(let step=0;step<3;step++){
  const d=await p.evaluate(()=>{const bs=[...document.querySelectorAll('.pano-spots .pin.go')];let best=null;for(const b of bs){const r=b.getBoundingClientRect();if(r.width<2||r.left<40||r.right>innerWidth-40||r.top<50||r.bottom>innerHeight-30)continue;const sc=Math.abs(r.left+r.width/2-innerWidth/2);if(!best||sc<best[2])best=[r.left+r.width/2,r.top+r.height/2,sc,b.textContent]}return best});
  console.log('door',d);
  if(!d){ev('drag2',500,220);await p.mouse.move(500,220);await p.mouse.down();for(let k=0;k<40;k++){await p.mouse.move(500-k*6,220);await p.waitForTimeout(30)}await p.mouse.up();await p.waitForTimeout(1200);continue;}
  ev('tap_door'+step,d[0],d[1]);await p.mouse.click(d[0],d[1]);await p.waitForTimeout(3200);
  ev('dragd'+step,620,220);await p.mouse.move(620,220);await p.mouse.down();for(let k=0;k<45;k++){await p.mouse.move(620-k*4,220);await p.waitForTimeout(40)}await p.mouse.up();await p.waitForTimeout(1300);
}
await p.waitForTimeout(1000);ev('end',0,0);
await cdp.send('Page.stopScreencast');fs.writeFileSync(OUT+'/log.json',JSON.stringify({T0,log}));console.log('frames',n);await b.close()})();
