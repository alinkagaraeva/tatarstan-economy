from pathlib import Path
import json,re,statistics as st,collections as co,math,csv
def read(n):return json.load(open('data/processed/'+n))
d=read('osm.json')
places={p[1]:p[2:4] for p in d if p[-1] in ('city','town')}
def dist(a,b):return math.hypot((a[0]-b[0])*111,(a[1]-b[1])*63)
def norm(s):return re.sub('[^0-9а-яa-z]','',s.lower().replace('ё','е'))
objects=[];seen=set()
for a in d:
 if a[0]==5:continue
 key=(a[0],norm(a[1]),*a[2:4])
 if key in seen:continue
 seen.add(key)
 city=min(places,key=lambda c:dist(a[2:4],places[c]))
 objects.append(a+[city if dist(a[2:4],places[city])<=10 else 'Вне зон'])
jobs=[];seen=set()
houses=co.defaultdict(list)
cities=set(j[0] for j in read('listings.json'))
for street,no,y,x in read('houses.json'):
 for city in cities:
  if dist([y,x],places[city])<15:houses[city].append((norm(street),norm(no),y,x))
for c,title,emp,addr,date,pay,url in read('listings.json'):
 key=(c,norm(title.replace('пр-кт','проспект')),norm(emp),norm(addr),pay)
 if key in seen or any(t in title for t in places if t!=c and len(t)>5) or date>'2026-12-22':continue
 seen.add(key)
 s=norm(re.split('офис|;',addr.split(c)[-1].split(', Новый город')[0])[0].replace('дом:','').replace('ДОМ','').replace('Д.',''))
 s=re.sub(r'(.+)(улица|проспект|переулок|проезд|шоссе|бульвар)([0-9].*)',r'\2\1\3',s)
 hits=[(y,x) for street,no,y,x in houses[c] if street and (s==street+no or s==no+street or s==street+'д'+no)]
 point=list(hits[0]) if len(hits)==1 else []
 match=None
 if point:
  for i,a in enumerate(objects):
   name=norm(a[1])
   if len(name)>=5 and name in norm(emp) and a[0]!=1 and dist(point,a[2:4])<.1:
    match=i;break
 jobs.append([c,title,emp,addr,date,pay,url,point,match])
jobs.sort(key=lambda j:j[4],reverse=True)
out=Path('docs') if Path('docs/index.html').exists() else Path('site/dist')
data=dict(objects=objects,places=places,jobs=jobs,border=read('boundary.geojson')['geometry'],roads=read('roads.json'))
(out/'data.js').write_text('const D='+json.dumps(data,ensure_ascii=False,separators=(',',':')))
for n,rows,header in [('jobs',jobs,'Город;Должность;Работодатель;Адрес;Дата;От руб.;Источник;Координаты;Кандидат без подтверждения (индекс с нуля)'),('objects',objects,'Код;Название;Широта;Долгота;Адрес;OSM;Тег;Зона')]:
 with open(out/(n+'.csv'),'w',encoding='utf-8-sig') as f:
  w=csv.writer(f,delimiter=';');w.writerow(header.split(';'));w.writerows(rows)
print(len(objects),co.Counter(i[0] for i in objects),co.Counter(i[7] for i in objects).most_common(8))
print(len(jobs),sum(bool(j[7]) for j in jobs),sum(j[8]!=None for j in jobs),st.median(j[5] for j in jobs),st.mean(j[5] for j in jobs),jobs[-1][4],jobs[0][4])
print(co.Counter(j[1] for j in jobs).most_common(6),co.Counter(j[2] for j in jobs).most_common(6))
for c in co.Counter(j[0] for j in jobs):
 a=[j[5] for j in jobs if j[0]==c];print(c,len(a),st.median(a))
