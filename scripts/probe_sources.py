import requests, concurrent.futures, json
from pathlib import Path
Path("data/raw").mkdir(parents=True,exist_ok=True)
q='[out:json][timeout:15];node(55.7,49.0,55.8,49.1)[amenity=bank];out 2;'
urls={
'osm_de':('https://overpass-api.de/api/interpreter',{'data':q}),
'osm_vk':('https://maps.vk.com/osm/tools/overpass/api/interpreter',{'data':q}),
'osm_mail':('https://maps.mail.ru/osm/tools/overpass/api/interpreter',{'data':q}),
'osm_dump':('https://download.geofabrik.de/russia/volga-fed-district.html',{}),
'osm_gis':('https://data.gis-lab.info/osm_dump/dump/latest/',{}),
'jobs_portal':('https://trudvsem.ru/opendata/api/v1/vacancies/region/1600000000000',{'limit':1}),
'jobs_api':('https://opendata.trudvsem.ru/api/v1/vacancies/region/16',{'limit':1}),
'jobs_test':('https://opendata.trudvsem.ru/api/v1/vacancies',{'limit':1}),
'jobs_hh':('https://api.hh.ru/vacancies',{'area':1624,'per_page':1}),
'stats':('https://mert.tatarstan.ru/rus/info.php?id=675167',{}),
'boundary':('https://raw.githubusercontent.com/codeforamerica/click_that_hood/master/public/data/russia.geojson',{}),
}
def run(it):
 k,(url,p)=it
 try:
  r=requests.get(url,params=p,headers={'User-Agent':'TatarstanEconomyStudy/1.0 (educational regional analysis)','Accept':'application/json'},timeout=22)
  Path(f'data/raw/probe_{k}.txt').write_text(r.text)
  return k,r.status_code,len(r.content),r.text[:90]
 except Exception as e:return k,str(e)
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
 for r in ex.map(run,urls.items()):print(r,flush=True)
