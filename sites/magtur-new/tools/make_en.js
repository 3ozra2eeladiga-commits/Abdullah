/* Собирает английскую версию черновика: simple.html → simple_en.html, js/*.js → js/en/*.js.
   Переводы — i18n/en.json (русская строка → английская). Запуск: node tools/make_en.js
   Строки в коде меняются точно по месту (через разбор JS), логика не трогается. */
const fs=require('fs'),path=require('path'),acorn=require('./vendor/acorn.js'),walk=require('./vendor/acorn-walk.js');
const ROOT=path.join(__dirname,'..'),CY=/[А-Яа-яЁё]/;
const MAP=JSON.parse(fs.readFileSync(path.join(ROOT,'i18n/en.json'),'utf8'));const miss=new Set();
const tr=s=>{if(!CY.test(s))return s;if(s in MAP)return MAP[s];miss.add(s);return s};
const q1=s=>"'"+s.replace(/\\/g,'\\\\').replace(/'/g,"\\'").replace(/\n/g,'\\n').replace(/\r/g,'\\r').replace(/\u2028/g,'\\u2028').replace(/\u2029/g,'\\u2029')+"'";
const qt=s=>s.replace(/\\/g,'\\\\').replace(/`/g,'\\`').replace(/\$\{/g,'\\${');
/* что в коде зависит от русского языка — правим для английского */
const PATCH={
 'data.js':[[/const plural=\(n,a,b,c\)=>\{[^\n]*?\};/,"const plural=(n,a,b,c)=>Math.abs(n)===1?a:b;"],[/n\.match\(\/«\(\.\+\)»\/\)/,"n.match(/[«“](.+)[»”]/)"]],
 'app.js':[[/toLocaleString\('ru-RU'\)/g,"toLocaleString('en-US')"],
  [/const skip=\/([^/]+)\/i;/,(m,a)=>`const skip=/${a}|free|departure|return|home|arriv|meet|transfer|rest|goodbye/i;`],
  [/\/отъезд\|возвращ\|домой\|выезд\/i/,'/отъезд|возвращ|домой|выезд|departure|return|home|leave|goodbye/i'],[/\/выезд\/i\.test/,'/выезд|depart|leave/i.test'],
  [/\['home',\/([^/]+)\/i\]/,(m,a)=>`['home',/${a}|departure|going home|return|goodbye/i]`],
  [/\['plane',\/([^/]+)\/i\]/,(m,a)=>`['plane',/${a}|airport|arriv|meet the group|meeting/i]`],
  [/\['cable',\/([^/]+)\/i\]/,(m,a)=>`['cable',/${a}|cable car|chairlift|gondola|lift/i]`],
  [/\['ski',\/([^/]+)\/i\]/,(m,a)=>`['ski',/${a}|ski|slope|snowboard/i]`],
  [/\['horse',\/([^/]+)\/i\]/,(m,a)=>`['horse',/${a}|horse|saddle|riding/i]`],
  [/\['fall',\/([^/]+)\/i\]/,(m,a)=>`['fall',/${a}|waterfall/i]`],
  [/\['lake',\/([^/]+)\/i\]/,(m,a)=>`['lake',/${a}|lake|river|spring|thermal/i]`],
  [/\['peak',\/([^/]+)\/i\]/,(m,a)=>`['peak',/${a}|glacier|elbrus|peak|summit|pass|plateau|ridge|cheget/i]`],
  [/\['tower',\/([^/]+)\/i\]/,(m,a)=>`['tower',/${a}|tour of|museum|city|town|fortress|tower|village|temple|mosque|makhachkala|vladikavkaz|derbent|grozny|pyatigorsk|kislovodsk|nalchik/i]`],
  [/\['food',\/([^/]+)\/i\]/,(m,a)=>`['food',/${a}|dinner|lunch|food|cuisine|khychin|feast|tasting/i]`],
  [/\['rest',\/([^/]+)\/i\]/,(m,a)=>`['rest',/${a}|rest|free day|free time|sauna|spa|yoga|relax|silence/i]`],
  [/\['car',\/([^/]+)\/i\]/,(m,a)=>`['car',/${a}|transfer|drive|bus|road|jeep/i]`]]};
const FILES=['data.js','programs.js','ski.js','app.js','simple.js'];fs.mkdirSync(path.join(ROOT,'js/en'),{recursive:true});
for(const f of FILES){let src=fs.readFileSync(path.join(ROOT,'js',f),'utf8');
 for(const [re,to] of PATCH[f]||[]){if(!re.test(src))console.warn('patch not found',f,re);src=src.replace(re,to)}
 const ast=acorn.parse(src,{ecmaVersion:'latest'}),R=[];
 walk.full(ast,n=>{if(n.type==='Literal'&&typeof n.value==='string'&&CY.test(n.value))R.push([n.start,n.end,q1(tr(n.value))]);
  else if(n.type==='TemplateElement'&&CY.test(n.value.cooked))R.push([n.start,n.end,qt(tr(n.value.cooked))])});
 R.sort((a,b)=>b[0]-a[0]);for(const [s,e,t] of R)src=src.slice(0,s)+t+src.slice(e);
 fs.writeFileSync(path.join(ROOT,'js/en',f),src)}
/* страница */
let h=fs.readFileSync(path.join(ROOT,'simple.html'),'utf8');
const parts=h.split(/(<script[\s\S]*?<\/script>|<style[\s\S]*?<\/style>)/);
h=parts.map((p,i)=>{if(i%2)return p;
 p=p.replace(/>([^<>]+)</g,(m,t)=>{if(!CY.test(t))return m;const a=t.match(/^\s*/)[0],z=t.match(/\s*$/)[0],core=t.trim();return '>'+a+tr(core)+z+'<'});
 return p.replace(/((?:alt|aria-label|title|placeholder|content|data-[a-z-]+)=")([^"]*)"/g,(m,k,v)=>CY.test(v)?k+tr(v).replace(/"/g,'&quot;')+'"':m)}).join('');
h=h.replace('<html lang="ru"','<html lang="en"');
for(const f of FILES)h=h.replace(new RegExp(`src="js/${f.replace('.','\\.')}(\\?v=[^"]*)?"`),(m,v)=>`src="js/en/${f}${v||''}"`);
/* переключатель языка */
h=h.replace(/<a class="lang" href="simple_en\.html"[^>]*>EN<\/a>/,'<a class="lang" href="simple.html" hreflang="ru" lang="ru">RU</a>');
fs.writeFileSync(path.join(ROOT,'simple_en.html'),h);
if(miss.size){console.log('НЕТ ПЕРЕВОДА:',miss.size);fs.writeFileSync(path.join(ROOT,'i18n/missing.json'),JSON.stringify([...miss],null,1))}
else{try{fs.unlinkSync(path.join(ROOT,'i18n/missing.json'))}catch(e){}console.log('ok: simple_en.html + js/en/*')}
