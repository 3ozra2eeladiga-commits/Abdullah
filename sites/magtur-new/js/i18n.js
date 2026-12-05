/* RU ⇄ EN на месте, без перезагрузки: музыка, прокрутка и открытые окна остаются.
   Словарь — i18n/en.json (русская строка → английская). Новые блоки (окна, списки) переводятся сами, пока выбран EN. */
(function(){const CY=/[А-Яа-яЁё]/,btn=document.querySelector('.nav2 .lang');if(!btn)return;
 let lang='ru',E=null,RX=null,RXM=null,busy=false;const done=new Map();/* узел → {o:оригинал,t:перевод} или {attrs} */
 const ATTR=['alt','aria-label','title','placeholder','data-n','data-tip'];
 function build(M){E=new Map();const add=(k,v)=>{k=k.replace(/\s+/g,' ').trim();v=String(v).replace(/\s+/g,' ').trim();if(k&&CY.test(k)&&!E.has(k))E.set(k,v)};
  for(const [k,v] of Object.entries(M)){
   if(k.includes('<')){const a=k.split(/(<[^>]*>)/),b=String(v).split(/(<[^>]*>)/);
    if(a.length===b.length)a.forEach((s,i)=>{if(i%2===0)add(s,b[i]);else{const av=[...s.matchAll(/="([^"]*)"/g)],bv=[...b[i].matchAll(/="([^"]*)"/g)];if(av.length===bv.length)av.forEach((m,j)=>add(m[1],bv[j][1]))}})}
   else add(k,v);
   if(/[➔→]/.test(k)){const a=k.split(/\s*[➔→]\s*/),b=String(v).split(/\s*[➔→]\s*/);if(a.length===b.length)a.forEach((s,i)=>add(s,b[i]))}
   const q=k.match(/«([^»]+)»/),w=String(v).match(/“([^”]+)”/);if(q&&w)add(q[1],w[1])}
  const keys=[...E.keys()].filter(k=>k.length<=140).sort((a,b)=>b.length-a.length).map(k=>k.replace(/[.*+?^${}()|[\]\\]/g,'\\$&'));
  RX=new RegExp('(?<![А-Яа-яЁё])(?:'+keys.join('|')+')(?![А-Яа-яЁё])','g')}
 function tr(s){if(!CY.test(s))return s;const core=s.replace(/\s+/g,' ').trim(),ex=E.get(core);
  const lo=ex===undefined&&E.get(core.charAt(0).toLowerCase()+core.slice(1));
  if(ex!==undefined||lo){const a=s.match(/^\s*/)[0],z=s.match(/\s*$/)[0];return a+(ex!==undefined?ex:lo.charAt(0).toUpperCase()+lo.slice(1))+z}
  return s.replace(RX,m=>E.get(m.replace(/\s+/g,' ').trim())??m)}
 function txt(n){const v=n.nodeValue;if(!CY.test(v))return;const t=tr(v);if(t===v)return;done.set(n,{o:v,t});n.nodeValue=t}
 function el(e){for(const a of ATTR){const v=e.getAttribute&&e.getAttribute(a);if(v&&CY.test(v)){const t=tr(v);if(t!==v){const r=done.get(e)||{attrs:{}};r.attrs=r.attrs||{};r.attrs[a]={o:v,t};done.set(e,r);e.setAttribute(a,t)}}}}
 function walk(root){if(root.nodeType===3){txt(root);return}if(root.nodeType!==1||/^(SCRIPT|STYLE|TEXTAREA)$/.test(root.nodeName))return;el(root);
  const w=document.createTreeWalker(root,NodeFilter.SHOW_TEXT|NodeFilter.SHOW_ELEMENT,{acceptNode:n=>n.nodeType===1&&/^(SCRIPT|STYLE|TEXTAREA)$/.test(n.nodeName)?NodeFilter.FILTER_REJECT:NodeFilter.FILTER_ACCEPT});
  let n;while(n=w.nextNode()){if(n.nodeType===3)txt(n);else el(n)}}
 const mo=new MutationObserver(rs=>{if(lang!=='en'||busy)return;busy=true;try{for(const r of rs){if(r.type==='characterData')txt(r.target);else if(r.type==='attributes')el(r.target);else r.addedNodes.forEach(walk)}}finally{busy=false}});
 function toEN(){lang='en';busy=true;walk(document.body);document.title=tr(document.title);busy=false;
  mo.observe(document.body,{subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:ATTR})}
 function toRU(){lang='ru';mo.disconnect();for(const [n,r] of done){if(r.attrs){for(const a in r.attrs)if(n.getAttribute(a)===r.attrs[a].t)n.setAttribute(a,r.attrs[a].o)}if(r.t!==undefined&&n.nodeValue===r.t)n.nodeValue=r.o}done.clear();document.title=T0}
 const T0=document.title;let load=null;
 const get=()=>load||(load=fetch('i18n/en.json?v=2').then(r=>r.json()).then(build));
 function set(l,save){(l==='en'?get().then(toEN):Promise.resolve(toRU())).then(()=>{document.documentElement.lang=l;btn.textContent=l==='en'?'RU':'EN';btn.setAttribute('aria-label',l==='en'?'Русская версия':'English version');
   if(save)try{localStorage.setItem('mtLang',l)}catch(e){}})}
 btn.addEventListener('click',e=>{e.preventDefault();set(lang==='en'?'ru':'en',true)});
 let saved=null;try{saved=localStorage.getItem('mtLang')}catch(e){}
 if(saved==='en')set('en');else addEventListener('load',()=>setTimeout(()=>{if(!(window.LITE&&LITE()))get()},1500));/* словарь заранее — переключение мгновенное */
})();
