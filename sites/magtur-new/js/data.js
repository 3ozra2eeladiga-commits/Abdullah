/* МАГТУР — данные: туры (T), справочники, галереи туров (GAL). Меняется здесь, логика в app.js */

const ALL=[1,2,3,4,5,6,7,8,9,10,11,12],r=(a,b)=>{const o=[];for(let i=a;;i=i%12+1){o.push(i);if(i===b)break}return o};const U='https://akademiya-gornih-turov.ru/tour/';
const T=[
 [7,'hike','Хайкинг «Притяжение Эльбруса»','Кабардино-Балкария','kbr',8,7,r(6,10),12,3,'выше среднего',79200,99000,'t7','peshij-trekking-tur-prityazhenie-elbrusa-2027/'],
 [5,'hike','Хайкинг «Горный Дагестан: тропой Императора»','Дагестан','dag',8,7,r(5,10),12,4,'средний',79999,99999,'t5','peshij-trekking-tur-gornyj-dagestan-tropoj-imperatora-2027/'],
 [13,'bus','Экскурсионный тур «Курортный роман»','КЧР, КБР и Кавминводы','kchr kbr kmv',8,7,r(4,10),6,1,'выше среднего',79200,99000,'t13','ekskursionnyj-tur-kurortnyj-roman-2027/'],
 [12,'bus','Экскурсионный тур «Звёздный путь»','Карачаево-Черкесия','kchr',6,5,r(4,10),8,1,'выше среднего',63200,79000,'t12','excursion-tour-star-trek-2027/'],
 [10,'bus','Экскурсионный тур «Грани Кавказа»','Осетия, Чечня, Ингушетия','oset',8,7,r(4,10),8,1,'выше среднего',88000,110000,'t10','excursion-tour-edges-of-the-caucasus-2027/'],
 [15,'horse','Конный тур «Кубанское кольцо»','Карачаево-Черкесия','kchr',8,7,r(6,9),12,4,'простой',79200,99000,'t15','konnyj-tur-kubanskoe-koltso-2027/'],
 [9,'hike','Пеший тур «Горная Дигория: ледники, водопады и тайны Осетии»','Северная Осетия','oset',8,7,r(6,10),8,1,'выше среднего',79999,99999,'t9','mountain-digory-secrets-of-ossetia-2027/'],
 [6,'hike','Хайкинг «Домбай и его окрестности»','Карачаево-Черкесия','kchr',8,7,r(6,10),6,2,'выше среднего',71111,88888,'t6','peshij-trekking-tur-dombaj-i-ego-okrestnosti-2027/'],
 [11,'bus','Экскурсионный тур «Завораживающий Дагестан»','Дагестан','dag',8,7,r(4,10),8,1,'средний',79200,99000,'t11','ekskursionnyj-tur-zavorazhivayushhij-dagestan-2027/'],
 [8,'hike','Хайкинг «Чарующий Архыз»','Карачаево-Черкесия','kchr',8,7,r(6,10),6,3,'выше среднего',79999,99999,'t8','peshij-trekking-tur-charuyushhij-arhyz-2027/'],
 [14,'horse','Конный тур «Джигитовка для чайников»','Карачаево-Черкесия','kchr',8,7,r(3,11),12,1,'выше среднего',71111,88888,'t14','konnyj-tur-dzhigitovka-dlya-chajnikov-2027/'],
 [4,'hike','Хайкинг «Архипелаг скалистых островов»','Кавказские Минеральные Воды','kmv',12,11,r(6,10),10,2,'выше среднего',71200,89000,'t4','peshij-trekking-tur-arhipelag-skalistyh-ostrovov-2027/'],
 [16,'horse','Конный тур «Зимняя джигитовка для чайников»','Карачаево-Черкесия','kchr',6,5,r(11,3),12,1,'выше среднего',45000,0,'t14','konnyj-tur-dzhigitovka-dlya-chajnikov-winter-2026-2027/',1],
 [17,'bus','«Кавказский калейдоскоп: от древних тайн до вершин Домбая»','Карачаево-Черкесия','kchr',6,5,null,6,1,'выше среднего',49000,0,'t6','caucasian-kaleidoscope-from-ancient-secrets-to-the-peaks-of-dombay/',1],
 [18,'ski','Горнолыжный тур в Домбай на автобусе из Москвы','Карачаево-Черкесия','kchr',6,5,r(1,3),6,0,'',64990,0,'t18','gornolyzhnyj-tur-v-dombaj-na-avtobuse/'],
 [19,'ski','Горнолыжный тур в Архыз на автобусе из Москвы','Карачаево-Черкесия','kchr',6,5,r(1,3),6,0,'',64990,0,'t19','gornolyzhnyj-tur-v-arhyz-iz-moskvy/'],
 [3,'rest','Агротуризм премиум «Жизнь аула»','Карачаево-Черкесия','kchr',5,4,ALL,5,2,'простой',210000,0,'t3','agro-tourism-premium-life-aula/'],
 [2,'rest','Digital detox-ретрит «Тишина гор»','Кабардино-Балкария','kbr',4,3,ALL,18,2,'простой',480000,0,'t2','digital-detox-silence-of-the-mountains/'],
 [1,'rest','Wellness-программа «Кавказские минералы»','Пятигорск, Железноводск, Кисловодск','kmv',6,5,ALL,6,1,'высокий',530000,0,'t1','caucasian-minerals-wellness-program/'],
].map(a=>({id:a[0],type:a[1],name:a[2],reg:a[3],rg:a[4].split(' '),d:a[5],n:a[6],m:a[7],age:a[8],diff:a[9],comfort:a[10],price:a[11],old:a[12],img:'img/'+a[13]+'.jpg',url:U+a[14],isNew:!!a[15]}));;
const TYPES={hike:'Пешком',bus:'Экскурсии',horse:'Верхом',ski:'Горные лыжи',rest:'Ретрит и отдых'};
const MS=['янв','фев','мар','апр','май','июн','июл','авг','сен','окт','ноя','дек'];
const DIFF=['','базовая','средняя','продвинутая','сложная'];
const $=id=>document.getElementById(id);
const plural=(n,a,b,c)=>{n=Math.abs(n)%100;const k=n%10;return n>10&&n<20?c:k>1&&k<5?b:k===1?a:c};
const short=n=>{const m=n.match(/«(.+)»/);return m?m[1]:n};
const period=t=>!t.m||t.m.length>=12?'круглый год':MS[t.m[0]-1]+'–'+MS[t.m[t.m.length-1]-1];
const cnt=k=>T.filter(t=>t.rg.includes(k)).length;
const pick=c=>{const [k,v]=c.split(':');return k==='all'?T:T.filter(t=>k==='t'?t.type===v:t.rg.includes(v))};


const GAL={"7":["7_0.webp","7_1.webp","7_2.webp","7_3.webp","7_4.webp"],"5":["5_0.webp","5_1.webp","5_2.webp","5_3.webp","5_4.webp","5_5.webp","5_6.webp","5_7.webp"],"13":["13_1.webp","13_2.webp","13_3.webp","13_4.webp","13_5.webp","13_6.webp","13_7.webp"],"12":["12_0.webp","12_1.webp","12_2.webp","12_3.webp","12_4.webp","12_5.webp","12_6.webp","12_7.webp"],"10":["10_0.webp","10_1.webp","10_2.webp","10_3.webp","10_4.webp","10_5.webp","10_6.webp","10_7.webp"],"15":["15_0.webp","15_1.webp","15_2.webp","15_3.webp","15_4.webp","15_5.webp","15_6.webp","15_7.webp"],"9":["9_0.webp","9_1.webp","9_2.webp","9_3.webp","9_4.webp","9_5.webp","9_6.webp","9_7.webp"],"6":["6_0.webp","6_1.webp","6_2.webp","6_3.webp","6_4.webp","6_5.webp","6_6.webp","6_7.webp"],"11":["11_0.webp","11_1.webp","11_2.webp","11_3.webp","11_4.webp","11_5.webp","11_6.webp","11_7.webp"],"8":["8_0.webp","8_1.webp","8_2.webp","8_3.webp","8_4.webp","8_5.webp","8_6.webp","8_7.webp"],"14":["14_0.webp","14_1.webp","14_2.webp","14_3.webp","14_4.webp","14_5.webp","14_6.webp","14_7.webp"],"4":["4_0.webp","4_1.webp","4_2.webp","4_3.webp","4_5.webp","4_6.webp","4_7.webp"],"18":["18_0.webp","18_1.webp","18_2.webp","18_3.webp","18_7.webp"],"19":["19_0.webp","19_1.webp","19_2.webp","19_3.webp","19_7.webp"],"3":["3_1.webp"],"2":["2_0.webp","2_1.webp","2_2.webp","2_3.webp","2_4.webp","2_5.webp","2_6.webp","2_7.webp"],"1":["1_0.webp","1_1.webp","1_2.webp","1_3.webp","1_4.webp","1_5.webp","1_6.webp","1_7.webp"],"17":["17_0.webp","17_1.webp","17_2.webp","17_3.webp"],"16":["16_0.webp","16_1.webp","16_2.webp","16_3.webp","16_4.webp","16_5.webp","16_6.webp","16_7.webp"]};
