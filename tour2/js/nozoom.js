/* запрет зума пальцами и двойным тапом (iPhone игнорирует user-scalable=no — держим жестами) */
(function(){var p=function(e){e.preventDefault();};['gesturestart','gesturechange','gestureend'].forEach(function(t){document.addEventListener(t,p,{passive:false});});
document.addEventListener('touchmove',function(e){if(e.touches.length>1||(e.scale&&e.scale!==1))e.preventDefault();},{passive:false});
var lt=0;document.addEventListener('touchend',function(e){var n=Date.now();if(n-lt<300&&e.touches.length===0&&!e.target.closest('button,a,input'))e.preventDefault();lt=n;},{passive:false});})();
