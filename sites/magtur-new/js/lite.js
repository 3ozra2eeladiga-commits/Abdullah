/* ЛЁГКИЙ РЕЖИМ: слабый интернет, экономия трафика, энергосбережение/низкий заряд, слабый телефон.
   Сайт сам переходит в него молча: вместо видео — их первые кадры (картинки в полном качестве), без снега, птиц и
   качания вещей, заставка не ждёт видео. Всё остальное (дерево, туры, «Выбрать тур», английский) — как обычно.
   Подключается в <head> ДО остальных скриптов. */
(function(){const de=document.documentElement;let on=false;const L=[];
 window.LITE=()=>on;window.onLite=f=>{if(on)f();else L.push(f)};
 function stopVid(v){if(v.closest('#intro0'))return;try{v.pause()}catch(e){}v.removeAttribute('autoplay');v.preload='none';
  if(v.getAttribute('src')||v.querySelector('source')){v.removeAttribute('src');v.querySelectorAll('source').forEach(s=>s.remove());try{v.load()}catch(e){}}}
 function go(why){if(on)return;on=true;de.classList.add('lite');window.__liteWhy=why;
  const all=()=>document.querySelectorAll('video').forEach(stopVid);
  if(document.body)all();else document.addEventListener('DOMContentLoaded',all);
  new MutationObserver(rs=>rs.forEach(r=>r.addedNodes.forEach(n=>{if(n.nodeType!==1)return;if(n.tagName==='VIDEO')stopVid(n);else n.querySelectorAll&&n.querySelectorAll('video').forEach(stopVid)}))).observe(de,{childList:true,subtree:true});
  L.splice(0).forEach(f=>{try{f()}catch(e){}})}
 window.goLite=go;
 try{const c=navigator.connection||navigator.mozConnection||navigator.webkitConnection;
  if(c&&(c.saveData||/(^|-)2g|3g/.test(c.effectiveType||'')||(c.downlink&&c.downlink<1.2)))go('net');
  if(matchMedia('(prefers-reduced-motion: reduce)').matches)go('motion');
  if((navigator.deviceMemory&&navigator.deviceMemory<=2)||(navigator.hardwareConcurrency&&navigator.hardwareConcurrency<=2))go('device');
  if(c&&c.addEventListener)c.addEventListener('change',()=>{if(c.saveData||/(^|-)2g/.test(c.effectiveType||''))go('net')})}catch(e){}
 /* низкий заряд (Chrome/Android) */
 try{navigator.getBattery&&navigator.getBattery().then(b=>{const t=()=>{if(!b.charging&&b.level<=.2)go('battery')};t();b.addEventListener('levelchange',t);b.addEventListener('chargingchange',t)}).catch(()=>{})}catch(e){}
 /* энергосбережение на iPhone: Safari не даёт видео играть само — проверяем крошечным роликом */
 try{const v=document.createElement('video');v.muted=true;v.playsInline=true;v.setAttribute('playsinline','');v.setAttribute('muted','');
  v.src='data:video/mp4;base64,AAAAIGZ0eXBpc29tAAACAGlzb21pc28yYXZjMW1wNDEAAANdbW9vdgAAAGxtdmhkAAAAAAAAAAAAAAAAAAAD6AAAAHgAAQAAAQAAAAAAAAAAAAAAAAEAAAAAAAAAAAAAAAAAAAABAAAAAAAAAAAAAAAAAABAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAgAAAod0cmFrAAAAXHRraGQAAAADAAAAAAAAAAAAAAABAAAAAAAAAHgAAAAAAAAAAAAAAAAAAAAAAAEAAAAAAAAAAAAAAAAAAAABAAAAAAAAAAAAAAAAAABAAAAAABAAAAAQAAAAAAAkZWR0cwAAABxlbHN0AAAAAAAAAAEAAAB4AAAEAAABAAAAAAH/bWRpYQAAACBtZGhkAAAAAAAAAAAAAAAAAAAyAAAABgBVxAAAAAAALWhkbHIAAAAAAAAAAHZpZGUAAAAAAAAAAAAAAABWaWRlb0hhbmRsZXIAAAABqm1pbmYAAAAUdm1oZAAAAAEAAAAAAAAAAAAAACRkaW5mAAAAHGRyZWYAAAAAAAAAAQAAAAx1cmwgAAAAAQAAAWpzdGJsAAAAvnN0c2QAAAAAAAAAAQAAAK5hdmMxAAAAAAAAAAEAAAAAAAAAAAAAAAAAAAAAABAAEABIAAAASAAAAAAAAAABFUxhdmM2MC4zMS4xMDIgbGlieDI2NAAAAAAAAAAAAAAAGP//AAAANGF2Y0MBZAAK/+EAF2dkAAqs2V7ARAAAAwAEAAADAMg8SJZYAQAGaOvjyyLA/fj4AAAAABBwYXNwAAAAAQAAAAEAAAAUYnRydAAAAAAAAL7iAAC+4gAAABhzdHRzAAAAAAAAAAEAAAADAAACAAAAABRzdHNzAAAAAAAAAAEAAAABAAAAKGN0dHMAAAAAAAAAAwAAAAEAAAQAAAAAAQAABgAAAAABAAACAAAAABxzdHNjAAAAAAAAAAEAAAABAAAAAwAAAAEAAAAgc3RzegAAAAAAAAAAAAAAAwAAAsUAAAAMAAAADAAAABRzdGNvAAAAAAAAAAEAAAONAAAAYnVkdGEAAABabWV0YQAAAAAAAAAhaGRscgAAAAAAAAAAbWRpcmFwcGwAAAAAAAAAAAAAAAAtaWxzdAAAACWpdG9vAAAAHWRhdGEAAAABAAAAAExhdmY2MC4xNi4xMDAAAAAIZnJlZQAAAuVtZGF0AAACrgYF//+q3EXpvebZSLeWLNgg2SPu73gyNjQgLSBjb3JlIDE2NCByMzEwOCAzMWUxOWY5IC0gSC4yNjQvTVBFRy00IEFWQyBjb2RlYyAtIENvcHlsZWZ0IDIwMDMtMjAyMyAtIGh0dHA6Ly93d3cudmlkZW9sYW4ub3JnL3gyNjQuaHRtbCAtIG9wdGlvbnM6IGNhYmFjPTEgcmVmPTMgZGVibG9jaz0xOjA6MCBhbmFseXNlPTB4MzoweDExMyBtZT1oZXggc3VibWU9NyBwc3k9MSBwc3lfcmQ9MS4wMDowLjAwIG1peGVkX3JlZj0xIG1lX3JhbmdlPTE2IGNocm9tYV9tZT0xIHRyZWxsaXM9MSA4eDhkY3Q9MSBjcW09MCBkZWFkem9uZT0yMSwxMSBmYXN0X3Bza2lwPTEgY2hyb21hX3FwX29mZnNldD0tMiB0aHJlYWRzPTEgbG9va2FoZWFkX3RocmVhZHM9MSBzbGljZWRfdGhyZWFkcz0wIG5yPTAgZGVjaW1hdGU9MSBpbnRlcmxhY2VkPTAgYmx1cmF5X2NvbXBhdD0wIGNvbnN0cmFpbmVkX2ludHJhPTAgYmZyYW1lcz0zIGJfcHlyYW1pZD0yIGJfYWRhcHQ9MSBiX2JpYXM9MCBkaXJlY3Q9MSB3ZWlnaHRiPTEgb3Blbl9nb3A9MCB3ZWlnaHRwPTIga2V5aW50PTI1MCBrZXlpbnRfbWluPTI1IHNjZW5lY3V0PTQwIGludHJhX3JlZnJlc2g9MCByY19sb29rYWhlYWQ9NDAgcmM9Y3JmIG1idHJlZT0xIGNyZj0yMy4wIHFjb21wPTAuNjAgcXBtaW49MCBxcG1heD02OSBxcHN0ZXA9NCBpcF9yYXRpbz0xLjQwIGFxPTE6MS4wMACAAAAAD2WIhAAz//727L4FNhTIwQAAAAhBmiJsQr/+wAAAAAgBnkF5Cv/EgQ==';const p=v.play();if(p&&p.catch)p.then(()=>v.pause()).catch(e=>{if(e&&e.name==='NotAllowedError')go('power')})}catch(e){}
})();
