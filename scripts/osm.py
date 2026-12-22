import osmium as o,json,shapely as s
from pathlib import Path
region=s.geometry.shape(json.load(open('data/processed/boundary.geojson'))['geometry'])
s.prepare(region)
cats=[('amenity',['bank']),('amenity',['atm']),('shop','supermarket convenience general'.split()),('shop','beauty hairdresser massage'.split()),('man_made',['works']),('industrial','factory manufacturing bakery brewery slaughterhouse grinding_mill machine_shop metal_processing brickyard concrete_plant sawmill'.split()),('place','city town village suburb'.split())]
items=[]
for obj in o.FileProcessor('data/raw/volga-latest.osm.pbf',o.osm.NODE|o.osm.WAY).with_locations('sparse_mem_array').with_filter(o.filter.TagFilter(*[(a,v) for a,b in cats for v in b])):
 t=obj.tags
 k=next(i for i,(tag,values) in enumerate(cats) if t.get(tag) in values)
 if obj.is_node(): x,y=obj.location.lon,obj.location.lat
 else:
  pts=[(n.lon,n.lat) for n in obj.nodes if n.location.valid()]
  if len(pts)<2:continue
  x,y=s.LineString(pts).centroid.coords[0]
 if not s.contains_xy(region,x,y):continue
 items.append([k if k<5 else k-1,t.get('name:ru') or t.get('name') or t.get('brand') or t.get('operator') or '',round(y,6),round(x,6),', '.join(t[a] for a in ('addr:city','addr:street','addr:housenumber') if a in t),obj.type_str()+str(obj.id),t.get(cats[k][0])])
json.dump(items,open('data/processed/osm.json','w'),ensure_ascii=False)
print(len(items))
