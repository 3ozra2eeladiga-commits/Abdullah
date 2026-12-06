/* Тур открывается ТОЛЬКО как установленная программа (значок на экране / в Dock / на рабочем столе).
   В обычной вкладке браузера тур не запускается и ничего тяжёлого не грузит — человек видит только экран «Установите тур».
   Как узнаём: у установленной программы нет строки браузера — display-mode standalone/fullscreen (iPhone/iPad — navigator.standalone). */
(function () {
  var mm = window.matchMedia, app = navigator.standalone === true ||
    !!(mm && mm('(display-mode: standalone), (display-mode: fullscreen), (display-mode: minimal-ui), (display-mode: window-controls-overlay)').matches);
  window.NKWeb = !app;
  if (!app) document.documentElement.classList.add('web');
})();
