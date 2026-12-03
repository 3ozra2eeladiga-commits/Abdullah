/* Переключатель RU/EN без «зависания»: при переходе на другой язык заставка не показывается,
   страница открывается сразу на том же месте. Файлы другого языка заранее тихо подгружаются в кэш. */
(function(){const a=document.querySelector('.nav2 .lang');let f=null;
 try{f=JSON.parse(sessionStorage.getItem('mtFast')||'null');sessionStorage.removeItem('mtFast')}catch(e){}
 if(a)a.addEventListener('click',e=>{e.preventDefault();try{sessionStorage.setItem('mtFast',JSON.stringify({y:scrollY}))}catch(_){}location.replace(a.getAttribute('href'))});
 if(f){const go=document.getElementById('inGo');document.documentElement.classList.remove('locked');
  if(go){go.disabled=false;go.click()}
  requestAnimationFrame(()=>scrollTo(0,f.y||0));setTimeout(()=>scrollTo(0,f.y||0),400)}
 /* заранее грузим другой язык */
 addEventListener('load',()=>setTimeout(()=>{if(!a)return;const en=/simple_en\.html$/.test(a.getAttribute('href'));
  const L=[a.getAttribute('href'),...[...document.querySelectorAll('script[src^="js/"]')].map(s=>s.getAttribute('src')).filter(s=>!/lang\.js/.test(s)).map(s=>en?s.replace(/^js\/(?!en\/)/,'js/en/'):s.replace(/^js\/en\//,'js/'))];
  L.forEach(u=>fetch(u).catch(()=>{}))},2500));
})();
