// Запись тура для рилса v5: R2 — крыша, кино, фасад, ночь, квартира на фасаде; R3 — двор 360 и паркинг 360.
const {chromium}=require('playwright');const fs=require('fs');
const MODE=process.argv[2], OUT=process.argv[3];fs.mkdirSync(OUT,{recursive:true});
(async()=>{const b=await chromium.launch({args:['--autoplay-policy=no-user-gesture-required','--window-size=844,390']});
const c=await b.newContext({viewport:{width:844,height:390},deviceScaleFactor:2,locale:'ru-RU',screen:{width:844,height:390}});
await c.route(/testmode\.js/,r=>r.fulfill({status:200,contentType:'text/javascript',body:''}));
await c.addInitScript(()=>{Object.defineProperty(navigator,'standalone',{get:()=>true});
  const st=document.createElement('style');st.textContent='.vpn,.tbadge,#testBadge,.test-badge{display:none!important}';document.addEventListener('DOMContentLoaded',()=>document.head.appendChild(st));});
const p=await c.newPage();const log=[];const T0=Date.now()/1000;const ev=(n,x,y)=>{const t=Date.now()/1000;log.push({n,t,x,y});console.log(n,(t-T0).toFixed(2),x,y)};
const W=ms=>p.waitForTimeout(ms);
const at=async(sel)=>p.evaluate(s=>{const e=typeof s==='string'?document.querySelector(s):null;if(!e)return null;const q=e.getBoundingClientRect();return[q.x+q.width/2,q.y+q.height/2]},sel);
const tap=async(n,xy)=>{ev(n,xy[0],xy[1]);await p.mouse.click(xy[0],xy[1]);};
const byText=async(t)=>p.evaluate(t=>{const e=[...document.querySelectorAll('button,.pin')].find(e=>e.textContent.includes(t)&&e.getBoundingClientRect().width>2);if(!e)return null;const q=e.getBoundingClientRect();return[q.x+q.width/2,q.y+q.height/2]},t);
const drag=async(n,x,y,dx,steps)=>{ev(n,x,y);await p.mouse.move(x,y);await p.mouse.down();for(let k=1;k<=steps;k++){await p.mouse.move(x+dx*k/steps,y);await W(30)}await p.mouse.up();ev(n+'_end',x+dx,y)};
await p.goto('https://gradosfera.com/tour2-test/');await p.waitForFunction(()=>document.getElementById('gateBtn'));await W(1500);
await p.click('#gateBtn');await p.waitForFunction(()=>document.getElementById('enter').classList.contains('on'),null,{timeout:90000});
const cdp=await c.newCDPSession(p);let n=0;
cdp.on('Page.screencastFrame',async f=>{fs.writeFileSync(OUT+'/f'+String(n).padStart(5,'0')+'_'+f.metadata.timestamp.toFixed(3)+'.jpg',Buffer.from(f.data,'base64'));n++;cdp.send('Page.screencastFrameAck',{sessionId:f.sessionId}).catch(()=>{})});
await cdp.send('Page.startScreencast',{format:'jpeg',quality:90,maxWidth:1688,maxHeight:780,everyNthFrame:1});
ev('start0',0,0);await W(1000);
await tap('tap_enter',await at('#enter'));await W(7000);
await tap('tap_yard',await at('#tower'));await W(7500);ev('yard_view',0,0);
if(MODE==='R2'||MODE==='R4'){
  await tap('tap_roof',await at('#tower'));await W(9000);ev('roof_view',0,0);
  await tap('tap_kino',await at('#tower'));await W(9000);ev('kino_view',0,0);
  await tap('tap_facade',await at('#tower'));await W(9000);ev('facade_view',0,0);
  await tap('tap_night',await byText('Ночь'));await W(5000);ev('night_view',0,0);
  await tap('tap_day',await byText('День'));await W(4000);
  const ap=await p.evaluate(()=>{const ps=[...document.querySelectorAll('#apts polygon')];let best=null;for(const q of ps){const r=q.getBoundingClientRect();if(r.width<4)continue;const cx=r.left+r.width/2,cy=r.top+r.height/2;const sc=Math.abs(cx-innerWidth*0.5)+Math.abs(cy-innerHeight*0.4);if(!best||sc<best[2])best=[cx,cy,sc]}return best});
  if(ap){await tap('tap_apt',ap);await W(2500);}
  const g=await at('#acGo');if(g){await tap('tap_acgo',g);await W(3000);}
  if(MODE==='R4'){const q=await at('#plGo');await tap('tap_plgo',q);await p.waitForFunction(()=>{const r=document.querySelector('.pano');return r&&r.classList.contains('on')&&!r.classList.contains('loading')},null,{timeout:60000}).catch(()=>{});ev('pano_on',0,0);await W(1500);
    await drag('drag_a',620,220,-200,30);await W(1000);
    for(let st=0;st<2;st++){const d=await p.evaluate(()=>{const bs=[...document.querySelectorAll('.pano-spots .pin.go')];let best=null;for(const b of bs){const r=b.getBoundingClientRect();if(r.width<2||r.left<60||r.right>innerWidth-60||r.top<60||r.bottom>innerHeight-40)continue;const sc=Math.abs(r.left+r.width/2-innerWidth/2);if(!best||sc<best[2])best=[r.left+r.width/2,r.top+r.height/2,sc,b.textContent]}return best});
      console.log('door',d);if(!d){await drag('drag_x',600,220,-250,30);await W(800);continue;}
      await tap('tap_door'+st,d);await p.waitForFunction(()=>!document.querySelector('.pano').classList.contains('loading'),null,{timeout:30000}).catch(()=>{});await W(1500);await drag('drag_d'+st,620,220,-200,30);await W(1000);}
  }
}else{
  await tap('tap_y360',await byText('Двор без машин 360'));await W(6000);ev('y360_view',0,0);
  await drag('drag_y',620,220,-280,40);await W(1500);
  const pk=await byText('Паркинг');ev('dbg',pk&&pk[0],pk&&pk[1]);if(pk){await tap('tap_park',pk);await W(6000);ev('park_view',0,0);}
  await drag('drag_p',620,220,-280,40);await W(1500);
  const sp=await byText('Ваше место');if(sp){await tap('tap_spot',sp);await W(5000);ev('spot_view',0,0);await drag('drag_s',620,220,-250,40);await W(1500);}
}
await W(1500);ev('end',0,0);
await cdp.send('Page.stopScreencast');fs.writeFileSync(OUT+'/log.json',JSON.stringify({T0,log}));console.log('frames',n);await b.close()})();
