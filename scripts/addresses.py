import osmium as o,json,shapely as s,re
from pathlib import Path
src='data/raw/volga-latest.osm.pbf'
region=s.geometry.shape(json.load(open('data/processed/boundary.geojson'))['geometry'])
s.prepare(region)
jobs=json.load(open('data/processed/listings.json'))
def street(st):
 return re.sub(r'улица|проспект|переулок|шоссе|проезд|площадь|бульвар|[^а-я0-9]','',st.lower().replace('ё','е'))
roads=[];houses=[]
targets=[street(j[3]) for j in jobs]
from functools import lru_cache
@lru_cache(None)
def wanted(name):return any(street(name) in j for j in targets)
for obj in o.FileProcessor(src,o.osm.NODE|o.osm.WAY).with_locations('sparse_mem_array').with_filter(o.filter.KeyFilter('addr:housenumber','highway','waterway')):
 t=obj.tags
 road=t.get('highway') in ('trunk','motorway','primary') or t.get('waterway')=='river'
 if not road and not t.get('addr:street'):continue
 if obj.is_node(): x,y=obj.location.lon,obj.location.lat
 else:
  if not obj.nodes or not obj.nodes[0].location.valid():continue
  x,y=obj.nodes[0].lon,obj.nodes[0].lat
 if not (47<x<55 and 53.8<y<56.8 and s.contains_xy(region,x,y)):continue
 if road and obj.is_way() and len(obj.nodes)>1:
  line=s.LineString([(n.lon,n.lat) for n in obj.nodes if n.location.valid()]).simplify(.001)
  if line.length>.002:roads.append([int(t.get('waterway')=='river'),[[round(b,4),round(a,4)] for a,b in line.coords]])
 elif t.get('addr:housenumber') and t.get('addr:street') and wanted(t['addr:street']):
  if obj.is_way():x,y=s.LineString([(n.lon,n.lat) for n in obj.nodes]).centroid.coords[0]
  houses.append([t['addr:street'],t['addr:housenumber'],round(y,6),round(x,6)])
json.dump(roads,open('data/processed/roads.json','w'))
json.dump(houses,open('data/processed/houses.json','w'),ensure_ascii=False)
