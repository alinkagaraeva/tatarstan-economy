const $=id=>document.getElementById(id),fmt=n=>Math.round(n).toLocaleString('ru'),esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;'),names=['Банки','Банкоматы','Магазины','Услуги красоты','Производства'],colors=['#356ddd','#8b5bd1','#05956f','#dd548e','#e48925'],O=D.objects,J=D.jobs
function med(a){let b=a.map(j=>j[5]).sort((a,b)=>a-b);return (b[Math.floor(b.length/2)]+b[Math.floor((b.length-1)/2)])/2}
const paths=['M3 21V7l9-4v18m0-12h9v12M6 10h2m-2 4h2m8-1h2m-2 4h2M1 21h22','M3 7h18v14H3zM8 7V3h8v4M3 12l9 2 9-2','M7 21V3h6a5 5 0 0 1 0 10H4m0 4h12','M3 21V11m6 10V6m6 15V9m6 12V2']
$('metrics').innerHTML=[['Объекты на карте',fmt(O.length)],['Вакансии в выборке',J.length],['Медиана ставки «от»',fmt(med(J))+' ₽'],['ВРП за 2025 год','5,73 трлн ₽']].map(([a,b],i)=>'<div><i><svg width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><path d="'+paths[i]+'"/></svg></i><span>'+a+'</span><b>'+b+'</b></div>').join('')
const map=L.map('map',{zoomControl:false,zoomSnap:.25,minZoom:5,maxZoom:18,preferCanvas:true,scrollWheelZoom:false}),border=L.geoJSON(D.border,{color:'#619a87',weight:1.6,fillColor:'#f9faf3',fillOpacity:1,interactive:false}).addTo(map)
function home(){map.fitBounds(border.getBounds(),{paddingTopLeft:[16,65],paddingBottomRight:[16,42]})}
home()
L.control.zoom({position:'topright'}).addTo(map)
map.attributionControl.setPrefix('<a href="https://leafletjs.com">Leaflet</a>').addAttribution('<a href="https://osm.org/copyright">© OpenStreetMap</a>')
for(let k of [0,1])L.polyline(D.roads.filter(a=>a[0]==k).map(a=>a[1]),{color:k?'#94ccea':'#e0cba6',weight:k?2:1,interactive:false}).addTo(map)
let tiles=L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{minZoom:10,maxZoom:18,pane:'overlayPane',opacity:.93}).addTo(map)
const markers=L.layerGroup().addTo(map),city=$('city'),q=$('query'),buttons=[...document.querySelectorAll('.tabs button')]
let mode=0,rows=[],checks=[]
const group=(a,f)=>{let g=new Map;for(let i of a){let k=f(i);if(!g.has(k))g.set(k,[]);g.get(k).push(i)}return [...g]}
function setup(m){
 mode=m;buttons.forEach((b,i)=>b.classList.toggle('on',i===m))
 const data=m?J:O,cs=[...new Set(data.map(a=>a[m?0:7]))].sort((a,b)=>a.localeCompare(b,'ru'))
 city.innerHTML='<option value="">Весь Татарстан</option>'+cs.map(c=>'<option>'+esc(c)+'</option>').join('')
 q.value='';q.placeholder=m?'Профессия или работодатель':'Поиск по названию'
 $('layers').innerHTML=(m?['До 45 тыс. ₽','45–69,9 тыс. ₽','От 70 тыс. ₽']:names).map((n,i)=>'<label><input type="checkbox" checked><em style="background:'+palette(i)+'"></em>'+n+'<span></span></label>').join('')
 checks=[...$('layers').querySelectorAll('input')];checks.forEach(a=>a.onchange=()=>filter(false))
 $('hint').textContent=m?'Цвет показывает нижнюю границу оплаты. Для города берётся медиана по выбранным объявлениям.':'Зона города охватывает точки в радиусе 10 км от центра. При пересечении выбран ближайший центр.'
 $('legend').innerHTML=m===2?'Медиана «от», тыс. ₽ · по городам':m?'По адресу или в центре города':'Число в круге · группа объектов'
 filter(true)
}
const band=p=>p<45000?0:p<70000?1:2,palette=i=>mode?['#487cc3','#199477','#d47524'][i]:colors[i],point=a=>mode?(mode===1&&a[7].length?a[7]:D.places[a[0]]):a.slice(2,4)
function filter(fit){
 map.closePopup()
 let a=(mode?J:O).filter(x=>(!city.value||x[mode?0:7]===city.value)&&[x[1],x[2],x[3],x[4],x[7]].join(' ').toLowerCase().includes(q.value.trim().toLowerCase()))
 const cat=x=>mode?band(x[5]):x[0]
 checks.forEach((b,i)=>b.parentNode.lastChild.textContent=fmt(a.filter(x=>cat(x)===i).length))
 rows=a.filter(x=>checks[cat(x)].checked)
 if(fit){if(!city.value&&!q.value)home();else if(rows.length)map.fitBounds(rows.map(point),{padding:[50,60],maxZoom:13})}
 $('total').textContent=(mode?'Список вакансий':'Каталог объектов')+' · '+fmt(rows.length)
 $('list').innerHTML='';more(0);draw()
}
function job(j){return '<b>'+esc(j[1])+'</b><br>'+esc(j[2])+' · от '+fmt(j[5])+' ₽<br>'+esc(j[3])+'<br>'+j[4]+' · <a target="_blank" href="'+j[6]+'">Список вакансий</a>'}
function card(a){if(mode)return job(a)+'<br>'+(a[7].length?'Адрес найден в OSM':'Известен город, точка условная')
let j=J.find(j=>j[8]===O.indexOf(a));return '<b>'+esc(a[1]||'Без названия')+'</b><br>'+names[a[0]]+' · '+esc(a[7])+'<br>'+esc(a[4]||'Адрес не указан')+'<br>'+a[2]+', '+a[3]+' · <a target="_blank" href="https://osm.org/'+(a[5][0]==='n'?'node':'way')+'/'+a[5].slice(1)+'">OSM</a>'+(j?'<hr>Адреса различаются (35 и 35Б). Связь не подтверждена.<br>'+job(j):'')}
function popup(p,g){L.popup({maxWidth:300}).setLatLng(p).setContent((mode?'<b>'+esc(g[0][0])+' · '+g.length+' объявл. · медиана '+fmt(med(g))+' ₽</b><hr>':'')+g.map(card).join('<hr>')).openOn(map)}
function more(n){for(let a of rows.slice(n,n+60)){let b=document.createElement('button');b.textContent=mode?[a[0],a[1],a[2],'от '+fmt(a[5])+' ₽'].join(' · '):[a[1]||'Без названия',names[a[0]],a[7],a[4]].join(' · ');b.onclick=()=>{map.setView(point(a),mode&&!a[7].length?10:16,{animate:false});popup(point(a),[a]);$('canvas').scrollIntoView({block:'center'})};$('list').append(b)}if(rows.length>n+60){let b=document.createElement('button');b.textContent='Показать ещё';b.onclick=()=>{b.remove();more(n+60)};$('list').append(b)}}
function draw(){
 markers.clearLayers()
 let z=map.getZoom(),size=z<9?65:z<13?46:32
 if(z<10)for(let [c,p] of Object.entries(D.places))if((z>8||['Казань','Набережные Челны','Альметьевск','Бугульма','Чистополь','Буинск','Арск','Агрыз','Нижнекамск'].includes(c))&&c.length<20)L.marker(p,{interactive:false,zIndexOffset:1000,icon:L.divIcon({className:'place',html:esc(c),iconAnchor:[c.length*3.4,-25]})}).addTo(markers)
 let batches=group(rows,a=>{let p=map.project(point(a),z);return mode===2?a[0]:mode&& !a[7].length?a[0]:[Math.round(p.x/size),Math.round(p.y/size)].join()})
 if(z<11&&mode!==2){
 const merged=[]
 for(let [,g] of batches.sort((a,b)=>b[1].length-a[1].length)){
 let center=map.project(point(g[0]))
 let m=merged.find(x=>center.distanceTo(x[0])<55)
 if(m)m[1].push(...g)
 else merged.push([center,g])
 }
 batches=merged
 }
 for(let [,g] of batches){
 let p=[0,1].map(i=>g.reduce((s,a)=>s+point(a)[i],0)/g.length)
 if(!map.getBounds().pad(.15).contains(p))continue
 if(z<11&&mode!==2&&g.length>1)p=point(g.reduce((a,b)=>map.distance(point(a),p)<map.distance(point(b),p)?a:b));let multi=g.length>1,r=mode===2?46:multi?Math.min(54,27+Math.log(g.length)*3):15,col=mode?palette(band(med(g))):multi?'#076958':palette(g[0][0])
 let icon=L.divIcon({className:'',iconSize:[r,r],html:'<div class="cluster" style="background:'+col+';width:'+r+'px;height:'+r+'px">'+(mode===2?(med(g)/1000).toFixed(1):multi?fmt(g.length):'')+'</div>'})
 L.marker(p,{icon,title:mode?g[0][0]:multi?g.length+' объектов':g[0][1]}).on('click',()=>{if(multi&&mode!==2&&z<18&&g.some(a=>map.distance(point(a),p)>1))map.setView(p,Math.min(18,z+2));else popup(p,g)}).addTo(markers)
 }
 if(!rows.length)$('total').textContent='Ничего не найдено · измените фильтры'
}
buttons.forEach((b,i)=>b.onclick=()=>setup(i));city.onchange=q.oninput=()=>filter(true);$('reset').onclick=()=>setup(mode);map.on('moveend',draw);map.on('focus',()=>map.scrollWheelZoom.enable());map.on('blur',()=>map.scrollWheelZoom.disable());setup(0)
function graph(title,a,unit=''){let max=Math.max(...a.map(x=>x[1]));return '<article><strong>'+title+'</strong>'+a.map(([name,v])=>'<div>'+esc(name)+'<b>'+v.toLocaleString('ru')+unit+'</b></div><i style="width:'+100*v/max+'%"></i>').join('')+'</article>'}
function ranking(a,i){return group(a,j=>j[i]).map(([k,v])=>[k,v.length]).sort((a,b)=>b[1]-a[1]).slice(0,6)}
$('graphs').innerHTML=graph('Доля в ВРП · 2025',[['Обработка',20.9],['Добыча',19],['Торговля',9.7],['Строительство',7],['Транспорт и хранение',5.8],['Сельское хозяйство',4.1]],'%')+graph('Объекты по зонам · 10 км',ranking(O.filter(x=>x[7]!=='Вне зон'),7))
$('note').textContent='В 284 объявлениях медиана нижней границы оплаты составила 57 600 ₽. В Набережных Челнах 32 из 37 объявлений разместил КАМАЗ. Состав работодателей влияет на сравнение городов. Числа описывают выборку, а не весь рынок труда.'
let groups=group(J,a=>a[0]).sort((a,b)=>b[1].length-a[1].length)
$('labor').innerHTML=graph('Работодатели · объявления',ranking(J,2))+graph('Должности · точные названия',ranking(J,1))+graph('Число объявлений',ranking(J,0))+graph('Медиана «от», ₽ · от 10 объявлений',groups.filter(x=>x[1].length>=10).map(([k,v])=>[k,Math.round(med(v))]))
$('table').innerHTML='<table><tr><th>Город</th><th>Объявления</th><th>Медиана «от»</th></tr>'+groups.map(([c,a])=>'<tr><td>'+esc(c)+'</td><td>'+a.length+'</td><td>'+fmt(med(a))+' ₽</td></tr>').join('')+'</table>'
