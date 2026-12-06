// Офлайн: при первом открытии всё скачивается в память, дальше тур работает без интернета.
var V = 'nk-tour-145';
var FILES = ['./', 'index.html', 'tour2.css?v=145', 'tour2.js?v=145', 'manifest.webmanifest',
  'js/three.min.js', 'js/house.js?v=145', 'js/intro3d.js?v=145', 'js/hud.js?v=145', 'js/pano.js?v=145', 'js/install.js?v=145', 'js/howto.js?v=145', 'js/lang.js?v=145', 'js/vr.js?v=145', 'js/nozoom.js?v=145', 'js/app.js?v=145', 'js/xmas.js?v=145',
  'fonts/forum-400-cyrillic.woff2', 'fonts/onest-300-cyrillic.woff2', 'fonts/onest-500-cyrillic.woff2',
  'm/logo.png', 'm/logo-ink.png', 'm/sky5.webp', 'f/p0.jpg?v=145', 'm/icon-192.png', 'm/icon-512.png', 'm/icon-180.png',
  's/music.mp3', 's/enter.mp3', 's/click.mp3', 's/swoop.mp3', 's/rise.mp3', 's/impact.mp3', 's/clouds.mp3', 's/zoom.mp3', 's/key.mp3', 's/blip.mp3', 's/appear.mp3'];
self.addEventListener('install', function (e) {
  e.waitUntil(caches.open(V).then(function (c) { return c.addAll(FILES.map(function (f) { return new Request(f, { cache: 'reload' }); })); }).then(function () { return self.skipWaiting(); }));
});
self.addEventListener('activate', function (e) {
  e.waitUntil(caches.keys().then(function (ks) {
    return Promise.all(ks.filter(function (k) { return k !== V && !/^nk-video-/.test(k); }).map(function (k) { return caches.delete(k); }));
  }).then(function () { return self.clients.claim(); }));
});
self.addEventListener('fetch', function (e) {
  var req = e.request;
  if (req.method !== 'GET') return;
  if (/\.mp4(\?|$)|tour-music/.test(req.url)) return;   // видео — напрямую с сервера (на iPhone через service worker оно зависает)
  var range = req.headers.get('range');
  // страницу и код берём сначала из сети (чтобы сразу была новая версия), без сети — из памяти
  if (req.mode === 'navigate' || /\.(js|css|webmanifest)(\?|$)/.test(req.url)) {
    e.respondWith(fetch(req).then(function (r) {
      var copy = r.clone(); caches.open(V).then(function (c) { c.put(req, copy); }); return r;
    }).catch(function () { return caches.match(req).then(function (h) { return h || caches.match('./'); }); }));
    return;
  }
  e.respondWith(caches.match(req.url.split('#')[0], { ignoreSearch: false }).then(function (hit) {
    if (!hit) hit = null;
    if (hit && range) {             // видео на iPad просит кусками — отдаём кусок из памяти
      return hit.arrayBuffer().then(function (buf) {
        var m = /bytes=(\d*)-(\d*)/.exec(range), size = buf.byteLength;
        var start = m && m[1] ? +m[1] : 0, end = m && m[2] ? +m[2] : size - 1;
        end = Math.min(end, size - 1);
        return new Response(buf.slice(start, end + 1), { status: 206, headers: {
          'Content-Type': hit.headers.get('Content-Type') || 'video/mp4',
          'Content-Range': 'bytes ' + start + '-' + end + '/' + size, 'Content-Length': String(end - start + 1), 'Accept-Ranges': 'bytes' } });
      });
    }
    return hit || fetch(req).catch(function () { return caches.match('index.html'); });
  }));
});
