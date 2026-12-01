// PDF-программы туров МАГТУР — чтобы открыть в горах без интернета.
// Запуск (из папки Abdullah):  node sites/magtur-new/tools/make_pdf.js        — все туры
//                              node sites/magtur-new/tools/make_pdf.js 18 19  — только эти
// Берёт данные сайта (js/data.js, js/programs.js, значки дней из js/app.js) и фото туров,
// собирает страницу A5 и печатает её в pdf/magtur-{id}.pdf через Chromium.
const {chromium}=require('playwright');
const fs=require('fs'),path=require('path'),url=require('url');
const ROOT=path.resolve(__dirname,'..'),OUT=path.join(ROOT,'pdf');
const rd=f=>fs.readFileSync(path.join(ROOT,f),'utf8');

// данные сайта: те же T, PROG, GAL, значки дней (PI/PR/pIcon) — без копирования руками
const app=rd('js/app.js'),a=app.indexOf('const PI={'),b=app.indexOf('/* лыжные вещи');
const ctx={};new Function('ctx',rd('js/data.js')+';'+rd('js/programs.js').replace('var PROG','const PROG')+';'+app.slice(a,b)+
 ';Object.assign(ctx,{T,PROG,GAL,TYPES,DIFF,plural,period,short,pIcon})')(ctx);
const {T,PROG,GAL,TYPES,DIFF,plural,period,short,pIcon}=ctx;

const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const cap=s=>s.charAt(0).toUpperCase()+s.slice(1);
const CACHE=path.join(ROOT,'tools','_cache');
// фото сжимаем в JPEG (обложка 1400px, остальные 900px) — PDF лёгкий, чтобы скачать даже при слабом интернете
const small=(p,w)=>{if(!/\.(webp|jpg|jpeg)$/i.test(p))return path.join(ROOT,p);fs.mkdirSync(CACHE,{recursive:true});
 const o=path.join(CACHE,p.replace(/[\/]/g,'_').replace(/\.\w+$/,'')+'_'+w+'.jpg');
 if(!fs.existsSync(o))require('child_process').execFileSync('python3',['-c',
  'import sys;from PIL import Image;i=Image.open(sys.argv[1]).convert("RGB");w=int(sys.argv[3]);i.thumbnail((w,w*2));i.save(sys.argv[2],quality=74,optimize=True,progressive=True)',
  path.join(ROOT,p),o,String(w)]);return o};
const F=(p,w)=>url.pathToFileURL(w?small(p,w):path.join(ROOT,p)).href;
const MONTHS=['январь','февраль','март','апрель','май','июнь','июль','август','сентябрь','октябрь','ноябрь','декабрь'];
const season=t=>!t.m||t.m.length>=12?'круглый год':cap(MONTHS[t.m[0]-1])+' — '+MONTHS[t.m[t.m.length-1]-1];

function html(t){
 const D=PROG[t.id]||[],G=(GAL[t.id]||[]).map(f=>'img/gal/'+f);
 const cover=t.img,pics=G.filter(p=>!p.endsWith('_0.webp')||G.length<3);
 // фото между днями: после каждого 2-го дня — пара снимков (или один широкий)
 let pi=0;const strip=()=>{if(pi>=pics.length)return'';const two=pics.length-pi>=2;const s=pics.slice(pi,pi+(two?2:1));pi+=s.length;
  return `<div class="ph ${two?'two':'one'}">${s.map(p=>`<img src="${F(p,two?700:1000)}">`).join('')}</div>`};
 const days=D.map((d,i)=>`<div class="day">${pIcon(d,i,D.length)}<div class="dt"><em>${esc(d[0])}</em><h3>${esc(cap(d[1]))}</h3>
  <p>${esc(d[2]).replace(/\n/g,'<br>')}</p></div></div>${i%2===1&&i<D.length-1?strip():''}`).join('');
 const facts=[[t.d+' '+plural(t.d,'день','дня','дней'),t.n+' '+plural(t.n,'ночь','ночи','ночей')],[season(t),'сезон'],['от '+t.age+' лет','возраст'],[cap(DIFF[t.diff]||'для всех'),'нагрузка']];
 return `<!doctype html><html lang="ru"><head><meta charset="utf-8"><link rel="stylesheet" href="${F('fonts/fonts.css')}"><style>
@page{size:148mm 210mm;margin:0}
*{box-sizing:border-box}html,body{margin:0}
body{font:400 10.2pt/1.5 Onest,sans-serif;color:#2b241c;background:#f6efe4;-webkit-print-color-adjust:exact;print-color-adjust:exact}
.cover{position:relative;height:210mm;overflow:hidden;color:#fff;break-after:page;background:#2b241c}
.cover>img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.cover:after{content:"";position:absolute;inset:0;background:linear-gradient(180deg,rgba(20,14,8,.55) 0,rgba(20,14,8,0) 28%,rgba(20,14,8,0) 38%,rgba(20,14,8,.7) 62%,rgba(20,14,8,.94) 100%)}
.cv{position:absolute;inset:12mm 11mm;z-index:1;display:flex;flex-direction:column}
.brand{display:flex;align-items:center;gap:3mm;font:900 13pt/1 Onest;letter-spacing:-.02em}
.brand img{width:9mm;height:9mm}
.brand small{display:block;font:600 6.2pt/1.3 "JetBrains Mono",monospace;letter-spacing:.16em;text-transform:uppercase;opacity:.85;margin-top:1mm}
.cv .sp{flex:1}
.lbl{font:600 6.8pt/1 "JetBrains Mono",monospace;letter-spacing:.18em;text-transform:uppercase;color:#f1d9b0}
.cv h1{margin:3mm 0 2mm;font:900 25pt/1.02 Onest;letter-spacing:-.03em}
.cv .reg{font:500 italic 15pt/1.2 "Cormorant Garamond",serif;color:#f3e3c4}
.facts{display:grid;grid-template-columns:repeat(4,1fr);gap:2mm;margin-top:7mm}
.facts div{border-top:.4mm solid rgba(243,227,196,.55);padding-top:2mm}
.facts b{display:block;font:800 9pt/1.2 Onest}.facts small{font:400 7pt/1.2 Onest;color:#e6d4b4}
.off{margin-top:6mm;display:flex;align-items:center;gap:2.5mm;font:500 7.4pt/1.35 Onest;color:#f3e3c4;opacity:.92}
.off svg{flex:none;width:5mm;height:5mm;fill:none;stroke:#f1d9b0;stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round}
.in{padding:13mm 11mm 12mm;-webkit-box-decoration-break:clone;box-decoration-break:clone}
.in h2{margin:0 0 1.5mm;font:900 19pt/1 Onest;letter-spacing:-.03em;text-transform:uppercase}
.in .sub{margin:0 0 7mm;font:500 italic 12.5pt/1.2 "Cormorant Garamond",serif;color:#7a6550}
.tl{position:relative}
.tl:before{content:"";position:absolute;left:4.6mm;top:3mm;bottom:3mm;width:.35mm;background:repeating-linear-gradient(#c9a46b 0 1.4mm,transparent 1.4mm 2.6mm)}
.day{position:relative;display:grid;grid-template-columns:9.2mm 1fr;gap:3.5mm;margin-bottom:5.5mm}
.dt em,.dt h3{break-after:avoid}.dt p{orphans:3;widows:3}
.pd-i{display:grid;place-items:center;width:9.2mm;height:9.2mm;border-radius:50%;background:#2b241c;position:relative;z-index:1}
.pd-i svg{width:5mm;height:5mm;fill:none;stroke:#f3e3c4;stroke-width:1.5;stroke-linecap:round;stroke-linejoin:round}
.dt em{display:block;font:700 6.6pt/1 "JetBrains Mono",monospace;letter-spacing:.16em;text-transform:uppercase;color:#a0855f;font-style:normal;margin-top:1mm}
.dt h3{margin:1.4mm 0 1.4mm;font:800 11.5pt/1.2 Onest;color:#2b241c}
.dt p{margin:0;color:#4a3d2f;font-size:9.4pt}
.ph{display:grid;gap:2.5mm;margin:1mm 0 6mm 12.7mm;break-inside:avoid}
.ph.two{grid-template-columns:1fr 1fr}.ph img{width:100%;height:31mm;object-fit:cover;border-radius:3mm;display:block}
.ph.one img{height:40mm}
.end{margin-top:6mm;padding:6mm;border-radius:4mm;background:#2b241c;color:#f3e3c4;break-inside:avoid;display:grid;grid-template-columns:13mm 1fr;gap:4mm;align-items:center}
.end img{width:13mm;height:13mm}
.end b{display:block;font:900 11pt/1.2 Onest;color:#fff;margin-bottom:1mm}
.end p{margin:0;font-size:8.6pt;line-height:1.45;color:#e6d4b4}.end a{color:#fff;font-weight:700;text-decoration:none}
.note{margin-top:4mm;font:400 7pt/1.4 Onest;color:#9a856b;text-align:center}
</style></head><body>
<section class="cover"><img src="${F(cover,1300)}"><div class="cv">
 <div class="brand"><img src="${F('icon.png')}"><div>МАГТУР<small>Авторские туры по Кавказу · с 2013</small></div></div>
 <div class="sp"></div>
 <div class="lbl">${esc(TYPES[t.type])} · программа тура</div>
 <h1>${esc(short(t.name))}</h1><div class="reg">${esc(t.reg)}</div>
 <div class="facts">${facts.map(f=>`<div><b>${esc(f[0])}</b><small>${esc(f[1])}</small></div>`).join('')}</div>
 <div class="off"><svg viewBox="0 0 24 24"><path d="M2 20l7-12 4 6 2.5-3.5L22 20z"/></svg>Этот файл открывается без интернета — сохраните его на телефон перед поездкой в горы.</div>
</div></section>
<section class="in"><h2>Программа по дням</h2><p class="sub">${esc(t.d+' '+plural(t.d,'день','дня','дней'))} · ${esc(t.reg)}</p>
 <div class="tl">${days}</div>
 <div class="end"><img src="${F('icon.png')}"><div><b>МАГТУР на связи</b><p>Вопросы в дороге — пишите в Telegram <a href="https://t.me/MAGTOURsales">@MAGTOURsales</a>.<br>Программа может немного меняться из-за погоды — гид предупредит заранее.</p></div></div>
 <p class="note">МАГТУР · ${esc(t.name)} · ${new Date().getFullYear()}</p>
</section></body></html>`}

(async()=>{
 const ids=process.argv.slice(2).map(Number);const list=T.filter(t=>PROG[t.id]&&(!ids.length||ids.includes(t.id)));
 fs.mkdirSync(OUT,{recursive:true});const tmp=path.join(ROOT,'tools','_pdf.html');
 const br=await chromium.launch();const pg=await br.newPage();
 for(const t of list){fs.writeFileSync(tmp,html(t));await pg.goto(url.pathToFileURL(tmp).href,{waitUntil:'networkidle'});
  await pg.evaluate(()=>document.fonts.ready);
  const f=path.join(OUT,`magtur-${t.id}.pdf`);await pg.pdf({path:f,width:'148mm',height:'210mm',printBackground:true,preferCSSPageSize:true});
  console.log(`✓ ${path.basename(f)}  ${(fs.statSync(f).size/1024).toFixed(0)} КБ  ${short(t.name)}`)}
 fs.unlinkSync(tmp);fs.rmSync(CACHE,{recursive:true,force:true});await br.close()})();
