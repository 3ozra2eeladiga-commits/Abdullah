/* МАГТУР: сохраняет сайт в телефоне. Второй заход — мгновенно, даже при плохом интернете или без него.
   Страница — сначала из сети (всегда свежая), без сети — из памяти. Файлы с ?v= / картинки / звуки — из памяти.
   Видео (mp4/webm) не трогаем: браузер сам грузит их частями. */
const C='magtur-v1';
self.addEventListener('install',e=>{self.skipWaiting()});
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x!==C).map(x=>caches.delete(x)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',e=>{const r=e.request,u=new URL(r.url);
 if(r.method!=='GET'||u.origin!==location.origin||r.headers.has('range')||/\.(mp4|webm)$/i.test(u.pathname))return;
 if(r.mode==='navigate'||/\.html?$/.test(u.pathname)||u.pathname.endsWith('/')){
  e.respondWith(fetch(r).then(res=>{if(res.ok){const cl=res.clone();caches.open(C).then(c=>c.put(r,cl))}return res}).catch(()=>caches.match(r).then(m=>m||caches.match('./'))));return}
 if(/\.json$/.test(u.pathname)){/* словарь: из памяти сразу, в фоне обновляем */
  e.respondWith(caches.open(C).then(c=>c.match(r).then(m=>{const f=fetch(r).then(res=>{if(res.ok)c.put(r,res.clone());return res}).catch(()=>m);return m||f})));return}
 e.respondWith(caches.open(C).then(c=>c.match(r).then(m=>m||fetch(r).then(res=>{if(res.ok&&res.status===200)c.put(r,res.clone());return res}))));
});
